"""Tests de esquema y cobertura de la ingesta de Transfermarkt (se saltan sin `data/`)."""

import pandas as pd
import pytest

from futbol.config import INTERIM, REFERENCE, TOP5

FILES = ["tm_games", "tm_appearances", "tm_lineups", "tm_valuations", "tm_players"]


def _load(name: str) -> pd.DataFrame:
    path = INTERIM / f"{name}.parquet"
    if not path.exists():
        pytest.skip(f"Falta {path.name}")
    return pd.read_parquet(path)


@pytest.fixture(scope="module")
def games():
    return _load("tm_games")


def test_team_map_complete():
    path = REFERENCE / "team_map_tm.csv"
    raw = pd.read_csv(path)
    assert raw["tm_club_id"].is_unique
    assert raw["canonical"].notna().all()
    fd = pd.read_csv(REFERENCE / "team_map.csv")
    assert set(raw["canonical"]) <= set(fd["canonical"])
    if not (INTERIM / "tm_games.parquet").exists():
        pytest.skip("Falta tm_games.parquet")
    g = pd.read_parquet(INTERIM / "tm_games.parquet")
    ids = set(g["home_club_id"]) | set(g["away_club_id"])
    assert ids <= set(raw["tm_club_id"])


def test_match_rate(games):
    m = pd.read_parquet(INTERIM / "matches.parquet", columns=["match_id", "league", "season",
                                                              "played"])
    m = m[m["league"].isin(TOP5) & (m["season"] >= 2014) & (m["season"] <= 2025) & m["played"]]
    got = m.merge(games[["match_id"]], on="match_id", how="left", indicator=True)
    rate = (got["_merge"] == "both").groupby([got["league"], got["season"]]).mean()
    assert rate.min() >= 0.995, rate[rate < 0.995]
    assert games["match_id"].is_unique
    assert (games["date_diff_days"] <= 3).all()


def test_appearances_sane(games):
    a = _load("tm_appearances")
    assert not a.duplicated(["match_id", "player_id"]).any()
    assert a["minutes"].between(0, 130).all()
    assert set(a["match_id"]) <= set(games["match_id"])
    assert (a["disponible_desde"] > a["date"]).all()  # solo desde el día siguiente


def test_lineups_sane(games):
    lu = _load("tm_lineups")
    assert not lu.duplicated(["match_id", "player_id"]).any()
    assert (lu["disponible_desde"] >= lu["date"]).all()
    s = lu.groupby("match_id")["is_starter"].sum()
    assert (s.between(20, 24)).mean() > 0.99


def test_valuations_have_dates():
    v = _load("tm_valuations")
    assert v["date"].notna().all()
    assert v["market_value_eur"].notna().all()
    assert not v.duplicated(["player_id", "date"]).any()
    assert (v["disponible_desde"] > v["date"]).all()


def test_players_state_columns_flagged():
    p = _load("tm_players")
    state = [c for c in p.columns if c.startswith("estado_actual_")]
    assert state, "las columnas de estado actual deben ir marcadas"
    static = [c for c in p.columns if not c.startswith("estado_actual_")]
    for forbidden in ("current_club_id", "market_value_in_eur", "contract_expiration_date"):
        assert forbidden not in static
    assert p["player_id"].is_unique
