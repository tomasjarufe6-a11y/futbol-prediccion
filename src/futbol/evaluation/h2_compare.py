"""Ficha 007 (H2): P-log − C-log sobre DC-005 (un solo cruce a validación).

    python -m futbol.evaluation.h2_compare power  # solo <= 2018/19 -> reports/h2_potencia.json
    python -m futbol.evaluation.h2_compare eval   # 2019/20–2023/24 -> reports/h2_validacion.md

Modelos (ficha docs/experimentos/007-h2-jugadores.md):
  - C-log: logística multinomial sobre log(p_h/p_d), log(p_a/p_d) de `preds_dc005`
    (probabilidades recortadas a [1e-12, 1]).
  - P-log: las mismas dos + dv, dv_nan, aus_home, aus_away, roja_home, roja_away.
  - Ambas: L2, C = 1, intercepto, lbfgs, max_iter 1.000, variables estandarizadas con media y
    desviación del entrenamiento (columna constante → 0).
  - Walk-forward por temporada: para predecir s, un ajuste con las filas de 2014/15..s − 1 que
    tienen resultado y predicción de DC-005.

`power` no lee ni calcula nada de 2019/20 en adelante. `eval` es el único cruce.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.h1_explore import promoted_info
from futbol.evaluation.metrics import logloss_rows, rps_rows
from futbol.evaluation.run import load
from futbol.features.h2 import OUT as H2_FEATURES
from futbol.models.dc006 import DC005_PREDS, DC005_PREDS_SHA, B, boot_sd, sha256
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST, VALID

DC_COLS = ["lr_h", "lr_d"]
H2_COLS = ["dv", "dv_nan", "aus_home", "aus_away", "roja_home", "roja_away"]
DV_COLS = ["dv", "dv_nan"]
MODELS = {"clog": DC_COLS, "plog": DC_COLS + H2_COLS, "plog_dv": DC_COLS + DV_COLS}
EPS = 1e-12
C_L2 = 1.0
POWER_SEASONS = (2016, 2018)
N_VALID = 8954
MDE_K = 2.8
EARLY = 5
CLOSING = "La señal de jugadores no se había mirado antes en esta validación."
LEAD = "En validación, el once probable (valor y ausencias)"
PREDS = {"plog": FEATURES / "preds_h2_plog.parquet", "clog": FEATURES / "preds_h2_clog.parquet"}
POWER_JSON = REPORTS / "h2_potencia.json"
REPORT_MD = REPORTS / "h2_validacion.md"
CLASSES = ["H", "D", "A"]


def assemble(max_season: int) -> pd.DataFrame:
    """Filas 2014/15..max_season con y, entradas de DC-005 y variables H2 (nada posterior)."""
    if max_season > MAX_DEV_SEASON:
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    if sha256(DC005_PREDS) != DC005_PREDS_SHA:
        sys.exit("preds_dc005.parquet no coincide con el SHA-256 congelado")
    b = pd.read_parquet(FEATURES / "base.parquet",
                        columns=["match_id", "league", "season", "decision_utc", "y"])
    b = b[b["season"].between(TRAIN_FIRST, max_season)]
    dc = pd.read_parquet(DC005_PREDS, columns=["match_id", "p_h", "p_d", "p_a"])
    h2 = pd.read_parquet(H2_FEATURES)
    df = b.merge(dc, on="match_id", how="left").merge(h2, on="match_id", how="left")
    if df[H2_COLS].isna().any().any():
        sys.exit("Faltan variables H2 para algún partido: corre `make h2-features`")
    p = np.clip(df[["p_h", "p_d", "p_a"]].to_numpy(float), EPS, 1)
    df["lr_h"] = np.log(p[:, 0] / p[:, 1])
    df["lr_d"] = np.log(p[:, 2] / p[:, 1])
    df["dc_ok"] = np.isfinite(df[["p_h", "p_d", "p_a"]].to_numpy(float)).all(axis=1)
    return df.reset_index(drop=True)


def split(df: pd.DataFrame, s: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Entrenamiento: 2014/15..s − 1 con resultado y DC-005; predicción: temporada s con DC-005."""
    tr = df[df["season"].between(TRAIN_FIRST, s - 1) & df["y"].notna() & df["dc_ok"]]
    te = df[(df["season"] == s) & df["dc_ok"]]
    return tr, te


class Fit:
    """Logística multinomial de la ficha con estandarización del entrenamiento."""

    def __init__(self, X: np.ndarray, y: np.ndarray):
        self.mu = X.mean(axis=0)
        self.sd = X.std(axis=0)
        # C = 1 de la ficha. sklearn 1.10 depreca `C` y pide `alpha` = 1/C (mismo objetivo:
        # Σ log-pérdida + α‖β‖²/2, intercepto sin penalizar).
        self.model = LogisticRegression(alpha=1.0 / C_L2, solver="lbfgs", max_iter=1000,
                                        fit_intercept=True)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            self.model.fit(self.z(X), y)
        if list(self.model.classes_) != [0, 1, 2]:
            raise ValueError("El entrenamiento debe traer las tres clases")
        self.n = len(y)
        self._y = y
        self._Z = self.z(X)

    def z(self, X: np.ndarray) -> np.ndarray:
        ok = self.sd > 0
        return np.where(ok, (X - self.mu) / np.where(ok, self.sd, 1.0), 0.0)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(self.z(X))

    def contrasts(self, names: list[str]) -> pd.DataFrame:
        """Coeficientes en escala estandarizada como contrastes contra el empate (H − D, A − D)
        y su SE por la (pseudo)inversa de la Hessiana del objetivo penalizado de sklearn
        (Σ log-verosimilitud negativa + ‖β‖²/(2C), intercepto sin penalizar)."""
        Z = np.c_[np.ones(len(self._Z)), self._Z]
        P = self.model.predict_proba(self._Z)
        k, q = 3, Z.shape[1]
        H = np.zeros((k * q, k * q))
        for a in range(k):
            for c in range(k):
                w = P[:, a] * ((a == c) - P[:, c])
                H[a * q:(a + 1) * q, c * q:(c + 1) * q] = (Z * w[:, None]).T @ Z
        pen = np.ones(k * q) / C_L2
        pen[::q] = 0.0
        H += np.diag(pen)
        cov = np.linalg.pinv(H)
        theta = np.c_[self.model.intercept_, self.model.coef_].ravel()
        rows = []
        for cls, a in (("H-D", 0), ("A-D", 2)):
            for j, name in enumerate(["intercepto"] + names):
                L = np.zeros(k * q)
                L[a * q + j], L[1 * q + j] = 1.0, -1.0
                rows.append({"contraste": cls, "variable": name, "coef": float(L @ theta),
                             "se": float(np.sqrt(L @ cov @ L))})
        return pd.DataFrame(rows)


def walk_forward(df: pd.DataFrame, seasons: tuple[int, int], cols: list[str]
                 ) -> tuple[pd.DataFrame, dict[int, Fit]]:
    if seasons[1] > MAX_DEV_SEASON or df["season"].max() > MAX_DEV_SEASON:
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    out, fits = [], {}
    for s in range(seasons[0], seasons[1] + 1):
        tr, te = split(df, s)
        f = Fit(tr[cols].to_numpy(float), tr["y"].astype(int).to_numpy())
        p = f.predict(te[cols].to_numpy(float))
        out.append(pd.DataFrame({"match_id": te["match_id"].to_numpy(), "p_h": p[:, 0],
                                 "p_d": p[:, 1], "p_a": p[:, 2]}))
        fits[s] = f
    return pd.concat(out, ignore_index=True), fits


def h2_coverage(df: pd.DataFrame) -> dict:
    """Cobertura de cada variable por temporada (sin resultados)."""
    g = df.groupby("season")
    cov = pd.DataFrame({
        "n": g.size(),
        "v_home_disponible": g["v_home"].apply(lambda s: s.notna().mean()),
        "v_away_disponible": g["v_away"].apply(lambda s: s.notna().mean()),
        "dv_nan_distinto_de_0": g["dv_nan"].apply(lambda s: (s != 0).mean()),
        "aus_home_pos": g["aus_home"].apply(lambda s: (s > 0).mean()),
        "aus_away_pos": g["aus_away"].apply(lambda s: (s > 0).mean()),
        "roja_home_pos": g["roja_home"].apply(lambda s: (s > 0).mean()),
        "roja_away_pos": g["roja_away"].apply(lambda s: (s > 0).mean()),
        "dc005_disponible": g["dc_ok"].mean()})
    return {str(s): {k: round(float(v), 4) for k, v in r.items()} for s, r in cov.iterrows()}


def power_cmd() -> None:
    last = POWER_SEASONS[1]
    df = assemble(last)
    if df["season"].max() > last:
        sys.exit("power no puede ver temporadas posteriores a 2018/19")
    preds, fits = {}, {}
    for m in ("clog", "plog"):
        preds[m], fits[m] = walk_forward(df, POWER_SEASONS, MODELS[m])
    ids = preds["plog"]["match_id"]
    assert ids.equals(preds["clog"]["match_id"])
    d0 = df.set_index("match_id").loc[ids]
    y = d0["y"].to_numpy()
    ok = ~np.isnan(y)
    y = y[ok].astype(int)
    ll = {m: logloss_rows(preds[m][["p_h", "p_d", "p_a"]].to_numpy()[ok], y) for m in preds}
    d = ll["plog"] - ll["clog"]
    blocks = d0["decision_utc"].dt.strftime("%Y-%m-%d").to_numpy()[ok]
    ls = (d0["league"] + "_" + d0["season"].astype(str)).to_numpy()[ok]
    sd = {"fecha": boot_sd(d, blocks), "liga_temporada": boot_sd(d, ls)}
    se = {k: v * np.sqrt(len(d) / N_VALID) for k, v in sd.items()}
    se_max = max(se.values())
    # Ajuste "de 2018/19": el que predice 2018/19 (entrenado en 2014/15–2017/18). Como lectura
    # alternativa se informa también el ajuste con 2014/15–2018/19 (solo datos <= 2018/19).
    tr_all = df[df["y"].notna() & df["dc_ok"]]
    f_all = Fit(tr_all[MODELS["plog"]].to_numpy(float), tr_all["y"].astype(int).to_numpy())
    names = MODELS["plog"]
    out = {
        "ficha": "007",
        "potencia": {
            "temporadas_fuera_de_muestra": "2016/17–2018/19", "n": int(len(d)),
            "B": B, "semilla": 0, "sd_bootstrap": sd,
            "se_escalado_a_n_8954": se, "se_usado": se_max, "mde": MDE_K * se_max,
            "nota": "SE = SD bootstrap de la media de Δ (P-log − C-log) × √(n/8954); "
                    "no se informa la media de Δ (la ficha solo pide su SE)."},
        "coeficientes_plog_ajuste_2018": {
            "entrenamiento": "2014/15–2017/18 (el ajuste que predice 2018/19)",
            "n": fits["plog"][last].n,
            "tabla": fits["plog"][last].contrasts(names).to_dict(orient="records")},
        "coeficientes_plog_ajuste_hasta_2018": {
            "entrenamiento": "2014/15–2018/19 (lectura alternativa; solo datos <= 2018/19)",
            "n": f_all.n, "tabla": f_all.contrasts(names).to_dict(orient="records")},
        "se_coeficientes": "escala estandarizada; contrastes H − D y A − D; SE por la "
                           "pseudoinversa de la Hessiana del objetivo penalizado (L2, C = 1)",
        "cobertura": h2_coverage(df),
        "sha256_h2_features": sha256(H2_FEATURES)}
    REPORTS.mkdir(exist_ok=True)
    POWER_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(out["potencia"], indent=2, ensure_ascii=False))
    print(f"-> {POWER_JSON}")


def fmt(e, lo, hi) -> str:
    return f"Δ = {e:+.4f} [{lo:+.4f}; {hi:+.4f}]".replace(".", ",")


def sentence(e, d_ci, l_ci, d_rps) -> str:
    """Regla pre-escrita de la ficha 007 (seis desenlaces). Manda el IC de bloques de fecha."""
    (dlo, dhi), (llo, lhi) = d_ci, l_ci
    main = fmt(e, dlo, dhi)
    side = f"liga × temporada: [{llo:+.4f}; {lhi:+.4f}]".replace(".", ",")
    below = dhi < 0 and lhi < 0
    above = dlo > 0 and llo > 0
    d_ex, l_ex = (dhi < 0 or dlo > 0), (lhi < 0 or llo > 0)
    opposite = (dhi < 0 and llo > 0) or (dlo > 0 and lhi < 0)
    if below and d_rps <= 0:
        s = f"{LEAD} baja el log-loss sobre DC-005 recalibrado ({main}; {side})."
    elif below:
        s = (f"{LEAD} baja el log-loss ({main}; {side}) pero no el RPS "
             f"(Δ RPS = {d_rps:+.5f}); no cumple el criterio.")
    elif above:
        s = f"{LEAD} empeora el log-loss ({main}; {side})."
    elif opposite:
        s = (f"En validación, los dos esquemas excluyen el cero con signos opuestos ({main}; "
             f"{side}); no cumple.")
    elif d_ex != l_ex:
        which = "bloques de fecha" if d_ex else "liga × temporada"
        other = "liga × temporada" if d_ex else "bloques de fecha"
        s = (f"En validación, el IC de {which} excluye el cero y el de {other} no ({main}; "
             f"{side}); no cumple el criterio y no se distingue de forma robusta.")
    else:
        s = (f"{LEAD} no se distingue de DC-005 recalibrado ({main}; {side}); no es un empate "
             f"demostrado.")
    return f"{s} {CLOSING}"


def early_mask(base: pd.DataFrame) -> np.ndarray:
    """Fechas 1–5: ambos equipos llevan como mucho 4 partidos de liga previos en la temporada
    (conteo por equipo sobre el calendario de la maestra, sin resultados)."""
    full = pd.read_parquet(FEATURES / "base.parquet",
                           columns=["match_id", "league", "season", "date", "home", "away"])
    full = full[full["season"] <= MAX_DEV_SEASON]
    long = pd.concat([full[["match_id", "league", "season", "date", "home"]]
                      .rename(columns={"home": "team"}),
                      full[["match_id", "league", "season", "date", "away"]]
                      .rename(columns={"away": "team"})]).sort_values(["date", "match_id"])
    long["fecha"] = long.groupby(["league", "season", "team"]).cumcount() + 1
    fecha = long.groupby("match_id")["fecha"].max()
    return (fecha.reindex(base.index) <= EARLY).to_numpy()


def eval_cmd() -> None:
    df = assemble(MAX_DEV_SEASON)
    preds, fits = {}, {}
    for m in MODELS:
        preds[m], fits[m] = walk_forward(df, VALID, MODELS[m])
    for m, path in PREDS.items():
        preds[m].to_parquet(path, index=False)
    base, probs = load(["dc005"])
    for m in MODELS:
        p = preds[m].set_index("match_id").reindex(base.index)[["p_h", "p_d", "p_a"]]
        probs[m] = p.to_numpy()
        if not np.isfinite(probs[m]).all():
            sys.exit(f"Faltan predicciones de {m} en la muestra de validación")
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    ls = (base["league"] + "_" + base["season"].astype(str)).to_numpy()
    ll = {k: logloss_rows(v, y) for k, v in probs.items()}
    rps = {k: rps_rows(v, y) for k, v in probs.items()}

    def ci(d, b=blocks):
        e, lo, hi, _ = paired(d, b, n=B, seed=0)
        return e, lo, hi

    d = ll["plog"] - ll["clog"]
    e, lo, hi = ci(d)
    _, llo, lhi = ci(d, ls)
    dr, rlo, rhi = ci(rps["plog"] - rps["clog"])
    frase = sentence(e, (lo, hi), (llo, lhi), dr)

    # Secundarios descriptivos (no cambian la frase).
    r_e, r_lo, r_hi = ci(ll["plog"] - ll["dc005"])
    per = pd.DataFrame({"delta": pd.Series(d).groupby(base["season"].to_numpy()).mean(),
                        "n": pd.Series(d).groupby(base["season"].to_numpy()).size()})
    sub = []
    prom = promoted_info(base)["promoted"].to_numpy()
    early = early_mask(base)
    for name, msk in (("con ascendido", prom), ("sin ascendido", ~prom),
                      ("fechas 1–5", early), ("fechas 6+", ~early)):
        es, los, his = ci(d[msk], blocks[msk])
        sub.append({"grupo": name, "n": int(msk.sum()), "delta": es,
                    "ic_95": f"[{los:+.5f}, {his:+.5f}]"})
    dv_e, dv_lo, dv_hi = ci(ll["plog_dv"] - ll["clog"])
    dv2_e, dv2_lo, dv2_hi = ci(ll["plog"] - ll["plog_dv"])
    coefs = pd.concat([f.contrasts(MODELS["plog"]).assign(temporada=s, n=f.n)
                       for s, f in fits["plog"].items()])
    coefs["coef_se"] = [f"{c:+.4f} ({s:.4f})" for c, s in zip(coefs["coef"], coefs["se"],
                                                              strict=True)]
    ctab = coefs.pivot_table(index=["contraste", "variable"], columns="temporada",
                             values="coef_se", aggfunc="first", sort=False)
    tab = pd.DataFrame([{"modelo": k, "log_loss": v.mean(), "rps": rps[k].mean()}
                        for k, v in ll.items() if k not in ("mercado_pre", "mercado_cierre")])
    md = ["# Ficha 007: H2 (once probable) — P-log − C-log en validación 2019/20–2023/24 "
          "(un solo cruce)", "",
          f"SHA-256 h2_features: {sha256(H2_FEATURES)}",
          f"SHA-256 preds_h2_plog: {sha256(PREDS['plog'])}",
          f"SHA-256 preds_h2_clog: {sha256(PREDS['clog'])}",
          f"SHA-256 preds_dc005: {DC005_PREDS_SHA}", "",
          f"n = {len(y)} partidos · {len(np.unique(blocks))} bloques de fecha · "
          f"{len(np.unique(ls))} bloques liga × temporada · B = {B} · semilla 0", "",
          tab.to_markdown(index=False, floatfmt=".5f"), "",
          "## Criterio", "",
          f"- Δ log-loss (P-log − C-log), bloques de fecha (manda): {e:+.5f} "
          f"[{lo:+.5f}, {hi:+.5f}]",
          f"- Δ log-loss, liga × temporada: [{llo:+.5f}, {lhi:+.5f}]",
          f"- Δ RPS: {dr:+.5f} [{rlo:+.5f}, {rhi:+.5f}]", "",
          "## Secundarios (descriptivos; no cambian la frase)", "",
          f"- P-log − DC-005 crudo: {r_e:+.5f} [{r_lo:+.5f}, {r_hi:+.5f}]",
          f"- P-log solo con dv y dv_nan − C-log: {dv_e:+.5f} [{dv_lo:+.5f}, {dv_hi:+.5f}]",
          f"- P-log (seis) − P-log (dv, dv_nan): {dv2_e:+.5f} [{dv2_lo:+.5f}, {dv2_hi:+.5f}]",
          "", "Δ por temporada:", "", per.to_markdown(floatfmt=".5f"), "",
          "Δ por subgrupo (IC con bloques de fecha; fechas 1–5 = ambos equipos con ≤ 4 partidos "
          "de liga previos en la temporada):", "",
          pd.DataFrame(sub).to_markdown(index=False, floatfmt=".5f"), "",
          "Coeficientes de P-log por temporada predicha (escala estandarizada, contrastes contra "
          "el empate; SE por la pseudoinversa de la Hessiana del objetivo penalizado):", "",
          ctab.to_markdown(), "",
          "## Frase (regla pre-escrita)", "", frase, ""]
    REPORTS.mkdir(exist_ok=True)
    REPORT_MD.write_text("\n".join(md), "utf-8")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["power", "eval"])
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    power_cmd() if a.cmd == "power" else eval_cmd()


if __name__ == "__main__":
    main()
