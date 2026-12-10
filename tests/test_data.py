import pandas as pd
import pytest

from futbol.config import INTERIM, REFERENCE
from futbol.ingest.master import parse_odds_column


@pytest.mark.parametrize("col,expected", [
    ("PSCH", ("ps", "close", "h")),
    ("PSH", ("ps", "pre", "h")),
    ("P>2.5", ("ps", "pre", "o25")),
    ("PC<2.5", ("ps", "close", "u25")),
    ("PCAHH", ("ps", "close", "ahh")),
    ("BFD", ("betfair_sb", "pre", "d")),
    ("BFDH", ("betfred", "pre", "h")),
    ("BFDCA", ("betfred", "close", "a")),
    ("BFECH", ("bfe", "close", "h")),
    ("BFCD", ("betfair_sb", "close", "d")),
    ("AvgC>2.5", ("avg", "close", "o25")),
    ("BbAvAHH", ("bbavg", "pre", "ahh")),
    ("B365CAHA", ("b365", "close", "aha")),
    ("1XBCH", ("1xbet", "close", "h")),
    ("HomeTeam", None), ("AHh", None), ("Bb1X2", None), ("BbOU", None),
])
def test_parse_odds_column(col, expected):
    assert parse_odds_column(col) == expected


def test_every_team_is_mapped():
    p = INTERIM / "matches.parquet"
    if not p.exists():
        pytest.skip("Falta matches.parquet")
    m = pd.read_parquet(p, columns=["home", "away"])
    tm = pd.read_csv(REFERENCE / "team_map.csv")
    missing = (set(m.home) | set(m.away)) - set(tm.fd_name)
    assert not missing, f"Equipos sin mapear en team_map.csv: {sorted(missing)}"


def test_master_table_integrity():
    p = INTERIM / "matches.parquet"
    if not p.exists():
        pytest.skip("Falta matches.parquet")
    m = pd.read_parquet(p)
    assert m.match_id.is_unique
    odds = m[[c for c in m if c.startswith("odds_")]]
    assert ((odds >= 1.01) | odds.isna()).all().all()
