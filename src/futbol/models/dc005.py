"""Ficha 005: congelar el baseline Dixon-Coles (DC-005).

    python -m futbol.models.dc005 grid     # solo <= 2018/19 -> reports/dc005_*.{json,csv}
    python -m futbol.models.dc005 predict  # lee SOLO reports/dc005_params.json -> preds_dc005

La grilla, la regla de selección, los bordes y el control están en la ficha
docs/experimentos/005-baseline-dc-congelado.md.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.models import dc_fair as D
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST

FIT = D.FIT_SEASONS
ALL = None  # ventana "toda"
GRID = {"xi": [0.00045, 0.0009, 0.0018, 0.0036], "window": [3, 5, 8, ALL],
        "lam": [0.5, 2.0, 8.0], "m": [1.0, 4.0, 16.0], "o": [0.0, -0.15, -0.30]}
DC_JUSTO = (0.0018, 3, 2.0, 1.0, -0.15)
AUDITOR = (0.0018, 8, 2.0, 4.0, -0.15)
PARAMS = REPORTS / "dc005_params.json"
GRID_CSV = REPORTS / "dc005_grid.csv"
TIE = 1e-6


def _days(window):
    return None if window is None else int(window) * 365


def _job(args):
    combo, league = args
    xi, window, lam, m, o = combo
    b = D.load_base(FIT[1])
    try:
        pr = D.predict(b, FIT, xi, lam, o, [league], window_days=_days(window), m=m)
    except D.FitFailed as e:
        return combo, league, None, str(e)
    y = b.set_index("match_id").loc[pr["match_id"], "y"].astype(int).to_numpy()
    p = pr[["p_h", "p_d", "p_a"]].to_numpy()
    return combo, league, (float(-np.log(p[np.arange(len(y)), y]).sum()), len(y)), None


def _score(combos, leagues, workers):
    jobs = [(c, lg) for c in combos for lg in leagues]
    acc: dict[tuple, list] = {c: [0.0, 0, None] for c in combos}
    with ProcessPoolExecutor(workers) as ex:
        for c, _, r, err in ex.map(_job, jobs, chunksize=1):
            if r is None:
                acc[c][2] = err
            else:
                acc[c][0] += r[0]
                acc[c][1] += r[1]
    rows = []
    for c, (s, n, err) in acc.items():
        rows.append({"xi": c[0], "window": "toda" if c[1] is None else c[1], "lam": c[2],
                     "m": c[3], "o": c[4], "n": n,
                     "logloss_ajuste": np.nan if err else s / n, "error": err or ""})
    return pd.DataFrame(rows)


def _simplicity(r) -> tuple:
    w = 99 if r["window"] == "toda" else int(r["window"])
    return (w, r["m"], r["lam"], abs(r["o"]), -r["xi"])


def select(grid: pd.DataFrame) -> pd.Series:
    ok = grid[grid["error"] == ""]
    nmax = ok["n"].max()
    ok = ok[ok["n"] == nmax]  # mismos partidos para todas
    best = ok["logloss_ajuste"].min()
    near = ok[ok["logloss_ajuste"] <= best + TIE]
    return near.loc[min(near.index, key=lambda i: _simplicity(near.loc[i]))]


def _edges(r, values) -> dict[str, list]:
    """Dimensiones en borde y el valor nuevo hacia afuera (una sola ronda)."""
    new = {}
    for k in ("xi", "lam", "m"):
        v = values[k]
        if r[k] == min(v):
            new[k] = [min(v) / 2]
        elif r[k] == max(v):
            new[k] = [max(v) * 2]
    if r["o"] == min(values["o"]):
        new["o"] = [-0.45]
    return new


def grid_cmd(workers: int) -> None:
    t0 = time.time()
    leagues = sorted(D.load_base(FIT[1])["league"].unique())
    ctrl = _score([DC_JUSTO, AUDITOR], leagues, workers)
    print(ctrl.to_string(index=False), flush=True)
    if (ctrl["error"] != "").any():
        sys.exit("Control fallido: DC-justo o la variante del auditor no convergen")
    dcj = ctrl.iloc[0]["logloss_ajuste"]
    if not abs(dcj - 0.97685) <= 1e-5:
        sys.exit(f"Control fallido: DC-justo da {dcj:.6f}, se esperaba 0,97685 ± 0,00001")
    aud = ctrl.iloc[1]["logloss_ajuste"]
    ctrl_note = (f"control DC-justo {dcj:.6f} (OK); variante del auditor {aud:.6f} "
                 f"({'OK' if abs(aud - 0.97543) <= 1e-4 else 'DIFIERE > 0,0001'})")
    print(ctrl_note, flush=True)
    combos = list(itertools.product(*GRID.values()))
    grid = _score(combos, leagues, workers)
    best = select(grid)
    edges = _edges(best, GRID)
    expanded = {}
    if edges:
        vals = {k: list(v) for k, v in GRID.items()}
        for k, extra in edges.items():
            vals[k] = vals[k] + extra
        allc = set(itertools.product(*vals.values()))
        extra_c = sorted(allc - set(combos), key=str)
        expanded = {k: v for k, v in edges.items()}
        grid = pd.concat([grid, _score(extra_c, leagues, workers)], ignore_index=True)
        best = select(grid)
    still_edge = _edges(best, {k: sorted(set(grid[k])) for k in ("xi", "lam", "m", "o")})
    params = {"xi": float(best["xi"]),
              "window": None if best["window"] == "toda" else int(best["window"]),
              "lam": float(best["lam"]), "m": float(best["m"]), "o": float(best["o"]),
              "logloss_ajuste": float(best["logloss_ajuste"]), "n_ajuste": int(best["n"]),
              "control": ctrl_note, "ampliacion_de_bordes": expanded,
              "sigue_en_borde": sorted(still_edge), "combinaciones_con_error":
                  int((grid["error"] != "").sum())}
    REPORTS.mkdir(exist_ok=True)
    grid.sort_values("logloss_ajuste").to_csv(GRID_CSV, index=False)
    PARAMS.write_text(json.dumps(params, indent=2, ensure_ascii=False), "utf-8")
    print(grid.sort_values("logloss_ajuste").head(15).to_string(index=False))
    print(json.dumps(params, indent=2, ensure_ascii=False))
    print(f"grilla en {time.time() - t0:.0f} s")


def _pred_league(args):
    lg, p = args
    b = D.load_base(MAX_DEV_SEASON)
    return D.predict(b, (TRAIN_FIRST, MAX_DEV_SEASON), p["xi"], p["lam"], p["o"], [lg],
                     window_days=_days(p["window"]), m=p["m"], on_fail="fallback")


def predict_cmd(workers: int) -> None:
    p = json.loads(PARAMS.read_text("utf-8"))
    leagues = sorted(D.load_base(MAX_DEV_SEASON)["league"].unique())
    with ProcessPoolExecutor(min(workers, len(leagues))) as ex:
        preds = pd.concat(ex.map(_pred_league, [(lg, p) for lg in leagues]), ignore_index=True)
    preds.to_parquet(FEATURES / "preds_dc005.parquet", index=False)
    print(f"dc005: {len(preds)} predicciones; fechas con ajuste de respaldo: "
          f"{int(preds['fallback'].sum())} partidos")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["grid", "predict"])
    # --workers solo reparte el trabajo en procesos; no cambia ningún resultado (ficha 005).
    ap.add_argument("--workers", type=int, default=14)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    grid_cmd(a.workers) if a.cmd == "grid" else predict_cmd(a.workers)


if __name__ == "__main__":
    main()
