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
    b = D.load_base(2018)
    return b[(b["league"] == "I1") & (b["season"] >= 2013)].copy()


def test_dc_fair_ignores_future(base):
    """Inventar resultados de todo partido con fecha >= día de decisión no cambia lo predicho."""
    decs = base.loc[base["season"] == 2018, "decision_utc"].sort_values().unique()
    rng = np.random.default_rng(0)
    for dec in [decs[0], decs[7], decs[20]]:
        day = pd.Timestamp(dec).tz_localize(None).normalize()
        sub = base[pd.to_datetime(base["date"]) <= day + pd.Timedelta(days=4)]
        real = D.predict(sub, (2018, 2018), 0.0018, 2.0, -0.15).set_index("match_id")
        fake = sub.copy()
        fut = pd.to_datetime(fake["date"]) >= day
        fake.loc[fut, "fthg"] = rng.integers(0, 7, fut.sum())
        fake.loc[fut, "ftag"] = rng.integers(0, 7, fut.sum())
        alt = D.predict(fake, (2018, 2018), 0.0018, 2.0, -0.15).set_index("match_id")
        ids = sub.loc[sub["decision_utc"] == dec, "match_id"]
        pd.testing.assert_frame_equal(real.loc[ids], alt.loc[ids])


def test_dc_fair_probabilities_valid(base):
    pr = D.predict(base, (2018, 2018), 0.0018, 2.0, -0.15)
    p = pr[["p_h", "p_d", "p_a"]].to_numpy()
    assert np.isfinite(p).all() and (p > 0).all() and np.allclose(p.sum(1), 1)
    assert pr["match_id"].is_unique
    assert len(pr) == (base["season"] == 2018).sum()


def test_dc_fair_shrinks_promoted_toward_prior(base):
    """Con λ grande, el ascendido en su primera fecha queda en su prior (más débil)."""
    first = base.loc[base["season"] == 2018, "decision_utc"].min()
    rows = base[base["decision_utc"] == first]
    a = D.predict(base, (2018, 2018), 0.0018, 1e4, 0.0).set_index("match_id")
    b = D.predict(base, (2018, 2018), 0.0018, 1e4, -0.3).set_index("match_id")
    prev = set(base.loc[base["season"] == 2017, ["home", "away"]].stack())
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
    return sorted(b.loc[(day == dd) & (b["season"] == 2018), "decision_utc"].unique())[:n]


def test_dc_fair_same_day_leak_has_power():
    """Fechas con partidos el día de la decisión (Bundesliga, viernes): el modelo real ignora el
    resultado de ese día; un mutante que lo usa sí cambia (control de poder, auditoría 004)."""
    if not (FEATURES / "base.parquet").exists():
        pytest.skip("Falta base.parquet (CI sin datos)")
    b = D.load_base(2018)
    b = b[(b["league"] == "D1") & (b["season"] >= 2013)].copy()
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
        real = D.predict(sub, (2018, 2018), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        alt = D.predict(fake, (2018, 2018), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        pd.testing.assert_frame_equal(real, alt)
        # mutante: el "día" de los partidos de la decisión se adelanta un día (fuga simulada)
        leak_real = sub.copy()
        leak_fake = fake.copy()
        for x in (leak_real, leak_fake):
            m = (pd.to_datetime(x["date"]) == day)
            x.loc[m, "date"] = (day - pd.Timedelta(days=1)).date()
        a = D.predict(leak_real, (2018, 2018), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        c = D.predict(leak_fake, (2018, 2018), 0.0018, 2.0, -0.15).set_index("match_id").loc[ids]
        assert not np.allclose(a["p_h"], c["p_h"])


def test_dc005_full_window_ignores_future(base):
    """Ventana 'toda' y λ de ascendidos (ficha 005): tampoco ven el futuro."""
    decs = base.loc[base["season"] == 2018, "decision_utc"].sort_values().unique()
    rng = np.random.default_rng(2)
    for dec in [decs[0], decs[12]]:
        day = pd.Timestamp(dec).tz_localize(None).normalize()
        sub = base[pd.to_datetime(base["date"]) <= day + pd.Timedelta(days=4)]
        kw = dict(window_days=None, m=4.0)
        real = D.predict(sub, (2018, 2018), 0.0009, 2.0, -0.15, **kw).set_index("match_id")
        fake = sub.copy()
        fut = pd.to_datetime(fake["date"]) >= day
        fake.loc[fut, ["fthg", "ftag"]] = rng.integers(0, 7, (fut.sum(), 2))
        alt = D.predict(fake, (2018, 2018), 0.0009, 2.0, -0.15, **kw).set_index("match_id")
        ids = sub.loc[sub["decision_utc"] == dec, "match_id"]
        pd.testing.assert_frame_equal(real.loc[ids], alt.loc[ids])


def test_dc005_m_changes_only_promoted(base):
    """m solo cambia el encogimiento de los ascendidos: con m = 1 se recupera DC-justo."""
    a = D.predict(base, (2018, 2018), 0.0018, 2.0, -0.15)
    b = D.predict(base, (2018, 2018), 0.0018, 2.0, -0.15, m=1.0, window_days=3 * 365)
    pd.testing.assert_frame_equal(a, b)
    c = D.predict(base, (2018, 2018), 0.0018, 2.0, -0.15, m=16.0)
    assert not np.allclose(a["p_h"], c["p_h"])


def test_dc005_selection_rules():
    from futbol.models import dc005 as F
    g = pd.DataFrame([
        {"xi": 0.0018, "window": "toda", "lam": 2.0, "m": 4.0, "o": -0.15, "n": 10,
         "logloss_ajuste": 0.9700000, "error": ""},
        {"xi": 0.0018, "window": 8, "lam": 2.0, "m": 4.0, "o": -0.15, "n": 10,
         "logloss_ajuste": 0.9700004, "error": ""},  # a < 1e-6: gana la ventana más corta
        {"xi": 0.0018, "window": 3, "lam": 2.0, "m": 1.0, "o": -0.15, "n": 10,
         "logloss_ajuste": 0.9800000, "error": ""},
        {"xi": 0.0018, "window": 3, "lam": 8.0, "m": 1.0, "o": 0.0, "n": 10,
         "logloss_ajuste": 0.9000000, "error": "no convergió"},  # excluida
    ])
    best = F.select(g)
    assert best["window"] == 8
    e = F._edges(pd.Series({"xi": 0.00045, "lam": 8.0, "m": 4.0, "o": -0.30}), F.GRID)
    assert e == {"xi": [0.000225], "lam": [16.0], "o": [-0.45]}
