"""Ficha de partido (PLAN §2, página 6): `python -m futbol.export.match_cards`.

Escribe en `web/public/data/matches/` (contrato en `web/public/data/matches/SCHEMA.md`):
  - index.json               lista ligera por temporada y liga;
  - {season}_{league}.json   detalle de cada partido.

Cubre la validación (2019/20–2023/24) y la prueba final (2024/25–2025/26). Nunca 2026/27.

Por partido: p del modelo puro S-log, p de sus cuatro insumos, λ de DC-005 y la grilla de
marcadores de Dixon-Coles, mercado pre (promedio, Shin) y cierre de referencia (probabilidades
sin margen, derivadas propias), marcador, log-loss del modelo y del cierre, y la descomposición del
logit de S-log (H−D y A−D) en contribuciones coef × x estandarizada.

Coeficientes de S-log: no están guardados con su media/DE, así que reajusto cada temporada s con la
misma tabla (`stack.load_inputs`) y la misma regla (entreno con temporadas < s,
`stack._standardize` + la logística de `stack._fit_predict`). Verifico que las probabilidades
reconstruidas coinciden con las guardadas a 1e-9.

ρ de Dixon-Coles: tampoco está guardado. Lo despejo exactamente de (λ_h, λ_a, p_d) de DC-005: la
corrección τ(ρ) no cambia la masa total y mueve p_d de forma lineal en ρ. Compruebo que la grilla
con ese ρ reproduce p_h, p_d, p_a guardadas; si no (recorte de τ), lo marco y caigo a Poisson
independiente (`grid: "poisson_aprox"`).

Prueba final: para cargar 2024/25–2025/26 abro la vía con `walkforward.final_test_open(...)`
solo dentro de esta exportación. Está permitido porque la prueba final ya se miró (ver
reports/prueba_final/); aquí no se elige nada con esos datos, solo se describen.

Nada de filas crudas de Football-Data: solo predicciones propias, probabilidades sin margen
derivadas por mí y el marcador final.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression

from futbol.config import FEATURES, ROOT, TOP5, season_label
from futbol.export.replay import reserva
from futbol.models import stack as S
from futbol.models import walkforward as W

OUT = ROOT / "web" / "public" / "data" / "matches"
PF = FEATURES / "prueba_final"
CONFIRM = "abro la prueba final una sola vez"
VALID_SEASONS = list(range(W.VALID[0], W.VALID[1] + 1))   # 2019..2023
FINAL_SEASONS = list(range(W.TEST[0], W.TEST[1] + 1))     # 2024..2025
MAX_SEASON = W.TEST[1]                                     # nunca 2026/27
ND = 4
MAXG = 11
TOP_SCORES = 6
CLIP = 1e-12
FAMILIES = [
    ("dc005", "Dixon-Coles (DC-005)", ["dc005_lhd", "dc005_lad"]),
    ("dc006", "DC con tiros", ["dc006_lhd", "dc006_lad"]),
    ("h1_tiros", "Modelo de estados (H1)", ["h1_tiros_lhd", "h1_tiros_lad"]),
    ("catboost_pi", "CatBoost + pi-ratings", ["catboost_pi_lhd", "catboost_pi_lad"]),
    ("contexto", "Contexto (descanso, ascendidos)", list(S.CONTEXT)),
]
# Familia combinada (no entra en la suma del logit: es dc005 + dc006).
COMBINED = [("dixon_coles_total", "Dixon-Coles (goles + tiros)", ["dc005", "dc006"])]
CONTRIB_NOTE = ("DC-005 y DC con tiros están muy correlacionados: sus contribuciones individuales "
                "se compensan; mirar la combinada.")
INPUT_LABELS = {"dc005": "DC-005", "dc006": "DC-tiros", "h1_tiros": "H1-tiros",
                "catboost_pi": "CatBoost+pi"}


# ------------------------------------------------------------------ S-log: ajuste y descomposición
def fit_slog_season(tab: pd.DataFrame, s: int, cols: list[str]) -> dict:
    """Reajusta S-log para la temporada `s` exactamente como `stack.season_predictions`."""
    ok_cols = [f"{m}_ok" for m in S.BASE_MODELS]
    tr = tab[(tab["season"] < s) & tab["y"].notna() & tab[ok_cols].all(axis=1)]
    te = tab[tab["season"] == s]
    xtr, xte = S._standardize(tr, te, cols)
    m = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
    m.fit(xtr, tr["y"].astype(int).to_numpy())
    p_ref, info = S._fit_predict("s_log", tr, te, cols)   # misma función que la validación
    p = m.predict_proba(xte)
    if np.abs(p - p_ref).max() > 1e-12:
        raise RuntimeError(f"S-log {s}: reajuste distinto de stack._fit_predict")
    if list(m.classes_) != [0, 1, 2]:
        raise RuntimeError("Clases inesperadas en S-log")
    return {"season": s, "index": te.index, "x": xte, "coef": m.coef_, "intercept": m.intercept_,
            "p": p, "n_train": len(tr), "mu": tr[cols].mean(), "sd": tr[cols].std(ddof=0)}


def decompose(fit: dict) -> dict:
    """Logit H−D y A−D = intercepto + Σ_j (w_kj − w_Dj)·x_j. Devuelve todo sin redondear."""
    w, b, x = fit["coef"], fit["intercept"], fit["x"]
    whd, wad = w[0] - w[1], w[2] - w[1]
    c_hd, c_ad = x * whd, x * wad
    return {"b_hd": b[0] - b[1], "b_ad": b[2] - b[1], "c_hd": c_hd, "c_ad": c_ad,
            "logit_hd": b[0] - b[1] + c_hd.sum(axis=1), "logit_ad": b[2] - b[1] + c_ad.sum(axis=1)}


def softmax_from_logits(lhd: np.ndarray, lad: np.ndarray) -> np.ndarray:
    z = np.c_[lhd, np.zeros_like(lhd), lad]
    z = z - z.max(axis=1, keepdims=True)
    q = np.exp(z)
    return q / q.sum(axis=1, keepdims=True)


def slog_tables() -> tuple[dict[int, dict], dict[int, pd.DataFrame]]:
    """Ajustes por temporada (validación y prueba final) y probabilidades guardadas."""
    cols = S.feature_cols(False)
    fits, stored = {}, {}
    tab_v = S.load_inputs(W.VALID[1])
    sv = pd.read_parquet(FEATURES / "preds_s_log.parquet").set_index("match_id")
    for s in VALID_SEASONS:
        fits[s] = fit_slog_season(tab_v, s, cols)
        stored[s] = sv
    # Prueba final: ya se miró (reports/prueba_final/); abro la vía solo para describirla.
    with W.final_test_open(CONFIRM):
        tab_f = S.load_inputs(MAX_SEASON, preds_dir=PF)
    sf = pd.read_parquet(PF / "preds_declarado.parquet").set_index("match_id")
    for s in FINAL_SEASONS:
        fits[s] = fit_slog_season(tab_f, s, cols)
        stored[s] = sf
    return fits, stored


# ------------------------------------------------------------------ Dixon-Coles: ρ y grilla
_G = np.arange(MAXG)


def _indep(lh: np.ndarray, la: np.ndarray) -> np.ndarray:
    return poisson.pmf(_G[None, :, None], lh[:, None, None]) * \
        poisson.pmf(_G[None, None, :], la[:, None, None])


def dc_grid(lh: np.ndarray, la: np.ndarray, rho: np.ndarray) -> np.ndarray:
    """Grilla 11×11 normalizada, igual que `dc_fair.onextwo` (antes de agregar a 1X2)."""
    g = _indep(lh, la)
    g[:, 0, 0] *= 1 - lh * la * rho
    g[:, 0, 1] *= 1 + lh * rho
    g[:, 1, 0] *= 1 + la * rho
    g[:, 1, 1] *= 1 - rho
    g = np.clip(g, 0, None)
    return g / g.sum(axis=(1, 2), keepdims=True)


def onextwo(g: np.ndarray) -> np.ndarray:
    gd = np.subtract.outer(_G, _G)
    return np.c_[(g * (gd > 0)).sum(axis=(1, 2)), (g * (gd == 0)).sum(axis=(1, 2)),
                 (g * (gd < 0)).sum(axis=(1, 2))]


def recover_rho(lh: np.ndarray, la: np.ndarray, p_d: np.ndarray) -> np.ndarray:
    """ρ exacto: τ conserva la masa y p_d·S = D0 − 2·ρ·λh·λa·e^{−λh−λa}."""
    g = _indep(lh, la)
    tot = g.sum(axis=(1, 2))
    d0 = np.trace(g, axis1=1, axis2=2)
    return (d0 - p_d * tot) / (2 * lh * la * np.exp(-lh - la))


# ------------------------------------------------------------------ armado
def _r(x) -> float | None:
    x = float(x)
    return round(x, ND) + 0.0 if np.isfinite(x) else None  # + 0.0: sin -0.0


def _p3(row) -> dict | None:
    v = [float(t) for t in row]
    if not np.isfinite(v).all():
        return None
    return {"h": round(v[0], ND), "d": round(v[1], ND), "a": round(v[2], ND)}


def _ll(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    out = np.full(len(y), np.nan)
    ok = np.isfinite(y) & np.isfinite(p).all(axis=1)
    yi = y[ok].astype(int)
    out[ok] = -np.log(np.clip(p[ok][np.arange(ok.sum()), yi], CLIP, 1))
    return out


def build_frame() -> tuple[pd.DataFrame, dict]:
    """Una fila por partido 2019/20–2025/26 con todo lo que exporta la ficha (sin redondear)."""
    fits, stored = slog_tables()
    cols = S.feature_cols(False)
    rows, fitinfo, max_err = [], {}, 0.0
    for s, fit in fits.items():
        dec = decompose(fit)
        p_rec = softmax_from_logits(dec["logit_hd"], dec["logit_ad"])
        p_st = stored[s].reindex(fit["index"])[["p_h", "p_d", "p_a"]].to_numpy()
        err = float(np.abs(p_rec - p_st).max())
        max_err = max(max_err, err)
        if not err < 1e-9:
            raise RuntimeError(f"S-log {s}: reconstrucción ≠ guardado ({err:.2e})")
        f = pd.DataFrame(index=fit["index"])
        f["p_h"], f["p_d"], f["p_a"] = p_st.T
        f["logit_hd"], f["logit_ad"] = dec["logit_hd"], dec["logit_ad"]
        f["b_hd"], f["b_ad"] = dec["b_hd"], dec["b_ad"]
        for j, c in enumerate(cols):
            f[f"chd_{c}"] = dec["c_hd"][:, j]
            f[f"cad_{c}"] = dec["c_ad"][:, j]
        rows.append(f)
        whd, wad = fit["coef"][0] - fit["coef"][1], fit["coef"][2] - fit["coef"][1]
        fitinfo[s] = {"n_train": int(fit["n_train"]),
                      "train_seasons": f"{season_label(S.TRAIN_FIRST)}–{season_label(s - 1)}",
                      "intercept": {"hd": _r(dec["b_hd"]), "ad": _r(dec["b_ad"])},
                      "coef": {c: {"hd": _r(whd[j]), "ad": _r(wad[j])}
                               for j, c in enumerate(cols)},
                      "mean": {c: _r(fit["mu"][c]) for c in cols},
                      "sd": {c: _r(fit["sd"][c]) for c in cols}}
    df = pd.concat(rows)
    df.index.name = "match_id"

    b = pd.read_parquet(FEATURES / "base.parquet", columns=[
        "match_id", "league", "season", "date", "kickoff_utc", "home", "away", "fthg", "ftag",
        "y", "pre_odds_usable", *[f"p_avg_pre_shin_{k}" for k in "hda"],
        *[f"p_ref_close_{k}" for k in "hda"], "ref_close_src"]).set_index("match_id")
    b = b[b["season"].between(VALID_SEASONS[0], MAX_SEASON)]
    df = df.join(b, how="left")
    if df["season"].isna().any() or (df["season"] > MAX_SEASON).any():
        raise RuntimeError("Partidos fuera de 2019/20–2025/26")

    for m in S.BASE_MODELS:
        pv = pd.read_parquet(FEATURES / f"preds_{m}.parquet").set_index("match_id")
        pf = pd.read_parquet(PF / f"preds_{m}.parquet").set_index("match_id")
        src = pd.concat([pv[pv.index.isin(df.index[df["season"] <= W.VALID[1]])],
                         pf[pf.index.isin(df.index[df["season"] >= W.TEST[0]])]])
        src = src.reindex(df.index)
        for k in "hda":
            df[f"{m}_{k}"] = src[f"p_{k}"]
        if m == "dc005":
            df["lambda_h"], df["lambda_a"] = src["lambda_h"], src["lambda_a"]

    lh, la = df["lambda_h"].to_numpy(), df["lambda_a"].to_numpy()
    rho = recover_rho(lh, la, df["dc005_d"].to_numpy())
    g = dc_grid(lh, la, rho)
    dc_err = np.abs(onextwo(g) - df[["dc005_h", "dc005_d", "dc005_a"]].to_numpy()).max(axis=1)
    exact = dc_err < 1e-9
    if (~exact).any():
        g[~exact] = dc_grid(lh[~exact], la[~exact], np.zeros((~exact).sum()))
    df["rho"] = np.where(exact, rho, np.nan)
    df["grid_exact"] = exact
    flat = g.reshape(len(df), -1)
    top = np.argsort(-flat, axis=1, kind="stable")[:, :TOP_SCORES]
    df["top_scores"] = [[[int(i // MAXG), int(i % MAXG), round(float(fl[i]), ND)] for i in t]
                        for t, fl in zip(top, flat, strict=True)]

    y = df["y"].to_numpy(dtype=float)
    df["ll_model"] = _ll(df[["p_h", "p_d", "p_a"]].to_numpy(), y)
    df["ll_close"] = _ll(df[[f"p_ref_close_{k}" for k in "hda"]].to_numpy(), y)
    stats = {"max_err_slog": max_err, "dc_exact": int(exact.sum()), "dc_aprox": int((~exact).sum()),
             "max_err_dc": float(dc_err[exact].max()) if exact.any() else None,
             "fits": fitinfo}
    return df.sort_values(["season", "league", "kickoff_utc", "date"]), stats


def _split(s: int) -> str:
    return "validacion" if s <= W.VALID[1] else "prueba_final"


def match_record(mid: str, r: pd.Series, cols: list[str]) -> dict:
    res = {0: "H", 1: "D", 2: "A"}.get(int(r["y"])) if pd.notna(r["y"]) else None
    fam = {}
    for key, _, vs in FAMILIES:
        fam[key] = {"hd": _r(sum(r[f"chd_{c}"] for c in vs)),
                    "ad": _r(sum(r[f"cad_{c}"] for c in vs))}
    comb = {}
    fam_vars = {k: vs for k, _, vs in FAMILIES}
    for key, _, parts in COMBINED:
        vs = [c for f in parts for c in fam_vars[f]]
        comb[key] = {"hd": _r(sum(r[f"chd_{c}"] for c in vs)),
                     "ad": _r(sum(r[f"cad_{c}"] for c in vs))}
    ko = r["kickoff_utc"]
    return {
        "id": mid,
        "date": str(pd.Timestamp(r["date"]).date()),
        "kickoff_utc": None if pd.isna(ko) else pd.Timestamp(ko).isoformat(),
        "home": r["home"], "away": r["away"],
        "score": None if pd.isna(r["fthg"]) else [int(r["fthg"]), int(r["ftag"])],
        "result": res,
        "p_model": _p3(r[["p_h", "p_d", "p_a"]]),
        "inputs": {m: _p3(r[[f"{m}_h", f"{m}_d", f"{m}_a"]]) for m in S.BASE_MODELS},
        "lambda": {"h": _r(r["lambda_h"]), "a": _r(r["lambda_a"])},
        "rho": _r(r["rho"]),
        "grid": "dixon_coles" if r["grid_exact"] else "poisson_aprox",
        "top_scores": r["top_scores"],
        # El pre se toma ~6 h después de la decisión: solo se publica si es usable.
        "p_market_pre": _p3(r[[f"p_avg_pre_shin_{k}" for k in "hda"]])
        if pd.notna(r["pre_odds_usable"]) and bool(r["pre_odds_usable"]) else None,
        "market_pre_usable": bool(r["pre_odds_usable"]) if pd.notna(r["pre_odds_usable"])
        else None,
        "p_close": _p3(r[[f"p_ref_close_{k}" for k in "hda"]]),
        "close_src": None if pd.isna(r["ref_close_src"]) else str(r["ref_close_src"]),
        "logloss": {"model": _r(r["ll_model"]), "close": _r(r["ll_close"])},
        "explain": {
            "logit": {"hd": _r(r["logit_hd"]), "ad": _r(r["logit_ad"])},
            "intercept": {"hd": _r(r["b_hd"]), "ad": _r(r["b_ad"])},
            "families": fam,
            "combined": comb,
            "vars": {"hd": [_r(r[f"chd_{c}"]) for c in cols],
                     "ad": [_r(r[f"cad_{c}"]) for c in cols]},
        },
    }


def _dump(path: Path, obj) -> int:
    txt = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path.write_text(txt + "\n", "utf-8")
    return path.stat().st_size


def export(out: Path = OUT) -> dict:
    t0 = time.time()
    df, stats = build_frame()
    cols = S.feature_cols(False)
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    fam_meta = [{"key": k, "label": lab, "vars": vs} for k, lab, vs in FAMILIES]
    comb_meta = [{"key": k, "label": lab, "families": fs} for k, lab, fs in COMBINED]
    res = reserva()
    index = {"generated_utc": now, "model": "s_log", "reserva": res, "seasons": []}
    total = 0
    for s, ds in df.groupby("season", sort=True):
        s = int(s)
        if s > MAX_SEASON:
            raise RuntimeError("2026/27 no se exporta")
        entry = {"season": s, "label": season_label(s), "split": _split(s), "leagues": []}
        for lg, dl in ds.groupby("league", sort=True):
            fname = f"{s}_{lg}.json"
            matches = [match_record(mid, r, cols) for mid, r in dl.iterrows()]
            detail = {"generated_utc": now, "season": s, "label": season_label(s),
                      "split": _split(s), "league": lg, "league_name": TOP5.get(lg, lg),
                      "model": "s_log", "reserva": res, "note": CONTRIB_NOTE,
                      "variables": cols, "families": fam_meta, "combined": comb_meta,
                      "inputs": INPUT_LABELS, "fit": stats["fits"][s], "matches": matches}
            total += _dump(out / fname, detail)
            entry["leagues"].append({
                "league": lg, "name": TOP5.get(lg, lg), "file": fname, "n": len(matches),
                "matches": [{"id": m["id"], "date": m["date"], "home": m["home"],
                             "away": m["away"], "score": m["score"], "p": m["p_model"]}
                            for m in matches]})
        index["seasons"].append(entry)
    total += _dump(out / "index.json", index)
    info = {"n_matches": len(df), "bytes": total, "seconds": round(time.time() - t0, 1),
            **{k: v for k, v in stats.items() if k != "fits"}}
    return info


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore", category=FutureWarning, module="sklearn")
    info = export()
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
