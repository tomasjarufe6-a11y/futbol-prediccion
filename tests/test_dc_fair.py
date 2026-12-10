"""Tests de fuga y de sanidad de DC-justo (ficha 004)."""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES
from futbol.models import dc_fair as D


@pytest.fixture(scope="module")
def base():
    if not (FEATURES / "base.parquet").exists():
        pytest.skip("Falta base.parquet")
    b = D.load_base(2019)
    return b[(b["league"] == "I1") & (b["season"] >= 2016)].copy()


def test_dc_fair_ignores_future(base):
    """Inventar resultados de todo partido con fecha >= día de decisión no cambia lo predicho."""
    decs = base.loc[base["season"] == 2019, "decision_utc"].sort_values().unique()
    rng = np.random.default_rng(0)
    for dec in [decs[0], decs[7], decs[20]]:
        day = pd.Timestamp(dec).tz_localize(None).normalize()
        sub = base[pd.to_datetime(base["date"]) <= day + pd.Timedelta(days=4)]
        real = D.predict(sub, (2019, 2019), 0.0018, 2.0, -0.15).set_index("match_id")
        fake = sub.copy()
        fut = pd.to_datetime(fake["date"]) >= day
        fake.loc[fut, "fthg"] = rng.integers(0, 7, fut.sum())
        fake.loc[fut, "ftag"] = rng.integers(0, 7, fut.sum())
        alt = D.predict(fake, (2019, 2019), 0.0018, 2.0, -0.15).set_index("match_id")
        ids = sub.loc[sub["decision_utc"] == dec, "match_id"]
        pd.testing.assert_frame_equal(real.loc[ids], alt.loc[ids])


def test_dc_fair_probabilities_valid(base):
    pr = D.predict(base, (2019, 2019), 0.0018, 2.0, -0.15)
    p = pr[["p_h", "p_d", "p_a"]].to_numpy()
    assert np.isfinite(p).all() and (p > 0).all() and np.allclose(p.sum(1), 1)
    assert pr["match_id"].is_unique
    assert len(pr) == (base["season"] == 2019).sum()


def test_dc_fair_shrinks_promoted_toward_prior(base):
    """Con λ grande, el ascendido en su primera fecha queda en su prior (más débil)."""
    first = base.loc[base["season"] == 2019, "decision_utc"].min()
    rows = base[base["decision_utc"] == first]
    a = D.predict(base, (2019, 2019), 0.0018, 1e4, 0.0).set_index("match_id")
    b = D.predict(base, (2019, 2019), 0.0018, 1e4, -0.3).set_index("match_id")
    prev = set(base.loc[base["season"] == 2018, ["home", "away"]].stack())
    m = rows[~rows["home"].isin(prev)]
    if m.empty:
        pytest.skip("Sin ascendido local en la primera fecha")
    assert (b.loc[m["match_id"], "lambda_h"] < a.loc[m["match_id"], "lambda_h"]).all()


def test_dc_fair_guards():
    with pytest.raises(ValueError):
        D.load_base(2024)
    with pytest.raises(ValueError):
        D.predict(pd.DataFrame({"season": [2024]}), (2019, 2024), 0.0018, 2.0, 0.0)


def _same_day_decisions(b, n=3):
    """Fechas de decisión con algún partido jugado el mismo día de la decisión."""
    day = pd.to_datetime(b["date"]).dt.normalize()
    dd = b["decision_utc"].dt.tz_localize(None).dt.normalize()
    return sorted(b.loc[(day == dd) & (b["season"] == 2019), "decision_utc"].unique())[:n]


def test_dc_fair_same_day_leak_has_power():
    """Fechas con partidos el día de la decisión (Bundesliga, viernes): el modelo real ignora el
    resultado de ese día; un mutante que lo usa sí cambia (control de poder, auditoría 004)."""
    b = D.load_base(2019)
    b = b[(b["league"] == "D1") & (b["season"] >= 2016)].copy()
    decs = _same_day_decisions(b)
    assert decs, "Sin fechas con partido el mismo día"
    rng = np.random.default_rng(1)
    for dec in decs:
        day = pd.Timestamp(dec).tz_localize(None).normalize()
        sub = b[pd.to_datetime(b["date"]) <= day + pd.Timedelta(days=4)]
        fake = sub.copy()
        fut = pd.to_datetime(fake["date"]) >= day
        fake.loc[fut, "fthg"] = rng.integers(0, 7, fut.sum())
        fake.loc[fut, "ftag"] = rng.integers(0, 7, fut.sum())
        ids = sub.loc[sub["decision_utc"] == dec, "match_id"]
        real = D.predict(sub, (2019, 2019), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        alt = D.predict(fake, (2019, 2019), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        pd.testing.assert_frame_equal(real, alt)
        # mutante: el "día" de los partidos de la decisión se adelanta un día (fuga simulada)
        leak_real = sub.copy()
        leak_fake = fake.copy()
        for x in (leak_real, leak_fake):
            m = (pd.to_datetime(x["date"]) == day)
            x.loc[m, "date"] = (day - pd.Timedelta(days=1)).date()
        a = D.predict(leak_real, (2019, 2019), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        c = D.predict(leak_fake, (2019, 2019), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        assert not np.allclose(a["p_h"], c["p_h"])
