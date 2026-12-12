"""Ficha 006: tiros en Dixon-Coles (DC-tiros), anidado en DC-005.

    python -m futbol.models.dc006 grid     # solo <= 2018/19 -> reports/dc006_{params.json,grid.csv}
    python -m futbol.models.dc006 predict  # lee SOLO reports/dc006_params.json -> preds_dc006

Diseño, regla 1 (rezago de tiros), selección, compuerta y potencia en
docs/experimentos/006-tiros-en-dixon-coles.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from futbol.config import FEATURES, INTERIM, REPORTS
from futbol.models import dc_fair as D
from futbol.models.h1 import shot_coefficients
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST

FIT = D.FIT_SEASONS
GRID_WX = [0.0, 0.125, 0.25, 0.5, 1.0, 2.0]
EDGE_UP = 4.0
LAG = 3
LAG_SENS = 7
TIE = 1e-5
GATE = 0.0003
B = 10_000
DC005_PARAMS = REPORTS / "dc005_params.json"
DC005_PREDS = FEATURES / "preds_dc005.parquet"
DC005_PREDS_SHA = "95a71cee47a1fd74f72351f534c7f38545d5926b6c93a76181f10b0656442987"
CONTROL_LL = 0.975229
C_ROUND = (0.275, 0.0037)
PARAMS = REPORTS / "dc006_params.json"
GRID_CSV = REPORTS / "dc006_grid.csv"


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def with_shots(b: pd.DataFrame, c1: float, c2: float) -> pd.DataFrame:
    """Agrega x_h, x_a = c1·tiros al arco + c2·max(tiros − al arco, 0), igual que h1.prepare."""
    m = pd.read_parquet(INTERIM / "matches.parquet",
                        columns=["match_id", "hs", "as_", "hst", "ast"]).set_index("match_id")
    m = m.reindex(b["match_id"])
    b = b.copy()
    b["x_h"] = (c1 * m["hst"] + c2 * (m["hs"] - m["hst"]).clip(lower=0)).to_numpy()
    b["x_a"] = (c1 * m["ast"] + c2 * (m["as_"] - m["ast"]).clip(lower=0)).to_numpy()
    return b


def frozen_coefficients() -> tuple[float, float]:
    """Una sola vez, en `grid`, con temporadas <= 2018/19 (la función usa 2005/06–2018/19)."""
    m = pd.read_parquet(INTERIM / "matches.parquet",
                        columns=["match_id", "season", "fthg", "ftag", "hs", "as_", "hst", "ast"])
    c1, c2 = shot_coefficients(m[m["season"] <= FIT[1]])
    if (round(c1, 3), round(c2, 4)) != C_ROUND:
        sys.exit(f"Control fallido: c1, c2 = {c1}, {c2}; se esperaba {C_ROUND}")
    return c1, c2


def _dc005() -> dict:
    return json.loads(DC005_PARAMS.read_text("utf-8"))


def _predict(b, seasons, league, p, wx, c1, c2, lag, on_fail="raise"):
    b = with_shots(b, c1, c2) if wx > 0 else b
    w = None if p["window"] is None else int(p["window"]) * 365
    return D.predict(b, seasons, p["xi"], p["lam"], p["o"], [league], window_days=w, m=p["m"],
                     on_fail=on_fail, wx=wx, shot_lag_days=lag)


def _job(args):
    wx, league, c1, c2, lag = args
    b = D.load_base(FIT[1])
    try:
        pr = _predict(b, FIT, league, _dc005(), wx, c1, c2, lag)
    except D.FitFailed as e:
        return wx, league, lag, None, str(e)
    pr = pr.merge(b[["match_id", "y", "decision_utc"]], on="match_id")
    p = pr[["p_h", "p_d", "p_a"]].to_numpy()
    pr["ll"] = -np.log(p[np.arange(len(pr)), pr["y"].astype(int).to_numpy()])
    return wx, league, lag, pr, None


def _score(wxs, leagues, c1, c2, workers, lag=LAG):
    jobs = [(wx, lg, c1, c2, lag) for wx in wxs for lg in leagues]
    rows, per, errs = {}, {}, {}
    with ProcessPoolExecutor(workers) as ex:
        for wx, _, _, pr, err in ex.map(_job, jobs, chunksize=1):
            if pr is None:
                errs[wx] = err
            else:
                per.setdefault(wx, []).append(pr)
    for wx in wxs:
        if wx in errs:
            rows[wx] = {"w_x": wx, "n": 0, "logloss_ajuste": np.nan, "error": errs[wx]}
            continue
        pr = pd.concat(per[wx], ignore_index=True).sort_values("match_id")
        per[wx] = pr
        rows[wx] = {"w_x": wx, "n": len(pr), "logloss_ajuste": pr["ll"].mean(), "error": ""}
    return pd.DataFrame(rows.values()), per


def boot_sd(d: np.ndarray, blocks: np.ndarray, n: int = B, seed: int = 0) -> float:
    """Desviación estándar bootstrap de la media de d, remuestreando bloques (como `paired`)."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(blocks, return_inverse=True)
    s, c = np.bincount(inv, d), np.bincount(inv)
    draws = rng.integers(0, len(uniq), (n, len(uniq)))
    return float((s[draws].sum(1) / c[draws].sum(1)).std(ddof=1))


def coverage() -> dict[str, float]:
    """Fracción de partidos con tiros completos por liga × temporada (solo <= 2018/19)."""
    b = with_shots(D.load_base(FIT[1]), 1.0, 1.0)
    ok = b["x_h"].notna() & b["x_a"].notna()
    cov = ok.groupby([b["league"], b["season"]]).mean()
    return {f"{lg}_{s}": round(float(v), 4) for (lg, s), v in cov.items() if v < 1}


def select(grid: pd.DataFrame) -> pd.Series:
    ok = grid[grid["error"] == ""]
    ok = ok[ok["n"] == ok["n"].max()]
    near = ok[ok["logloss_ajuste"] <= ok["logloss_ajuste"].min() + TIE]
    return near.loc[near["w_x"].idxmin()]


def grid_cmd(workers: int) -> None:
    t0 = time.time()
    if sha256(DC005_PREDS) != DC005_PREDS_SHA:
        sys.exit("preds_dc005.parquet no coincide con el SHA-256 congelado")
    c1, c2 = frozen_coefficients()
    print(f"c1 = {c1!r}, c2 = {c2!r}", flush=True)
    leagues = sorted(D.load_base(FIT[1])["league"].unique())
    # Control: w_x = 0 reproduce DC-005 (agregado y por partido) antes de ver el resto.
    ctrl, per = _score([0.0], leagues, c1, c2, workers)
    if ctrl["error"].iloc[0]:
        sys.exit("Control fallido: w_x = 0 no converge")
    ll0 = float(ctrl["logloss_ajuste"].iloc[0])
    ref = pd.read_parquet(DC005_PREDS).set_index("match_id")
    p0 = per[0.0].set_index("match_id")
    maxdiff = float(np.abs(p0[["p_h", "p_d", "p_a"]].to_numpy()
                           - ref.loc[p0.index, ["p_h", "p_d", "p_a"]].to_numpy()).max())
    print(f"control w_x = 0: {ll0:.6f}; máx |Δp| por partido vs preds_dc005 = {maxdiff:.2e}",
          flush=True)
    if abs(ll0 - CONTROL_LL) > 1e-5 or maxdiff > 1e-9:
        sys.exit("Control fallido: w_x = 0 no reproduce DC-005")
    rest, per_rest = _score(GRID_WX[1:], leagues, c1, c2, workers)
    grid = pd.concat([ctrl, rest], ignore_index=True)
    per.update(per_rest)
    best = select(grid)
    expanded = []
    if best["w_x"] == max(GRID_WX):
        extra, per_extra = _score([EDGE_UP], leagues, c1, c2, workers)
        grid = pd.concat([grid, extra], ignore_index=True)
        per.update(per_extra)
        expanded = [EDGE_UP]
        best = select(grid)
    wx = float(best["w_x"])
    gain = ll0 - float(best["logloss_ajuste"])
    gate_open = wx > 0 and gain >= GATE
    params = {"w_x": wx, "c1": c1, "c2": c2, "shot_lag_days": LAG,
              "dc005": {k: _dc005()[k] for k in ("xi", "window", "lam", "m", "o")},
              "logloss_ajuste": float(best["logloss_ajuste"]), "logloss_ajuste_wx0": ll0,
              "mejora_vs_wx0": gain, "n_ajuste": int(best["n"]),
              "control": f"w_x = 0: {ll0:.6f}; máx |Δp| vs preds_dc005 = {maxdiff:.2e} (OK)",
              "ampliacion_de_bordes": expanded,
              "sigue_en_borde": bool(wx == grid["w_x"].max()),
              "combinaciones_con_error": int((grid["error"] != "").sum()),
              "compuerta_abierta": gate_open,
              "cobertura_tiros_incompleta_ajuste": coverage()}
    if gate_open:
        # Potencia (ajuste): SE del Δ pareado con ambos esquemas, escalado a n de validación.
        a = per[wx].set_index("match_id")
        z = per[0.0].set_index("match_id").loc[a.index]
        d = (a["ll"] - z["ll"]).to_numpy()
        blocks = a["decision_utc"].astype(str).to_numpy()
        bb = D.load_base(FIT[1]).set_index("match_id").loc[a.index]
        ls = (bb["league"] + "_" + bb["season"].astype(str)).to_numpy()
        ses = {}
        for name, bl in (("fecha", blocks), ("liga_temporada", ls)):
            ses[name] = boot_sd(d, bl) * np.sqrt(len(d) / 8954)
        se = max(ses.values())
        params["potencia"] = {"se_escalado": ses, "se_usado": se, "mde_80": 2.8 * se,
                              "nota": "cota inferior (ver ficha)"}
        # Sensibilidad pre-declarada (descriptiva): la elegida con rezago de 7 días.
        sens, _ = _score([wx], leagues, c1, c2, workers, lag=LAG_SENS)
        params["sensibilidad_rezago_7"] = float(sens["logloss_ajuste"].iloc[0])
    REPORTS.mkdir(exist_ok=True)
    grid.sort_values("w_x").to_csv(GRID_CSV, index=False)
    PARAMS.write_text(json.dumps(params, indent=2, ensure_ascii=False), "utf-8")
    print(grid.sort_values("w_x").to_string(index=False))
    print(json.dumps(params, indent=2, ensure_ascii=False))
    print(f"grilla en {time.time() - t0:.0f} s")


def _pred_league(args):
    lg, p = args
    b = D.load_base(MAX_DEV_SEASON)
    return _predict(b, (TRAIN_FIRST, MAX_DEV_SEASON), lg, p["dc005"], p["w_x"], p["c1"],
                    p["c2"], p["shot_lag_days"], on_fail="fallback")


def predict_cmd(workers: int) -> None:
    p = json.loads(PARAMS.read_text("utf-8"))
    if not p["compuerta_abierta"]:
        sys.exit("Compuerta cerrada en ajuste: la ficha 006 no cruza a validación")
    leagues = sorted(D.load_base(MAX_DEV_SEASON)["league"].unique())
    with ProcessPoolExecutor(min(workers, len(leagues))) as ex:
        preds = pd.concat(ex.map(_pred_league, [(lg, p) for lg in leagues]), ignore_index=True)
    preds.to_parquet(FEATURES / "preds_dc006.parquet", index=False)
    print(f"dc006: {len(preds)} predicciones; partidos con ajuste de respaldo: "
          f"{int(preds['fallback'].sum())}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["grid", "predict"])
    # --workers solo reparte el trabajo en procesos; no cambia ningún resultado.
    ap.add_argument("--workers", type=int, default=14)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    grid_cmd(a.workers) if a.cmd == "grid" else predict_cmd(a.workers)


if __name__ == "__main__":
    main()
