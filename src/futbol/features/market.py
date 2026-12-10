"""Mercado sin margen e instante de decisión (fase A2).

Instante de decisión del backtest (A.7): Football-Data toma las cuotas "pre" el viernes en la
tarde (partidos de vie–lun) y el martes en la tarde (partidos de mar–jue). En vivo, el
workflow `predict` corre viernes y martes a las 12:00 UTC. Fijo `decision_utc` = ese viernes o
martes a las 12:00 UTC. Un modelo "T−24/48 h" solo puede usar partidos con fecha < fecha de
decisión y las cuotas "pre"; las de cierre quedan para el modelo "cierre" y para medir CLV.

Cierre de referencia (jerarquía A.7, por partido, se registra la fuente):
  1. Pinnacle de cierre, solo hasta 2024/25 (en 2025/26 se descarta por datos desactualizados).
  2. Betfair Exchange de cierre, ajustado por comisión.
  3. Promedio de mercado de cierre.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import penaltyblog as pb

from futbol.config import INTERIM

METHODS = ("multiplicative", "power", "shin")
BOOK_PHASES = [("ps", "pre"), ("ps", "close"), ("avg", "pre"), ("avg", "close"),
               ("b365", "pre"), ("b365", "close"), ("bfe", "pre"), ("bfe", "close")]
BFE_COMMISSION = 0.05  # tasa base de mercado estándar de Betfair Exchange (verificar desde Chile)
LAST_PINNACLE_SEASON = 2024  # 2024/25


def decision_utc(dates: pd.Series) -> pd.Series:
    """Viernes (partidos vie–lun) o martes (mar–jue) anterior o igual, a las 12:00 UTC."""
    d = pd.to_datetime(dates)
    wd = d.dt.day_of_week  # lun=0 … dom=6
    # días a restar para llegar al viernes (4) o martes (1) correspondiente
    back = np.select(
        [wd == 4, wd == 5, wd == 6, wd == 0, wd == 1, wd == 2, wd == 3],
        [0, 1, 2, 3, 0, 1, 2],
    )
    out = d - pd.to_timedelta(back, unit="D") + pd.Timedelta(hours=12)
    return out.dt.tz_localize("UTC")


def bfe_net(odds: pd.Series, commission: float = BFE_COMMISSION) -> pd.Series:
    """Cuota de exchange neta de comisión: 1 + (o − 1)(1 − c)."""
    return 1 + (odds - 1) * (1 - commission)


def devig_rows(odds: np.ndarray, method: str) -> np.ndarray:
    out = np.full(odds.shape, np.nan)
    ok = np.isfinite(odds).all(axis=1) & (odds > 1).all(axis=1)
    for i in np.flatnonzero(ok):
        out[i] = pb.implied.calculate_implied(list(odds[i]), method=method).probabilities
    return out


def build_market(df: pd.DataFrame) -> pd.DataFrame:
    out = df[["match_id", "league", "season", "date", "kickoff_utc", "home", "away",
              "fthg", "ftag", "ftr"]].copy()
    out["decision_utc"] = decision_utc(df["date"])
    for book, phase in BOOK_PHASES:
        cols = [f"odds_{book}_{phase}_{s}" for s in "hda"]
        if not all(c in df for c in cols):
            continue
        # Betfair Exchange: la probabilidad sale de la cuota cruda (la comisión reduce el
        # pago al apostador, no cambia lo que el precio implica). La comisión se aplica
        # con `bfe_net` solo al calcular ROI/CLV de una apuesta tomada en el exchange.
        odds = df[cols].to_numpy(dtype=float)
        out[f"margin_{book}_{phase}"] = (1 / df[cols]).sum(axis=1, min_count=3) - 1
        for m in METHODS:
            p = devig_rows(odds, m)
            for j, s in enumerate("hda"):
                out[f"p_{book}_{phase}_{m}_{s}"] = p[:, j]
    out = add_reference_close(out)
    return out


def add_reference_close(m: pd.DataFrame, method: str = "shin") -> pd.DataFrame:
    """Probabilidad de cierre de referencia según la jerarquía A.7."""
    src = pd.Series(None, index=m.index, dtype=object)
    probs = {s: pd.Series(np.nan, index=m.index) for s in "hda"}
    candidates = [
        ("ps", m["season"] <= LAST_PINNACLE_SEASON),
        ("bfe", pd.Series(True, index=m.index)),
        ("avg", pd.Series(True, index=m.index)),
    ]
    for book, allowed in candidates:
        col = f"p_{book}_close_{method}_h"
        if col not in m:
            continue
        take = src.isna() & allowed & m[col].notna()
        src[take] = book
        for s in "hda":
            probs[s][take] = m.loc[take, f"p_{book}_close_{method}_{s}"]
    m = m.copy()
    m["ref_close_src"] = src
    for s in "hda":
        m[f"p_ref_close_{s}"] = probs[s]
    # referencia "pre" (instante de decisión): Pinnacle hasta 2024/25, luego BFE, luego promedio
    src_pre = pd.Series(None, index=m.index, dtype=object)
    for s in "hda":
        m[f"p_ref_pre_{s}"] = np.nan
    for book, allowed in candidates:
        col = f"p_{book}_pre_{method}_h"
        if col not in m:
            continue
        take = src_pre.isna() & allowed & m[col].notna()
        src_pre[take] = book
        for s in "hda":
            m.loc[take, f"p_ref_pre_{s}"] = m.loc[take, f"p_{book}_pre_{method}_{s}"]
    m["ref_pre_src"] = src_pre
    return m


def main() -> None:
    df = pd.read_parquet(INTERIM / "matches.parquet")
    m = build_market(df)
    m.to_parquet(INTERIM / "market.parquet", index=False)
    print(f"market.parquet: {len(m)} filas")
    print(m.groupby("season")["ref_close_src"].value_counts().unstack(fill_value=0))


if __name__ == "__main__":
    main()
