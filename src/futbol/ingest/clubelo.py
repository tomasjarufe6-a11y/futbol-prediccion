"""Ingesta de ClubElo (api.clubelo.com).

- Fotos por fecha (`/{AAAA-MM-DD}`) solo para conocer los nombres de los clubes.
- Historia completa por club (`/{Club}`): un archivo por club, renovado como máximo
  una vez por semana. Cada fila: Elo vigente entre `From` y `To` (fechas inclusive).
"""

from __future__ import annotations

import argparse
from datetime import timedelta
from io import StringIO

import pandas as pd

from futbol.config import CURRENT_SEASON, FIRST_SEASON, INTERIM, RAW, REFERENCE
from futbol.ingest.http import fetch

RAW_DIR = RAW / "clubelo"
COUNTRIES = {"E0": "ENG", "SP1": "ESP", "I1": "ITA", "D1": "GER", "F1": "FRA"}


def snapshot(date: str) -> pd.DataFrame:
    p = fetch(f"http://api.clubelo.com/{date}", RAW_DIR / "snapshots" / f"{date}.csv")
    return pd.read_csv(p)


def club_history(club: str) -> pd.DataFrame:
    p = fetch(f"http://api.clubelo.com/{club.replace(' ', '')}",
              RAW_DIR / "clubs" / f"{club.replace(' ', '')}.csv", max_age=timedelta(days=7))
    df = pd.read_csv(StringIO(p.read_text("utf-8")))
    df["From"] = pd.to_datetime(df["From"])
    df["To"] = pd.to_datetime(df["To"])
    return df


def known_names(first=FIRST_SEASON, last=CURRENT_SEASON) -> pd.DataFrame:
    frames = []
    for y in range(first, last + 1):
        for md in ("09-15", "03-15"):
            yy = y if md.startswith("09") else y + 1
            date = f"{yy}-{md}"
            if pd.Timestamp(date) > pd.Timestamp.today():
                continue
            s = snapshot(date)
            frames.append(s[s["Country"].isin(COUNTRIES.values())][["Club", "Country"]])
    return pd.concat(frames).drop_duplicates()


def load_all(team_map: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for club in sorted(team_map["clubelo"].dropna().unique()):
        h = club_history(club)
        h["clubelo"] = club
        frames.append(h[["clubelo", "Elo", "From", "To"]])
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--names-only", action="store_true")
    args = ap.parse_args()
    names = known_names()
    REFERENCE.mkdir(parents=True, exist_ok=True)
    names.to_csv(REFERENCE / "clubelo_names.csv", index=False)
    print(f"{len(names)} nombres de ClubElo")
    if args.names_only:
        return
    tm = pd.read_csv(REFERENCE / "team_map.csv")
    elo = load_all(tm)
    elo.to_parquet(INTERIM / "clubelo.parquet", index=False)
    print(f"clubelo.parquet: {len(elo)} tramos, {elo.clubelo.nunique()} clubes")


if __name__ == "__main__":
    main()
