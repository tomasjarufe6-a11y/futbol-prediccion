"""Ficha 007 (H2): valor y disponibilidad del once probable (Transfermarkt).

    python -m futbol.features.h2   # -> data/features/h2_features.parquet (2014/15–2023/24)

Definiciones (fijadas en docs/experimentos/007-h2-jugadores.md; no se cambian aquí). Por equipo
y día de decisión C (= `decision_utc` normalizado, como `dc_fair.predict`):
  - Datos: apariciones con `disponible_desde` (= D + 1) ≤ C; valoraciones con
    `disponible_desde` ≤ C. `is_starter` se lee SOLO de `tm_appearances`; `tm_lineups` no se
    lee. `club_id_at_valuation` y `estado_actual_*` no se leen.
  - Ventana: partidos de liga del equipo en esa liga, de la temporada actual y la anterior. La
    lista de partidos sale de `tm_games` (emparejados con la maestra) con la misma disponibilidad
    D + 1 ≤ C; los jugadores y minutos, de `tm_appearances`.
  - Once probable: 11 jugadores con más minutos en los últimos 5 partidos de la ventana;
    desempate por minutos en el más reciente y luego `player_id` menor.
  - v = log(1 + valor del once en M€), con la última valoración ≤ C de cada jugador; sin
    valoración → mediana de los valorados del once; < 11 jugadores → log(1 + 11 × media);
    < 7 jugadores o < 7 valorados → NaN; 0 partidos → NaN.
  - aus = jugadores con ≥ 3 titularidades en los últimos 5 que no fueron titulares en el más
    reciente con dato de `is_starter`; < 3 partidos con dato → 0.
  - roja = jugadores con `red_cards` ≥ 1 o `yellow_cards` = 2 en el último partido de liga del
    equipo de la misma temporada (0 en la fecha 1).
  - dv = v_local − v_visita (NaN → 0); dv_nan = +1 si falta v_local, −1 si falta v_visita, 0 si
    no falta ninguno o faltan los dos.

Este módulo NO lee ninguna columna de resultado (fthg, ftag, ftr, y; tampoco los goles de
`tm_games`): las lecturas usan listas de columnas explícitas.
"""

from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

from futbol.config import FEATURES, INTERIM
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST, dev_limit

OUT = FEATURES / "h2_features.parquet"
N_LAST = 5
N_ONCE = 11
MIN_PLAYERS = 7
MIN_STARTS = 3
MIN_DATA_GAMES = 3

RESULT_COLS = {"fthg", "ftag", "ftr", "y", "home_club_goals", "away_club_goals"}
BASE_COLS = ["match_id", "league", "season", "decision_utc", "home", "away"]
GAME_COLS = ["match_id", "league", "season", "date", "home", "away", "home_club_id",
             "away_club_id"]
APP_COLS = ["match_id", "club_id", "player_id", "minutes", "is_starter", "red_cards",
            "yellow_cards", "disponible_desde", "season"]
VAL_COLS = ["player_id", "market_value_eur", "disponible_desde"]
OUT_COLS = ["match_id", "v_home", "v_away", "aus_home", "aus_away", "roja_home", "roja_away",
            "dv", "dv_nan", "n_players_window_home", "n_players_window_away",
            "n_valued_home", "n_valued_away"]


def _guard(max_season: int) -> None:
    if max_season > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")


def load_inputs(max_season: int = MAX_DEV_SEASON, min_season: int = TRAIN_FIRST
                ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(base, partidos TM, apariciones, valoraciones) con columnas explícitas y sin resultados."""
    _guard(max_season)
    base = pd.read_parquet(FEATURES / "base.parquet", columns=BASE_COLS)
    base = base[base["season"].between(min_season, max_season)].reset_index(drop=True)
    games = pd.read_parquet(INTERIM / "tm_games.parquet", columns=GAME_COLS)
    games = games[games["season"] <= max_season].reset_index(drop=True)
    apps = pd.read_parquet(INTERIM / "tm_appearances.parquet", columns=APP_COLS)
    apps = apps[apps["season"] <= max_season].reset_index(drop=True)
    vals = pd.read_parquet(INTERIM / "tm_valuations.parquet", columns=VAL_COLS)
    last_cut = decision_day(base["decision_utc"]).max()
    vals = vals[vals["disponible_desde"] <= last_cut].reset_index(drop=True)
    return base, games, apps, vals


def decision_day(dec: pd.Series) -> pd.Series:
    """Día C de la decisión: `decision_utc` en UTC, sin zona, normalizado (como dc_fair)."""
    d = pd.to_datetime(dec)
    if d.dt.tz is not None:
        d = d.dt.tz_convert("UTC").dt.tz_localize(None)
    return d.dt.normalize().astype("datetime64[ns]")


def _team_games(games: pd.DataFrame) -> pd.DataFrame:
    """Partidos de liga por equipo (formato largo), ordenados, con su rango por (liga, equipo)."""
    cols = ["match_id", "league", "season", "date"]
    tg = pd.concat([
        games[cols + ["home", "home_club_id"]].rename(columns={"home": "team",
                                                               "home_club_id": "club_id"}),
        games[cols + ["away", "away_club_id"]].rename(columns={"away": "team",
                                                               "away_club_id": "club_id"})],
        ignore_index=True)
    tg["date"] = pd.to_datetime(tg["date"]).astype("datetime64[ns]")
    tg["avail"] = tg["date"] + pd.Timedelta(days=1)
    tg = tg.sort_values(["league", "team", "date", "match_id"]).reset_index(drop=True)
    tg["rank"] = tg.groupby(["league", "team"]).cumcount()
    return tg.rename(columns={"season": "season_g"})


def team_features(keys: pd.DataFrame, games: pd.DataFrame, apps: pd.DataFrame,
                  vals: pd.DataFrame) -> pd.DataFrame:
    """Variables por llave (league, season, team, cut). Devuelve una fila por llave."""
    keys = keys[["league", "season", "team", "cut"]].drop_duplicates().reset_index(drop=True)
    keys["cut"] = keys["cut"].astype("datetime64[ns]")
    keys["key"] = np.arange(len(keys))
    tg = _team_games(games)

    # Último partido del equipo con D + 1 ≤ C (merge_asof hacia atrás, igualdad incluida).
    k_sorted = keys.sort_values("cut")
    last = pd.merge_asof(k_sorted, tg[["league", "team", "avail", "rank"]].sort_values("avail"),
                         left_on="cut", right_on="avail", by=["league", "team"],
                         direction="backward", allow_exact_matches=True)
    last = last[last["rank"].notna()]
    # Expande a los últimos 5 partidos y los filtra a la temporada actual y la anterior.
    rep = last.loc[last.index.repeat(N_LAST), ["key", "league", "team", "season", "cut", "rank"]]
    rep["k"] = np.tile(np.arange(N_LAST), len(last))
    rep["rank"] = rep["rank"].astype(int) - rep["k"]
    rep = rep[rep["rank"] >= 0]
    win = rep.merge(tg[["league", "team", "rank", "match_id", "club_id", "season_g", "avail"]],
                    on=["league", "team", "rank"], how="inner")
    win = win[(win["season_g"] >= win["season"] - 1) & (win["season_g"] <= win["season"])
              & (win["avail"] <= win["cut"])]
    # Los k que quedan son los más recientes (k = 0 el último), porque el orden es por fecha.
    n_games = win.groupby("key").size()

    a = apps[["match_id", "club_id", "player_id", "minutes", "is_starter", "red_cards",
              "yellow_cards", "disponible_desde"]]
    rows = win[["key", "k", "match_id", "club_id", "cut", "season_g", "season"]].merge(
        a, on=["match_id", "club_id"], how="inner")
    rows = rows[rows["disponible_desde"] <= rows["cut"]]
    rows["starter"] = rows["is_starter"].eq(True)
    rows["has_flag"] = rows["is_starter"].notna()

    # Once probable.
    k0 = win.groupby("key", as_index=False)["k"].min().rename(columns={"k": "k0"})
    rows = rows.merge(k0, on="key")
    rows["rec_min"] = np.where(rows["k"] == rows["k0"], rows["minutes"], 0)
    pool = rows.groupby(["key", "player_id"], as_index=False).agg(
        tot=("minutes", "sum"), rec=("rec_min", "sum"))
    pool = pool.sort_values(["key", "tot", "rec", "player_id"],
                            ascending=[True, False, False, True])
    n_players = pool.groupby("key").size()
    once = pool[pool.groupby("key").cumcount() < N_ONCE].merge(keys[["key", "cut"]], on="key")
    once = pd.merge_asof(once.sort_values("cut"),
                         vals[["player_id", "disponible_desde", "market_value_eur"]]
                         .astype({"disponible_desde": "datetime64[ns]"})
                         .sort_values("disponible_desde"),
                         left_on="cut", right_on="disponible_desde", by="player_id",
                         direction="backward", allow_exact_matches=True)
    once["val_m"] = once["market_value_eur"] / 1e6
    g = once.groupby("key")["val_m"]
    agg = pd.DataFrame({"n_once": g.size(), "n_valued": g.count(), "sum_val": g.sum(),
                        "med": g.median()})
    filled = agg["sum_val"] + (agg["n_once"] - agg["n_valued"]) * agg["med"]
    v = np.where(agg["n_once"] < N_ONCE, np.log1p(N_ONCE * filled / agg["n_once"]),
                 np.log1p(filled))
    bad = (agg["n_once"] < MIN_PLAYERS) | (agg["n_valued"] < MIN_PLAYERS)
    agg["v"] = np.where(bad, np.nan, v)

    # Ausencias: solo partidos con dato de is_starter.
    gflag = rows.groupby(["key", "k"])["has_flag"].any().reset_index()
    gflag = gflag[gflag["has_flag"]]
    n_data = gflag.groupby("key").size()
    kstar = gflag.groupby("key", as_index=False)["k"].min().rename(columns={"k": "kstar"})
    dr = rows.merge(gflag[["key", "k"]], on=["key", "k"]).merge(kstar, on="key")
    dr["start_star"] = dr["starter"] & (dr["k"] == dr["kstar"])
    st = dr.groupby(["key", "player_id"]).agg(starts=("starter", "sum"),
                                              star=("start_star", "any"))
    st = st[(st["starts"] >= MIN_STARTS) & ~st["star"]]
    aus = st.groupby(level="key").size()
    aus = aus[aus.index.isin(n_data[n_data >= MIN_DATA_GAMES].index)]

    # Expulsiones en el último partido de la misma temporada.
    lastg = rows[(rows["k"] == rows["k0"]) & (rows["season_g"] == rows["season"])]
    sent = (lastg["red_cards"] >= 1) | (lastg["yellow_cards"] == 2)
    roja = sent.groupby(lastg["key"]).sum()

    out = keys.set_index("key")
    out["v"] = agg["v"].reindex(out.index)
    out["aus"] = aus.reindex(out.index).fillna(0).astype(int)
    out["roja"] = roja.reindex(out.index).fillna(0).astype(int)
    out["n_players_window"] = n_players.reindex(out.index).fillna(0).astype(int)
    out["n_valued"] = agg["n_valued"].reindex(out.index).fillna(0).astype(int)
    out["n_games"] = n_games.reindex(out.index).fillna(0).astype(int)
    return out.reset_index(drop=True)


def build(base: pd.DataFrame, games: pd.DataFrame, apps: pd.DataFrame,
          vals: pd.DataFrame) -> pd.DataFrame:
    """Variables H2 por partido de `base` (columnas BASE_COLS; ignora cualquier otra)."""
    _guard(int(base["season"].max()))
    b = base[BASE_COLS].copy()
    b["cut"] = decision_day(b["decision_utc"])
    keys = pd.concat([b[["league", "season", "home", "cut"]].rename(columns={"home": "team"}),
                      b[["league", "season", "away", "cut"]].rename(columns={"away": "team"})])
    tf = team_features(keys, games, apps, vals)
    on = ["league", "season", "team", "cut"]
    cols = ["v", "aus", "roja", "n_players_window", "n_valued"]
    for side in ("home", "away"):
        part = tf[on + cols].rename(columns={"team": side} | {c: f"{c}_{side}" for c in cols})
        b = b.merge(part, on=["league", "season", side, "cut"], how="left")
    b["dv"] = (b["v_home"] - b["v_away"]).fillna(0.0)
    nh, na = b["v_home"].isna(), b["v_away"].isna()
    b["dv_nan"] = np.where(nh & ~na, 1, np.where(na & ~nh, -1, 0))
    return b[OUT_COLS]


def build_all(max_season: int) -> pd.DataFrame:
    """load_inputs + build (lo usa la prueba final, con la vía abierta)."""
    return build(*load_inputs(max_season))


def coverage(feat: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    """Cobertura por temporada (sin resultados)."""
    f = feat.merge(base[["match_id", "season"]], on="match_id")
    return f.groupby("season").agg(
        n=("match_id", "size"), v_home_ok=("v_home", lambda s: s.notna().mean()),
        v_away_ok=("v_away", lambda s: s.notna().mean()),
        dv_nan_no0=("dv_nan", lambda s: (s != 0).mean()), dv_media=("dv", "mean"),
        aus_media=("aus_home", "mean"), roja_home_pos=("roja_home", lambda s: (s > 0).mean()),
        n_valued_home_medio=("n_valued_home", "mean"))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    base, games, apps, vals = load_inputs(MAX_DEV_SEASON)
    feat = build(base, games, apps, vals)
    FEATURES.mkdir(parents=True, exist_ok=True)
    feat.to_parquet(OUT, index=False)
    print(coverage(feat, base).to_string(float_format=lambda x: f"{x:.3f}"))
    print(f"h2: {len(feat)} partidos -> {OUT} en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
