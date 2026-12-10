"""Tests de fuga con poder (respuesta al hallazgo H1 de la auditoría del 2026-12-10).

Idea: para una fecha de decisión D, borrar los resultados de TODO partido con fecha >= D no puede
cambiar nada de lo que se predice con decisión D. A diferencia del test con corte fijo, esto
detecta fugas de pocos días (p. ej., el partido del sábado viendo el resultado del viernes).
"""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES, INTERIM
from futbol.features.ratings import compute_ratings
from futbol.models import baselines as B
from futbol.models.walkforward import MAX_DEV_SEASON, walk_forward

RATING_COLS = ["elo_home", "elo_away", "pi_home_h", "pi_home_a", "pi_away_h", "pi_away_a"]


@pytest.fixture(scope="module")
def market():
    p = INTERIM / "market.parquet"
    if not p.exists():
        pytest.skip("Falta market.parquet")
    m = pd.read_parquet(p, columns=["match_id", "league", "season", "date", "decision_utc",
                                    "home", "away", "fthg", "ftag"])
    return m[m["season"].between(2017, 2019)].copy()


def _mask_from(df: pd.DataFrame, day: pd.Timestamp) -> pd.DataFrame:
    out = df.copy()
    fut = pd.to_datetime(out["date"]) >= day
    out.loc[fut, ["fthg", "ftag"]] = np.nan
    return out


def test_ratings_truncation_per_decision_date(market):
    full = compute_ratings(market).set_index("match_id")
    decs = sorted(market["decision_utc"].unique())
    rng = np.random.default_rng(1)
    picks = [decs[i] for i in rng.choice(len(decs), 12, replace=False)]
    for dec in picks:
        day = pd.Timestamp(dec).tz_localize(None).normalize()
        trunc = compute_ratings(_mask_from(market, day)).set_index("match_id")
        ids = market.loc[market["decision_utc"] == dec, "match_id"]
        pd.testing.assert_frame_equal(full.loc[ids, RATING_COLS], trunc.loc[ids, RATING_COLS],
                                      obj=f"decisión {dec}")


def test_truncation_test_has_power(market):
    """Control: si se mira la fecha del partido en vez de la decisión, el test debe fallar."""
    shifted = market.copy()
    shifted["decision_utc"] = pd.to_datetime(shifted["date"]).dt.tz_localize("UTC") + \
        pd.Timedelta(days=1)  # mutante: ve el propio partido y los previos
    full = compute_ratings(shifted).set_index("match_id")
    dec = market["decision_utc"].sort_values().unique()[60]
    day = pd.Timestamp(dec).tz_localize(None).normalize()
    trunc = compute_ratings(_mask_from(shifted, day)).set_index("match_id")
    ids = shifted.loc[pd.to_datetime(shifted["date"]) == day + pd.Timedelta(days=1), "match_id"]
    assert len(ids) and not np.allclose(full.loc[ids, "elo_home"], trunc.loc[ids, "elo_home"])


def test_walk_forward_trains_only_on_past():
    p = FEATURES / "base.parquet"
    if not p.exists():
        pytest.skip("Falta base.parquet")
    base = pd.read_parquet(p, columns=["match_id", "league", "season", "date", "decision_utc",
                                       "y"])
    seen = []

    def spy(train, pred):
        last_train = pd.to_datetime(train["date"]).max()
        first_dec = pred["decision_utc"].min().tz_localize(None).normalize()
        seen.append((last_train, first_dec))
        assert last_train < first_dec
        assert not set(train["match_id"]) & set(pred["match_id"])
        assert train["season"].max() <= MAX_DEV_SEASON
        return np.full((len(pred), 3), 1 / 3)

    walk_forward(base, spy, (2019, 2020))
    assert len(seen) > 10


def test_dixon_coles_ignores_future():
    p = FEATURES / "base.parquet"
    if not p.exists():
        pytest.skip("Falta base.parquet")
    base = pd.read_parquet(p)
    base = base[base["league"] == "E0"]
    dec = base.loc[base["season"] == 2019, "decision_utc"].sort_values().unique()[10]
    day = pd.Timestamp(dec).tz_localize(None).normalize()
    sub = base[pd.to_datetime(base["date"]) <= day + pd.Timedelta(days=4)]
    real = B.dixon_coles_predict(sub, (2019, 2019)).set_index("match_id")
    fake = sub.copy()
    fut = pd.to_datetime(fake["date"]) >= day
    rng = np.random.default_rng(0)
    fake.loc[fut, "fthg"] = rng.integers(0, 6, fut.sum())
    fake.loc[fut, "ftag"] = rng.integers(0, 6, fut.sum())
    alt = B.dixon_coles_predict(fake, (2019, 2019)).set_index("match_id")
    ids = sub.loc[sub["decision_utc"] == dec, "match_id"]
    pd.testing.assert_frame_equal(real.loc[ids], alt.loc[ids])


def test_final_test_is_guarded():
    from futbol.evaluation.run import load
    empty = pd.DataFrame(columns=["season", "decision_utc", "date", "y"])
    with pytest.raises(ValueError):
        walk_forward(empty, lambda t, p: None, (2019, 2024))
    with pytest.raises(ValueError):
        B.dixon_coles_predict(empty, (2024, 2025))
    with pytest.raises(ValueError):
        load([], (2019, 2024))
