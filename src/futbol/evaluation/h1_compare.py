"""Comparación de la ficha 003 (H1) contra Dixon-Coles, en validación 2019/20–2023/24.

Usa la misma muestra que `make eval` (partidos con todas las probabilidades finitas, incluido el
cierre) y bloques de jornada para el bootstrap. Δ = H1 − referencia, por partido; p unilateral
bootstrap = fracción de réplicas con Δ medio ≥ 0. Holm sobre la familia {tiros, xG, xG-estado}
con m = 3 fijo (ficha 003), aunque todavía no existan todas las variantes.
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.metrics import logloss_rows, rps_rows
from futbol.evaluation.run import load

FAMILY = ["h1_tiros", "h1_xg", "h1_xg_estado"]
HOLM_M = 3
REFS = ["dixon_coles", "catboost_pi"]


def paired(d: np.ndarray, blocks: np.ndarray, n: int = 2000, seed: int = 0):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(blocks, return_inverse=True)
    s, c = np.bincount(inv, d), np.bincount(inv)
    draws = rng.integers(0, len(uniq), (n, len(uniq)))
    boot = s[draws].sum(1) / c[draws].sum(1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    # p con corrección (k + 1) / (B + 1): nunca 0 con B réplicas finitas (auditoría B1).
    return d.mean(), lo, hi, float(((boot >= 0).sum() + 1) / (n + 1))


def holm(pvals: dict[str, float], m: int) -> dict[str, float]:
    order = sorted(pvals, key=pvals.get)
    out, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (m - i) * pvals[k]))
        out[k] = run
    return out


def main() -> None:
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--h1", nargs="*", default=["h1_goles", "h1_tiros"])
    args = ap.parse_args()
    h1s = [m for m in args.h1 if (FEATURES / f"preds_{m}.parquet").exists()]
    base, probs = load(REFS + h1s)
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    rows, p_fam = [], {}
    for m in h1s:
        for ref in REFS:
            dll = logloss_rows(probs[m], y) - logloss_rows(probs[ref], y)
            drps = rps_rows(probs[m], y) - rps_rows(probs[ref], y)
            e, lo, hi, p = paired(dll, blocks)
            er, lor, hir, _ = paired(drps, blocks)
            rows.append({"modelo": m, "contra": ref, "n": len(y), "dlogloss": e,
                         "ic_logloss": f"[{lo:+.5f}, {hi:+.5f}]", "p_unilateral": p,
                         "drps": er, "ic_rps": f"[{lor:+.5f}, {hir:+.5f}]"})
            if ref == "dixon_coles" and m in FAMILY:
                p_fam[m] = p
    t = pd.DataFrame(rows)
    ph = holm(p_fam, HOLM_M)
    t["p_holm"] = [ph.get(m) if r == "dixon_coles" else None
                   for m, r in zip(t["modelo"], t["contra"], strict=True)]
    by = []
    for key in ("league", "season"):
        for g, idx in base.groupby(key).indices.items():
            for m in h1s + REFS:
                by.append({"corte": key, "grupo": g, "modelo": m,
                           "log_loss": logloss_rows(probs[m][idx], y[idx]).mean()})
    by = pd.DataFrame(by)
    md = ["# Ficha 003: H1 contra Dixon-Coles y CatBoost + pi (validación 2019/20–2023/24)", "",
          "Δ = H1 − referencia por partido (negativo = H1 mejor). IC 95 % y p unilateral por "
          f"bootstrap de jornadas; Holm con m = {HOLM_M} sobre {FAMILY} contra Dixon-Coles.", "",
          t.to_markdown(index=False, floatfmt=".5f"), ""]
    for key in ("league", "season"):
        pv = by[by.corte == key].pivot(index="grupo", columns="modelo", values="log_loss")
        md += [f"## Log-loss por {'liga' if key == 'league' else 'temporada'}", "",
               pv.to_markdown(floatfmt=".4f"), ""]
    (REPORTS / "h1_validacion.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
