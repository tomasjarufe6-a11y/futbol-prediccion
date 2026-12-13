"""Marco walk-forward: reentreno en puntos fijos y predigo hasta el siguiente.

Para cada punto de reentreno R (primera fecha de decisión de cada mes), el entrenamiento usa
solo partidos con fecha < fecha de R (resultados ya conocidos en R), y se predicen los
partidos con decision_utc en [R, siguiente R). Las features ya vienen "congeladas" en su
decision_utc, así que no hay fuga.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

import numpy as np
import pandas as pd

# Temporadas (año de inicio). La prueba final no se predice aquí.
TRAIN_FIRST = 2014
VALID = (2019, 2023)
TEST = (2024, 2025)
MAX_DEV_SEASON = VALID[1]

# Ficha 008: única vía para abrir la prueba final. Solo `futbol.evaluation.prueba_final` entra al
# contexto; fuera de él `dev_limit()` es MAX_DEV_SEASON y nada cambia.
_FINAL_OPEN = False


_HOLDOUT_OPEN = False
HOLDOUT_2026 = 2026  # ficha 012: 2026/27 ya jugada (muestra nueva, una sola mirada)


def dev_limit() -> int:
    """Última temporada que el código puede cargar o predecir en este momento."""
    if _HOLDOUT_OPEN:
        return HOLDOUT_2026
    return TEST[1] if _FINAL_OPEN else MAX_DEV_SEASON


@contextmanager
def holdout_2026_open(confirm: str) -> Iterator[None]:
    """Ficha 012: abre hasta 2026/27. Solo lo usa `futbol.evaluation.muestra_2627`."""
    global _HOLDOUT_OPEN
    if confirm != "abro la muestra 2026/27 una sola vez":
        raise PermissionError("Confirmación inválida para abrir la muestra 2026/27")
    _HOLDOUT_OPEN = True
    try:
        yield
    finally:
        _HOLDOUT_OPEN = False


@contextmanager
def final_test_open(confirm: str) -> Iterator[None]:
    """Abre la prueba final. `confirm` debe ser el texto exacto; lo usa solo prueba_final."""
    global _FINAL_OPEN
    if confirm != "abro la prueba final una sola vez":
        raise PermissionError("Confirmación inválida para abrir la prueba final")
    _FINAL_OPEN = True
    try:
        yield
    finally:
        _FINAL_OPEN = False


def refit_points(base: pd.DataFrame, seasons: tuple[int, int]) -> list[pd.Timestamp]:
    sub = base[base["season"].between(*seasons)]
    dec = sub["decision_utc"].sort_values().unique()
    months = pd.Series(dec).dt.to_period("M")
    return list(pd.Series(dec).groupby(months).min())


def walk_forward(base: pd.DataFrame,
                 fit_predict: Callable[[pd.DataFrame, pd.DataFrame], np.ndarray],
                 seasons: tuple[int, int] = (TRAIN_FIRST, MAX_DEV_SEASON)) -> pd.DataFrame:
    if seasons[1] > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    pts = refit_points(base, seasons)
    target = base[base["season"].between(*seasons)]
    dates = pd.to_datetime(base["date"]).dt.tz_localize("UTC")
    out = []
    for i, r in enumerate(pts):
        nxt = pts[i + 1] if i + 1 < len(pts) else pd.Timestamp.max.tz_localize("UTC")
        pred_rows = target[(target["decision_utc"] >= r) & (target["decision_utc"] < nxt)]
        if pred_rows.empty:
            continue
        train = base[(dates < r.normalize()) & base["y"].notna()]
        p = fit_predict(train, pred_rows)
        out.append(pd.DataFrame(p, columns=["p_h", "p_d", "p_a"],
                                index=pred_rows["match_id"].values))
    res = pd.concat(out)
    res.index.name = "match_id"
    return res.reset_index()
