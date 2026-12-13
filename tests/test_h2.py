"""Ficha 007 (H2): fuga de las variables del once probable, definiciones y redacción.

Solo temporadas <= 2018/19. Los tests con datos reales saltan si faltan los parquet.
"""

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES, INTERIM
from futbol.evaluation import h2_compare as HC
from futbol.features import h2

# Decisiones con partidos el día anterior (D + 1 = C) de equipos que juegan en esa decisión.
CUTS = [pd.Timestamp("2018-09-28"), pd.Timestamp("2018-12-28")]
MAX_TEST_SEASON = 2018


@pytest.fixture(scope="module")
def data():
    need = [FEATURES / "base.parquet", INTERIM / "tm_games.parquet",
            INTERIM / "tm_appearances.parquet", INTERIM / "tm_valuations.parquet"]
    if not all(p.exists() for p in need):
        pytest.skip("Faltan datos")
    return h2.load_inputs(MAX_TEST_SEASON)


def _at(base, cut):
    b = base[h2.decision_day(base["decision_utc"]) == cut]
    assert len(b) > 0
    return b


def _run(b, games, apps, vals):
    return h2.build(b, games, apps, vals).set_index("match_id").sort_index()


@pytest.mark.parametrize("cut", CUTS)
def test_unavailable_data_do_not_matter(data, cut):
    """Mutante: alterar apariciones, expulsiones y valoraciones con disponible_desde > C (y
    borrar partidos posteriores) no cambia nada, incluido todo lo del partido predicho."""
    base, games, apps, vals = data
    b = _at(base, cut)
    real = _run(b, games, apps, vals)
    rng = np.random.default_rng(0)
    fa = apps.copy()
    fut = fa["disponible_desde"] > cut
    assert fut.any() and fa["match_id"].isin(b["match_id"]).any()
    fa.loc[fut, "minutes"] = rng.integers(0, 91, fut.sum())
    fa.loc[fut, "red_cards"] = 1
    fa.loc[fut, "yellow_cards"] = 2
    fa.loc[fut, "is_starter"] = rng.random(fut.sum()) < 0.5
    fv = vals.copy()
    vf = fv["disponible_desde"] > cut
    assert vf.any()
    fv.loc[vf, "market_value_eur"] = fv.loc[vf, "market_value_eur"] * 100 + 1
    extra = pd.DataFrame({"player_id": fv["player_id"].unique(), "market_value_eur": 10 ** 9,
                          "disponible_desde": cut + pd.Timedelta(days=1)})
    fv = pd.concat([fv, extra], ignore_index=True)
    pd.testing.assert_frame_equal(real, _run(b, games, fa, fv))
    # Borrar lo posterior tampoco cambia nada.
    keep = pd.to_datetime(games["date"]) + pd.Timedelta(days=1) <= cut
    pd.testing.assert_frame_equal(
        real, _run(b, games[keep], apps[~fut], vals[vals["disponible_desde"] <= cut]))


@pytest.mark.parametrize("cut", CUTS)
def test_own_match_lineup_never_enters(data, cut):
    """Aunque las filas del partido predicho se marquen disponibles en C (como `tm_lineups`,
    disponible desde D) y se alteren, no entran: el partido mismo no está en la ventana."""
    base, games, apps, vals = data
    b = _at(base, cut)
    real = _run(b, games, apps, vals)
    fa = apps.copy()
    own = fa["match_id"].isin(b["match_id"])
    assert own.any()
    fa.loc[own, "disponible_desde"] = cut
    fa.loc[own, "is_starter"] = ~fa.loc[own, "is_starter"].eq(True)
    fa.loc[own, "minutes"] = 90
    fa.loc[own, "red_cards"] = 1
    pd.testing.assert_frame_equal(real, _run(b, games, fa, vals))


@pytest.mark.parametrize("cut", CUTS)
def test_boundary_power(data, cut):
    """Control de poder: alterar las apariciones de un partido con D + 1 = C sí cambia."""
    base, games, apps, vals = data
    b = _at(base, cut)
    real = _run(b, games, apps, vals)
    edge = apps["disponible_desde"] == cut
    assert edge.any()
    fa = apps.copy()
    fa.loc[edge, "red_cards"] = 1
    alt = _run(b, games, fa, vals)
    assert (alt["roja_home"] + alt["roja_away"] > real["roja_home"] + real["roja_away"]).any()
    fa.loc[edge, "minutes"] = 0
    fa.loc[edge, "is_starter"] = False
    alt = _run(b, games, fa, vals)
    cols = ["v_home", "v_away", "aus_home", "aus_away"]
    assert not alt[cols].equals(real[cols])


def test_valuation_boundary(data):
    """Una valoración con disponible_desde = C entra; con C + 1 no (ya cubierto arriba)."""
    base, games, apps, vals = data
    cut = CUTS[1]
    b = _at(base, cut)
    real = _run(b, games, apps, vals)
    extra = pd.DataFrame({"player_id": vals["player_id"].unique(), "market_value_eur": 10 ** 9,
                          "disponible_desde": cut})
    alt = _run(b, games, apps, pd.concat([vals, extra], ignore_index=True))
    assert (alt["v_home"] > real["v_home"] + 1).all()
    extra["disponible_desde"] = cut + pd.Timedelta(days=1)
    pd.testing.assert_frame_equal(real, _run(b, games, apps,
                                             pd.concat([vals, extra], ignore_index=True)))


def test_no_result_columns_read(data, monkeypatch):
    """h2 nunca pide columnas de resultado (ni deja `columns` sin especificar) y funciona con una
    base sin esas columnas."""
    calls = []
    orig = pd.read_parquet

    def spy(path, *a, columns=None, **kw):
        calls.append((str(path), columns))
        return orig(path, *a, columns=columns, **kw)

    monkeypatch.setattr(h2.pd, "read_parquet", spy)
    base, games, apps, vals = h2.load_inputs(MAX_TEST_SEASON)
    assert len(calls) == 4
    for path, cols in calls:
        assert cols is not None, path
        assert not set(cols) & h2.RESULT_COLS, path
    for df in (base, games, apps, vals):
        assert not set(df.columns) & h2.RESULT_COLS
    b = _at(base, CUTS[0])
    out = h2.build(b, games, apps, vals)
    assert len(out) == len(b)
    assert list(out.columns) == h2.OUT_COLS


def test_guard_test_seasons():
    with pytest.raises(ValueError):
        h2.load_inputs(2024)
    with pytest.raises(ValueError):
        HC.assemble(2024)


# --- Definiciones con datos sintéticos ------------------------------------------------------

def _synth(games_spec, season=2018, start="2018-08-01"):
    """Equipo A (club 1) contra rivales distintos; `games_spec` = lista de listas de jugadores
    (player_id, minutos, titular, amarillas, rojas) de A en cada partido, en orden."""
    g, a = [], []
    d0 = pd.Timestamp(start)
    for i, players in enumerate(games_spec):
        mid = f"g{i}"
        date = d0 + pd.Timedelta(days=7 * i)
        g.append({"match_id": mid, "league": "X", "season": season, "date": date, "home": "A",
                  "away": f"R{i}", "home_club_id": 1, "away_club_id": 100 + i})
        for pid, mins, st, yc, rc in players:
            a.append({"match_id": mid, "club_id": 1, "player_id": pid, "minutes": mins,
                      "is_starter": st, "red_cards": rc, "yellow_cards": yc,
                      "disponible_desde": date + pd.Timedelta(days=1), "season": season})
    games, apps = pd.DataFrame(g), pd.DataFrame(a)
    vals = pd.DataFrame({"player_id": apps["player_id"].unique(), "market_value_eur": 10 ** 7,
                         "disponible_desde": pd.Timestamp("2018-01-01")})
    last = games["date"].max()
    dec = (last + pd.Timedelta(days=3)).tz_localize("UTC") + pd.Timedelta(hours=12)
    base = pd.DataFrame({"match_id": ["p1", "p2"], "league": "X", "season": 2018,
                         "decision_utc": dec, "home": ["A", "Z"], "away": ["Z", "A"]})
    return base, games, apps, vals


def _eleven(card=(0, 0), n=11, starter=True):
    out = [(p, 90, starter, 0, 0) for p in range(1, n + 1)]
    out[0] = (1, 90, starter, *card)
    return out


@pytest.mark.parametrize("card,expected", [((2, 0), 1), ((0, 1), 1), ((1, 1), 1),
                                           ((1, 0), 0), ((0, 0), 0)])
def test_double_yellow_is_red(card, expected):
    base, games, apps, vals = _synth([_eleven(), _eleven(card)])
    out = h2.build(base, games, apps, vals).set_index("match_id")
    assert out.loc["p1", "roja_home"] == expected
    assert out.loc["p2", "roja_away"] == expected
    assert out.loc["p1", "roja_away"] == 0  # Z sin partidos


def test_red_from_previous_season_does_not_count():
    """En la fecha 1 de la temporada, roja = 0 aunque el último partido (anterior) la tenga."""
    base, games, apps, vals = _synth([_eleven((0, 1))], season=2017)
    out = h2.build(base, games, apps, vals).set_index("match_id")
    assert out.loc["p1", "roja_home"] == 0
    assert np.isfinite(out.loc["p1", "v_home"])  # la temporada anterior sí entra a la ventana


def test_dv_nan_signed():
    base, games, apps, vals = _synth([_eleven()])
    out = h2.build(base, games, apps, vals).set_index("match_id")
    v = np.log1p(11 * 10.0)
    assert out.loc["p1", "v_home"] == pytest.approx(v) and np.isnan(out.loc["p1", "v_away"])
    assert out.loc["p1", "dv_nan"] == -1 and out.loc["p1", "dv"] == 0
    assert out.loc["p2", "dv_nan"] == 1 and out.loc["p2", "dv"] == 0
    both = base.assign(home="Z", away="W")
    o2 = h2.build(both, games, apps, vals)
    assert (o2["dv_nan"] == 0).all() and (o2["dv"] == 0).all()
    assert (o2["aus_home"] == 0).all() and (o2["roja_home"] == 0).all()


@pytest.mark.parametrize("n,finite", [(6, False), (7, True), (10, True)])
def test_few_players(n, finite):
    base, games, apps, vals = _synth([_eleven(n=n)])
    out = h2.build(base, games, apps, vals).set_index("match_id")
    assert out.loc["p1", "n_players_window_home"] == n
    if finite:
        assert out.loc["p1", "v_home"] == pytest.approx(np.log1p(11 * 10.0))
    else:
        assert np.isnan(out.loc["p1", "v_home"])


def test_valuation_median_and_min_valued():
    base, games, apps, vals = _synth([_eleven()])
    vals = vals.copy()
    vals.loc[vals["player_id"] == 1, "market_value_eur"] = 3 * 10 ** 7
    v8 = vals[vals["player_id"] <= 8]  # 8 valorados: mediana 10 M para los 3 restantes
    out = h2.build(base, games, apps, v8).set_index("match_id")
    assert out.loc["p1", "v_home"] == pytest.approx(np.log1p(30 + 10 * 10))
    assert out.loc["p1", "n_valued_home"] == 8
    v6 = vals[vals["player_id"] <= 6]
    out = h2.build(base, games, apps, v6).set_index("match_id")
    assert np.isnan(out.loc["p1", "v_home"])


def test_once_tiebreak_and_aus():
    """Once: más minutos, luego más minutos en el más reciente, luego player_id menor.
    aus: ≥ 3 titularidades en los últimos 5 y no titular en el más reciente con dato."""
    core = [(p, 90, True, 0, 0) for p in range(1, 11)]
    fx = [(p, 90, True, 0, 0) for p in range(2, 11)]
    g1 = core + [(20, 90, True, 0, 0), (23, 90, True, 0, 0), (24, 90, True, 0, 0),
                 (21, 0, False, 0, 0)]
    g2 = core + [(20, 90, True, 0, 0), (23, 90, True, 0, 0), (24, 90, True, 0, 0)]
    g3 = core + [(20, 90, True, 0, 0), (23, 90, True, 0, 0)]
    g4 = fx + [(21, 90, True, 0, 0), (22, 90, True, 0, 0), (20, 0, False, 0, 0)]
    g5 = [(p, m, None, 0, 0) for p, m, *_ in g4] + [(24, 90, None, 0, 0)]  # sin dato
    base, games, apps, vals = _synth([g1, g2, g3, g4, g5])
    vals = vals.assign(market_value_eur=vals["player_id"] * 10 ** 6)
    out = h2.build(base, games, apps, vals).set_index("match_id")
    # Minutos: 2..10 → 450; 1, 20, 23, 24 → 270 (solo 24 juega en el más reciente); 21, 22 →
    # 180. Once = 2..10 + 24 + 1 (desempate de 1, 20, 23 por player_id). Valor = 54 + 24 + 1.
    assert out.loc["p1", "v_home"] == pytest.approx(np.log1p(79))
    # Con dato: g1..g4; el más reciente con dato es g4 (g5 no cuenta). 1, 20 y 23 tienen 3
    # titularidades y no fueron titulares en g4; 24 tiene 2.
    assert out.loc["p1", "aus_home"] == 3


def test_aus_null_game_is_not_most_recent():
    g = [(p, 90, True, 0, 0) for p in range(1, 12)]
    g2 = [(p, 90, True, 0, 0) for p in range(2, 13)]
    nulls = [(p, 90, None, 0, 0) for p in range(2, 13)]
    base, games, apps, vals = _synth([g, g, g, g2])
    out = h2.build(base, games, apps, vals).set_index("match_id")
    assert out.loc["p1", "aus_home"] == 1
    # Si el último partido no tiene dato, el "más reciente" es el anterior (jugador 1 titular).
    base, games, apps, vals = _synth([g, g, g, nulls])
    out = h2.build(base, games, apps, vals).set_index("match_id")
    assert out.loc["p1", "aus_home"] == 0
    # Con < 3 partidos con dato, aus = 0.
    base, games, apps, vals = _synth([g, nulls, nulls, g2])
    out = h2.build(base, games, apps, vals).set_index("match_id")
    assert out.loc["p1", "aus_home"] == 0


# --- Comparación ----------------------------------------------------------------------------

def test_sentence_cases():
    tail = "La señal de jugadores no se había mirado antes en esta validación."
    cases = [
        ((-0.002, (-0.003, -0.001), (-0.004, -0.0005), -0.001),
         "baja el log-loss sobre DC-005 recalibrado"),
        ((-0.002, (-0.003, -0.001), (-0.004, -0.0005), 0.0002), "pero no el RPS"),
        ((0.002, (0.001, 0.003), (0.0005, 0.004), 0.001), "empeora el log-loss"),
        ((-0.002, (-0.003, -0.001), (-0.004, 0.0005), -0.001),
         "el IC de bloques de fecha excluye el cero y el de liga × temporada no"),
        ((0.002, (-0.001, 0.003), (0.001, 0.004), 0.001),
         "el IC de liga × temporada excluye el cero y el de bloques de fecha no"),
        ((0.0, (-0.002, -0.001), (0.001, 0.002), 0.0), "signos opuestos"),
        ((-0.001, (-0.002, 0.001), (-0.003, 0.001), -0.001),
         "no se distingue de DC-005 recalibrado"),
    ]
    seen = set()
    for args, frag in cases:
        s = HC.sentence(*args)
        assert frag in s, (args, s)
        assert s.startswith("En validación, ")
        assert s.endswith(tail)
        seen.add(frag)
    assert "no cumple" not in HC.sentence(*cases[0][0])
    assert "no es un empate demostrado" in HC.sentence(*cases[-1][0])
    assert "no cumple." in HC.sentence(*cases[5][0])
    assert len(seen) == 7


def _wf_frame(seasons=range(2014, 2019), n=60, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for s in seasons:
        for i in range(n):
            rows.append({"match_id": f"{s}_{i}", "season": s, "y": float(i % 3),
                         "dc_ok": True, "lr_h": float(s), "lr_d": rng.normal(),
                         **{c: rng.normal() for c in HC.H2_COLS}})
    df = pd.DataFrame(rows)
    df.loc[df.index[::7], "y"] = np.nan  # sin resultado: fuera del entrenamiento
    df.loc[df.index[::11], "dc_ok"] = False
    return df


def test_walk_forward_by_season(monkeypatch):
    """Para predecir s se entrena solo con 2014/15..s − 1 con resultado y DC-005."""
    df = _wf_frame()
    seen = {}

    class Spy:
        def __init__(self, X, y):
            self.X, self.n = X, len(y)
            assert not np.isnan(y).any()

        def predict(self, X):
            s = int(X[0, 0])
            seen[s] = set(self.X[:, 0].astype(int))
            return np.full((len(X), 3), 1 / 3)

    monkeypatch.setattr(HC, "Fit", Spy)
    preds, _ = HC.walk_forward(df, (2015, 2018), HC.MODELS["plog"])
    for s in range(2015, 2019):
        assert seen[s] == set(range(2014, s))
        tr, te = HC.split(df, s)
        assert tr["season"].max() == s - 1 and tr["y"].notna().all() and tr["dc_ok"].all()
        assert (te["season"] == s).all() and te["dc_ok"].all()
    assert set(preds["match_id"]) == set(df.loc[(df["season"] >= 2015) & df["dc_ok"],
                                                "match_id"])
    with pytest.raises(ValueError):
        HC.walk_forward(df, (2015, 2024), HC.MODELS["plog"])


def test_fit_standardization_and_constant_column():
    df = _wf_frame(seed=1)
    df["roja_home"] = 0.0  # columna constante → 0 tras estandarizar
    tr, te = HC.split(df, 2018)
    cols = HC.MODELS["plog"]
    f = HC.Fit(tr[cols].to_numpy(float), tr["y"].astype(int).to_numpy())
    z = f.z(tr[cols].to_numpy(float))
    j = cols.index("roja_home")
    assert np.all(z[:, j] == 0)
    others = [i for i in range(len(cols)) if i != j]
    assert np.allclose(z[:, others].mean(0), 0) and np.allclose(z[:, others].std(0), 1)
    p = f.predict(te[cols].to_numpy(float))
    assert np.allclose(p.sum(1), 1)
    c = f.contrasts(cols)
    assert np.isfinite(c["se"]).all() and (c["se"] > 0).all()
