"""Corrida correctiva S-log-r3 (ficha 008, pre-declarada en 5ee2a24), SIN reclamo.

    python -m futbol.evaluation.correctiva_r3

Especificación: S-log idéntico, con un solo cambio: H1-tiros → H1-tiros-r3 (un partido del día D
aporta sus tiros solo si D + 3 ≤ C; goles con D < C; mismos hiperparámetros). El apilador se
reentrena con las predicciones de H1-tiros-r3 desde 2014/15 con la regla por temporada. Misma
muestra (n = 3.504), mismo criterio y mismo bootstrap que la prueba final. Se anota en
reports/prueba_final/miradas.json como "corrida correctiva, sin reclamo".
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.metrics import block_bootstrap, logloss_rows, rps_rows
from futbol.evaluation.prueba_final import BASELINES, NAMES, PF, _ci_str, _n, _sha
from futbol.models import h1
from futbol.models import stack as S
from futbol.models import walkforward as W

DEST = FEATURES / "correctiva_r3"
OUT = REPORTS / "prueba_final"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if not (OUT / "miradas.json").exists():
        sys.exit("La corrida correctiva solo tiene sentido después de la mirada.")
    DEST.mkdir(parents=True, exist_ok=True)
    hp = json.loads((REPORTS / "h1_params_tiros.json").read_text("utf-8"))
    with W.final_test_open(W.FINAL_TEST_CONFIRM):
        df = h1.prepare("tiros", W.TEST[1])
        r3 = h1.run_filter(df, h1.Params(**hp), (W.TRAIN_FIRST, W.TEST[1]), shot_lag_days=3)
        r3.to_parquet(DEST / "preds_h1_tiros.parquet", index=False)
        for m in ("dc005", "dc006", "catboost_pi"):
            shutil.copy(PF / f"preds_{m}.parquet", DEST / f"preds_{m}.parquet")
        tab = S.load_inputs(W.TEST[1], False, preds_dir=DEST)
        pred, log = S.season_predictions(tab, list(range(S.FIRST_PRED, W.TEST[1] + 1)), False,
                                         ("s_log",))
        p = pred[["s_log_h", "s_log_d", "s_log_a"]].rename(columns=lambda k: "p_" + k[-1])
        p.reset_index().to_parquet(DEST / "preds_s_log_r3.parquet", index=False)
        base = pd.read_parquet(FEATURES / "base.parquet")
    base = base[base["season"].between(*W.TEST)].set_index("match_id")
    ref = base[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    samp = base[base["y"].notna() & np.isfinite(ref).all(axis=1)]
    y, bl = samp["y"].astype(int).to_numpy(), samp["matchweek_block"].to_numpy()
    pr3, nbad = S.invalid_to_uniform(p.reindex(samp.index).to_numpy())
    decl = pd.read_parquet(PF / "preds_declarado.parquet").set_index("match_id") \
        .reindex(samp.index)[["p_h", "p_d", "p_a"]].to_numpy()
    rows = []
    for b in BASELINES:
        q = pd.read_parquet(PF / f"preds_{b}.parquet").set_index("match_id") \
            .reindex(samp.index)[["p_h", "p_d", "p_a"]].to_numpy()
        d = logloss_rows(pr3, y) - logloss_rows(q, y)
        e, lo, hi = block_bootstrap(d, bl, n=2000, seed=0)
        _, lo10, hi10, _ = paired(d, bl, n=10_000, seed=0)
        rows.append({"baseline": b, "d": float(e), "lo": float(lo), "hi": float(hi),
                     "lo_B10000": float(lo10), "hi_B10000": float(hi10),
                     "d_rps": float((rps_rows(pr3, y) - rps_rows(q, y)).mean())})
    dd = logloss_rows(pr3, y) - logloss_rows(decl, y)
    e_vs, lo_vs, hi_vs = block_bootstrap(dd, bl, n=2000, seed=0)
    ok = all(r["hi"] < 0 and r["d_rps"] <= 0 for r in rows)
    d5 = next(r for r in rows if r["baseline"] == "dc005")
    if ok:
        frase = ("La versión corregida (S-log-r3) también le gana a los cuatro baselines (Δ contra "
                 f"DC-005 = {_n(d5['d'])} {_ci_str(d5['lo'], d5['hi'])}); el Bronce queda "
                 "confirmado con insumos disponibles en tiempo real.")
    else:
        lst = " · ".join(f"{NAMES[r['baseline']]}: {_n(r['d'])} {_ci_str(r['lo'], r['hi'])}, "
                         f"Δ RPS {_n(r['d_rps'])}" for r in rows)
        frase = ("Bronce formal del modelo declarado; no confirmado con insumos disponibles en "
                 f"tiempo real (S-log-r3: {lst}).")
    res = {"n": int(len(y)), "invalidas": nbad, "confirma": bool(ok), "comparaciones": rows,
           "s_log_r3_menos_s_log": [float(e_vs), float(lo_vs), float(hi_vs)],
           "logloss": {"s_log_r3": float(logloss_rows(pr3, y).mean()),
                       "s_log": float(logloss_rows(decl, y).mean())},
           "sha256": {f.name: _sha(f) for f in sorted(DEST.glob("*.parquet"))},
           "frase": frase}
    (OUT / "correctiva_r3.json").write_text(json.dumps(res, indent=1, ensure_ascii=False),
                                            "utf-8")
    md = ["# Corrida correctiva S-log-r3 (sin reclamo; ficha 008)", "", frase, "",
          pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"), "",
          f"S-log-r3 − S-log (declarado): {_n(e_vs)} {_ci_str(lo_vs, hi_vs)}", ""]
    (OUT / "correctiva_r3.md").write_text("\n".join(md), "utf-8")
    mir = json.loads((OUT / "miradas.json").read_text("utf-8"))
    mir.setdefault("correctivas", []).append({
        "nombre": "S-log-r3", "tipo": "corrida correctiva, sin reclamo",
        "fecha_utc": datetime.now(UTC).isoformat(timespec="seconds"), "pre_declarada": "5ee2a24"})
    (OUT / "miradas.json").write_text(json.dumps(mir, indent=2, ensure_ascii=False), "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
