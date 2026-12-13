"""Ficha 008: el apilador no usa la temporada que predice; guardas; temperatura; NaN."""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES
from futbol.models import stack as S
from futbol.models import walkforward as W


@pytest.fixture(scope="module")
def tab():
    if not (FEATURES / "base.parquet").exists() or not (FEATURES / "preds_dc006.parquet").exists():
        pytest.skip("Faltan datos")
    return S.load_inputs(2018)


def _preds(t, seasons=(2017, 2018), cands=("s_log",)):
    p, _ = S.season_predictions(t, list(seasons), False, cands)
    return p


def test_season_not_used_for_itself(tab):
    """Alterar resultados de 2018 no cambia nada de 2018; alterar 2017 sí (control de poder)."""
    real = _preds(tab)
    fake = tab.copy()
    m18 = fake["season"] == 2018
    fake.loc[m18, "y"] = (fake.loc[m18, "y"] + 1) % 3
    alt = _preds(fake)
    pd.testing.assert_frame_equal(real[real["season"] == 2018], alt[alt["season"] == 2018])
    fake2 = tab.copy()
    m17 = fake2["season"] == 2017
    fake2.loc[m17, "y"] = (fake2.loc[m17, "y"] + 1) % 3
    alt2 = _preds(fake2)
    a = real.loc[real["season"] == 2018, "s_log_raw_h"].to_numpy()
    b = alt2.loc[alt2["season"] == 2018, "s_log_raw_h"].to_numpy()
    assert np.abs(a - b).max() > 1e-4


def test_cb_temperature_uses_only_past(tab):
    p, log = S.season_predictions(tab, [2017, 2018], False, ("s_cb",))
    assert log["s_cb"][2017]["T"] is None  # sin fuera de muestra previo
    t = log["s_cb"][2018]["T"]
    assert S.T_BOUNDS[0] <= t <= S.T_BOUNDS[1]
    raw = p.loc[p["season"] == 2018, ["s_cb_raw_h", "s_cb_raw_d", "s_cb_raw_a"]].to_numpy()
    fin = p.loc[p["season"] == 2018, ["s_cb_h", "s_cb_d", "s_cb_a"]].to_numpy()
    assert np.allclose(S.apply_temperature(raw, t), fin)


def test_probabilities_valid(tab):
    p = _preds(tab)
    q = p[["s_log_h", "s_log_d", "s_log_a"]].to_numpy()
    assert np.isfinite(q).all() and np.allclose(q.sum(1), 1)
    assert len(p) == tab["season"].between(2017, 2018).sum()


def test_guards():
    with pytest.raises(ValueError):
        S.load_inputs(2024)
    assert W.dev_limit() == 2023
    with pytest.raises(PermissionError):
        with W.final_test_open("sí"):
            pass
    assert W.dev_limit() == 2023


def test_invalid_to_uniform():
    p = np.array([[0.5, 0.3, 0.2], [np.nan, 0.5, 0.5], [0.0, 0.5, 0.5], [0.4, 0.4, 0.4]])
    q, n = S.invalid_to_uniform(p)
    assert n == 3 and np.allclose(q[1:], 1 / 3) and np.allclose(q[0], p[0])


def test_temperature_recovers():
    rng = np.random.default_rng(0)
    true = rng.dirichlet([3, 2, 2], 20000)
    y = np.array([rng.choice(3, p=r) for r in true])
    sharp = S.apply_temperature(true, 0.8)  # sobreconfiado: T óptima ≈ 1/0,8 = 1,25
    assert abs(S.temperature(sharp, y) - 1.25) < 0.05
