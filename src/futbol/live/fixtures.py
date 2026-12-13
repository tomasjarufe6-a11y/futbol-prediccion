"""Próximos partidos en vivo (fase A7) a partir de los snapshots de The Odds API.

Football-Data solo trae partidos jugados, así que el fixture futuro sale del recolector propio
(`odds_snapshot.py`). Este módulo no llama a la API: solo lee snapshots ya guardados.

- Nombres: `data/reference/team_map_oddsapi.csv` (nombre de The Odds API → `canonical`, que es el
  nombre de Football-Data). Un equipo sin mapear es un error (`UnmappedTeam`), nunca un descarte
  silencioso.
- `match_id`: misma regla que la tabla maestra (`ingest.master.make_match_id`), con la fecha
  local de Inglaterra (Football-Data publica fecha y hora del Reino Unido).
- `decision_utc`: misma regla que el backtest (`features.market.decision_utc`): viernes o martes
  12:00 UTC anterior o igual al día del partido.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from futbol.config import RAW, REFERENCE
from futbol.features.market import decision_utc
from futbol.ingest.master import make_match_id
from futbol.live.odds_snapshot import SPORTS

TEAM_MAP = REFERENCE / "team_map_oddsapi.csv"
SPORT_TO_LEAGUE = {v: k for k, v in SPORTS.items()}
_FNAME = re.compile(r"^(\d{6})_([A-Z0-9]+)_(decision|close)\.json$")


def snapshots_dir() -> Path:
    """En GitHub Actions apunta al clon del repo privado (variable ODDS_SNAPSHOTS_DIR)."""
    return Path(os.environ.get("ODDS_SNAPSHOTS_DIR") or RAW / "odds_snapshots")


class UnmappedTeam(KeyError):
    """Un nombre de The Odds API no está en team_map_oddsapi.csv."""


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).strip()


def load_team_map(path: Path = TEAM_MAP) -> dict[tuple[str, str], str]:
    tm = pd.read_csv(path, encoding="utf-8")
    return {(r.league, _norm(r.oddsapi_name)): r.canonical for r in tm.itertuples()}


def to_canonical(league: str, name: str, team_map: dict[tuple[str, str], str]) -> str:
    try:
        return team_map[(league, _norm(name))]
    except KeyError:
        raise UnmappedTeam(f"{league}: '{name}' no está en {TEAM_MAP.name}") from None


@dataclass(frozen=True)
class Snapshot:
    path: Path
    taken_utc: pd.Timestamp
    league: str
    mode: str


def list_snapshots(root: Path | None = None) -> list[Snapshot]:
    root = root or snapshots_dir()
    out = []
    if not root.exists():
        return out
    for day in sorted(p for p in root.iterdir() if p.is_dir()):
        for f in sorted(day.glob("*.json")):
            m = _FNAME.match(f.name)
            if not m:
                continue
            ts = pd.Timestamp(f"{day.name} {m.group(1)[:2]}:{m.group(1)[2:4]}:{m.group(1)[4:]}",
                              tz="UTC")
            out.append(Snapshot(f, ts, m.group(2), m.group(3)))
    return sorted(out, key=lambda s: (s.taken_utc, s.league))


def read_snapshot(s: Snapshot) -> dict:
    return json.loads(s.path.read_text("utf-8"))


def latest_per_league(snaps: list[Snapshot], before: pd.Timestamp,
                      mode: str | None = None) -> dict[str, Snapshot]:
    """Último snapshot de cada liga tomado en o antes de `before` (opcionalmente de un modo)."""
    out: dict[str, Snapshot] = {}
    for s in snaps:
        if s.taken_utc <= before and (mode is None or s.mode == mode):
            out[s.league] = s  # snaps viene ordenado por instante
    return out


# La tabla maestra (`ingest.master.normalize`) toma la temporada del archivo de Football-Data
# (año de inicio). Para reconstruirla desde una fecha: la temporada nueva empieza el 1 de julio,
# salvo 2020, cuando la 2019/20 terminó tarde por el COVID (Serie A el 2020-08-02) y la 2020/21
# empezó el 2020-08-21 (Ligue 1). Lo prueba `test_season_of_matches_master` con toda la maestra
# desde 2019/20.
SEASON_START = {2020: pd.Timestamp("2020-08-10")}


def season_of(day: pd.Timestamp) -> int:
    """Año de inicio de la temporada europea, con la misma partición que la tabla maestra."""
    day = pd.Timestamp(day)
    start = SEASON_START.get(day.year, pd.Timestamp(year=day.year, month=7, day=1))
    return day.year if day.normalize() >= start else day.year - 1


def london_date(kickoff_utc: pd.Series) -> pd.Series:
    return kickoff_utc.dt.tz_convert("Europe/London").dt.tz_localize(None).dt.normalize()


def next_decision(dec: pd.Timestamp) -> pd.Timestamp:
    """Viernes → martes siguiente (+4 días); martes → viernes (+3 días)."""
    wd = dec.day_of_week
    if wd not in (1, 4) or (dec.hour, dec.minute) != (12, 0):
        raise ValueError(f"{dec} no es un instante de decisión (martes o viernes 12:00 UTC)")
    return dec + pd.Timedelta(days=4 if wd == 4 else 3)


def last_decision(now: pd.Timestamp) -> pd.Timestamp:
    """Instante de decisión más reciente en o antes de `now`."""
    d = now.tz_convert("UTC").normalize() + pd.Timedelta(hours=12)
    while d.day_of_week not in (1, 4) or d > now:
        d -= pd.Timedelta(days=1)
    return d


def events_frame(payload: dict, team_map: dict[tuple[str, str], str]) -> pd.DataFrame:
    """Eventos de un snapshot → filas con nombres canónicos, match_id y decision_utc."""
    lg = payload["league"]
    rows = []
    for ev in payload["data"]:
        rows.append({"event_id": ev["id"], "league": lg,
                     "kickoff_utc": pd.Timestamp(ev["commence_time"]).tz_convert("UTC"),
                     "home_oddsapi": ev["home_team"], "away_oddsapi": ev["away_team"],
                     "home": to_canonical(lg, ev["home_team"], team_map),
                     "away": to_canonical(lg, ev["away_team"], team_map)})
    cols = ["event_id", "league", "kickoff_utc", "home_oddsapi", "away_oddsapi", "home", "away"]
    df = pd.DataFrame(rows, columns=cols)
    return add_ids(df)


def add_ids(df: pd.DataFrame) -> pd.DataFrame:
    """date (fecha UK), season, match_id y decision_utc, con las reglas de la tabla maestra."""
    df = df.copy()
    if df.empty:
        for c in ("date", "season", "match_id", "decision_utc"):
            df[c] = pd.Series(dtype=object)
        return df
    df["kickoff_utc"] = pd.to_datetime(df["kickoff_utc"], utc=True)
    df["date"] = london_date(df["kickoff_utc"])
    df["season"] = df["date"].map(season_of).astype(int)
    df["match_id"] = make_match_id(df)
    df["decision_utc"] = decision_utc(df["date"])
    return df


def upcoming(decision: pd.Timestamp, now: pd.Timestamp | None = None,
             snaps: list[Snapshot] | None = None,
             team_map: dict[tuple[str, str], str] | None = None) -> tuple[pd.DataFrame, dict]:
    """Partidos cuya decisión es `decision` (ventana hasta la siguiente decisión), según el último
    snapshot de cada liga tomado antes de `now`. Excluye partidos ya empezados."""
    now = now or pd.Timestamp(datetime.now(UTC))
    snaps = list_snapshots() if snaps is None else snaps
    team_map = team_map or load_team_map()
    latest = latest_per_league(snaps, now)
    parts, used = [], {}
    for lg, s in sorted(latest.items()):
        parts.append(events_frame(read_snapshot(s), team_map))
        used[lg] = {"file": f"{s.path.parent.name}/{s.path.name}", "taken_utc": s.taken_utc,
                    "mode": s.mode}
    if not parts:
        return add_ids(pd.DataFrame(columns=["event_id", "league", "kickoff_utc", "home",
                                             "away"])), used
    ev = pd.concat(parts, ignore_index=True)
    ev = ev[(ev["decision_utc"] == decision) & (ev["kickoff_utc"] > now)]
    ev = ev.drop_duplicates("match_id").sort_values(["kickoff_utc", "league", "home"])
    return ev.reset_index(drop=True), used


SNAPSHOT_LOOKBACK = pd.Timedelta(days=14)


def expected_events(snaps: list[Snapshot], since: pd.Timestamp, until: pd.Timestamp,
                    team_map: dict[tuple[str, str], str] | None = None) -> pd.DataFrame:
    """Partidos que, según los snapshots, se juegan (o jugaron) con inicio en [since, until).

    Un evento cuenta solo si el último snapshot de su liga tomado antes de su inicio todavía lo
    trae: un partido suspendido o reprogramado con anticipación desaparece de ese snapshot (o
    cambia de hora) y no se exige su resultado. La hora y los nombres salen del snapshot más
    reciente que trae el evento. Solo se leen snapshots tomados en [since − 14 días, until)."""
    team_map = team_map or load_team_map()
    cols = ["event_id", "league", "kickoff_utc", "home", "away", "date", "season", "match_id"]
    use = [s for s in snaps if since - SNAPSHOT_LOOKBACK <= s.taken_utc < until]
    ids_by_snap: dict[tuple[str, pd.Timestamp], set[str]] = {}
    rows: dict[str, dict] = {}
    for s in use:  # ordenados por instante: el último que trae el evento manda
        payload = read_snapshot(s)
        ids_by_snap[(s.league, s.taken_utc)] = {ev["id"] for ev in payload["data"]}
        if not payload["data"]:
            continue
        ev = events_frame(payload, team_map)
        for r in ev[cols].to_dict("records"):
            rows[r["event_id"]] = r
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(list(rows.values()), columns=cols)
    df = df[(df["kickoff_utc"] >= since) & (df["kickoff_utc"] < until)]
    taken = {}
    for lg, t in ids_by_snap:
        taken.setdefault(lg, []).append(t)

    def still_listed(r) -> bool:
        before = [t for t in taken.get(r.league, []) if t < r.kickoff_utc]
        return bool(before) and r.event_id in ids_by_snap[(r.league, max(before))]

    keep = [still_listed(r) for r in df.itertuples()]
    df = df[keep] if len(df) else df
    return df.drop_duplicates("match_id").sort_values(["kickoff_utc", "league", "home"]
                                                      ).reset_index(drop=True)
