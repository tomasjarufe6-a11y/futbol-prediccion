"""Ficha 005: informe descriptivo de DC-005 en validación 2019/20–2023/24.

Nada aquí es ciego (ver ficha). IC de la frase: bootstrap de bloques de fecha de decisión
(percentil, B = 2.000, semilla 0); liga × temporada y t por temporada como robustez. Sin p.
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

CLOSING = ("Las dimensiones de este baseline se eligieron mirando esta misma validación, lo que lo "
           "favorece; la confirmación queda para la prueba final.")


def sentence(d_lo: float, d_hi: float, ls_lo: float, ls_hi: float, txt: str) -> str:
    if d_hi < 0 and ls_hi < 0:
        s = f"En validación, H1-tiros tiene menor log-loss que el Dixon-Coles congelado ({txt})."
    elif d_lo > 0:
        s = f"En validación, el Dixon-Coles congelado tiene menor log-loss que H1-tiros ({txt})."
    else:
        s = (f"En validación, H1-tiros no se distingue del Dixon-Coles congelado ({txt}); no es "
             "un empate demostrado.")
    return f"{s} {CLOSING}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    base, probs = load(["dixon_coles", "dc_justo", "dc005", "catboost_pi", "h1_tiros"])
    y = base["y"].astype(int).to_numpy()
    blocks = base["matchweek_block"].to_numpy()
    ls = (base["league"] + "_" + base["season"].astype(str)).to_numpy()
    ll = {k: logloss_rows(v, y) for k, v in probs.items()}
    rps = {k: rps_rows(v, y) for k, v in probs.items()}

    def ci(d, b=blocks):
        e, lo, hi, _ = paired(d, b)
        return e, lo, hi

    rows = []
    for a, b in (("dc005", "dc_justo"), ("dc005", "catboost_pi"), ("h1_tiros", "dc005")):
        for met, M in (("log-loss", ll), ("RPS", rps)):
            e, lo, hi = ci(M[a] - M[b])
            rows.append({"comparación": f"{met} {a} − {b}", "delta": e,
                         "ic_95": f"[{lo:+.5f}, {hi:+.5f}]"})
    d = ll["h1_tiros"] - ll["dc005"]
    e, lo, hi = ci(d)
    _, llo, lhi = ci(d, ls)
    per = pd.Series(d).groupby(base["season"].to_numpy()).mean()
    t = stats.ttest_1samp(per, 0).statistic
    prom = promoted_info(base)["promoted"].to_numpy()
    rob = [{"esquema": "bloques de fecha de decisión (manda)", "ic_95": f"[{lo:+.5f}, {hi:+.5f}]"},
           {"esquema": "bloques liga × temporada", "ic_95": f"[{llo:+.5f}, {lhi:+.5f}]"},
           {"esquema": "t sobre 5 temporadas", "ic_95": f"t = {t:.2f}"}]
    sub = []
    for name, m in (("con ascendido", prom), ("sin ascendido", ~prom)):
        es, los, his = ci(d[m], blocks[m])
        sub.append({"grupo": name, "n": int(m.sum()), "delta": es,
                    "ic_95": f"[{los:+.5f}, {his:+.5f}]"})
    txt = f"Δ = {e:+.4f} [{lo:+.4f}; {hi:+.4f}]".replace(".", ",")
    frase = sentence(lo, hi, llo, lhi, txt)
    params = json.loads((REPORTS / "dc005_params.json").read_text("utf-8"))
    tab = pd.DataFrame([{"modelo": k, "log_loss": v.mean(), "rps": rps[k].mean()}
                        for k, v in ll.items()])
    fb = pd.read_parquet(FEATURES / "preds_dc005.parquet").set_index("match_id")["fallback"]
    n_fb = int(fb.reindex(base.index).sum())
    md = ["# Ficha 005: DC-005 en validación 2019/20–2023/24 (descriptivo, no ciego)", "",
          f"Parámetros congelados: `{json.dumps(params, ensure_ascii=False)}`", "",
          f"n = {len(y)} partidos · {len(np.unique(blocks))} bloques de fecha de decisión · "
          f"{len(np.unique(ls))} bloques liga × temporada · partidos predichos con el ajuste "
          f"de respaldo por no convergencia: {n_fb}", "",
          tab.to_markdown(index=False, floatfmt=".5f"), "",
          "## Comparaciones", "", pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"),
          "", "## H1-tiros − DC-005: esquemas de dependencia", "",
          pd.DataFrame(rob).to_markdown(index=False), "", "Δ por temporada:", "",
          per.to_frame("delta").to_markdown(floatfmt=".5f"), "",
          pd.DataFrame(sub).to_markdown(index=False, floatfmt=".5f"), "",
          "## Frase (regla pre-escrita)", "", frase, ""]
    (REPORTS / "dc005_validacion.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))



if __name__ == "__main__":
    main()
