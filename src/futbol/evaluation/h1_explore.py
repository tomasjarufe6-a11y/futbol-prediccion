"""Ficha 003: análisis EXPLORATORIOS posteriores al resultado (no pre-registrados, sin corrección
por multiplicidad). Reproduce las salvedades de la auditoría y la revisión estadística.

1. Robustez de la dependencia: bloques liga×temporada y t sobre los 5 Δ por temporada.
2. Partidos con recién ascendido (equipo que no jugó en esa liga la temporada anterior) y, dentro
   de ellos, según cuántos partidos lleva el ascendido en la temporada (1–6 = pseudo-equipo del
   baseline Dixon-Coles; 7+ = estimación propia).
3. Aporte de los tiros con hiperparámetros iguales: H1 con los hiperparámetros de tiros y w_x = 0,
   y H1 con los de goles y el w_x de tiros.
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from scipy import stats

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.metrics import logloss_rows
from futbol.evaluation.run import load
from futbol.models import h1
from futbol.models.walkforward import MAX_DEV_SEASON, VALID


def promoted_info(base: pd.DataFrame) -> pd.DataFrame:
    """Para cada partido: ¿hay un recién ascendido? y partidos previos del ascendido en la
    temporada (el mínimo si hay dos)."""
    full = pd.read_parquet(FEATURES / "base.parquet", columns=["match_id", "league", "season",
                                                               "date", "home", "away"])
    full = full[full["season"] <= MAX_DEV_SEASON]
    teams = {(lg, s): set(t["home"]) | set(t["away"]) for (lg, s), t in
             full.groupby(["league", "season"])}
    long = pd.concat([full[["match_id", "league", "season", "date", "home"]]
                      .rename(columns={"home": "team"}),
                      full[["match_id", "league", "season", "date", "away"]]
                      .rename(columns={"away": "team"})]).sort_values(["date", "match_id"])
    long["n_prev"] = long.groupby(["league", "season", "team"]).cumcount()
    long["promoted"] = [t not in teams.get((lg, s - 1), {t})
                        for lg, s, t in zip(long["league"], long["season"], long["team"],
                                            strict=True)]
    pr = long[long["promoted"]].groupby("match_id")["n_prev"].min()
    out = pd.DataFrame(index=base.index)
    out["promoted"] = out.index.isin(pr.index)
    out["n_prev_promoted"] = pr.reindex(out.index)
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    base, probs = load(["dixon_coles", "catboost_pi", "h1_goles", "h1_tiros"])
    y = base["y"].astype(int).to_numpy()
    ll = {k: logloss_rows(v, y) for k, v in probs.items()}
    d = ll["h1_tiros"] - ll["dixon_coles"]
    md = ["# Ficha 003 — análisis exploratorios (posteriores al resultado)", "",
          "No pre-registrados y sin corrección por multiplicidad. Δ = H1-tiros − Dixon-Coles.", ""]

    # 1. Robustez
    blocks = base["matchweek_block"].to_numpy()
    ls = (base["league"] + "_" + base["season"].astype(str)).to_numpy()
    rows = []
    for name, b in (("jornada (pre-registrado)", blocks), ("liga × temporada", ls)):
        e, lo, hi, p = paired(d, b)
        rows.append({"bloques": name, "n_bloques": len(np.unique(b)), "delta": e,
                     "ic": f"[{lo:+.5f}, {hi:+.5f}]", "p_unilateral": p})
    per_season = pd.Series(d).groupby(base["season"].to_numpy()).mean()
    t, p2 = stats.ttest_1samp(per_season, 0)
    rows.append({"bloques": "temporada (t de Student, gl = 4)", "n_bloques": len(per_season),
                 "delta": per_season.mean(), "ic": f"t = {t:.2f}",
                 "p_unilateral": p2 / 2 if t < 0 else 1 - p2 / 2})
    md += ["## 1. Robustez a la dependencia entre jornadas", "",
           pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"), ""]

    # 2. Ascendidos
    info = promoted_info(base)
    groups = {
        "sin ascendido": ~info["promoted"],
        "con ascendido": info["promoted"],
        "  ascendido con 0–5 partidos previos": info["n_prev_promoted"] < 6,
        "  ascendido con 6+ partidos previos": info["n_prev_promoted"] >= 6,
    }
    rows = []
    for name, m in groups.items():
        m = m.to_numpy()
        e, lo, hi, p = paired(d[m], blocks[m])
        rows.append({"grupo": name, "n": int(m.sum()), "delta": e,
                     "ic": f"[{lo:+.5f}, {hi:+.5f}]",
                     "aporte_a_la_ganancia": d[m].sum() / d.sum()})
    md += ["## 2. Recién ascendidos", "",
           "Recién ascendido = equipo que no jugó en esa liga la temporada anterior. El baseline "
           "Dixon-Coles agrupa a los equipos con menos de 6 partidos en la ventana en un "
           "pseudo-equipo.", "",
           pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"), ""]

    # 3. Aporte de los tiros con hiperparámetros iguales
    par = {v: h1.Params(**json.loads((FEATURES / f"h1_params_{v}.json").read_text("utf-8")))
           for v in h1.VARIANTS}
    df = h1.prepare("tiros", MAX_DEV_SEASON)
    swaps = {
        "dinámica de tiros: con tiros − sin tiros": (
            par["tiros"], h1.Params(**{**par["tiros"].__dict__, "w_x": 0.0})),
        "dinámica de goles: con tiros − sin tiros": (
            h1.Params(**{**par["goles"].__dict__, "w_x": par["tiros"].w_x}), par["goles"]),
    }
    rows = []
    idx = base.index
    for name, (pa, pb) in swaps.items():
        a = h1.run_filter(df, pa, VALID).set_index("match_id").reindex(idx)
        b = h1.run_filter(df, pb, VALID).set_index("match_id").reindex(idx)
        dd = (logloss_rows(a[["p_h", "p_d", "p_a"]].to_numpy(), y)
              - logloss_rows(b[["p_h", "p_d", "p_a"]].to_numpy(), y))
        for g, m in (("todos", np.ones(len(y), bool)),
                     ("sin ascendido", ~info["promoted"].to_numpy())):
            e, lo, hi, p = paired(dd[m], blocks[m])
            rows.append({"comparación": name, "partidos": g, "delta": e,
                         "ic": f"[{lo:+.5f}, {hi:+.5f}]", "p_unilateral": p})
    md += ["## 3. Aporte de los tiros con hiperparámetros iguales", "",
           pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"), ""]
    (REPORTS / "h1_exploratorio.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
