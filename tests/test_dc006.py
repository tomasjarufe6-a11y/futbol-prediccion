"""Ficha 006 (DC-tiros): regla 1 de los tiros (rezago D + 3), anidamiento y redacción.

Solo temporadas <= 2018/19. c1, c2 fijos de prueba (los redondeados de la ficha 003): nunca se
recalculan aquí, para que alterar tiros no mueva la señal.
"""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES, INTERIM
from futbol.evaluation.dc006_compare import sentence
from futbol.models import dc006
from futbol.models import dc_fair as D

C1, C2 = dc006.C_ROUND
P = dict(xi=0.0018, lam=0.5, o=-0.15, m=16.0, window_days=None)
WX = 1.0
# Decisión de martes y de viernes con partidos en [decisión − 3, decisión − 1] (I1, 2018/19).
CUTS = [pd.Timestamp("2018-09-25"), pd.Timestamp("2018-09-28")]


@pytest.fixture(scope="module")
def base():
    if not ((FEATURES / "base.parquet").exists() and (INTERIM / "matches.parquet").exists()):
        pytest.skip("Faltan datos")
    b = D.load_base(2018)
    b = b[(b["league"] == "I1") & (b["season"] >= 2013)]
    return dc006.with_shots(b, C1, C2)


def _run(b, cut, wx=WX):
    sub = b[pd.to_datetime(b["date"]).dt.normalize() <= cut + pd.Timedelta(days=4)]
    pr = D.predict(sub, (2018, 2018), wx=wx, **P).set_index("match_id")
    ids = sub.loc[sub["decision_utc"].dt.tz_localize(None).dt.normalize() == cut, "match_id"]
    assert len(ids) > 0
    return pr.loc[ids]


def _day(b):
    return pd.to_datetime(b["date"]).dt.normalize()


@pytest.mark.parametrize("cut", CUTS)
def test_unavailable_shots_do_not_matter(base, cut):
    """Mutante: tiros con D + 3 > decisión (valores y NaN) no cambian nada, bit a bit."""
    day = _day(base)
    near = (day >= cut - pd.Timedelta(days=2)) & (day <= cut - pd.Timedelta(days=1))
    assert near.any(), "sin partidos en la frontera: el test pasaría en vacío"
    fut = day + pd.Timedelta(days=dc006.LAG) > cut
    fake = base.copy()
    rng = np.random.default_rng(0)
    fake.loc[fut, "x_h"] = rng.uniform(0, 8, fut.sum())
    fake.loc[fut, "x_a"] = rng.uniform(0, 8, fut.sum())
    fake.loc[fut & near, "x_a"] = np.nan
    pd.testing.assert_frame_equal(_run(base, cut), _run(fake, cut))


@pytest.mark.parametrize("cut", CUTS)
def test_boundary(base, cut):
    """D + 3 = decisión cambia la predicción (control de poder); D + 2 = decisión no."""
    day = _day(base)
    real = _run(base, cut)
    for lag, changes in ((3, True), (2, False)):
        m = day == cut - pd.Timedelta(days=lag)
        assert m.any()
        fake = base.copy()
        fake.loc[m, "x_h"] = fake.loc[m, "x_h"] + 5
        alt = _run(fake, cut)
        diff = np.abs(real[["p_h", "p_d", "p_a"]].to_numpy()
                      - alt[["p_h", "p_d", "p_a"]].to_numpy()).max()
        assert (diff > 1e-6) if changes else (diff == 0), (lag, diff)


def test_wx0_is_dc005(base):
    """Anidamiento: con w_x = 0 los tiros no entran y el resultado es idéntico al de DC-005."""
    cut = CUTS[0]
    plain = _run(base.drop(columns=["x_h", "x_a"]), cut, wx=0.0)
    pd.testing.assert_frame_equal(plain, _run(base, cut, wx=0.0))
    assert not plain.equals(_run(base, cut, wx=WX))


def test_wx_requires_shots(base):
    with pytest.raises(ValueError):
        D.predict(base.drop(columns=["x_h", "x_a"]), (2018, 2018), wx=WX, **P)


def test_sentence_cases():
    a = sentence(-0.002, (-0.003, -0.001), (-0.004, -0.0005), -0.001)
    assert a.startswith("En validación, agregar tiros a Dixon-Coles baja el log-loss (")
    assert "no cumple" not in a
    assert "no el RPS" in sentence(-0.002, (-0.003, -0.001), (-0.004, -0.0005), 0.0002)
    assert "empeora" in sentence(0.002, (0.001, 0.003), (0.0005, 0.004), 0.001)
    assert "de forma robusta" in sentence(-0.002, (-0.003, -0.001), (-0.004, 0.0005), -0.001)
    assert "de forma robusta" in sentence(0.002, (0.001, 0.003), (-0.001, 0.004), 0.001)
    assert "no se distingue" in sentence(-0.001, (-0.002, 0.001), (-0.003, 0.001), -0.001)
    assert "signos opuestos" in sentence(0.0, (-0.002, -0.001), (0.001, 0.002), 0.0)
    assert "no se distingue del" in sentence(-0.001, (-0.002, 0.0), (-0.003, 0.0), -0.001)
    for s in (a,):
        assert s.endswith("La hipótesis salió de un análisis exploratorio en esta misma "
                          "validación.")
