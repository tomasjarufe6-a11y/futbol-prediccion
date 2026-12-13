"""Ficha 008: combinador (A6) y declaración del modelo puro.

    python -m futbol.models.stack validate   # 2017/18–2023/24 walk-forward -> reports/stack_*
    python -m futbol.models.stack freeze     # escribe reports/modelo_puro.json (tras validar)

Candidatos (fijos, sin búsqueda): S-log (logística multinomial L2, C = 1) y S-cb (CatBoost +
temperatura). Entrenamiento por temporada: para predecir s, filas de 2014/15..s−1 con resultado y
las cuatro predicciones base. Temperatura p^(1/T) renormalizada, T ∈ [0,5; 2], estimada con las
predicciones fuera de muestra del mismo candidato desde 2017/18 hasta s − 1. Detalle y protocolo en
docs/experimentos/008-combinador-modelo-puro.md.

`season_predictions` es la única función de cálculo: la usan la validación, el ensayo general y
la prueba final (con `max_season` permitido por `walkforward.dev_limit()`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LogisticRegression

from futbol.config import FEATURES, REPORTS
from futbol.models.walkforward import TRAIN_FIRST, VALID, dev_limit
from futbol.utils import sha256

BASE_MODELS = ["dc005", "dc006", "h1_tiros", "catboost_pi"]
CONTEXT = ["no_crowd", "rest_diff", "promoted_home", "promoted_away"]
H2_COLS = ["dv", "dv_nan", "aus_home", "aus_away", "roja_home", "roja_away"]
FIRST_PRED = 2017          # primera temporada predicha (2014/15–2016/17 solo entrenan)
CLIP = 1e-12
T_BOUNDS = (0.5, 2.0)
CB_PARAMS = dict(loss_function="MultiClass", iterations=500, depth=3, learning_rate=0.03,
                 l2_leaf_reg=10, random_seed=0, thread_count=4, verbose=False)
# S-log: L2 con alpha = 1/C, C = 1 (scikit-learn >= 1.10 depreca `C`; alpha = 1/C es idéntico)
LOGIT_PARAMS = dict(alpha=1.0, solver="lbfgs", max_iter=1000)
CANDIDATES = ("s_log", "s_cb")
INDIVIDUAL = ("dc006", "h1_tiros")
SIMPLICITY = ("dc006", "h1_tiros", "s_log", "s_cb")  # desempate (< 1e-5)
TIE = 1e-5
BRONZE_BASELINES = ["dixon_coles", "dc_justo", "dc005", "catboost_pi"]


def promoted_flags(base: pd.DataFrame) -> pd.DataFrame:
    """Ascendido = no jugó en esa liga la temporada anterior (regla de `dc_fair.predict`)."""
    teams = {(lg, s): set(t["home"]) | set(t["away"])
             for (lg, s), t in base.groupby(["league", "season"])}
    ph = [h not in teams.get((lg, s - 1), {h})
          for lg, s, h in zip(base["league"], base["season"], base["home"], strict=True)]
    pa = [a not in teams.get((lg, s - 1), {a})
          for lg, s, a in zip(base["league"], base["season"], base["away"], strict=True)]
    return pd.DataFrame({"promoted_home": np.array(ph, int), "promoted_away": np.array(pa, int)},
                        index=base.index)


def load_inputs(max_season: int, use_h2: bool = False,
                preds_dir=FEATURES, suffix: str = "") -> pd.DataFrame:
    """Tabla del apilador: una fila por partido con objetivo, contexto y log-odds de los base.

    `max_season` debe estar permitido por `dev_limit()` (2023 salvo en la prueba final).
    `suffix` permite leer predicciones base de otra corrida (p. ej. las de la prueba final).
    """
    if max_season > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    b = pd.read_parquet(FEATURES / "base.parquet",
                        columns=["match_id", "league", "season", "date", "decision_utc", "home",
                                 "away", "y", "no_crowd", "rest_diff", "matchweek_block"])
    b = b[(b["season"] >= TRAIN_FIRST - 1) & (b["season"] <= max_season)].copy()
    b = b.join(promoted_flags(b))
    b = b[b["season"] >= TRAIN_FIRST].set_index("match_id")
    b["rest_diff"] = b["rest_diff"].clip(-14, 14).fillna(0.0)
    for m in BASE_MODELS:
        p = pd.read_parquet(preds_dir / f"preds_{m}{suffix}.parquet").set_index("match_id")
        p = p.reindex(b.index)[["p_h", "p_d", "p_a"]].to_numpy()
        p = np.clip(p, CLIP, 1)
        b[f"{m}_lhd"] = np.log(p[:, 0] / p[:, 1])
        b[f"{m}_lad"] = np.log(p[:, 2] / p[:, 1])
        b[f"{m}_ok"] = np.isfinite(p).all(axis=1)
    if use_h2:
        h = pd.read_parquet(preds_dir / f"h2_features{suffix}.parquet").set_index("match_id")
        b = b.join(h[H2_COLS])
    return b


def feature_cols(use_h2: bool) -> list[str]:
    cols = [f"{m}_{k}" for m in BASE_MODELS for k in ("lhd", "lad")] + CONTEXT
    return cols + (H2_COLS if use_h2 else [])


def _standardize(tr: pd.DataFrame, te: pd.DataFrame, cols: list[str]):
    mu = tr[cols].mean()
    sd = tr[cols].std(ddof=0)
    const = sd <= 0
    sd[const] = 1.0
    xtr = ((tr[cols] - mu) / sd).to_numpy()
    xte = ((te[cols] - mu) / sd).to_numpy()
    xtr[:, const.to_numpy()] = 0.0
    xte[:, const.to_numpy()] = 0.0
    return xtr, xte


def _fit_predict(name: str, tr: pd.DataFrame, te: pd.DataFrame, cols: list[str]):
    y = tr["y"].astype(int).to_numpy()
    if name == "s_log":
        xtr, xte = _standardize(tr, te, cols)
        m = LogisticRegression(**LOGIT_PARAMS)
        m.fit(xtr, y)
        info = {"coef": m.coef_.round(5).tolist(), "intercept": m.intercept_.round(5).tolist(),
                "n_iter": int(m.n_iter_.max())}
        return m.predict_proba(xte), info
    xtr, xte = _standardize(tr, te, cols)
    xtr = pd.DataFrame(xtr, columns=cols).assign(league=tr["league"].to_numpy())
    xte = pd.DataFrame(xte, columns=cols).assign(league=te["league"].to_numpy())
    m = CatBoostClassifier(**CB_PARAMS, cat_features=["league"])
    m.fit(xtr, y)
    return m.predict_proba(xte), {"tree_count": int(m.tree_count_)}


def temperature(p: np.ndarray, y: np.ndarray) -> float:
    lp = np.log(np.clip(p, CLIP, 1))

    def nll(t):
        z = lp / t
        z = z - z.max(axis=1, keepdims=True)
        q = np.exp(z)
        q /= q.sum(axis=1, keepdims=True)
        return -np.log(np.clip(q[np.arange(len(y)), y], CLIP, 1)).mean()

    return float(minimize_scalar(nll, bounds=T_BOUNDS, method="bounded",
                                 options={"xatol": 1e-6}).x)


def apply_temperature(p: np.ndarray, t: float) -> np.ndarray:
    z = np.log(np.clip(p, CLIP, 1)) / t
    z = z - z.max(axis=1, keepdims=True)
    q = np.exp(z)
    return q / q.sum(axis=1, keepdims=True)


def season_predictions(tab: pd.DataFrame, seasons: list[int], use_h2: bool,
                       candidates=CANDIDATES) -> tuple[pd.DataFrame, dict]:
    """Walk-forward por temporada. Devuelve predicciones (raw y finales) y la bitácora del ajuste.

    Para s entrena con filas de TRAIN_FIRST..s−1 con resultado y con las cuatro predicciones base
    finitas. La temperatura de s usa las predicciones raw fuera de muestra del mismo candidato en
    FIRST_PRED..s−1 (por eso se predice desde FIRST_PRED).
    """
    cols = feature_cols(use_h2)
    ok_cols = [f"{m}_ok" for m in BASE_MODELS]
    out, log = [], {}
    for s in seasons:
        tr = tab[(tab["season"] < s) & tab["y"].notna() & tab[ok_cols].all(axis=1)]
        te = tab[tab["season"] == s]
        if te.empty:
            continue
        if use_h2 and tr[H2_COLS].isna().any().any():
            raise ValueError("Variables H2 con NaN en el entrenamiento (deben venir imputadas)")
        rows = pd.DataFrame(index=te.index)
        rows["season"] = s
        for c in candidates:
            p, info = _fit_predict(c, tr, te, cols)
            rows[[f"{c}_raw_h", f"{c}_raw_d", f"{c}_raw_a"]] = p
            log.setdefault(c, {})[int(s)] = {"n_train": len(tr), **info}
        out.append(rows)
    pred = pd.concat(out)
    # temperatura, con las predicciones raw fuera de muestra de temporadas anteriores
    yy = tab["y"]
    for c in candidates:
        raw = pred[[f"{c}_raw_h", f"{c}_raw_d", f"{c}_raw_a"]]
        fin = raw.to_numpy().copy()
        for s in seasons:
            prev = pred.index[(pred["season"] < s) & (pred["season"] >= FIRST_PRED)]
            prev = prev[yy.reindex(prev).notna().to_numpy()]
            cur = (pred["season"] == s).to_numpy()
            if len(prev) == 0 or not cur.any():
                log[c][int(s)]["T"] = None
                continue
            t = temperature(raw.loc[prev].to_numpy(), yy.loc[prev].astype(int).to_numpy())
            log[c][int(s)]["T"] = round(t, 6)
            if c == "s_cb":
                fin[cur] = apply_temperature(fin[cur], t)
        pred[[f"{c}_h", f"{c}_d", f"{c}_a"]] = fin
    return pred, log


def invalid_to_uniform(p: np.ndarray) -> tuple[np.ndarray, int]:
    """Ficha 008: NaN, fuera de (0, 1) o suma ≠ 1 ± 1e-9 → (1/3, 1/3, 1/3)."""
    bad = (~np.isfinite(p).all(axis=1) | (p <= 0).any(axis=1) | (p >= 1).any(axis=1)
           | (np.abs(p.sum(axis=1) - 1) > 1e-9))
    q = p.copy()
    q[bad] = 1 / 3
    return q, int(bad.sum())


def git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return "desconocido"


def validate_cmd(use_h2: bool) -> None:
    from futbol.evaluation.stack_report import report  # informe descriptivo (no ciego)
    tab = load_inputs(VALID[1], use_h2)
    seasons = list(range(FIRST_PRED, VALID[1] + 1))
    pred, log = season_predictions(tab, seasons, use_h2)
    variants = {"": use_h2}
    if use_h2:  # variante sin H2 para el vivo (ficha 007/008)
        tab0 = load_inputs(VALID[1], False)
        pred0, log0 = season_predictions(tab0, seasons, False)
        variants["_sinH2"] = False
    for c in CANDIDATES:
        p = pred[[f"{c}_h", f"{c}_d", f"{c}_a"]].rename(columns=lambda k: "p_" + k[-1])
        p.reset_index().to_parquet(FEATURES / f"preds_{c}.parquet", index=False)
        if use_h2:
            p0 = pred0[[f"{c}_h", f"{c}_d", f"{c}_a"]].rename(columns=lambda k: "p_" + k[-1])
            p0.reset_index().to_parquet(FEATURES / f"preds_{c}_sinH2.parquet", index=False)
    (REPORTS / "stack_ajustes.json").write_text(json.dumps(
        {"use_h2": use_h2, "log": log, "log_sinH2": log0 if use_h2 else None},
        indent=1, ensure_ascii=False), "utf-8")
    report(use_h2)


def _logit_spec() -> dict:
    """Especificación del logit como quedó congelada en modelo_puro.json (en términos de C)."""
    return {"C": 1.0 / LOGIT_PARAMS["alpha"],
            **{k: v for k, v in LOGIT_PARAMS.items() if k != "alpha"}}


def freeze_cmd() -> None:
    sel = json.loads((REPORTS / "stack_seleccion.json").read_text("utf-8"))
    use_h2 = sel["use_h2"]
    files = {m: sha256(FEATURES / f"preds_{m}.parquet") for m in
             BASE_MODELS + list(CANDIDATES) + BRONZE_BASELINES}
    if use_h2:
        files["h2_features"] = sha256(FEATURES / "h2_features.parquet")
        for c in CANDIDATES:
            files[f"{c}_sinH2"] = sha256(FEATURES / f"preds_{c}_sinH2.parquet")
    h1p = FEATURES / "h1_params_tiros.json"
    (REPORTS / "h1_params_tiros.json").write_bytes(h1p.read_bytes())
    out = {"declarado": sel["declarado"], "use_h2": use_h2,
           "variante_vivo": (sel["declarado"] + "_sinH2"
                             if use_h2 and sel["declarado"] in CANDIDATES else sel["declarado"]),
           "commit_codigo": git_head(), "logloss_validacion": sel["logloss"],
           "especificacion": {"base": BASE_MODELS, "contexto": CONTEXT,
                              "h2": H2_COLS if use_h2 else [], "cb": CB_PARAMS,
                              "logit": _logit_spec(),
                              "T_bounds": T_BOUNDS, "first_pred": FIRST_PRED},
           "sha256": {k + ".parquet": v for k, v in files.items()},
           "h1_params_tiros.json": sha256(REPORTS / "h1_params_tiros.json"),
           "dc005_params.json": sha256(REPORTS / "dc005_params.json"),
           "dc006_params.json": sha256(REPORTS / "dc006_params.json")}
    (REPORTS / "modelo_puro.json").write_text(json.dumps(out, indent=2, ensure_ascii=False),
                                              "utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["validate", "freeze"])
    ap.add_argument("--h2", action="store_true",
                    help="solo si la ficha 007 cumplió su criterio (regla de la ficha 008)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    validate_cmd(a.h2) if a.cmd == "validate" else freeze_cmd()


if __name__ == "__main__":
    main()
