"""Tabla comparativa reproducible (`make eval`), período de validación 2019/20–2023/24.

Compara cada modelo contra el mercado en el instante de decisión (pre) y contra el cierre
de referencia (jerarquía A.7), con IC 95 % por bootstrap de bloques de jornada.
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.metrics import (brier_rows, calibration_table, ece, logloss_rows,
                                       rps_rows)
from futbol.models.walkforward import VALID

MARKETS = {"mercado_pre": "p_ref_pre", "mercado_cierre": "p_ref_close"}


def load(models: list[str], seasons=VALID) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    if seasons[1] > VALID[1]:
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    base = pd.read_parquet(FEATURES / "base.parquet")
    base = base[base["season"].between(*seasons) & base["y"].notna()].set_index("match_id")
    probs = {}
    for name, pref in MARKETS.items():
        probs[name] = base[[f"{pref}_{s}" for s in "hda"]].to_numpy()
    for m in models:
        p = pd.read_parquet(FEATURES / f"preds_{m}.parquet").set_index("match_id")
        probs[m] = p.reindex(base.index)[["p_h", "p_d", "p_a"]].to_numpy()
    ok = np.ones(len(base), bool)
    for p in probs.values():
        ok &= np.isfinite(p).all(axis=1)
    base = base[ok]
    probs = {k: v[ok] for k, v in probs.items()}
    return base, probs


def ratio_ci(a: np.ndarray, b: np.ndarray, blocks: np.ndarray, n=2000, seed=0):
    """Skill = 1 − mean(a)/mean(b) con IC por bootstrap de bloques."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(blocks, return_inverse=True)
    sa, sb = np.bincount(inv, a), np.bincount(inv, b)
    d = rng.integers(0, len(uniq), (n, len(uniq)))
    boot = 1 - sa[d].sum(1) / sb[d].sum(1)
    return 1 - a.sum() / b.sum(), *np.percentile(boot, [2.5, 97.5])


def evaluate(models: list[str], seasons=VALID) -> tuple[pd.DataFrame, pd.DataFrame,
                                                         pd.DataFrame]:
    base, probs = load(models, seasons)
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    ll_close = logloss_rows(probs["mercado_cierre"], y)
    ll_pre = logloss_rows(probs["mercado_pre"], y)
    rows, by = [], []
    for name, p in probs.items():
        ll = logloss_rows(p, y)
        sk_c = ratio_ci(ll, ll_close, blocks)
        sk_p = ratio_ci(ll, ll_pre, blocks)
        rows.append({
            "modelo": name, "n": len(y), "log_loss": ll.mean(),
            "brier": brier_rows(p, y).mean(), "rps": rps_rows(p, y).mean(), "ece": ece(p, y),
            "skill_vs_pre": sk_p[0], "skill_vs_pre_ic": f"[{sk_p[1]:+.4f}, {sk_p[2]:+.4f}]",
            "skill_vs_cierre": sk_c[0],
            "skill_vs_cierre_ic": f"[{sk_c[1]:+.4f}, {sk_c[2]:+.4f}]",
        })
        for key in ("league", "season"):
            for g, idx in base.groupby(key).indices.items():
                by.append({"modelo": name, "corte": key, "grupo": g,
                           "log_loss": ll[idx].mean(), "rps": rps_rows(p[idx], y[idx]).mean()})
    cal = pd.concat([calibration_table(p, y).assign(modelo=n) for n, p in probs.items()])
    return pd.DataFrame(rows), pd.DataFrame(by), cal


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*",
                    default=["freq", "elo_logit", "dixon_coles", "catboost_pi"])
    args = ap.parse_args()
    avail = [m for m in args.models if (FEATURES / f"preds_{m}.parquet").exists()]
    table, by, cal = evaluate(avail)
    REPORTS.mkdir(exist_ok=True)
    pd.options.display.float_format = "{:.4f}".format
    by_l = by[by.corte == "league"].pivot(index="grupo", columns="modelo", values="log_loss")
    by_s = by[by.corte == "season"].pivot(index="grupo", columns="modelo", values="log_loss")
    md = ["# Evaluación en validación (2019/20–2023/24)", "",
          "Skill = 1 − log-loss_modelo / log-loss_mercado; IC 95 % por bootstrap de jornadas.",
          "Mercado pre = cuotas del viernes/martes (instante de decisión); cierre = jerarquía A.7"
          " (en validación: Pinnacle de cierre, Shin).", "",
          table.to_markdown(index=False, floatfmt=".4f"), "", "## Log-loss por liga", "",
          by_l.to_markdown(floatfmt=".4f"), "", "## Log-loss por temporada", "",
          by_s.to_markdown(floatfmt=".4f")]
    (REPORTS / "eval_validacion.md").write_text("\n".join(md), "utf-8")
    cal.to_csv(REPORTS / "calibracion_validacion.csv", index=False)
    print("\n".join(md))


if __name__ == "__main__":
    main()
