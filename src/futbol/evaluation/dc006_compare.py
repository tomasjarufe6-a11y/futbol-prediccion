"""Ficha 006: DC-tiros − DC-005 en validación 2019/20–2023/24 (un solo cruce).

Criterio: IC 95 % de Δ log-loss entero bajo cero con bloques de fecha de decisión y con liga ×
temporada (percentil, B = 10.000, semilla 0) y Δ RPS ≤ 0. Frase según la regla pre-escrita.
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.h1_explore import promoted_info
from futbol.evaluation.metrics import logloss_rows, rps_rows
from futbol.evaluation.run import load
from futbol.models.dc006 import DC005_PREDS, DC005_PREDS_SHA, PARAMS, B, sha256

CLOSING = "La hipótesis salió de un análisis exploratorio en esta misma validación."


def fmt(e, lo, hi) -> str:
    return f"Δ = {e:+.4f} [{lo:+.4f}; {hi:+.4f}]".replace(".", ",")


def sentence(e, d_ci, l_ci, d_rps) -> str:
    """Regla pre-escrita de la ficha 006 (cinco desenlaces). Manda el IC de bloques de fecha."""
    (dlo, dhi), (llo, lhi) = d_ci, l_ci
    main = fmt(e, dlo, dhi)
    side = f"liga × temporada: [{llo:+.4f}; {lhi:+.4f}]".replace(".", ",")
    below = dhi < 0 and lhi < 0
    above = dlo > 0 and llo > 0
    one = ((dhi < 0 or dlo > 0) != (lhi < 0 or llo > 0))
    # Auditoría 006, H3: ambos excluyen el cero con signos opuestos (no previsto en la ficha).
    opposite = (dhi < 0 and llo > 0) or (dlo > 0 and lhi < 0)
    if below and d_rps <= 0:
        s = f"En validación, agregar tiros a Dixon-Coles baja el log-loss ({main}; {side})."
    elif below:
        s = (f"En validación, agregar tiros a Dixon-Coles baja el log-loss ({main}; {side}) pero "
             f"no el RPS (Δ RPS = {d_rps:+.5f}); no cumple el criterio.")
    elif above:
        s = f"En validación, agregar tiros a Dixon-Coles empeora el log-loss ({main}; {side})."
    elif opposite:
        s = (f"En validación, los dos esquemas excluyen el cero con signos opuestos ({main}; "
             f"{side}); no cumple el criterio y no se distingue de forma robusta.")
    elif one:
        which = "bloques de fecha" if (dhi < 0 or dlo > 0) else "liga × temporada"
        other = "liga × temporada" if which == "bloques de fecha" else "bloques de fecha"
        s = (f"En validación, el IC de {which} excluye el cero y el de {other} no ({main}; "
             f"{side}); no cumple el criterio y no se distingue de forma robusta.")
    else:
        s = (f"En validación, Dixon-Coles con tiros no se distingue del Dixon-Coles congelado "
             f"({main}; {side}); no es un empate demostrado.")
    return f"{s} {CLOSING}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if sha256(DC005_PREDS) != DC005_PREDS_SHA:
        sys.exit("preds_dc005.parquet no coincide con el SHA-256 congelado")
    params = json.loads(PARAMS.read_text("utf-8"))
    base, probs = load(["dc005", "dc006", "h1_tiros"])
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    ls = (base["league"] + "_" + base["season"].astype(str)).to_numpy()
    ll = {k: logloss_rows(v, y) for k, v in probs.items()}
    rps = {k: rps_rows(v, y) for k, v in probs.items()}

    def ci(d, b=blocks):
        e, lo, hi, _ = paired(d, b, n=B, seed=0)
        return e, lo, hi

    d = ll["dc006"] - ll["dc005"]
    e, lo, hi = ci(d)
    _, llo, lhi = ci(d, ls)
    dr, rlo, rhi = ci(rps["dc006"] - rps["dc005"])
    frase = sentence(e, (lo, hi), (llo, lhi), dr)
    per = pd.Series(d).groupby(base["season"].to_numpy()).mean()
    prom = promoted_info(base)["promoted"].to_numpy()
    sub = []
    for name, msk in (("con ascendido", prom), ("sin ascendido", ~prom)):
        es, los, his = ci(d[msk], blocks[msk])
        sub.append({"grupo": name, "n": int(msk.sum()), "delta": es,
                    "ic_95": f"[{los:+.5f}, {his:+.5f}]"})
    h_e, h_lo, h_hi = ci(ll["dc006"] - ll["h1_tiros"])
    tab = pd.DataFrame([{"modelo": k, "log_loss": v.mean(), "rps": rps[k].mean()}
                        for k, v in ll.items()])
    fb = pd.read_parquet(FEATURES / "preds_dc006.parquet").set_index("match_id")["fallback"]
    n_fb = int(fb.reindex(base.index).sum())
    md = ["# Ficha 006: DC-tiros − DC-005 en validación 2019/20–2023/24 (un solo cruce, no ciego)",
          "", f"Parámetros congelados: `{json.dumps(params, ensure_ascii=False)}`", "",
          f"SHA-256 preds_dc006: {sha256(FEATURES / 'preds_dc006.parquet')}", "",
          f"n = {len(y)} partidos · {len(np.unique(blocks))} bloques de fecha · "
          f"{len(np.unique(ls))} bloques liga × temporada · B = {B} · partidos con ajuste de "
          f"respaldo: {n_fb}", "",
          tab.to_markdown(index=False, floatfmt=".5f"), "",
          "## Criterio", "",
          f"- Δ log-loss, bloques de fecha (manda): {e:+.5f} [{lo:+.5f}, {hi:+.5f}]",
          f"- Δ log-loss, liga × temporada: [{llo:+.5f}, {lhi:+.5f}]",
          f"- Δ RPS: {dr:+.5f} [{rlo:+.5f}, {rhi:+.5f}]", "",
          "## Secundarios (descriptivos; no cambian la frase)", "",
          per.to_frame("delta").to_markdown(floatfmt=".5f"), "",
          pd.DataFrame(sub).to_markdown(index=False, floatfmt=".5f"), "",
          f"DC-tiros − H1-tiros: {h_e:+.5f} [{h_lo:+.5f}, {h_hi:+.5f}]", "",
          "## Frase (regla pre-escrita)", "", frase, ""]
    (REPORTS / "dc006_validacion.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
