"""Ingesta de Transfermarkt (fase A5, capa de jugadores H2) vía `dcaribou/transfermarkt-datasets`.

Fuente: https://github.com/dcaribou/transfermarkt-datasets (licencia CC0-1.0, verificada en el
archivo LICENSE del repo el 13/12/2026). Archivos `*.csv.gz` en el bucket público R2 del
proyecto. Las actualizaciones están en pausa desde julio de 2026: `games` llega al 06/07/2026,
`appearances` al 28/06/2026 y `player_valuations` al 12/06/2026; no hay temporada 2026/27.
No se hace scraping de transfermarkt.com: solo se bajan esos archivos, una vez, con caché.

Salidas en `data/interim/` (todas con fechas):
  tm_games.parquet        partidos de liga top 5 emparejados con `match_id` de la maestra.
  tm_appearances.parquet  jugador-partido con minutos, goles, asistencias, tarjetas, titular.
  tm_lineups.parquet      alineación (titular/suplente, posición, número, capitán).
  tm_valuations.parquet   valor de mercado por jugador con su fecha de valoración.
  tm_players.parquet      atributos estáticos; las columnas de "estado actual" llevan el prefijo
                          `estado_actual_` y están PROHIBIDAS en backtest (fuga).

REGLA 1 (cero fuga): qué se sabe en el instante de decisión (viernes o martes 12:00 UTC, de 1 a
4 días antes del partido):
  - Alineaciones (`tm_lineups`) del partido a predecir: NO se conocen (se publican ~1 h antes).
    Solo sirven como objetivo o para construir el "once probable" con partidos ANTERIORES.
    Columna `disponible_desde` = fecha del partido (no antes), y nunca para el mismo partido.
  - Apariciones (`tm_appearances`): `disponible_desde` = día siguiente al partido.
  - Valor de mercado: vale desde su fecha de valoración. Por prudencia `disponible_desde` =
    fecha + 1 día (la hora del día de la valoración es desconocida). Usar siempre el último
    valor con `disponible_desde` <= día de decisión.
  - `tm_players`: solo atributos estáticos (posición, nacimiento, pie, estatura). Club actual,
    valor actual, contrato, selección, partidos internacionales son del momento de la descarga.
  - Las fechas de TM pueden diferir 0-1 día de Football-Data (zona horaria); se usa la de la
    maestra para `date` y la de TM queda en `date_tm`.

Uso: `python -m futbol.ingest.transfermarkt` (descarga si falta, normaliza, escribe informe).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pandas as pd

from futbol.config import INTERIM, RAW, REFERENCE, REPORTS, TOP5
from futbol.ingest.http import fetch

BASE_URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data"
LICENSE = "CC0-1.0"
LICENSE_URL = "https://github.com/dcaribou/transfermarkt-datasets/blob/master/LICENSE"
TABLES = ["competitions", "clubs", "games", "players", "player_valuations", "appearances",
          "game_lineups"]
TM_RAW = RAW / "transfermarkt"
TM_LEAGUE = {"GB1": "E0", "ES1": "SP1", "IT1": "I1", "L1": "D1", "FR1": "F1"}
FIRST_TM_SEASON = 2012

# Columnas de players que describen el estado al momento de la descarga: prohibidas en backtest.
STATE_COLS = ["current_club_id", "current_club_domestic_competition_id", "current_club_name",
              "market_value_in_eur", "highest_market_value_in_eur", "contract_expiration_date",
              "last_season", "international_caps", "international_goals",
              "current_national_team_id", "agent_name"]
STATIC_COLS = ["player_id", "name", "date_of_birth", "country_of_birth", "city_of_birth",
               "country_of_citizenship", "position", "sub_position", "foot", "height_in_cm"]


def download() -> None:
    """Descarga una sola vez cada tabla y anota la licencia en el `.meta.json`."""
    for t in TABLES:
        path = TM_RAW / f"{t}.csv.gz"
        fetch(f"{BASE_URL}/{t}.csv.gz", path)
        meta = path.with_suffix(path.suffix + ".meta.json")
        m = json.loads(meta.read_text("utf-8"))
        if "licencia" not in m:
            m.update(licencia=LICENSE, licencia_url=LICENSE_URL)
            meta.write_text(json.dumps(m), "utf-8")


def _read(t: str, **kw) -> pd.DataFrame:
    return pd.read_csv(TM_RAW / f"{t}.csv.gz", **kw)


def load_team_map() -> pd.DataFrame:
    return pd.read_csv(REFERENCE / "team_map_tm.csv")


def build_games() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (emparejados, todos los partidos TM con columna `match_id` nula si no hay par)."""
    g = _read("games")
    g = g[g["competition_id"].isin(TM_LEAGUE) & (g["season"] >= FIRST_TM_SEASON)].copy()
    tmap = load_team_map().set_index("tm_club_id")["canonical"]
    g["league"] = g["competition_id"].map(TM_LEAGUE)
    g["home"] = g["home_club_id"].map(tmap)
    g["away"] = g["away_club_id"].map(tmap)
    g["date_tm"] = pd.to_datetime(g.pop("date")).astype("datetime64[ns]")
    m = pd.read_parquet(INTERIM / "matches.parquet",
                        columns=["match_id", "league", "season", "date", "home", "away"])
    m = m[m["league"].isin(TOP5) & (m["season"] >= FIRST_TM_SEASON)].copy()
    m["date"] = pd.to_datetime(m["date"]).astype("datetime64[ns]")
    # Cada cruce local-visita se juega una vez por liga y temporada: se empareja por esa llave
    # y se exige que las fechas difieran <= 3 días (cubre zona horaria y reprogramaciones).
    out = g.merge(m, on=["league", "season", "home", "away"], how="left", suffixes=("", "_m"))
    out["date_diff_days"] = (out["date_tm"] - out["date"]).dt.days.abs()
    bad = out["date_diff_days"] > 3
    out.loc[bad, ["match_id", "date"]] = [None, pd.NaT]
    out["matched"] = out["match_id"].notna()
    cols = ["game_id", "match_id", "league", "season", "date", "date_tm", "date_diff_days",
            "home", "away", "home_club_id", "away_club_id", "home_club_goals",
            "away_club_goals", "round", "matched"]
    allg = out[cols].rename(columns={"game_id": "tm_game_id"})
    return allg[allg["matched"]].drop(columns="matched").reset_index(drop=True), allg


def build_lineups(games: pd.DataFrame) -> pd.DataFrame:
    gm = games[["tm_game_id", "match_id", "league", "season", "date"]]
    ids = set(gm["tm_game_id"])
    chunks = []
    for ch in _read("game_lineups", chunksize=500_000,
                    usecols=["game_id", "player_id", "club_id", "type", "position", "number",
                             "team_captain"], dtype={"number": str}):
        chunks.append(ch[ch["game_id"].isin(ids)])
    lu = pd.concat(chunks).rename(columns={"game_id": "tm_game_id"})
    lu = lu.merge(gm, on="tm_game_id")
    lu["is_starter"] = lu["type"].eq("starting_lineup")
    lu["number"] = pd.to_numeric(lu["number"], errors="coerce").astype("Int64")
    lu["team_captain"] = lu["team_captain"].fillna(0).astype(int).astype(bool)
    lu["disponible_desde"] = lu["date"]  # ~1 h antes del partido; NO usar para ese partido
    return lu.drop_duplicates(["match_id", "player_id"]).reset_index(drop=True)


def build_appearances(games: pd.DataFrame, lineups: pd.DataFrame) -> pd.DataFrame:
    gm = games[["tm_game_id", "match_id", "league", "season", "date"]]
    ap = _read("appearances", usecols=["game_id", "player_id", "player_club_id", "yellow_cards",
                                        "red_cards", "goals", "assists", "minutes_played"])
    ap = ap.rename(columns={"game_id": "tm_game_id", "player_club_id": "club_id",
                            "minutes_played": "minutes"})
    ap = ap.merge(gm, on="tm_game_id")
    st = lineups[["match_id", "player_id", "is_starter"]]
    ap = ap.merge(st, on=["match_id", "player_id"], how="left")
    ap["disponible_desde"] = ap["date"] + pd.Timedelta(days=1)
    return ap.drop_duplicates(["match_id", "player_id"]).reset_index(drop=True)


def build_valuations(appearances: pd.DataFrame) -> pd.DataFrame:
    v = _read("player_valuations")
    v["date_val"] = pd.to_datetime(v["date"]).astype("datetime64[ns]")
    keep = v["player_id"].isin(set(appearances["player_id"])) | v[
        "player_club_domestic_competition_id"].isin(TM_LEAGUE)
    v = v[keep].rename(columns={"market_value_in_eur": "market_value_eur",
                                "current_club_id": "club_id_at_valuation"})
    v = v[["player_id", "date_val", "market_value_eur", "club_id_at_valuation",
           "player_club_domestic_competition_id"]].rename(columns={"date_val": "date"})
    v["disponible_desde"] = v["date"] + pd.Timedelta(days=1)  # prudencia: hora desconocida
    return v.drop_duplicates(["player_id", "date"]).sort_values(["player_id", "date"]
                                                                ).reset_index(drop=True)


def build_players(appearances: pd.DataFrame, valuations: pd.DataFrame) -> pd.DataFrame:
    p = _read("players")
    p = p[p["player_id"].isin(set(appearances["player_id"]) | set(valuations["player_id"]))]
    out = p[STATIC_COLS].copy()
    out["date_of_birth"] = pd.to_datetime(out["date_of_birth"], errors="coerce")
    for c in STATE_COLS:
        out[f"estado_actual_{c}"] = p[c].to_numpy()
    return out.reset_index(drop=True)


def coverage(allg: pd.DataFrame, apps: pd.DataFrame, lu: pd.DataFrame, vals: pd.DataFrame
             ) -> pd.DataFrame:
    """Cobertura por liga × temporada (partidos TM, emparejados, alineación, apariciones)."""
    m = pd.read_parquet(INTERIM / "matches.parquet", columns=["match_id", "league", "season",
                                                              "played"])
    m = m[m["league"].isin(TOP5) & (m["season"] >= FIRST_TM_SEASON) & m["played"]]
    left = apps[["match_id", "player_id", "date"]].sort_values("date")
    right = vals[["player_id", "date"]].rename(columns={"date": "date_val"}).sort_values(
        "date_val")
    j = pd.merge_asof(left, right, left_on="date", right_on="date_val", by="player_id",
                      allow_exact_matches=False)
    j["tiene_val"] = j["date_val"].notna()
    app_n = apps.groupby("match_id").size()
    lu_games = set(lu["match_id"])
    rows = []
    for (lg, s), grp in allg.groupby(["league", "season"]):
        ids = set(grp.loc[grp["matched"], "match_id"]) if "matched" in grp else set()
        mm = m[(m["league"] == lg) & (m["season"] == s)]
        a_ids = [i for i in ids if i in app_n.index]
        rows.append({
            "liga": lg, "temporada": s, "partidos_tm": len(grp), "emparejados": len(ids),
            "pct_emparejado": 100 * len(ids) / len(grp),
            "partidos_maestra": len(mm),
            "pct_maestra_cubierta": 100 * len(set(mm["match_id"]) & ids) / max(len(mm), 1),
            "pct_con_alineacion": 100 * len(ids & lu_games) / max(len(ids), 1),
            "apariciones_por_partido": app_n.reindex(a_ids).mean() if a_ids else float("nan"),
            "pct_apariciones_con_valoracion_previa":
                100 * j.loc[j["match_id"].isin(ids), "tiene_val"].mean() if ids else 0.0,
        })
    return pd.DataFrame(rows)


def write_report(cov: pd.DataFrame, unmatched: pd.DataFrame, meta: dict) -> None:
    lines = [
        "# Cobertura de Transfermarkt (fase A5)", "",
        f"Fuente: `dcaribou/transfermarkt-datasets` ({LICENSE}), descargado el "
        f"{meta['descargado_el']}. Datos hasta {meta['games_hasta']} (partidos); "
        "no existe 2026/27. Generado por `python -m futbol.ingest.transfermarkt`.", "",
        "Notas: `% emparejado` = partidos TM con `match_id` de la maestra; "
        "`% maestra cubierta` = partidos jugados de la maestra presentes en TM; "
        "`% con alineación` y `apariciones/partido` sobre partidos emparejados; "
        "la última columna es el % de apariciones cuyo jugador tenía una valoración con fecha "
        "anterior al partido.", "",
        "| Liga | Temp. | Partidos TM | Emparejados | % emp. | Partidos maestra | % maestra "
        "cubierta | % alineación | Aparic./partido | % aparic. con valoración previa |",
        "|---|---|---|---|---|---|---|---|---|---|"]
    for r in cov.itertuples():
        lines.append(f"| {r.liga} | {r.temporada}/{(r.temporada + 1) % 100:02d} | "
                     f"{r.partidos_tm} | {r.emparejados} | {r.pct_emparejado:.1f} | "
                     f"{r.partidos_maestra} | {r.pct_maestra_cubierta:.1f} | "
                     f"{r.pct_con_alineacion:.1f} | {r.apariciones_por_partido:.1f} | "
                     f"{r.pct_apariciones_con_valoracion_previa:.1f} |")
    lines += ["", "## Partidos TM sin emparejar", ""]
    if unmatched.empty:
        lines.append("Ninguno.")
    else:
        lines += ["| Liga | Temp. | Fecha TM | Local | Visita |", "|---|---|---|---|---|"]
        for r in unmatched.itertuples():
            lines.append(f"| {r.league} | {r.season} | {r.date_tm:%Y-%m-%d} | {r.home} | "
                         f"{r.away} |")
    lines += ["", "## Limitaciones", "",
              "- Actualizaciones del dataset en pausa desde julio de 2026.",
              "- Las alineaciones se publican ~1 h antes del partido: no son conocidas en el "
              "instante de decisión (viernes/martes 12:00 UTC).",
              "- `tm_players.estado_actual_*` describe el momento de la descarga: prohibido en "
              "backtest.",
              "- `appearances` solo existe para jugadores que jugaron; minutos de TM pueden "
              "diferir de otras fuentes.", ""]
    (REPORTS / "cobertura_transfermarkt.md").write_text("\n".join(lines), "utf-8")


def main() -> None:
    download()
    games, allg = build_games()
    lu = build_lineups(games)
    apps = build_appearances(games, lu)
    vals = build_valuations(apps)
    players = build_players(apps, vals)
    INTERIM.mkdir(parents=True, exist_ok=True)
    games.to_parquet(INTERIM / "tm_games.parquet", index=False)
    lu.to_parquet(INTERIM / "tm_lineups.parquet", index=False)
    apps.to_parquet(INTERIM / "tm_appearances.parquet", index=False)
    vals.to_parquet(INTERIM / "tm_valuations.parquet", index=False)
    players.to_parquet(INTERIM / "tm_players.parquet", index=False)
    unmatched = allg[~allg["matched"]].sort_values(["league", "season", "date_tm"])
    cov = coverage(allg, apps, lu, vals)
    meta = json.loads((TM_RAW / "games.csv.gz.meta.json").read_text("utf-8"))
    meta["games_hasta"] = f"{allg['date_tm'].max():%Y-%m-%d}"
    meta.setdefault("descargado_el", datetime.now(UTC).isoformat())
    REPORTS.mkdir(exist_ok=True)
    write_report(cov, unmatched, meta)
    (INTERIM / "tm_cobertura.json").write_text(cov.to_json(orient="records"), "utf-8")
    print(cov.to_string())
    print(f"sin emparejar: {len(unmatched)} de {len(allg)}")


if __name__ == "__main__":
    main()
