"""Mercado sin margen desde un snapshot de The Odds API (vivo).

Jerarquía por partido (A.7, versión en vivo; se registra la fuente usada):
  1. Pinnacle (`pinnacle`).
  2. Betfair Exchange (`betfair_ex_eu`): probabilidad desde la cuota cruda; la comisión solo se
     aplica a ROI/CLV de una apuesta tomada en el exchange (igual que `features.market`).
  3. Promedio de las casas presentes (sin exchanges), cuota a cuota, como `Avg` de Football-Data.
Método para quitar el margen: Shin (decisión de la ficha 001).
"""

from __future__ import annotations

import numpy as np

from futbol.features.market import devig_rows

PRIORITY = ("pinnacle", "betfair_ex_eu")
EXCHANGES = {"betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "matchbook", "smarkets"}
METHOD = "shin"


def h2h_odds(book: dict, home: str, away: str) -> np.ndarray | None:
    """Cuotas (local, empate, visita) del mercado h2h de una casa, o None si falta alguna."""
    for mk in book.get("markets", []):
        if mk.get("key") != "h2h":
            continue
        by = {o["name"]: o.get("price") for o in mk.get("outcomes", [])}
        o = np.array([by.get(home), by.get("Draw"), by.get(away)], dtype=float)
        if np.isfinite(o).all() and (o > 1).all():
            return o
    return None


def fair_probs(event: dict) -> tuple[np.ndarray | None, str | None]:
    """Probabilidades sin margen (h, d, a) y la fuente según la jerarquía."""
    home, away = event["home_team"], event["away_team"]
    books = {b["key"]: b for b in event.get("bookmakers", [])}
    for key in PRIORITY:
        if key in books:
            o = h2h_odds(books[key], home, away)
            if o is not None:
                p = devig_rows(o[None, :], METHOD)[0]
                if np.isfinite(p).all():
                    return p, key
    rows = [o for k, b in books.items() if k not in EXCHANGES
            and (o := h2h_odds(b, home, away)) is not None]
    if rows:
        avg = np.mean(rows, axis=0)
        p = devig_rows(avg[None, :], METHOD)[0]
        if np.isfinite(p).all():
            return p, f"avg_{len(rows)}"
    return None, None
