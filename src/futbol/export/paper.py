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
acumulado de cada una a fin de cada temporada con apuestas reales; percentiles 5 y 95 en esos
cortes. Solo se publican agregados (resumen y curva por temporada; una temporada con 1 sola apuesta
se fusiona con la siguiente o la anterior); por apuesta: mes, liga y partido, sin selección ni
resultado. Nada publicado permite deducir una cuota (términos de Football-Data).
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
CONFIRM = W.FINAL_TEST_CONFIRM
MIN_PER_CUT = 3  # apuestas mínimas por corte de la curva
CONTEXT = ("La regla apuesta muy poco y con CLV negativo: no hay ventaja (fichas 009 y 012). "
           "Es dinero de papel: nunca hubo dinero real.")
SPLITS = {
    "validacion": {"label": "Validación 2019/20–2023/24", "max_season": 2023, "first": 2019,
                   "preds": FEATURES / "preds_mezcla.parquet", "final": False},
    "prueba_final": {"label": "Prueba final 2024/25–2025/26", "max_season": 2025, "first": 2024,
                     "preds": FEATURES / "prueba_final" / "preds_mezcla.parquet", "final": True},
}


def month_end(dec: pd.Series | np.ndarray) -> np.ndarray:
    """Mes (AAAA-MM) de cada fecha de decisión."""
    return pd.to_datetime(pd.Series(np.asarray(dec))).dt.strftime("%Y-%m").to_numpy()


def kelly_by_decision(bets: pd.DataFrame) -> pd.Series:
    """Misma lógica que `market_layer.kelly_bank`, guardando el banco tras cada apuesta."""
    bank, out = ML.BANK0, {}
    for _, g in bets.groupby("decision_utc", sort=True):
        f = ML.KELLY_FRAC * (g["p"] * g["odds"] - 1) / (g["odds"] - 1)
        bank += float((bank * f.clip(lower=0) * g["profit"]).sum())
        for mid in g.index:
            out[mid] = bank
    return pd.Series([out[m] for m in bets.index], index=bets.index)


def season_groups(counts: dict[int, int]) -> list[list[int]]:
    """Agrupa temporadas consecutivas (con apuestas) para que cada corte tenga >= 2 apuestas: una
    temporada con 1 sola apuesta se fusiona con la siguiente (la última, con la anterior). Con un
    corte de 1 apuesta, la diferencia del acumulado dejaría deducir su cuota."""
    groups: list[list[int]] = []
    cur: list[int] = []
    for s_ in sorted(counts):
        cur.append(s_)
        if sum(counts[x] for x in cur) >= MIN_PER_CUT:
            groups.append(cur)
            cur = []
    if cur:
        if groups:
            groups[-1].extend(cur)
        else:
            groups.append(cur)
    return groups


def season_label(g: list[int]) -> str:
    lab = [f"{x}/{(x + 1) % 100:02d}" for x in (g[0], g[-1])]
    return lab[0] if len(g) == 1 else f"{lab[0]}–{lab[1]}"


def random_band(mk: pd.DataFrame, n: int, cuts: list[int],
                rng: np.random.Generator) -> tuple[list, list]:
    """Percentiles 5-95, a fin de cada corte (última temporada del grupo), del beneficio plano
    acumulado de N_RANDOM estrategias al azar (como `random_strategies`, mismas extracciones):
    para cada estrategia, suma de sus apuestas de esa temporada o anteriores."""
    c = mk[["odds_h", "odds_d", "odds_a"]].to_numpy()
    ok = (c <= ML.MAX_ODDS) & mk["usable"].to_numpy()[:, None]
    pool = np.flatnonzero(ok.any(axis=1))
    y = mk["y"].to_numpy()
    sea = mk["season"].to_numpy()
    curves = np.empty((ML.N_RANDOM, len(cuts)))
    for r in range(ML.N_RANDOM):
        idx = rng.choice(pool, size=min(n, len(pool)), replace=False)
        ks = np.array([rng.choice(np.flatnonzero(ok[i])) for i in idx])
        pr = np.where(y[idx] == ks, c[idx, ks] - 1, -1.0)
        curves[r] = [(pr[sea[idx] <= cut]).sum() for cut in cuts]
    lo, hi = np.percentile(curves, [5, 95], axis=0)
    return [round(float(v), 4) for v in lo], [round(float(v), 4) for v in hi]


def _num(x: float, nd: int = 0, sign: bool = False) -> str:
    """Número con coma decimal y punto de miles; `−` tipográfico para negativos."""
    s = f"{abs(x):,.{nd}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if x < 0 else "+" if sign and x > 0 else "") + s


def band_note() -> str:
    return (f"Banda puntual (no simultánea) de {_num(ML.N_RANDOM)} estrategias al azar con el "
            "mismo número de apuestas, evaluada a fin de cada temporada con apuestas; con n "
            "pequeño la curva puede salir de la banda por azar. "
            "Manda el CLV: si su IC queda bajo cero, no hay ventaja aunque el beneficio sea "
            "positivo.")


def n_note(s: dict) -> str:
    ci = "bajo cero" if s["clv_ci"][1] < 0 else ("sobre cero" if s["clv_ci"][0] > 0
                                                 else "que cruza el cero")
    return (f"Solo {s['n']} apuestas; ROI {_num(100 * s['roi_flat'], 0, True)} % es ruido: "
            f"CLV {_num(100 * s['clv'], 1, True)} % con IC {ci}.")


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
    mon = month_end(bets["decision_utc"].to_numpy())
    # Solo agregados: nada por apuesta permite deducir la cuota (términos de Football-Data).
    # Curva por temporada (cortes de >= 2 apuestas); por apuesta, sin selección ni resultado.
    groups = season_groups(bets["season"].value_counts().to_dict())
    cuts = [g[-1] for g in groups]
    cum_all = bets["profit"].cumsum()
    bank_all = kelly_by_decision(bets)
    sea = bets["season"].to_numpy()
    last = [int(np.flatnonzero(sea <= cut)[-1]) for cut in cuts]
    lo, hi = random_band(mk, len(bets), cuts, np.random.default_rng(ML.SEED))
    rows = [{"month": m, "league": str(mk.at[mid, "league"]),
             "match": f"{ti.at[mid, 'home']} – {ti.at[mid, 'away']}"}
            for mid, m in zip(bets.index, mon, strict=True)]
    cp = [round(float(cum_all.iloc[i]), 4) for i in last]
    n_below = sum(v < low for v, low in zip(cp, lo, strict=True))
    out = {"label": cfg["label"], "n_bets": len(rows), "band_note": band_note(),
           "n_below_band": n_below, "bets": rows,
           "curve": {"season": [season_label(g) for g in groups],
                     "n": [int(np.isin(sea, g).sum()) for g in groups],
                     "cum_profit": cp, "lo": lo, "hi": hi,
                     "bank_kelly": [round(float(bank_all.iloc[i]), 4) for i in last]},
           "summary": {"n": summ["n"], "clv": summ["clv"], "clv_ci": summ["clv_ic"],
                       "roi_flat": summ["roi_plano"], "drawdown_flat": summ["drawdown_plano"],
                       "bank_kelly": summ["banco_kelly"], "drawdown_kelly": summ["drawdown_kelly"],
                       "clv_random_percentile": summ["percentil_clv_azar"],
                       "roi_random_percentile": summ["percentil_roi_azar"]}}
    if cfg["final"]:
        out["n_note"] = n_note(out["summary"])
    return out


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
