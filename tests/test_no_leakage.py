"""Regla 1 del plan: ninguna feature puede usar información posterior al instante de decisión."""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES, INTERIM
from futbol.features.market import decision_utc
from futbol.features.ratings import compute_ratings

RATING_COLS = ["elo_home", "elo_away", "pi_home_h", "pi_home_a", "pi_away_h", "pi_away_a"]


@pytest.fixture(scope="module")
def base():
    p = FEATURES / "base.parquet"
    if not p.exists():
        pytest.skip("Falta data/features/base.parquet (make features)")
    return pd.read_parquet(p)


def test_disponible_desde_before_decision(base):
    ok = base["disponible_desde"].isna() | (base["disponible_desde"] <= base["decision_utc"])
    assert ok.all(), base.loc[~ok, ["match_id", "disponible_desde", "decision_utc"]].head()


def test_decision_not_after_match(base):
    match_day = pd.to_datetime(base["date"]).dt.tz_localize("UTC")
    assert (base["decision_utc"] <= match_day + pd.Timedelta(hours=12)).all()
    # Y si hay hora de inicio, la decisión es anterior al inicio
    k = base["kickoff_utc"].notna()
    assert (base.loc[k, "decision_utc"] < base.loc[k, "kickoff_utc"]).all()


def test_decision_weekday_rule():
    d = pd.Series(pd.to_datetime(["2025-08-16", "2025-08-18", "2025-08-19", "2025-08-21",
                                  "2025-08-15"]))
    got = decision_utc(d).dt.strftime("%Y-%m-%d %a").tolist()
    assert got == ["2025-08-15 Fri", "2025-08-15 Fri", "2025-08-19 Tue", "2025-08-19 Tue",
                   "2025-08-15 Fri"]


def test_ratings_ignore_the_future():
    """Prueba del futuro falso: si cambio los resultados posteriores a un corte, los ratings
    de los partidos decididos antes del corte no pueden cambiar."""
    p = INTERIM / "market.parquet"
    if not p.exists():
        pytest.skip("Falta market.parquet")
    m = pd.read_parquet(p, columns=["match_id", "league", "season", "date", "decision_utc",
                                    "home", "away", "fthg", "ftag"])
    m = m[m["season"].between(2016, 2018)].copy()
    cutoff = pd.Timestamp("2018-01-01", tz="UTC")
    real = compute_ratings(m).set_index("match_id")
    fake = m.copy()
    after = pd.to_datetime(fake["date"]) >= pd.Timestamp("2018-01-01")
    rng = np.random.default_rng(0)
    fake.loc[after, "fthg"] = rng.integers(0, 6, after.sum())
    fake.loc[after, "ftag"] = rng.integers(0, 6, after.sum())
    alt = compute_ratings(fake).set_index("match_id")
    before = m.loc[m["decision_utc"] <= cutoff, "match_id"]
    pd.testing.assert_frame_equal(real.loc[before, RATING_COLS], alt.loc[before, RATING_COLS])
    # y control: después del corte sí cambian (el test tiene poder)
    later = m.loc[m["decision_utc"] > cutoff + pd.Timedelta(days=14), "match_id"]
    assert not np.allclose(real.loc[later, "elo_home"], alt.loc[later, "elo_home"])


def test_pre_odds_after_decision_and_before_kickoff(base):
    assert (base["pre_odds_disponible_desde"] > base["decision_utc"]).all()
    u = base[base["pre_odds_usable"] & base["kickoff_utc"].notna()]
    assert (u["kickoff_utc"] > u["decision_mkt_utc"]).all()


def test_pure_features_exclude_market():
    from futbol.models.features import PURE_FEATURES
    assert not [c for c in PURE_FEATURES if c.startswith(("p_", "odds_", "margin_"))]


def test_no_closing_odds_in_pre_features():
    from futbol.models.features import PRE_FEATURES
    assert not [c for c in PRE_FEATURES if "close" in c]
