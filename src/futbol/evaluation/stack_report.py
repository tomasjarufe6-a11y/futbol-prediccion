"""Ficha 008: selección del modelo puro e informe descriptivo en validación (no ciego).

Lo llama `python -m futbol.models.stack validate`. Selección: menor log-loss de validación entre
{S-log, S-cb, DC-tiros, H1-tiros}; desempate < 1e-5 por simplicidad (DC-tiros, H1-tiros, S-log,
S-cb). Escribe reports/stack_seleccion.json y reports/stack_validacion.md.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from futbol.config import REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.metrics import block_bootstrap, ece, logloss_rows, rps_rows
from futbol.evaluation.run import load

PURE = ["s_log", "s_cb", "dc006", "h1_tiros"]
BASELINES = ["dixon_coles", "dc_justo", "dc005", "catboost_pi"]
SIMPLICITY = ["dc006", "h1_tiros", "s_log", "s_cb"]
TIE = 1e-5


def select(ll: dict[str, float]) -> str:
    best = min(ll[m] for m in PURE)
    near = [m for m in PURE if ll[m] <= best + TIE]
    return min(near, key=SIMPLICITY.index)


def report(use_h2: bool) -> None:
    base, probs = load(PURE + BASELINES)
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    ls = (base["league"] + "_" + base["season"].astype(str)).to_numpy()
    ll = {k: logloss_rows(v, y) for k, v in probs.items()}
    rps = {k: rps_rows(v, y) for k, v in probs.items()}
    means = {k: float(v.mean()) for k, v in ll.items()}
    decl = select(means)
    tab = pd.DataFrame([{"modelo": k, "log_loss": ll[k].mean(), "rps": rps[k].mean(),
                         "ece": ece(probs[k], y)} for k in PURE + BASELINES + ["mercado_cierre"]
                        if k in probs]).sort_values("log_loss")
    rows = []
    for b in BASELINES:
        d = ll[decl] - ll[b]
        e, lo, hi = block_bootstrap(d, blocks, n=2000, seed=0)
        _, lo10, hi10, _ = paired(d, blocks, n=10_000, seed=0)
        _, llo, lhi, _ = paired(d, ls, n=10_000, seed=0)
        dr, rlo, rhi = block_bootstrap(rps[decl] - rps[b], blocks, n=2000, seed=0)
        rows.append({"contra": b, "delta_ll": e, "ic_fecha_B2000": f"[{lo:+.5f}, {hi:+.5f}]",
                     "ic_fecha_B10000": f"[{lo10:+.5f}, {hi10:+.5f}]",
                     "ic_liga_temp": f"[{llo:+.5f}, {lhi:+.5f}]", "delta_rps": dr,
                     "ic_rps": f"[{rlo:+.5f}, {rhi:+.5f}]"})
    per = pd.DataFrame({m: pd.Series(ll[m] - ll["dc005"]).groupby(base["season"].to_numpy())
                        .mean() for m in PURE})
    aj = json.loads((REPORTS / "stack_ajustes.json").read_text("utf-8"))
    temps = {c: {s: v.get("T") for s, v in aj["log"][c].items()} for c in ("s_log", "s_cb")}
    sel = {"declarado": decl, "use_h2": use_h2, "logloss": {m: means[m] for m in PURE},
           "n": int(len(y))}
    (REPORTS / "stack_seleccion.json").write_text(json.dumps(sel, indent=2), "utf-8")
    md = ["# Ficha 008: combinador en validación 2019/20–2023/24 (descriptivo, no ciego)", "",
          f"Variables H2: {'sí' if use_h2 else 'no'} · n = {len(y)} · "
          f"{len(np.unique(blocks))} bloques de fecha · {len(np.unique(ls))} liga × temporada", "",
          tab.to_markdown(index=False, floatfmt=".5f"), "",
          f"## Modelo puro declarado: **{decl}**", "",
          "Regla: menor log-loss entre S-log, S-cb, DC-tiros y H1-tiros; desempate < 1e-5 por "
          "simplicidad.", "",
          "## Declarado − baselines de Bronce", "",
          pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"), "",
          "## Δ log-loss contra DC-005 por temporada", "", per.to_markdown(floatfmt=".5f"), "",
          "## Temperatura por temporada (S-cb aplicada; S-log solo informada)", "",
          pd.DataFrame(temps).to_markdown(), ""]
    (REPORTS / "stack_validacion.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))
