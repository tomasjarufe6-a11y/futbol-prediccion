"""Tests del pipeline en vivo (fase A7): nombres, decisión, sello, guardas, fuga y contrato JSON."""

from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest

from futbol.config import INTERIM
from futbol.export import web_data as W
from futbol.features.market import decision_utc
from futbol.live import fixtures as FX
from futbol.live import history as H
from futbol.live import predict as P
from futbol.live import settle as S
from futbol.models import dc_fair as D
from futbol.models import walkforward as WF

DC005 = {"xi": 0.0018, "lam": 0.5, "o": -0.15, "m": 16.0}


# ------------------------------------------------------------------ datos sintéticos
def synthetic(seasons=(2018, 2019, 2020), seed=0) -> pd.DataFrame:
    """Liga de 8 equipos, doble vuelta los sábados; en 2020 sube 'P1' y baja 'T7'."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in seasons:
        teams = [f"T{i}" for i in range(7)] + (["P1"] if s >= 2020 else ["T7"])
        str_ = {t: rng.normal(0, 0.3) for t in teams}
        day = pd.Timestamp(f"{s}-08-04")
        day += pd.Timedelta(days=(5 - day.day_of_week) % 7)  # sábado
        pairs = [(h, a) for h in teams for a in teams if h != a]
        rng.shuffle(pairs)
        for k in range(0, len(pairs), 4):
            for h, a in pairs[k:k + 4]:
                lh = np.exp(0.3 + 0.25 + str_[h] - str_[a])
                la = np.exp(0.3 + str_[a] - str_[h])
                rows.append({"league": "E0", "season": s, "date": day, "home": h, "away": a,
                             "fthg": rng.poisson(lh), "ftag": rng.poisson(la)})
            day += pd.Timedelta(days=7)
    df = pd.DataFrame(rows)
    df["match_id"] = (df["league"] + "_" + df["season"].astype(str) + "_"
                      + df["date"].dt.strftime("%Y%m%d") + "_" + df["home"] + "_" + df["away"])
    df["decision_utc"] = decision_utc(df["date"])
    df["y"] = np.select([df.fthg > df.ftag, df.fthg == df.ftag], [0, 1], 2)
    return df


def shift_to_future(df: pd.DataFrame, dec: pd.Timestamp) -> tuple[pd.DataFrame, pd.Timedelta]:
    """Corre todas las fechas un múltiplo de 7 días para que `dec` quede en el futuro."""
    today = pd.Timestamp.now(tz="UTC").normalize()
    weeks = math.ceil(((today + pd.Timedelta(days=8)) - dec).days / 7)
    delta = pd.Timedelta(days=7 * weeks)
    out = df.copy()
    out["date"] = out["date"] + delta
    out["decision_utc"] = decision_utc(out["date"])
    years = int(np.ceil(delta.days / 365.25)) + 1
    out["season"] = out["season"] + years
    out["match_id"] = out["match_id"] + "_f"
    return out, delta


def _live(hist, fx, dec):
    return D.predict_live(hist, fx, dec, DC005["xi"], DC005["lam"], DC005["o"],
                          window_days=None, m=DC005["m"]).set_index("match_id")


# ------------------------------------------------------------------ nombres
def test_unmapped_team_raises():
    tm = FX.load_team_map()
    payload = {"league": "E0", "data": [{"id": "x", "commence_time": "2026-12-19T15:00:00Z",
                                         "home_team": "Arsenal", "away_team": "Equipo Inventado"}]}
    with pytest.raises(FX.UnmappedTeam):
        FX.events_frame(payload, tm)


def test_team_map_shape():
    tm = pd.read_csv(FX.TEAM_MAP, encoding="utf-8")
    assert len(tm) == 96
    assert not tm.duplicated(["league", "oddsapi_name"]).any()
    assert not tm.duplicated(["league", "canonical"]).any()
    assert tm.groupby("league").size().to_dict() == {"D1": 18, "E0": 20, "F1": 18, "I1": 20,
                                                     "SP1": 20}


def test_team_map_covers_current_season():
    if not (INTERIM / "matches.parquet").exists():
        pytest.skip("Falta matches.parquet")
    m = pd.read_parquet(INTERIM / "matches.parquet", columns=["league", "season", "home", "away"])
    cur = m[m["season"] == m["season"].max()]
    teams = {(r.league, t) for r in cur.itertuples() for t in (r.home, r.away)}
    mapped = {(lg, c) for (lg, _), c in FX.load_team_map().items()}
    assert teams <= mapped, f"Clubes sin nombre de The Odds API: {sorted(teams - mapped)}"


def test_team_map_covers_snapshots():
    snaps = FX.list_snapshots()
    if not snaps:
        pytest.skip("Sin snapshots de The Odds API")
    tm = FX.load_team_map()
    for s in snaps:
        FX.events_frame(FX.read_snapshot(s), tm)  # lanza UnmappedTeam si falta alguno


# ------------------------------------------------------------------ decisión e ids
@pytest.mark.parametrize("kickoff,expected", [
    ("2026-12-18T19:30:00Z", "2026-12-18 12:00"),  # viernes
    ("2026-12-19T15:00:00Z", "2026-12-18 12:00"),  # sábado
    ("2026-12-21T20:00:00Z", "2026-12-18 12:00"),  # lunes
    ("2026-12-22T19:45:00Z", "2026-12-22 12:00"),  # martes
    ("2026-12-24T20:00:00Z", "2026-12-22 12:00"),  # jueves
    ("2027-05-23T23:30:00Z", "2027-05-21 12:00"),  # domingo 23:30 UTC = lunes 00:30 en UK
])
def test_decision_for_kickoff(kickoff, expected):
    df = FX.add_ids(pd.DataFrame({"league": ["E0"], "kickoff_utc": [kickoff],
                                  "home": ["Man City"], "away": ["Nott'm Forest"]}))
    assert df["decision_utc"].iloc[0] == pd.Timestamp(expected, tz="UTC")


def test_next_and_last_decision():
    fri = pd.Timestamp("2026-12-18 12:00", tz="UTC")
    assert FX.next_decision(fri) == pd.Timestamp("2026-12-22 12:00", tz="UTC")
    assert FX.next_decision(FX.next_decision(fri)) == pd.Timestamp("2026-12-25 12:00", tz="UTC")
    assert FX.last_decision(pd.Timestamp("2026-12-20 09:00", tz="UTC")) == fri
    assert FX.last_decision(pd.Timestamp("2026-12-18 11:59", tz="UTC")) == pd.Timestamp(
        "2026-12-15 12:00", tz="UTC")
    with pytest.raises(ValueError):
        FX.next_decision(pd.Timestamp("2026-12-19 12:00", tz="UTC"))


def test_match_id_and_decision_same_rule_as_master():
    """Un partido jugado de la tabla maestra reconstruido desde su hora UTC da el mismo
    match_id y la misma decision_utc que la base del backtest."""
    if not (INTERIM / "market.parquet").exists():
        pytest.skip("Falta market.parquet")
    m = pd.read_parquet(INTERIM / "market.parquet",
                        columns=["match_id", "league", "season", "kickoff_utc", "home", "away",
                                 "decision_utc"])
    m = m[(m["season"] == m["season"].max()) & m["kickoff_utc"].notna()].head(300)
    if m.empty:
        pytest.skip("Sin partidos con hora")
    got = FX.add_ids(m[["league", "kickoff_utc", "home", "away"]])
    assert (got["match_id"].to_numpy() == m["match_id"].to_numpy()).all()
    assert (got["decision_utc"].to_numpy() == m["decision_utc"].to_numpy()).all()


# ------------------------------------------------------------------ sello
def test_sealed_file_is_never_overwritten(tmp_path):
    p = tmp_path / "2026-12-18.json"
    P.write_sealed(p, {"a": 1})
    with pytest.raises(P.AlreadySealed):
        P.write_sealed(p, {"a": 2})
    assert json.loads(p.read_text("utf-8")) == {"a": 1}
    with pytest.raises(P.AlreadySealed):  # run() aborta antes de calcular nada
        P.run(pd.Timestamp("2026-12-18 12:00", tz="UTC"), out_dir=tmp_path)


# ------------------------------------------------------------------ guardas de prueba final
def test_backtest_guards_still_block_final_test():
    df = synthetic((2023, 2024))
    with pytest.raises(ValueError, match="prueba-final"):
        D.predict(df, (2024, 2024), **{k: DC005[k] for k in ("xi", "lam", "o")})
    with pytest.raises(ValueError, match="prueba-final"):
        D.predict(df[df.season == 2023], (2023, 2025), 0.0018, 0.5, -0.15)
    with pytest.raises(ValueError, match="prueba-final"):
        D.load_base(2024)
    with pytest.raises(ValueError, match="prueba-final"):
        WF.walk_forward(df, lambda tr, te: None, seasons=(2014, 2024))
    assert WF.MAX_DEV_SEASON == 2023 and WF.TEST == (2024, 2025)


def test_live_rejects_past_decisions_and_old_seasons():
    df = synthetic()
    fut, _ = shift_to_future(df, df["decision_utc"].iloc[-1])
    fx = fut[fut["decision_utc"] == fut["decision_utc"].max()]
    past = pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=2) + pd.Timedelta(hours=12)
    with pytest.raises(ValueError, match="solo acepta decisiones"):
        _live(fut, fx, past)
    with pytest.raises(ValueError, match="solo acepta decisiones"):
        _live(fut, fx, pd.Timestamp("2025-03-07 12:00", tz="UTC"))
    old = fx.assign(season=2025)
    with pytest.raises(ValueError, match="2026/27"):
        _live(fut, old, fx["decision_utc"].iloc[0])
    with pytest.raises(ValueError, match="zona horaria"):
        _live(fut, fx, fx["decision_utc"].iloc[0].tz_localize(None))


# ------------------------------------------------------------------ fuga
def test_live_uses_only_days_before_decision():
    """Mutante: cambiar resultados del día de la decisión en adelante no mueve nada; cambiarlos
    el día anterior sí (control de poder)."""
    df = synthetic()
    decs = df.loc[df.season == 2020, "decision_utc"].sort_values().unique()
    fut, delta = shift_to_future(df, pd.Timestamp(decs[10]))
    dec = pd.Timestamp(decs[10]) + delta
    # partidos del mismo día de la decisión (viernes) para probar la regla "día <"
    extra = fut[fut["decision_utc"] == dec].copy()
    extra["date"] = dec.tz_localize(None).normalize()
    extra["match_id"] = extra["match_id"] + "_fri"
    hist = pd.concat([fut, extra], ignore_index=True)
    fx = fut[fut["decision_utc"] == dec]
    real = _live(hist, fx, dec)
    rng = np.random.default_rng(1)
    fake = hist.copy()
    later = pd.to_datetime(fake["date"]) >= dec.tz_localize(None).normalize()
    assert later.sum() > len(fx)
    fake.loc[later, "fthg"] = rng.integers(5, 9, later.sum())
    fake.loc[later, "ftag"] = 0
    pd.testing.assert_frame_equal(real, _live(fake, fx, dec))
    ctrl = hist.copy()
    before = pd.to_datetime(ctrl["date"]) == pd.to_datetime(ctrl["date"])[
        pd.to_datetime(ctrl["date"]) < dec.tz_localize(None).normalize()].max()
    ctrl.loc[before, "fthg"] = 9
    ctrl.loc[before, "ftag"] = 0
    assert not np.allclose(real["p_h"], _live(ctrl, fx, dec)["p_h"])


def test_live_matches_backtest_rule():
    """Con los mismos datos corridos al futuro un múltiplo de 7 días, la ruta en vivo reproduce
    la predicción del backtest (mismo ajuste, mismo prior de ascendidos)."""
    df = synthetic()
    decs = df.loc[df.season == 2020, "decision_utc"].sort_values().unique()
    dec = pd.Timestamp(decs[3])  # temprano en la temporada: pesa el prior de 'P1'
    bt = D.predict(df, (2020, 2020), DC005["xi"], DC005["lam"], DC005["o"], window_days=None,
                   m=DC005["m"]).set_index("match_id")
    fut, delta = shift_to_future(df, dec)
    fx = fut[fut["decision_utc"] == dec + delta]
    lv = _live(fut, fx, dec + delta)
    ids = df.loc[df["decision_utc"] == dec, "match_id"]
    np.testing.assert_allclose(lv.loc[ids + "_f", ["p_h", "p_d", "p_a"]].to_numpy(),
                               bt.loc[ids, ["p_h", "p_d", "p_a"]].to_numpy(), atol=1e-6)


# ------------------------------------------------------------------ historia y settle
def test_history_merge_prefers_football_data():
    a = pd.DataFrame([{"match_id": "x", "league": "E0", "season": 2026, "date": "2026-12-19",
                       "home": "Arsenal", "away": "Chelsea", "fthg": 1, "ftag": 1,
                       "source": "oddsapi_scores"}])
    b = a.assign(match_id="y", date="2026-12-20", fthg=2, ftag=1, source="football_data")
    out = H.merge(a, b)
    assert len(out) == 1 and out["source"].iloc[0] == "football_data" and out["fthg"].iloc[0] == 2


def test_metrics_and_clv_placeholder_off():
    p = np.array([0.5, 0.3, 0.2])
    assert S.logloss(p, 0) == pytest.approx(-math.log(0.5))
    assert S.rps(p, 0) == pytest.approx(((0.5 - 1) ** 2 + (0.8 - 1) ** 2) / 2)
    assert S.PAPER_CLV_ENABLED is False
    assert S.paper_clv(p, np.array([0.4, 0.3, 0.3]), np.array([0.45, 0.3, 0.25])) is None
    on = S.paper_clv(p, np.array([0.4, 0.3, 0.3]), np.array([0.45, 0.3, 0.25]), enabled=True)
    assert on["pick"] == "h" and on["clv"] == pytest.approx(0.45 / 0.4 - 1)


def _doc(kickoff="2026-12-19T15:00:00+00:00"):
    return {"model": "dc005", "model_version": "dc005+abc", "decision_utc":
            "2026-12-18T12:00:00+00:00", "window_end_utc": "2026-12-22T12:00:00+00:00",
            "generated_utc": "2026-12-18T12:01:00+00:00", "commit": "deadbeef",
            "repository": "u/r", "dry_run": False,
            "matches": [{"match_id": "E0_2026_20261219_Arsenal_Chelsea", "league": "E0",
                         "season": 2026, "kickoff_utc": kickoff, "home": "Arsenal",
                         "away": "Chelsea", "event_id": "e1",
                         "p_model": {"h": 0.5, "d": 0.3, "a": 0.2},
                         "lambda_home": 1.6, "lambda_away": 1.0,
                         "fair_odds": {"h": 2.0, "d": 3.333333, "a": 5.0},
                         "p_market": {"h": 0.45, "d": 0.3, "a": 0.25},
                         "market_source": "pinnacle",
                         "market_snapshot_utc": "2026-12-17T18:00:00+00:00",
                         "diff": {"h": 0.05, "d": 0.0, "a": -0.05}}]}


def test_settle_document_and_scores_gating():
    doc = _doc()
    now = pd.Timestamp("2026-12-20 07:00", tz="UTC")
    known = {("E0", 2026, "Arsenal", "Chelsea"): (2, 0, "oddsapi_scores")}
    st = S.settle_document(doc, known, [], now, "2026-12-18.json")
    m = st["matches"][0]
    assert m["status"] == "settled" and m["result"]["outcome"] == "H"
    assert m["logloss_model"] == pytest.approx(-math.log(0.5), abs=1e-6)
    assert m["clv"] is None and m["p_market_close"] is None
    assert S.settle_document(doc, {}, [], now, "x")["matches"][0]["status"] == "pending"
    # consulta: terminado sin resultado y sin más partidos de la liga en 20 h
    assert S.leagues_to_query([doc], {}, now) == ["E0"]
    assert S.leagues_to_query([doc], known, now) == []
    other = _doc("2026-12-20T16:00:00+00:00")  # la jornada sigue hoy: espera
    other["matches"][0]["match_id"] += "2"
    other["matches"][0]["home"] = "Fulham"
    assert S.leagues_to_query([doc, other], {}, now) == []
    later = pd.Timestamp("2026-12-21 16:00", tz="UTC")  # ≥ 48 h: consulta aunque siga
    other["matches"][0]["kickoff_utc"] = "2026-12-21T20:00:00+00:00"
    assert S.leagues_to_query([doc, other], {}, later) == ["E0"]


def test_scores_to_history_and_fetch_without_network(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVE_DATA_DIR", str(tmp_path))
    events = [{"id": "e1", "commence_time": "2026-12-19T15:00:00Z", "completed": True,
               "home_team": "Arsenal", "away_team": "Chelsea",
               "scores": [{"name": "Arsenal", "score": "2"}, {"name": "Chelsea", "score": "0"}]},
              {"id": "e2", "commence_time": "2026-12-19T17:30:00Z", "completed": False,
               "home_team": "Fulham", "away_team": "Everton", "scores": None}]

    class R:
        status_code = 200
        headers = {"x-requests-remaining": "321"}
        text = ""

        def json(self):
            return events

    calls = []

    def fake_get(url, **kw):
        calls.append((url, kw["params"]["daysFrom"]))
        return R()

    now = pd.Timestamp("2026-12-20 07:00", tz="UTC")
    data = S.fetch_scores("E0", "k", now, get=fake_get)
    assert calls == [(S.SCORES_API.format(sport="soccer_epl"), 3)]
    assert (tmp_path / "scores" / "credits.json").exists()
    h = S.scores_to_history("E0", data, FX.load_team_map())
    assert len(h) == 1 and h["match_id"].iloc[0] == "E0_2026_20261219_Arsenal_Chelsea"
    assert S.last_known_credits() == 321


# ------------------------------------------------------------------ contrato JSON
UPCOMING_KEYS = {"generated_utc", "decision_utc", "model_version", "commit", "matches"}
MATCH_KEYS = {"match_id", "league", "kickoff_utc", "home", "away", "p_model", "p_market",
              "market_source", "fair_odds", "lambda_home", "lambda_away", "diff"}
RECORD_KEYS = {"match_id", "commit_url", "result", "p_model", "p_market_close", "logloss",
               "rps", "clv"}


def _hda_ok(d, allow_none=False):
    if d is None:
        return allow_none
    return set(d) == {"h", "d", "a"} and all(isinstance(v, float | int) for v in d.values())


def check_contract(up, rec, met, exp):
    assert UPCOMING_KEYS <= set(up)
    for m in up["matches"]:
        assert MATCH_KEYS <= set(m)
        assert _hda_ok(m["p_model"]) and _hda_ok(m["fair_odds"])
        assert _hda_ok(m["p_market"], True) and _hda_ok(m["diff"], True)
        assert abs(sum(m["p_model"].values()) - 1) < 1e-4
    assert isinstance(rec, list)
    for r in rec:
        assert RECORD_KEYS <= set(r)
    assert {"live", "validation"} <= set(met)
    assert {"n", "logloss_model", "logloss_market", "rps_model", "rps_market",
            "by_date"} <= set(met["live"])
    assert isinstance(exp, list) and all({"number", "title", "status", "result"} <= set(e)
                                         for e in exp)
    val = met["validation"]
    assert all(r["grupo"] not in (2024, 2025) for r in val.get("h1_by_season", []))
    assert val.get("period", "2019/20–2023/24") == "2019/20–2023/24"


def test_export_contract(tmp_path, monkeypatch):
    if not (W.REPORTS / "dc005_validacion.md").exists():
        pytest.skip("Faltan informes")
    monkeypatch.setattr(W, "seal_commit", lambda p: None)
    pred = tmp_path / "pred"
    pred.mkdir()
    (pred / "2026-12-18.json").write_text(json.dumps(_doc()), "utf-8")
    st = S.settle_document(_doc(), {("E0", 2026, "Arsenal", "Chelsea"): (2, 0, "x")}, [],
                           pd.Timestamp("2026-12-20", tz="UTC"), "2026-12-18.json")
    (pred / "settled").mkdir()
    (pred / "settled" / "2026-12-18.json").write_text(json.dumps(st), "utf-8")
    out = tmp_path / "web"
    W.export(pred, out)
    load = lambda n: json.loads((out / n).read_text("utf-8"))  # noqa: E731
    up, rec, met, exp = (load(n) for n in ("upcoming.json", "record.json", "metrics.json",
                                           "experiments.json"))
    check_contract(up, rec, met, exp)
    assert rec[0]["commit_url"] == "https://github.com/u/r/commit/deadbeef"
    assert met["live"]["n"] == 1 and met["live"]["logloss_model"] == pytest.approx(
        -math.log(0.5), abs=1e-6)


def test_published_web_data_contract():
    files = [W.WEB_DATA / n for n in ("upcoming.json", "record.json", "metrics.json",
                                      "experiments.json")]
    if not all(f.exists() for f in files):
        pytest.skip("Sin web/public/data generado")
    check_contract(*(json.loads(f.read_text("utf-8")) for f in files))
