"""Tests de fuga y de sanidad del modelo de estados H1 (ficha 003)."""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES
from futbol.models import h1


@pytest.fixture(scope="module")
def data():
    if not (FEATURES / "base.parquet").exists():
        pytest.skip("Falta base.parquet")
    df = h1.prepare("tiros", 2019)
    return df[df["league"].isin(["E0", "SP1"]) & (df["season"] >= 2016)].copy()


def _decisions(df, n=6, seed=3):
    decs = df.loc[df["season"] == 2019, "decision_utc"].sort_values().unique()
    rng = np.random.default_rng(seed)
    return sorted(rng.choice(decs[1:], n, replace=False))


@pytest.mark.parametrize("variant_wx", [0.0, 0.7])
def test_h1_ignores_future_per_decision(data, variant_wx):
    """Inventar goles y tiros de todo partido con fecha >= día de decisión no cambia nada de lo
    que se predice en esa decisión."""
    p = h1.Params(w_x=variant_wx)
    real = h1.run_filter(data, p, (2019, 2019)).set_index("match_id")
    rng = np.random.default_rng(0)
    for dec in _decisions(data):
        day = pd.Timestamp(dec).tz_localize(None).normalize()
        fake = data.copy()
        fut = fake["day"] >= day
        fake.loc[fut, "fthg"] = rng.integers(0, 6, fut.sum())
        fake.loc[fut, "ftag"] = rng.integers(0, 6, fut.sum())
        fake.loc[fut, "x_h"] = rng.uniform(0, 4, fut.sum())
        fake.loc[fut, "x_a"] = rng.uniform(0, 4, fut.sum())
        alt = h1.run_filter(fake, p, (2019, 2019)).set_index("match_id")
        ids = data.loc[data["decision_utc"] == dec, "match_id"]
        pd.testing.assert_frame_equal(real.loc[ids], alt.loc[ids])


def test_h1_truncation_has_power(data):
    """Control de poder: si el día del corte incluye el propio día de la decisión (fuga de un
    día), el test anterior lo detecta."""
    p = h1.Params(w_x=0.7)
    dec = _decisions(data, 1)[0]
    day = pd.Timestamp(dec).tz_localize(None).normalize()
    ids = data.loc[data["decision_utc"] == dec, "match_id"]
    leaky = data.copy()
    # Simulo una fuga: los partidos de la jornada aparecen como jugados el día anterior.
    m = leaky["match_id"].isin(ids)
    leaky.loc[m, "day"] = day - pd.Timedelta(days=1)
    leaky = leaky.sort_values(["day", "match_id"])
    a = h1.run_filter(leaky, p, (2019, 2019)).set_index("match_id").loc[ids]
    fake = leaky.copy()
    fake.loc[m, ["fthg", "ftag"]] = 9
    b = h1.run_filter(fake, p, (2019, 2019)).set_index("match_id").loc[ids]
    assert not np.allclose(a["p_h"], b["p_h"])


def test_h1_probabilities_valid(data):
    pr = h1.run_filter(data, h1.Params(w_x=0.7), (2019, 2019))
    p = pr[["p_h", "p_d", "p_a"]].to_numpy()
    assert np.isfinite(p).all() and (p > 0).all()
    assert np.allclose(p.sum(axis=1), 1)
    assert pr["match_id"].is_unique


def test_h1_final_test_is_guarded(data):
    with pytest.raises(ValueError):
        h1.run_filter(data, h1.Params(), (2019, 2024))
    bad = data.assign(season=2024)
    with pytest.raises(ValueError):
        h1.run_filter(bad, h1.Params(), (2019, 2019))
