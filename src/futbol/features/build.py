"""Tabla de features con `disponible_desde` (fase A2).

Salida: data/features/base.parquet, una fila por partido con:
  - identificación, resultado (objetivo) y decision_utc,
  - ratings (Elo, pi) vigentes en decision_utc,
  - contexto conocido de antemano (calendario: descanso; sin público),
  - mercado "pre" (instante de decisión) y "close" (solo para medir, nunca como feature T−24 h).
`feature_availability` documenta, por familia de columnas, de qué depende su `disponible_desde`.
"""

from __future__ import annotations

import pandas as pd

from futbol.config import FEATURES, INTERIM
from futbol.features.ratings import compute_ratings

# Partidos a puerta cerrada (pandemia): marcados aparte (A.7)
NO_CROWD = (pd.Timestamp("2020-03-13"), pd.Timestamp("2021-06-30"))


def rest_days(df: pd.DataFrame) -> pd.DataFrame:
    """Días desde el partido de liga anterior de cada equipo. El calendario se conoce de antemano
    (no depende de resultados), así que está disponible en el instante de decisión.
    Limitación: solo liga (no copas ni torneos europeos)."""
    long = pd.concat([
        df[["match_id", "date", "home"]].rename(columns={"home": "team"}).assign(side="home"),
        df[["match_id", "date", "away"]].rename(columns={"away": "team"}).assign(side="away"),
    ]).sort_values(["team", "date"])
    long["date"] = pd.to_datetime(long["date"])
    long["rest"] = long.groupby("team")["date"].diff().dt.days.clip(upper=30)
    wide = long.pivot_table(index="match_id", columns="side", values="rest")
    return wide.rename(columns={"home": "rest_home", "away": "rest_away"}).reset_index()


def build() -> pd.DataFrame:
    market = pd.read_parquet(INTERIM / "market.parquet")
    ratings = compute_ratings(market)
    base = market.merge(ratings, on="match_id", how="left").merge(
        rest_days(market), on="match_id", how="left")
    d = pd.to_datetime(base["date"])
    base["no_crowd"] = d.between(*NO_CROWD).astype(int)
    base["rest_diff"] = base["rest_home"] - base["rest_away"]
    base["y"] = base["ftr"].map({"H": 0, "D": 1, "A": 2})
    base["matchweek_block"] = base["decision_utc"].dt.strftime("%Y-%m-%d")
    # Hallazgo H2 de la auditoría: Football-Data toma las cuotas "pre" el viernes/martes EN LA
    # TARDE (hora UK, hora exacta no publicada), es decir DESPUÉS de decision_utc (12:00 UTC).
    # Cota conservadora: disponibles desde las 18:00 UTC de ese día. Un modelo que use mercado
    # pre decide en `decision_mkt_utc`, no en decision_utc; partidos que empiezan antes quedan
    # fuera de ese modelo (`pre_odds_usable` = False).
    base["pre_odds_disponible_desde"] = base["decision_utc"] + pd.Timedelta(hours=6)
    base["decision_mkt_utc"] = base["pre_odds_disponible_desde"]
    base["pre_odds_usable"] = base["kickoff_utc"].isna() | (
        base["kickoff_utc"] > base["pre_odds_disponible_desde"])
    return base


feature_availability = {
    "elo_*, pi_*": "disponible_desde (fin del último día de partidos incorporado) <= decision_utc",
    "rest_*": "calendario publicado de antemano; no usa resultados",
    "no_crowd": "regla conocida en la fecha",
    "p_*_pre_*": "cuotas pre tomadas viernes/martes en la tarde: pre_odds_disponible_desde "
                 "(18:00 UTC, conservador) > decision_utc. Solo para el modelo de mercado, que "
                 "decide en decision_mkt_utc",
    "hs, hst, as_, ast (tiros)": "Football-Data actualiza ~2 veces por semana: los tiros de un "
                                 "partido del día D están disponibles desde D + 3 días, 00:00 UTC "
                                 "(ficha 006; (verificar) en vivo). Se usan solo si D + 3 <= día "
                                 "de la decisión",
    "p_*_close_*": "PROHIBIDO como feature T−24 h; solo para medir y para el modelo 'cierre'",
}


def main() -> None:
    FEATURES.mkdir(parents=True, exist_ok=True)
    base = build()
    base.to_parquet(FEATURES / "base.parquet", index=False)
    print(f"base.parquet: {len(base)} filas, {base.shape[1]} columnas")


if __name__ == "__main__":
    main()
