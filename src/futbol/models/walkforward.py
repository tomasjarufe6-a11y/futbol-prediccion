"""Marco walk-forward: reentreno en puntos fijos y predigo hasta el siguiente.

Para cada punto de reentreno R (primera fecha de decisión de cada mes), el entrenamiento usa
solo partidos con fecha < fecha de R (resultados ya conocidos en R), y se predicen los
partidos con decision_utc en [R, siguiente R). Las features ya vienen "congeladas" en su
decision_utc, así que no hay fuga.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

# Temporadas (año de inicio). La prueba final no se predice aquí.
TRAIN_FIRST = 2014
VALID = (2019, 2023)
TEST = (2024, 2025)
MAX_DEV_SEASON = VALID[1]


def refit_points(base: pd.DataFrame, seasons: tuple[int, int]) -> list[pd.Timestamp]:
    sub = base[base["season"].between(*seasons)]
    dec = sub["decision_utc"].sort_values().unique()
    months = pd.Series(dec).dt.to_period("M")
    return list(pd.Series(dec).groupby(months).min())


def walk_forward(base: pd.DataFrame,
                 fit_predict: Callable[[pd.DataFrame, pd.DataFrame], np.ndarray],
                 seasons: tuple[int, int] = (TRAIN_FIRST, MAX_DEV_SEASON)) -> pd.DataFrame:
    if seasons[1] > MAX_DEV_SEASON:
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
