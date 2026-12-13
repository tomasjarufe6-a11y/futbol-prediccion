"""Ficha 009: cuota reconstruida, identificación de M0/M1, regla H5, walk-forward sin fuga."""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES, INTERIM
from futbol.models import market_layer as M


@pytest.fixture(scope="module")
def mk():
    if not (FEATURES / "base.parquet").exists():
        pytest.skip("Faltan datos")
    return M.load_market(2018)


def test_reconstructed_odds_match_raw(mk):
    raw = pd.read_parquet(INTERIM / "matches.parquet",
                          columns=["match_id", "odds_avg_pre_h", "odds_avg_pre_d",
                                   "odds_avg_pre_a"]).set_index("match_id").reindex(mk.index)
    for k in "hda":
        ok = raw[f"odds_avg_pre_{k}"].notna() & mk[f"odds_{k}"].notna()
        assert ok.mean() > 0.99
        assert np.allclose(mk.loc[ok, f"odds_{k}"], raw.loc[ok, f"odds_avg_pre_{k}"], rtol=1e-6)


def test_blend_recovers_parameters():
    rng = np.random.default_rng(0)
    n = 40000
    pm = rng.dirichlet([4, 3, 3], n)
    pp = rng.dirichlet([4, 3, 3], n)
    true = np.array([0.9, 0.3, 0.1, -0.05])
    q = M.predict_blend(true, pm, pp)
    y = (rng.random(n)[:, None] > q.cumsum(1)).sum(1)
    est = M.fit_blend(pm, y, pp)
    assert np.allclose(est, true, atol=0.05)
    est0 = M.fit_blend(pm, y)
    assert est0.shape == (3,)


def test_h5_rule():
    idx = pd.Index(["a", "b", "c"], name="match_id")
    mk = pd.DataFrame({"odds_h": [2.0, 7.0, 2.0], "odds_d": [3.5, 3.5, 3.0],
                       "odds_a": [4.0, 1.5, 4.0], "usable": [True, True, False],
                       "y": [0, 1, 2], "p_ref_close_h": [0.5, 0.1, 0.5],
                       "p_ref_close_d": [0.3, 0.3, 0.3], "p_ref_close_a": [0.2, 0.6, 0.2],
                       "max_h": [2.1, 7.5, 2.1], "max_d": [3.6, 3.6, 3.1],
                       "max_a": [4.2, 1.6, 4.2], "matchweek_block": ["x", "x", "x"],
                       "decision_utc": pd.to_datetime(["2020-01-03"] * 3, utc=True),
                       "season": [2019] * 3}, index=idx)
    p = pd.DataFrame({"m1_h": [0.55, 0.30, 0.9], "m1_d": [0.25, 0.30, 0.05],
                      "m1_a": [0.20, 0.40, 0.05]}, index=idx)
    bets = M.h5_bets(mk, p)
    # a: EV_h = 0,10, EV_a = −0,2 → apuesta H; b: H tiene EV 1,1 pero cuota 7 > 6; D EV 0,05 → D
    # c: no usable
    assert list(bets.index) == ["a", "b"]
    assert list(bets["k"]) == [0, 1]
    assert np.isclose(bets.loc["a", "clv"], 2.0 * 0.5 - 1)
    assert bets.loc["a", "win"] and bets.loc["b", "win"]  # b: y = empate, apuesta empate


def test_blend_season_not_used_for_itself(mk):
    puro = pd.read_parquet(FEATURES / "preds_dc005.parquet").set_index("match_id")
    real, _ = M.blend_walkforward(mk, puro, [2018])
    fake = mk.copy()
    m18 = fake["season"] == 2018
    fake.loc[m18, "y"] = (fake.loc[m18, "y"] + 1) % 3
    alt, _ = M.blend_walkforward(fake, puro, [2018])
    pd.testing.assert_frame_equal(real, alt)


def test_guard():
    with pytest.raises(ValueError):
        M.load_market(2024)
