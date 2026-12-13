"""Historia propia para el vivo: `live_history.parquet` (fase A7).

Los términos de Football-Data excluyen bots, scrapers e IA automatizada: **ningún job automático
descarga de football-data.co.uk**. La historia del vivo es un parquet propio que vive en el repo
PRIVADO de datos (nunca en el público):

    python -m futbol.live.history export   # LOCAL y MANUAL: desde data/interim/matches.parquet
    python -m futbol.live.history info     # resumen (filas, último partido por liga y fuente)

`export` se corre a mano después de un refresco manual de Football-Data (`make data`), y el
archivo resultante se sube a mano al repo privado. El workflow `settle` lo completa con los
resultados del endpoint `scores` de The Odds API (`append`). Si un partido está en las dos
fuentes, manda Football-Data. La clave de un partido es (liga, temporada, local, visita): en una
liga cada cruce con localía se juega una sola vez por temporada, así que un partido aplazado no
se duplica aunque su fecha cambie.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd

from futbol.config import INTERIM, RAW

COLS = ["match_id", "league", "season", "date", "kickoff_utc", "home", "away", "fthg", "ftag",
        "hs", "hst", "as_", "ast", "source"]
KEY = ["league", "season", "home", "away"]
SOURCE_RANK = {"football_data": 0, "oddsapi_scores": 1}


def live_dir() -> Path:
    """En GitHub Actions apunta al clon del repo privado (variable LIVE_DATA_DIR)."""
    return Path(os.environ.get("LIVE_DATA_DIR") or RAW / "live")


def history_path() -> Path:
    return live_dir() / "live_history.parquet"


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in COLS:
        if c not in df:
            df[c] = pd.NA
    df = df[COLS]
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["kickoff_utc"] = pd.to_datetime(df["kickoff_utc"], utc=True)
    df["season"] = df["season"].astype(int)
    for c in ("fthg", "ftag", "hs", "hst", "as_", "ast"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    return df


def from_matches(matches: pd.DataFrame) -> pd.DataFrame:
    """Solo partidos jugados y solo columnas propias (sin cuotas ni filas crudas)."""
    m = matches[matches["fthg"].notna() & matches["ftag"].notna()]
    return _normalize(m.assign(source="football_data"))


def merge(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Une sin duplicar; con el mismo cruce gana la fuente de menor rango (Football-Data)."""
    both = pd.concat([_normalize(old), _normalize(new)], ignore_index=True)
    both["_rank"] = both["source"].map(SOURCE_RANK).fillna(9)
    both = both.sort_values(KEY + ["_rank"]).drop_duplicates(KEY, keep="first")
    return both.drop(columns="_rank").sort_values(["date", "league", "home"]).reset_index(
        drop=True)


def load(path: Path | None = None) -> pd.DataFrame:
    path = path or history_path()
    if not path.exists():
        raise SystemExit(f"Falta {path}. Genérala en local con `python -m futbol.live.history "
                         "export` y súbela al repo privado de datos (carpeta live/).")
    return _normalize(pd.read_parquet(path))


def save(df: pd.DataFrame, path: Path | None = None) -> Path:
    path = path or history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path


def append(new: pd.DataFrame, path: Path | None = None) -> int:
    """Agrega resultados nuevos (p. ej. de `scores`). Devuelve cuántas filas nuevas entraron."""
    old = load(path)
    out = merge(old, new)
    save(out, path)
    return len(out) - len(old)


def export(path: Path | None = None) -> pd.DataFrame:
    """Local y manual: matches.parquet → live_history.parquet, conservando los resultados de
    `scores` que Football-Data todavía no trae."""
    hist = from_matches(pd.read_parquet(INTERIM / "matches.parquet"))
    path = path or history_path()
    if path.exists():
        hist = merge(hist, pd.read_parquet(path))
    save(hist, path)
    return hist


def info(df: pd.DataFrame) -> str:
    g = df.groupby(["league", "source"]).agg(n=("match_id", "size"), ultimo=("date", "max"))
    return g.to_string()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "info"])
    a = ap.parse_args()
    if a.cmd == "export":
        h = export()
        print(f"{history_path()}: {len(h)} partidos")
        print(info(h))
    else:
        print(info(load()))


if __name__ == "__main__":
    main()
