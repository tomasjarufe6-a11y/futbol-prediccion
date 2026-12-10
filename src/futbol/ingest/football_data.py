"""Ingesta de Football-Data.co.uk.

Términos de uso: datos para uso particular, sin redistribuir ni recolectar en masa.
Cada temporada cerrada se descarga una sola vez; la temporada en curso, como máximo
una vez por semana. Los CSV crudos nunca se suben al repo (data/raw está en .gitignore).
"""

from __future__ import annotations

import argparse
import csv
import io
from datetime import timedelta
from pathlib import Path

import pandas as pd

from futbol.config import CURRENT_SEASON, FIRST_SEASON, RAW, TOP5, season_code
from futbol.ingest.http import downloaded_at, fetch

BASE = "https://www.football-data.co.uk/mmz4281/{season}/{league}.csv"
RAW_DIR = RAW / "football_data"


def raw_path(league: str, start_year: int) -> Path:
    return RAW_DIR / season_code(start_year) / f"{league}.csv"


def download(leagues=tuple(TOP5), first=FIRST_SEASON, last=CURRENT_SEASON) -> list[Path]:
    out = []
    for year in range(first, last + 1):
        for lg in leagues:
            url = BASE.format(season=season_code(year), league=lg)
            max_age = timedelta(days=7) if year == CURRENT_SEASON else None
            out.append(fetch(url, raw_path(lg, year), max_age=max_age))
    return out


def read_raw(path: Path) -> pd.DataFrame:
    """Lee un CSV de Football-Data tolerando filas con comas de más y codificaciones antiguas."""
    data = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    rows = list(csv.reader(io.StringIO(text)))
    header = [h.strip() for h in rows[0]]
    # columnas vacías al final del encabezado
    while header and header[-1] == "":
        header.pop()
    n = len(header)
    body = [r[:n] + [""] * (n - len(r)) for r in rows[1:] if any(c.strip() for c in r)]
    df = pd.DataFrame(body, columns=header)
    df = df.loc[:, [c for c in df.columns if c]]
    df = df.replace({"": None})
    df["_descargado_el"] = downloaded_at(path).isoformat() if downloaded_at(path) else None
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, default=FIRST_SEASON)
    ap.add_argument("--last", type=int, default=CURRENT_SEASON)
    args = ap.parse_args()
    paths = download(first=args.first, last=args.last)
    print(f"{len(paths)} archivos en caché bajo {RAW_DIR}")


if __name__ == "__main__":
    main()
