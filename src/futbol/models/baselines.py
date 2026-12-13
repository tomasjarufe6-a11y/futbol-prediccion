"""Baselines de A.6 (niveles 0 y 1).

- freq:        frecuencias H/D/A de la liga en las 5 temporadas previas.
- elo_logit:   regresión logística multinomial sobre diferencia de Elo + liga.
- dixon_coles: Dixon-Coles con decaimiento temporal (penaltyblog), reajustado en cada fecha
               de decisión por liga con los partidos anteriores (ventana de 3 temporadas).
- catboost_pi: CatBoost multiclase sobre pi-ratings (réplica del ganador del Soccer
               Prediction Challenge 2023), reentrenado cada mes.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import penaltyblog as pb
from catboost import CatBoostClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

from futbol.models.features import PI_FEATURES

SEED = 42
BURN_IN_SEASON = 2008  # los ratings necesitan ~3 temporadas para asentarse
PROMOTED = "_PROMOTED_"


def _probs(model, X, classes=(0, 1, 2)) -> np.ndarray:
    p = model.predict_proba(X)
    out = np.zeros((len(X), 3))
    for j, c in enumerate(model.classes_):
        out[:, list(classes).index(int(c))] = p[:, j]
    return out


def freq_fit_predict(train: pd.DataFrame, pred: pd.DataFrame) -> np.ndarray:
    out = np.zeros((len(pred), 3))
    for i, lg in enumerate(pred["league"].values):
        t = train[train["league"] == lg]
        t = t[t["season"] >= t["season"].max() - 4]
        out[i] = np.bincount(t["y"].astype(int), minlength=3) / len(t)
    return out


def elo_fit_predict(train: pd.DataFrame, pred: pd.DataFrame) -> np.ndarray:
    train = train[train["season"] >= BURN_IN_SEASON]
    enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(train[["league"]])

    def X(d):
        return np.column_stack([d["elo_diff"].to_numpy() / 100, enc.transform(d[["league"]])])

    # Se mantiene C = 10 (deprecado en scikit-learn 1.10): alpha = 0.1 NO es bit a bit igual
    # (0.1/n ≠ 1/(10·n) en coma flotante, |Δp| ~ 1e-16), y elo_logit es un baseline publicado.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="'C' was deprecated", category=FutureWarning)
        m = LogisticRegression(C=10.0, max_iter=2000).fit(X(train), train["y"].astype(int))
    return _probs(m, X(pred))


def catboost_pi_fit_predict(train: pd.DataFrame, pred: pd.DataFrame) -> np.ndarray:
    train = train[train["season"] >= BURN_IN_SEASON]
    cols = PI_FEATURES + ["league"]
    m = CatBoostClassifier(loss_function="MultiClass", iterations=600, depth=4,
                           learning_rate=0.03, l2_leaf_reg=5, random_seed=SEED, verbose=False,
                           cat_features=["league"], thread_count=-1)
    m.fit(train[cols], train["y"].astype(int))
    return _probs(m, pred[cols])


def _dc_labels(train: pd.DataFrame, current_teams: set[str], min_matches: int) -> pd.DataFrame:
    """Equipos con pocos partidos en la ventana y equipos descendidos de la temporada anterior
    pasan a un pseudo-equipo común (proxy de un recién ascendido)."""
    t = train.copy()
    counts = pd.concat([t["home"], t["away"]]).value_counts()
    weak = {x for x, n in counts.items() if n < min_matches}
    gone = set(counts.index) - current_teams  # descendidos (no están esta temporada)
    for side in ("home", "away"):
        t[side] = t[side].where(~t[side].isin(weak | gone), PROMOTED)
    return t


def dixon_coles_predict(base: pd.DataFrame, seasons: tuple[int, int], xi: float = 0.0018,
                        window_days: int = 3 * 365, min_matches: int = 6) -> pd.DataFrame:
    """Reajuste por liga y por fecha de decisión."""
    from futbol.models.walkforward import dev_limit
    if seasons[1] > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    target = base[base["season"].between(*seasons)]
    dates = pd.to_datetime(base["date"])
    out = []
    for (lg, dec), rows in target.groupby(["league", "decision_utc"]):
        cut = dec.tz_localize(None).normalize()
        tr = base[(base["league"] == lg) & (dates < cut) & (dates >= cut - pd.Timedelta(
            days=window_days)) & base["y"].notna()]
        season = rows["season"].iloc[0]
        cur = set(base.loc[(base["league"] == lg) & (base["season"] == season),
                           ["home", "away"]].stack())
        tr = _dc_labels(tr, cur, min_matches)
        known = set(tr["home"]) | set(tr["away"])
        w = pb.models.dixon_coles_weights(pd.to_datetime(tr["date"]), xi,
                                          base_date=cut)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = pb.models.DixonColesGoalModel(tr["fthg"].astype(int), tr["ftag"].astype(int),
                                              tr["home"], tr["away"], weights=w)
            m.fit()
        h = rows["home"].where(rows["home"].isin(known - {PROMOTED}), PROMOTED)
        a = rows["away"].where(rows["away"].isin(known - {PROMOTED}), PROMOTED)
        for mid, hh, aa in zip(rows["match_id"], h, a, strict=True):
            g = m.predict(hh, aa)
            p = np.array(g.home_draw_away, dtype=float)
            out.append((mid, *(p / p.sum()), g.home_goal_expectation,
                        g.away_goal_expectation))
    return pd.DataFrame(out, columns=["match_id", "p_h", "p_d", "p_a", "lambda_h", "lambda_a"])
