"""Tabla maestra de partidos (fase A1): una fila por partido, nombres normalizados.

Convención de cuotas (verificada en notes.txt):
  - "pre"   = primer juego de cuotas: viernes en la tarde (fin de semana) o martes en la
              tarde (entre semana). NO es la apertura del mercado.
  - "close" = cierre (columnas con C). Existen para casi todas las casas desde 2019/20;
              antes solo Pinnacle (desde 2012/13).
Columnas resultantes: odds_{book}_{pre|close}_{sel}
  sel 1X2: h, d, a · goles: o25, u25 · hándicap asiático: ahh, aha
  y líneas ah_line_pre, ah_line_close (hándicap del local).
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from futbol.config import CURRENT_SEASON, FIRST_SEASON, INTERIM, TOP5
from futbol.ingest.football_data import raw_path, read_raw

# prefijo en Football-Data -> nombre canónico de la casa
BOOKS = {
    "1XB": "1xbet", "B365": "b365", "BF": "betfair_sb", "BFD": "betfred", "BFE": "bfe",
    "BMGM": "betmgm", "BS": "bluesquare", "BV": "betvictor", "BW": "bwin", "CL": "coral",
    "GB": "gamebookers", "IW": "interwetten", "LB": "ladbrokes", "PP": "paddypower",
    "PS": "ps", "P": "ps", "SB": "sportingbet", "SJ": "stanjames", "SKB": "skybet",
    "VC": "vcbet", "WH": "williamhill", "Max": "max", "Avg": "avg", "BbMx": "bbmax",
    "BbAv": "bbavg",
}
_PREFIXES = sorted(BOOKS, key=len, reverse=True)
_SEL = {"H": "h", "D": "d", "A": "a", ">2.5": "o25", "<2.5": "u25", "AHH": "ahh", "AHA": "aha"}
_REST = re.compile(r"^(C?)(H|D|A|>2\.5|<2\.5|AHH|AHA)$")

BASE_COLS = {
    "Div": "league", "HomeTeam": "home", "AwayTeam": "away", "FTHG": "fthg", "FTAG": "ftag",
    "FTR": "ftr", "HTHG": "hthg", "HTAG": "htag", "HTR": "htr", "Referee": "referee",
    "HS": "hs", "AS": "as_", "HST": "hst", "AST": "ast", "HC": "hc", "AC": "ac", "HF": "hf",
    "AF": "af", "HY": "hy", "AY": "ay", "HR": "hr", "AR": "ar", "HxG": "hxg", "AxG": "axg",
}
INT_COLS = ["fthg", "ftag", "hthg", "htag", "hs", "as_", "hst", "ast", "hc", "ac", "hf", "af",
            "hy", "ay", "hr", "ar"]


def parse_odds_column(col: str) -> tuple[str, str, str] | None:
    """'PSCH' -> ('ps','close','h'); 'BFD' -> ('betfair_sb','pre','d'); otras -> None."""
    for p in _PREFIXES:
        if col.startswith(p):
            m = _REST.match(col[len(p):])
            if m:
                book = BOOKS[p]
                sel = _SEL[m.group(2)]
                # 'P' solo se usa para goles y hándicap; 'PS' solo para 1X2
                if p == "P" and sel in ("h", "d", "a"):
                    continue
                return book, "close" if m.group(1) else "pre", sel
    return None


def _to_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def normalize(df: pd.DataFrame, league: str, start_year: int) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for src, dst in BASE_COLS.items():
        out[dst] = df[src] if src in df else None
    out["league"] = league
    out["season"] = start_year
    date = pd.to_datetime(df["Date"], format="%d/%m/%Y", errors="coerce")
    date2 = pd.to_datetime(df["Date"], format="%d/%m/%y", errors="coerce")
    out["date"] = date.fillna(date2).dt.date
    if "Time" in df and df["Time"].notna().any():
        local = pd.to_datetime(df["Date"].where(date.notna(), None).fillna("") + " " +
                               df["Time"].fillna(""), format="%d/%m/%Y %H:%M", errors="coerce")
        local2 = pd.to_datetime(df["Date"] + " " + df["Time"].fillna(""),
                                format="%d/%m/%y %H:%M", errors="coerce")
        local = local.fillna(local2)
        out["kickoff_utc"] = (local.dt.tz_localize("Europe/London", ambiguous="NaT",
                                                   nonexistent="NaT").dt.tz_convert("UTC"))
    else:
        out["kickoff_utc"] = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    for c in INT_COLS:
        out[c] = pd.to_numeric(out[c], errors="coerce").astype("Int64")
    for c in ("hxg", "axg"):
        out[c] = _to_float(out[c])

    odds = {}
    for col in df.columns:
        parsed = parse_odds_column(col)
        if parsed:
            book, phase, sel = parsed
            odds[f"odds_{book}_{phase}_{sel}"] = _to_float(df[col])
    for src, dst in (("AHh", "ah_line_pre"), ("BbAHh", "bb_ah_line_pre"),
                     ("AHCh", "ah_line_close")):
        if src in df:
            odds[dst] = _to_float(df[src])
    out = pd.concat([out, pd.DataFrame(odds, index=df.index)], axis=1)
    out["descargado_el"] = df["_descargado_el"]
    return out


def _coalesce_market(df: pd.DataFrame) -> pd.DataFrame:
    """Antes de 2019/20 el promedio/máximo de mercado viene de BetBrain (BbAv/BbMx)."""
    df = df.copy()
    for new, old in (("avg", "bbavg"), ("max", "bbmax")):
        for sel in ("h", "d", "a", "o25", "u25", "ahh", "aha"):
            n, o = f"odds_{new}_pre_{sel}", f"odds_{old}_pre_{sel}"
            if o in df:
                if n not in df:
                    df[n] = np.nan
                df[f"src_{new}_pre"] = np.where(df[n].notna(), new,
                                                np.where(df[o].notna(), old, None))
                df[n] = df[n].fillna(df[o])
    if "bb_ah_line_pre" in df:
        df["ah_line_pre"] = df.get("ah_line_pre", pd.Series(np.nan, index=df.index)).fillna(
            df["bb_ah_line_pre"])
    return df


def clean_odds(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Ceros y cuotas < 1,01 son faltantes; un trío 1X2/O-U/AH con margen negativo en una
    casa individual o promedio es imposible y se anula completo (el máximo sí puede tenerlo)."""
    df = df.copy()
    odds_cols = [c for c in df.columns if c.startswith("odds_")]
    bad = df[odds_cols] < 1.01
    log = {"cuotas_menores_1_01_anuladas": int(bad.sum().sum())}
    df[odds_cols] = df[odds_cols].mask(bad)
    groups: dict[tuple[str, str, str], list[str]] = {}
    for c in odds_cols:
        _, rest = c.split("_", 1)
        book, phase, sel = rest.rsplit("_", 2)
        mkt = "1x2" if sel in "hda" else "ou" if sel in ("o25", "u25") else "ah"
        groups.setdefault((book, phase, mkt), []).append(c)
    n_neg = 0
    for (book, _phase, mkt), cols in groups.items():
        if book in ("max", "bbmax") or mkt == "ah":
            continue  # AH: líneas distintas por casa, no se puede sumar sin la línea
        ov = (1 / df[cols]).sum(axis=1, min_count=len(cols))
        neg = ov < 1.0
        n_neg += int(neg.sum())
        df.loc[neg, cols] = np.nan
    log["trios_margen_negativo_anulados"] = n_neg
    return df, log


def make_match_id(df: pd.DataFrame) -> pd.Series:
    clean = lambda s: s.str.replace(r"[^A-Za-z0-9]+", "", regex=True)  # noqa: E731
    return (df["league"] + "_" + df["season"].astype(str) + "_" +
            pd.to_datetime(df["date"]).dt.strftime("%Y%m%d") + "_" + clean(df["home"]) + "_" +
            clean(df["away"]))


def build(leagues=tuple(TOP5), first=FIRST_SEASON, last=CURRENT_SEASON) -> pd.DataFrame:
    parts = []
    for y in range(first, last + 1):
        for lg in leagues:
            p = raw_path(lg, y)
            if not p.exists():
                continue
            raw = read_raw(p)
            raw = raw[raw["HomeTeam"].notna() & raw["AwayTeam"].notna()]
            parts.append(normalize(raw, lg, y))
    df = pd.concat(parts, ignore_index=True)
    df = _coalesce_market(df)
    df, log = clean_odds(df)
    df = df.copy()
    df.attrs["limpieza"] = log
    df = df.assign(match_id=make_match_id(df),
                   played=df["fthg"].notna() & df["ftag"].notna())
    lead = ["match_id", "league", "season", "date", "kickoff_utc", "home", "away", "played"]
    df = df[lead + [c for c in df.columns if c not in lead]]
    return df.sort_values(["date", "league", "home"]).reset_index(drop=True)


def main() -> None:
    import json

    df = build()
    log = df.attrs.pop("limpieza", {})
    INTERIM.mkdir(parents=True, exist_ok=True)
    df.to_parquet(INTERIM / "matches.parquet", index=False)
    (INTERIM / "matches_limpieza.json").write_text(json.dumps(log, indent=1), "utf-8")
    print(f"matches.parquet: {len(df)} partidos, {df.shape[1]} columnas · limpieza {log}")


if __name__ == "__main__":
    main()
