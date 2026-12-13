"""Ficha 012: muestra nueva 2026/27 ya jugada (una sola mirada).

    python -m futbol.evaluation.muestra_2627 predecir   # fase A: sin métricas
    python -m futbol.evaluation.muestra_2627 evaluar    # fase B: registra la mirada, sube, evalúa

Reutiliza el flujo congelado de la prueba final (`prueba_final.run_pipeline`) con la historia de
desarrollo + prueba final como "previa". Pregunta principal: S-log − cierre del mercado (Betfair
Exchange sin margen), IC por bloques de fecha (B = 2.000, semilla 0).
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.evaluation import prueba_final as PFm
from futbol.evaluation.metrics import block_bootstrap, logloss_rows, rps_rows
from futbol.models import market_layer as ML
from futbol.models import walkforward as W
from futbol.models.stack import invalid_to_uniform

CONFIRM = "abro la muestra 2026/27 una sola vez"
SEASONS = (W.HOLDOUT_2026, W.HOLDOUT_2026)
DEST = FEATURES / "muestra_2627"
OUT = REPORTS / "muestra_2627"


def predecir_cmd() -> None:
    if (OUT / "miradas.json").exists():
        sys.exit("Ya hubo una mirada a la muestra 2026/27.")
    with W.holdout_2026_open(CONFIRM):
        man = PFm.run_pipeline(SEASONS, W.HOLDOUT_2026, DEST, old_dir=PFm.PF)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fase_a_manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False,
                                                         default=PFm.to_jsonable), "utf-8")
    print(json.dumps(man["controles"], indent=1))
    print("Fase A lista: commit y push de reports/muestra_2627/fase_a_manifest.json.")


def _cmp(a: np.ndarray, b: np.ndarray, y, bl) -> dict:
    d = logloss_rows(a, y) - logloss_rows(b, y)
    e, lo, hi = block_bootstrap(d, bl, n=2000, seed=0)
    return {"d": float(e), "lo": float(lo), "hi": float(hi),
            "d_rps": float((rps_rows(a, y) - rps_rows(b, y)).mean()),
            "ll_a": float(logloss_rows(a, y).mean()), "ll_b": float(logloss_rows(b, y).mean())}


def frase(c: dict, n: int, que: str) -> str:
    rel = (c["ll_a"] / c["ll_b"] - 1) * 100
    ic = PFm._ci_str(c["lo"], c["hi"])
    if c["hi"] < 0:
        return (f"Sí: en 2026/27 ({n} partidos) mi modelo predijo mejor que {que} "
                f"(Δ log-loss = {PFm._n(c['d'])} {ic}).")
    if c["lo"] > 0:
        return (f"No: en 2026/27 ({n} partidos) {que} predijo mejor que mi modelo (mi log-loss es "
                f"{PFm._n(rel, 2, False)} % peor; Δ = {PFm._n(c['d'])} {ic}).")
    return (f"No se puede decir: en 2026/27 ({n} partidos) mi modelo y {que} no se distinguen "
            f"(Δ = {PFm._n(c['d'])} {ic}).")


def evaluate(src, man) -> tuple[dict, str]:
    with W.holdout_2026_open(CONFIRM):
        base = pd.read_parquet(FEATURES / "base.parquet")
        mk = ML.load_market(W.HOLDOUT_2026)
    base = base[base["season"] == W.HOLDOUT_2026].set_index("match_id")
    ref = base[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    s = base[base["y"].notna() & np.isfinite(ref).all(axis=1)]
    y, bl = s["y"].astype(int).to_numpy(), s["matchweek_block"].to_numpy()

    def P(name):
        return pd.read_parquet(src / f"preds_{name}.parquet").set_index("match_id") \
            .reindex(s.index)[["p_h", "p_d", "p_a"]].to_numpy()

    puro, nbad = invalid_to_uniform(P("declarado"))
    close = s[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    c_close = _cmp(puro, close, y, bl)
    u = s[s.index.isin(mk.index[mk["usable"]])]
    yu, bu = u["y"].astype(int).to_numpy(), u["matchweek_block"].to_numpy()
    pre = u[[f"p_avg_pre_shin_{k}" for k in "hda"]].to_numpy()
    pu = pd.DataFrame(puro, index=s.index).loc[u.index].to_numpy()
    c_pre = _cmp(pu, pre, yu, bu)
    bases = {b: _cmp(puro, P(b), y, bl) for b in PFm.BASELINES}
    bl_ = pd.read_parquet(src / "preds_mezcla.parquet").set_index("match_id")
    mk_s = mk[(mk["season"] == W.HOLDOUT_2026) & mk["y"].notna()]
    bets = ML.h5_bets(mk_s, bl_)
    gold = ML.bet_summary(bets, mk_s)
    f_main = frase(c_close, len(y), "el cierre de las casas")
    f_pre = frase(c_pre, len(yu), "el mercado a la hora de mi decisión (promedio pre)")
    res = {"n": int(len(y)), "invalidas": nbad, "vs_cierre": c_close, "vs_pre": c_pre,
           "vs_baselines": bases, "apuestas_h5": gold,
           "frases": {"principal": f_main, "pre": f_pre}, "fase_a": man["commit"]}
    rows = [{"contra": PFm.NAMES[b], **{k: v for k, v in c.items() if k in ("d", "lo", "hi",
                                                                            "d_rps")}}
            for b, c in bases.items()]
    md = ["# Ficha 012: muestra nueva 2026/27 (15/08–07/12/2026), una sola mirada", "",
          f"**¿Le ganamos a las casas?** {f_main}", "",
          f"Contra el mercado pre: {f_pre}", "",
          f"Log-loss: mi modelo {c_close['ll_a']:.5f} · cierre {c_close['ll_b']:.5f} · "
          f"n = {len(y)} · predicciones inválidas: {nbad}".replace(".", ","), "",
          "## Contra mis baselines (descriptivo)", "",
          pd.DataFrame(rows).to_markdown(index=False, floatfmt=".5f"), "",
          "## Apuestas de papel, regla H5 (descriptivo)", "", "```json",
          json.dumps(gold, indent=1, ensure_ascii=False, default=PFm.to_jsonable), "```", ""]
    return res, "\n".join(md)


def evaluar_cmd() -> None:
    if (OUT / "miradas.json").exists():
        sys.exit("Ya hubo una mirada a la muestra 2026/27. No se repite.")
    man = json.loads((OUT / "fase_a_manifest.json").read_text("utf-8"))
    for name, h in man["sha256"].items():
        if PFm._sha(DEST / name) != h:
            sys.exit(f"{name} no coincide con la fase A")
    PFm._git("fetch", "-q")
    PFm._git("pull", "--rebase", "--autostash", "-q")
    PFm._git("ls-files", "--error-unmatch", "reports/muestra_2627/fase_a_manifest.json")
    record = {"miradas": 1, "fecha_utc": datetime.now(UTC).isoformat(timespec="seconds"),
              "declarado": man["declarado"], "fase_a": man["commit"]}
    if not PFm.register_look(OUT, record):
        sys.exit("No se pudo subir el registro: se deshizo; no se leyó ninguna métrica.")
    res, md = evaluate(DEST, man)
    (OUT / "informe.md").write_text(md, "utf-8")
    print(md)
    (OUT / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False,
                                                   default=PFm.to_jsonable), "utf-8")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"predecir": predecir_cmd, "evaluar": evaluar_cmd}[cmd]()


if __name__ == "__main__":
    main()
