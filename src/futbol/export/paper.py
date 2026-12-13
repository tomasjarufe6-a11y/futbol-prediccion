"""JSON de la página "Saldo de papel": `python -m futbol.export.paper`.

Escribe `web/public/data/paper.json` (contrato en `web/public/data/paper.SCHEMA.md`).
Usa la regla H5 congelada (`market_layer.h5_bets`, ficha 009) sobre la mezcla M1, sin tocarla:
  - validación 2019/20–2023/24: data/features/preds_mezcla.parquet, load_market(2023);
  - prueba final 2024/25–2025/26: data/features/prueba_final/preds_mezcla.parquet,
    load_market(2025). La prueba final YA se miró (reports/prueba_final/resultado.json); aquí solo
    se relee, abriendo la vía con `walkforward.final_test_open` únicamente dentro de esta
    exportación. Nada de 2026/27 (ficha 012).
Banda del azar: 2.000 estrategias aleatorias con la lógica de `market_layer.random_strategies`
(mismo N, muestra usable con cuota <= 6, `default_rng(0)`, mismas extracciones que `bet_summary`),
ordenadas por fecha de decisión; percentiles 5 y 95 de la curva acumulada en cada número de
apuesta k (eje x = k-ésima apuesta, que se alinea con las fechas de las apuestas reales).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from futbol.config import FEATURES, ROOT
from futbol.models import market_layer as ML
from futbol.models import walkforward as W

OUT = ROOT / "web" / "public" / "data" / "paper.json"
CONFIRM = "abro la prueba final una sola vez"
CONTEXT = ("La regla apuesta muy poco y con CLV negativo: no hay ventaja (fichas 009 y 012). "
           "Es dinero de papel: nunca hubo dinero real.")
OUTCOME = ["Local", "Empate", "Visita"]
SPLITS = {
    "validacion": {"label": "Validación 2019/20–2023/24", "max_season": 2023, "first": 2019,
                   "preds": FEATURES / "preds_mezcla.parquet", "final": False},
    "prueba_final": {"label": "Prueba final 2024/25–2025/26", "max_season": 2025, "first": 2024,
                     "preds": FEATURES / "prueba_final" / "preds_mezcla.parquet", "final": True},
}


def kelly_path(bets: pd.DataFrame) -> list[float]:
    """Misma lógica que `market_layer.kelly_bank`, guardando el banco tras cada apuesta."""
    bank, out = ML.BANK0, {}
    for _, g in bets.groupby("decision_utc", sort=True):
        f = ML.KELLY_FRAC * (g["p"] * g["odds"] - 1) / (g["odds"] - 1)
        bank += float((bank * f.clip(lower=0) * g["profit"]).sum())
        for mid in g.index:
            out[mid] = bank
    return [round(out[m], 4) for m in bets.index]


def random_band(mk: pd.DataFrame, n: int, rng: np.random.Generator) -> tuple[list, list]:
    """Percentiles 5-95 de la curva acumulada de N_RANDOM estrategias al azar (como
    `random_strategies`, mismas extracciones), con las apuestas ordenadas por fecha."""
    c = mk[["odds_h", "odds_d", "odds_a"]].to_numpy()
    ok = (c <= ML.MAX_ODDS) & mk["usable"].to_numpy()[:, None]
    pool = np.flatnonzero(ok.any(axis=1))
    y = mk["y"].to_numpy()
    dec = mk["decision_utc"].to_numpy()
    curves = np.empty((ML.N_RANDOM, min(n, len(pool))))
    for r in range(ML.N_RANDOM):
        idx = rng.choice(pool, size=min(n, len(pool)), replace=False)
        ks = np.array([rng.choice(np.flatnonzero(ok[i])) for i in idx])
        pr = np.where(y[idx] == ks, c[idx, ks] - 1, -1.0)
        curves[r] = np.cumsum(pr[np.argsort(dec[idx], kind="stable")])
    lo, hi = np.percentile(curves, [5, 95], axis=0)
    return [round(float(v), 4) for v in lo], [round(float(v), 4) for v in hi]


def build_split(name: str) -> dict:
    cfg = SPLITS[name]
    mk = ML.load_market(cfg["max_season"])
    mk = mk[mk["season"] >= cfg["first"]]
    bl = pd.read_parquet(cfg["preds"]).set_index("match_id")
    mk = mk[mk["y"].notna()]
    bets = ML.h5_bets(mk, bl)
    summ = ML.bet_summary(bets, mk)
    ti = pd.read_parquet(ML.INTERIM / "matches.parquet", columns=["match_id", "home", "away"])
    ti = ti.set_index("match_id").reindex(bets.index)
    cum = bets["profit"].cumsum()
    lo, hi = random_band(mk, len(bets), np.random.default_rng(ML.SEED))
    rows = []
    for (_mid, b), (_, t), cu, bk in zip(bets.iterrows(), ti.iterrows(), cum, kelly_path(bets),
                                        strict=True):
        rows.append({
            "date": pd.Timestamp(b["decision_utc"]).strftime("%Y-%m-%d"),
            "match": f"{t['home']} – {t['away']}", "bet": OUTCOME[int(b["k"])],
            "odds_taken": round(float(b["odds"]), 3),
            "fair_close_odds": round(float(b["odds"] / (1 + b["clv"])), 3),
            "clv": round(float(b["clv"]), 4), "won": bool(b["win"]),
            "profit": round(float(b["profit"]), 4), "cum_profit": round(float(cu), 4),
            "bank_kelly": bk})
    return {"label": cfg["label"], "n_bets": len(rows), "bets": rows,
            "curve": {"cum_profit": [r["cum_profit"] for r in rows], "lo": lo, "hi": hi,
                      "bank_kelly": [r["bank_kelly"] for r in rows]},
            "summary": {"n": summ["n"], "clv": summ["clv"], "clv_ci": summ["clv_ic"],
                        "roi_flat": summ["roi_plano"], "drawdown_flat": summ["drawdown_plano"],
                        "bank_kelly": summ["banco_kelly"], "drawdown_kelly": summ["drawdown_kelly"],
                        "clv_random_percentile": summ["percentil_clv_azar"],
                        "roi_random_percentile": summ["percentil_roi_azar"]}}


def build() -> dict:
    splits = {}
    for name, cfg in SPLITS.items():
        if cfg["final"]:
            with W.final_test_open(CONFIRM):
                splits[name] = build_split(name)
        else:
            splits[name] = build_split(name)
    return {"generated_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "context": CONTEXT, "rule": "H5 (ficha 009), ¼ Kelly, banco inicial 100",
            "band": "percentiles 5–95 de 2.000 estrategias al azar, mismo N, semilla 0",
            "splits": splits}


def main() -> None:
    argparse.ArgumentParser().parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    data = build()
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), "utf-8")
    for k, s in data["splits"].items():
        print(k, s["summary"]["n"], round(s["summary"]["clv"], 4))


if __name__ == "__main__":
    main()
