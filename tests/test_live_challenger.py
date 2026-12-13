"""Challenger S-log en vivo (A.8): fuga de cada insumo, rezago de H1, artefacto del apilador y
sello paralelo que nunca toca ni bloquea al del champion. Los tests con datos saltan sin ellos."""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES, REPORTS
from futbol.export import web_data as W
from futbol.live import history as H
from futbol.live import predict as P
from futbol.live import registry as R
from futbol.live import settle as ST
from futbol.models import dc_fair as D
from futbol.models import h1
from futbol.models import live_inputs as LI
from futbol.models import stack as S

H1_TIROS_SHA = "bc82439156eeefdf41465bcdd3a7aec4606165c58587f3bf60dbe2eddbed178e"
LIVE_HISTORY = H.history_path()
C = pd.Timestamp("2026-12-01 12:00", tz="UTC")  # martes: D + 3 > C para domingo y lunes
PROBS = ["p_h", "p_d", "p_a"]


def _need(*paths):
    for p in paths:
        if not p.exists():
            pytest.skip(f"Falta {p.name}")


def _h1_params():
    return h1.Params(**json.loads((REPORTS / "h1_params_tiros.json").read_text("utf-8")))


# ------------------------------------------------------------------ H1: rezago de tiros
@pytest.fixture(scope="module")
def h1_data():
    _need(FEATURES / "base.parquet", FEATURES / "preds_h1_tiros.parquet")
    return h1.prepare("tiros", 2023)


@pytest.mark.slow
def test_run_filter_default_reproduces_frozen_predictions(h1_data):
    """Con el parámetro nuevo en su valor por defecto, 2014–2023 sale igual que
    preds_h1_tiros.parquet (SHA congelado). Tolerancia 1e-12: el código anterior al cambio,
    corrido en esta máquina, ya difiere en ~1e-15 del archivo (redondeo de punto flotante)."""
    ref_path = FEATURES / "preds_h1_tiros.parquet"
    assert hashlib.sha256(ref_path.read_bytes()).hexdigest() == H1_TIROS_SHA
    ref = pd.read_parquet(ref_path)
    got = h1.run_filter(h1_data, _h1_params(), (2014, 2023))
    assert list(got.columns) == list(ref.columns)
    assert (got["match_id"].to_numpy() == ref["match_id"].to_numpy()).all()
    num = ["p_h", "p_d", "p_a", "lambda_h", "lambda_a"]
    assert np.abs(got[num].to_numpy() - ref[num].to_numpy()).max() < 1e-12
    lag = h1.run_filter(h1_data, _h1_params(), (2014, 2023), shot_lag_days=3)
    assert np.abs(lag[PROBS].to_numpy() - got[PROBS].to_numpy()).max() > 1e-4  # sí cambia


def test_run_filter_lag_ignores_recent_shots(h1_data):
    """Con rezago 3, inventar tiros de partidos con D + 3 > C no cambia la decisión C; con
    D + 3 = C sí (control de poder)."""
    df = h1_data[h1_data["league"].isin(["E0"]) & (h1_data["season"].between(2016, 2018))]
    df = df.copy()
    p = _h1_params()
    decs = df.loc[df["season"] == 2018, "decision_utc"].sort_values().unique()[5:9]
    real = h1.run_filter(df, p, (2018, 2018), shot_lag_days=3).set_index("match_id")
    for dec in decs:
        cut = pd.Timestamp(dec).tz_localize(None).normalize()
        ids = df.loc[df["decision_utc"] == dec, "match_id"]
        recent = (df["day"] < cut) & (df["day"] + pd.Timedelta(days=3) > cut)
        fake = df.copy()
        fake.loc[recent, ["x_h", "x_a"]] = 9.0
        alt = h1.run_filter(fake, p, (2018, 2018), shot_lag_days=3).set_index("match_id")
        pd.testing.assert_frame_equal(real.loc[ids], alt.loc[ids])
    dec = decs[0]
    cut = pd.Timestamp(dec).tz_localize(None).normalize()
    ids = df.loc[df["decision_utc"] == dec, "match_id"]
    usable = (df["day"] + pd.Timedelta(days=3) <= cut) & (df["day"] >= cut - pd.Timedelta(days=7))
    fake = df.copy()
    fake.loc[usable, ["x_h", "x_a"]] = 9.0
    alt = h1.run_filter(fake, p, (2018, 2018), shot_lag_days=3).set_index("match_id")
    assert np.abs(alt.loc[ids, PROBS].to_numpy() - real.loc[ids, PROBS].to_numpy()).max() > 1e-6


# ------------------------------------------------------------------ misma regla que el backtest
@pytest.mark.slow
def test_live_inputs_match_backtest_rule():
    """En una decisión de 2023 (historia del vivo hasta el día anterior), cada insumo en vivo da
    lo mismo que su versión de backtest: DC-tiros y DC-005 (w_x = 0) que preds_dc006 / dc005,
    H1-tiros-r3 que run_filter(..., shot_lag_days=3) y CatBoost+pi que preds_catboost_pi."""
    _need(LIVE_HISTORY, FEATURES / "base.parquet", FEATURES / "preds_catboost_pi.parquet")
    dec = pd.Timestamp("2023-10-06 12:00", tz="UTC")
    base = pd.read_parquet(FEATURES / "base.parquet",
                           columns=["match_id", "league", "season", "date", "decision_utc",
                                    "home", "away"])
    fx = base[base["decision_utc"] == dec].copy()
    hp = LI.past_history(H.load(), dec)

    def gap(name, got):
        ref = pd.read_parquet(FEATURES / f"preds_{name}.parquet").set_index("match_id")
        return np.abs(got[PROBS].to_numpy() - ref.loc[got["match_id"], PROBS].to_numpy()).max()

    assert gap("dc006", LI.dc_shots_live(hp, fx, dec)) < 1e-8
    p6 = {**json.loads((REPORTS / "dc006_params.json").read_text("utf-8")), "w_x": 0.0}
    assert gap("dc005", LI.dc_shots_live(hp, fx, dec, p6)) < 1e-8
    cb, refit = LI.catboost_pi_live(hp, fx, dec)
    assert refit == pd.Timestamp("2023-10-03 12:00", tz="UTC")
    assert gap("catboost_pi", cb) == 0.0
    got = LI.h1_tiros_r3_live(hp, fx, dec)
    ref = h1.run_filter(h1.prepare("tiros", 2023), _h1_params(), (2023, 2023),
                        shot_lag_days=3).set_index("match_id")
    assert np.abs(got[PROBS].to_numpy() - ref.loc[got["match_id"], PROBS].to_numpy()).max() \
        < 1e-12


# ------------------------------------------------------------------ fuga en vivo
@pytest.fixture(scope="module")
def live_case():
    _need(LIVE_HISTORY, LI.ARTIFACT)
    hist = H.load()
    day = pd.to_datetime(hist["date"])
    cut = C.tz_localize(None).normalize()
    fx = hist[(day >= cut) & (day < cut + pd.Timedelta(days=6))]
    if fx.empty or hist.loc[day < cut, "season"].max() < 2026:
        pytest.skip("La historia no cubre la decisión de prueba")
    fx = fx[["match_id", "league", "season", "date", "home", "away"]].copy()
    fx["decision_utc"] = C
    return hist, fx.reset_index(drop=True)


@pytest.fixture(autouse=True)
def _allow_old_decision(monkeypatch):
    monkeypatch.setattr(D, "LIVE_MAX_LAG", pd.Timedelta(days=3650))


def _probs(inputs: dict[str, pd.DataFrame]) -> dict[str, np.ndarray]:
    return {k: v.set_index("match_id").sort_index()[PROBS].to_numpy() for k, v in inputs.items()}


@pytest.mark.slow
def test_live_inputs_ignore_matches_from_decision_day(live_case):
    """Mutante: inventar resultados y tiros de todo partido con día >= C (incluidos los que se
    predicen) y agregar partidos falsos con día >= C no cambia ningún insumo, ni el contexto,
    ni S-log."""
    hist, fx = live_case
    real, ctx, meta = LI.predict_inputs(hist, fx, C)
    rng = np.random.default_rng(0)
    fake = hist.copy()
    fut = pd.to_datetime(fake["date"]) >= C.tz_localize(None).normalize()
    for c in ("fthg", "ftag", "hs", "hst", "as_", "ast"):
        fake.loc[fut, c] = rng.integers(0, 9, fut.sum())
    extra = fake[fut].head(3).assign(home="Equipo Falso", match_id=lambda d: d["match_id"] + "x")
    fake = pd.concat([fake, extra], ignore_index=True)
    alt, ctx2, meta2 = LI.predict_inputs(fake, fx, C)
    a, b = _probs(real), _probs(alt)
    for k in a:
        assert np.array_equal(a[k], b[k]), k
    pd.testing.assert_frame_equal(ctx, ctx2)
    assert meta["shots_last_date"] == meta2["shots_last_date"]
    # control de poder: cambiar goles del día anterior a C sí mueve DC-005
    prev = fake.copy()
    eve = pd.to_datetime(prev["date"]) == C.tz_localize(None).normalize() - pd.Timedelta(days=1)
    assert eve.any()
    prev.loc[eve, "fthg"] = 7
    hp = LI.past_history(prev, C)
    moved = LI.dc005_live(hp, fx, C).set_index("match_id").sort_index()[PROBS].to_numpy()
    assert np.abs(moved - a["dc005"]).max() > 1e-4


def test_live_shots_respect_lag(live_case):
    """Tiros con D + 3 > C no cambian DC-tiros ni H1-tiros-r3; con D + 3 = C, sí."""
    hist, fx = live_case
    cut = C.tz_localize(None).normalize()
    day = pd.to_datetime(hist["date"])

    def run(h):
        hp = LI.past_history(h, C)
        return (LI.dc_shots_live(hp, fx, C).set_index("match_id").sort_index()[PROBS].to_numpy(),
                LI.h1_tiros_r3_live(hp, fx, C).set_index("match_id").sort_index()[PROBS]
                .to_numpy())

    base_dc, base_h1 = run(hist)
    recent = (day < cut) & (day + pd.Timedelta(days=3) > cut)
    assert recent.any()
    fake = hist.copy()
    fake.loc[recent, ["hs", "hst", "as_", "ast"]] = [40, 30, 40, 30]
    dc, hh = run(fake)
    assert np.array_equal(dc, base_dc) and np.array_equal(hh, base_h1)
    edge = day + pd.Timedelta(days=3) == cut
    assert edge.any()
    fake = hist.copy()
    fake.loc[edge, ["hs", "hst", "as_", "ast"]] = [40, 30, 40, 30]
    dc, hh = run(fake)
    assert np.abs(dc - base_dc).max() > 1e-5 and np.abs(hh - base_h1).max() > 1e-5
    # sin tiros (p. ej. resultados de `scores`) el término se omite y no falla
    fake = hist.copy()
    fake.loc[day >= cut - pd.Timedelta(days=10), ["hs", "hst", "as_", "ast"]] = np.nan
    hp = LI.past_history(fake, C)
    assert np.isfinite(LI.dc_shots_live(hp, fx, C)[PROBS].to_numpy()).all()
    last = LI.shots_last_date(hp)
    assert all(v is not None and v < f"{cut - pd.Timedelta(days=10):%Y-%m-%d}"
               for v in last.values())


def test_challenger_rejects_old_seasons(live_case, monkeypatch):
    hist, fx = live_case
    with pytest.raises(ValueError, match="2026/27"):
        LI.check_live(fx.assign(season=2025), C)
    monkeypatch.setattr(D, "LIVE_MAX_LAG", pd.Timedelta(days=1))
    with pytest.raises(ValueError, match="solo acepta"):
        LI.check_live(fx, C)


# ------------------------------------------------------------------ artefacto del apilador
def test_training_table_matches_load_inputs():
    _need(FEATURES / "base.parquet", FEATURES / "preds_dc006.parquet")
    mine = LI.training_table(2018, FEATURES)
    ref = S.load_inputs(2018)
    cols = S.feature_cols(False) + ["y", "season", "league"] + [f"{m}_ok" for m in S.BASE_MODELS]
    pd.testing.assert_frame_equal(mine[cols], ref[cols])


def test_stack_artifact_is_reproducible():
    """El artefacto se reconstruye igual desde los insumos congelados, y aplicarlo da lo mismo
    que `stack._fit_predict` (la función de la ficha 008)."""
    _need(LI.ARTIFACT, FEATURES / "base.parquet", LI.PF / "manifest.json")
    saved = LI.load_artifact()
    new = LI.fit_artifact()
    for k, v in new.items():
        if k in ("coef", "intercept", "mean", "sd"):
            assert np.allclose(np.array(saved[k]), np.array(v), rtol=0, atol=1e-10), k
        else:
            assert saved[k] == v, k
    assert saved["check_max_abs_diff_vs_fit"] < 1e-12
    assert saved["train_seasons"] == [2014, 2025] and saved["columns"] == S.feature_cols(False)
    assert R.MODEL_REGISTRY["s_log"].role == "challenger"
    assert R.MODEL_REGISTRY["s_log"].params_path == LI.ARTIFACT


# ------------------------------------------------------------------ sello del challenger
DEC = pd.Timestamp("2026-12-18 12:00", tz="UTC")
NOW = pd.Timestamp("2026-12-18 12:05", tz="UTC")


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Un partido futuro en los snapshots e historia al día; champion y challenger ficticios."""
    snaps, live = tmp_path / "snaps", tmp_path / "live"
    monkeypatch.setenv("ODDS_SNAPSHOTS_DIR", str(snaps))
    monkeypatch.setenv("LIVE_DATA_DIR", str(live))
    d = snaps / "2026-12-17"
    d.mkdir(parents=True)
    ev = {"id": "e2", "commence_time": "2026-12-19T15:00:00Z", "home_team": "Fulham",
          "away_team": "Everton", "bookmakers": []}
    (d / "180000_E0_close.json").write_text(json.dumps(
        {"league": "E0", "mode": "close", "remaining": "400", "data": [ev]}), "utf-8")
    H.save(H._normalize(pd.DataFrame([{
        "match_id": "E0_2026_20261213_Liverpool_Fulham", "league": "E0", "season": 2026,
        "date": "2026-12-13", "kickoff_utc": "2026-12-13T15:00:00Z", "home": "Liverpool",
        "away": "Fulham", "fthg": 1, "ftag": 0, "source": "football_data"}])))
    params = tmp_path / "params.json"
    params.write_text("{}", "utf-8")

    def champ(hist, fx, dec):
        return pd.DataFrame({"match_id": fx["match_id"], "p_h": 0.4, "p_d": 0.3, "p_a": 0.3,
                             "lambda_h": 1.3, "lambda_a": 1.1})

    state = {"mode": "ok"}

    def chal(hist, fx, dec):
        if state["mode"] == "fail":
            raise RuntimeError("insumo roto")
        out = pd.DataFrame({"match_id": fx["match_id"], "p_h": 0.5, "p_d": 0.25, "p_a": 0.25,
                            "lambda_h": np.nan, "lambda_a": np.nan})
        out.attrs["meta"] = {"shots_last_date": {"E0": "2026-12-13"}}
        return out

    reg = {"dummy": R.ModelSpec("dummy", params, champ, ""),
           "chal": R.ModelSpec("chal", params, chal, "", role="challenger")}
    monkeypatch.setattr(R, "MODEL_REGISTRY", reg)
    monkeypatch.setattr(R, "CHAMPION", "dummy")
    return tmp_path, state


def test_challenger_sealed_next_to_champion(env):
    tmp, _ = env
    out = tmp / "pred"
    p = P.run(DEC, out_dir=out, now=NOW)
    champ = json.loads(p.read_text("utf-8"))
    ch = json.loads(P.challenger_path(out, DEC).read_text("utf-8"))
    assert champ["model"] == "dummy" and "role" not in champ
    assert ch["role"] == "challenger" and ch["status"] == "ok"
    assert ch["model_meta"]["shots_last_date"] == {"E0": "2026-12-13"}
    assert [m["match_id"] for m in ch["matches"]] == [m["match_id"] for m in champ["matches"]]
    assert ch["matches"][0]["p_model"] == {"h": 0.5, "d": 0.25, "a": 0.25}
    assert ch["matches"][0]["lambda_home"] is None
    assert ch["champion_file"] == p.name


def test_failing_challenger_never_blocks_champion(env):
    tmp, state = env
    state["mode"] = "fail"
    out = tmp / "pred"
    p = P.run(DEC, out_dir=out, now=NOW)
    assert json.loads(p.read_text("utf-8"))["matches"][0]["p_model"]["h"] == 0.4
    ch = json.loads(P.challenger_path(out, DEC).read_text("utf-8"))
    assert ch["status"] == "error" and "insumo roto" in ch["error"] and ch["matches"] == []
    # el error queda sellado: ni el champion ni el challenger se sobrescriben
    with pytest.raises(P.AlreadySealed):
        P.run(DEC, out_dir=out, now=NOW)
    state["mode"] = "ok"
    with pytest.raises(P.AlreadySealed):
        P.run_challenger_only(DEC, out, now=NOW)
    assert json.loads(P.challenger_path(out, DEC).read_text("utf-8"))["status"] == "error"


def test_existing_challenger_file_does_not_block_champion(env):
    tmp, _ = env
    out = tmp / "pred"
    pre = P.challenger_path(out, DEC)
    pre.parent.mkdir(parents=True)
    pre.write_text('{"intruso": true}', "utf-8")
    p = P.run(DEC, out_dir=out, now=NOW)
    assert json.loads(p.read_text("utf-8"))["model"] == "dummy"
    assert json.loads(pre.read_text("utf-8")) == {"intruso": True}


def test_challenger_only_step(env):
    """Paso separado del workflow: sin champion no hace nada; con champion sella el challenger
    con sus mismos partidos y su mismo mercado, sin tocar el archivo del champion."""
    tmp, _ = env
    out = tmp / "pred"
    assert P.run_challenger_only(DEC, out, now=NOW) == []
    p = P.run(DEC, out_dir=out, now=NOW, with_challenger=False)
    before = p.read_bytes()
    assert not P.challenger_path(out, DEC).exists()
    (path,) = P.run_challenger_only(DEC, out, now=NOW)
    assert p.read_bytes() == before
    ch, champ = (json.loads(x.read_text("utf-8")) for x in (path, p))
    assert [m["match_id"] for m in ch["matches"]] == [m["match_id"] for m in champ["matches"]]
    assert [m["p_market"] for m in ch["matches"]] == [m["p_market"] for m in champ["matches"]]


def test_settle_and_export_challenger(env, monkeypatch):
    if not (W.REPORTS / "dc005_validacion.md").exists():
        pytest.skip("Faltan informes")
    tmp, _ = env
    out = tmp / "pred"
    P.run(DEC, out_dir=out, now=NOW)
    H.append(H._normalize(pd.DataFrame([{
        "match_id": "E0_2026_20261219_Fulham_Everton", "league": "E0", "season": 2026,
        "date": "2026-12-19", "kickoff_utc": "2026-12-19T15:00:00Z", "home": "Fulham",
        "away": "Everton", "fthg": 2, "ftag": 1, "source": "football_data"}])))
    written = ST.run(out, now=pd.Timestamp("2026-12-20 07:00", tz="UTC"))
    assert sorted(w.relative_to(out).as_posix() for w in written) == [
        "settled/2026-12-18.json", "settled/challenger/2026-12-18.json"]
    monkeypatch.setattr(W, "seal_commit", lambda p: None)
    W.export(out, tmp / "web")
    met = json.loads((tmp / "web" / "metrics.json").read_text("utf-8"))
    rec = json.loads((tmp / "web" / "record.json").read_text("utf-8"))
    ch = met["live"]["challenger"]
    assert met["live"]["n"] == 1 and ch["n"] == 1 and ch["n_sealed"] == 1
    assert ch["logloss_model"] == pytest.approx(-np.log(0.5), abs=1e-6)
    assert met["live"]["logloss_model"] == pytest.approx(-np.log(0.4), abs=1e-6)
    assert all(r["sealed_file"].startswith("predictions/2026") for r in rec)  # solo champion
