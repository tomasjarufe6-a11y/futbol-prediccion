"""Ficha 004: H1-tiros contra DC-justo (validación 2019/20–2023/24), análisis pre-registrado.

Principal: Δ log-loss = H1-tiros − DC-justo, bootstrap de bloques de fecha de decisión, p
unilateral (k + 1)/(B + 1). Robustez: bloques liga × temporada y t sobre Δ por temporada.
Secundarias: Δ RPS, DC-justo − Dixon-Coles y el Δ principal con y sin recién ascendido.
No declaradas (exploratorias): DC-justo − Dixon-Coles con ascendido y DC-justo − CatBoost + pi.
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from scipy import stats

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.h1_explore import promoted_info
from futbol.evaluation.metrics import logloss_rows, rps_rows
from futbol.evaluation.run import load


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    base, probs = load(["dixon_coles", "dc_justo", "h1_tiros", "catboost_pi"])
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    ll = {k: logloss_rows(v, y) for k, v in probs.items()}
    rps = {k: rps_rows(v, y) for k, v in probs.items()}
    params = json.loads((FEATURES / "dc_fair_params.json").read_text("utf-8"))
    grid = pd.read_csv(FEATURES / "dc_fair_grid.csv")

    def row(name, d, b=blocks):
        e, lo, hi, p = paired(d, b)
        return {"comparación": name, "n": len(d), "n_bloques": len(np.unique(b)), "delta": e,
                "ic": f"[{lo:+.5f}, {hi:+.5f}]", "p_unilateral": p}

    d = ll["h1_tiros"] - ll["dc_justo"]
    main_rows = [row("PRINCIPAL: log-loss H1-tiros − DC-justo", d),
                 row("RPS H1-tiros − DC-justo", rps["h1_tiros"] - rps["dc_justo"])]
    ls = (base["league"] + "_" + base["season"].astype(str)).to_numpy()
    rob = [row("bloques liga × temporada", d, ls)]
    per = pd.Series(d).groupby(base["season"].to_numpy()).mean()
    t, p2 = stats.ttest_1samp(per, 0)
    rob.append({"comparación": "t sobre Δ por temporada (gl = 4)", "n": len(d), "n_bloques": 5,
                "delta": per.mean(), "ic": f"t = {t:.2f}",
                "p_unilateral": p2 / 2 if t < 0 else 1 - p2 / 2})
    info = promoted_info(base)
    prom = info["promoted"].to_numpy()
    sec = [row("log-loss DC-justo − Dixon-Coles", ll["dc_justo"] - ll["dixon_coles"]),
           row("log-loss H1-tiros − DC-justo, con ascendido", d[prom], blocks[prom]),
           row("log-loss H1-tiros − DC-justo, sin ascendido", d[~prom], blocks[~prom])]
    nodecl = [row("log-loss DC-justo − Dixon-Coles, con ascendido",
                  (ll["dc_justo"] - ll["dixon_coles"])[prom], blocks[prom]),
              row("log-loss DC-justo − CatBoost + pi", ll["dc_justo"] - ll["catboost_pi"])]
    tab = pd.DataFrame([{"modelo": k, "log_loss": v.mean(), "rps": rps[k].mean()}
                        for k, v in ll.items()])
    md = ["# Ficha 004: H1-tiros contra DC-justo (validación 2019/20–2023/24)", "",
          f"Hiperparámetros de DC-justo (grilla en 2014/15–2018/19): {params}", "",
          "## Grilla (log-loss de ajuste 2014/15–2018/19)", "",
          grid.to_markdown(index=False, floatfmt=".5f"), "",
          "## Log-loss y RPS en validación", "", tab.to_markdown(index=False, floatfmt=".4f"), "",
          "## Análisis principal (pre-registrado)", "",
          pd.DataFrame(main_rows).to_markdown(index=False, floatfmt=".5f"), "",
          "## Robustez (declarada)", "", pd.DataFrame(rob).to_markdown(index=False,
                                                                       floatfmt=".5f"), "",
          "## Secundarias declaradas (sin corrección por multiplicidad)", "",
          pd.DataFrame(sec).to_markdown(index=False, floatfmt=".5f"), "",
          "## No declaradas en la ficha (exploratorias)", "",
          pd.DataFrame(nodecl).to_markdown(index=False, floatfmt=".5f"), ""]
    (REPORTS / "dc_justo_validacion.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
