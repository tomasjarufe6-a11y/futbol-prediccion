"""Ratings dinámicos sin leakage: Elo propio y pi-ratings (Constantinou y Fenton, 2013).

Regla de disponibilidad: el rating que se asigna a un partido es el estado del sistema tras
procesar SOLO los partidos con fecha < fecha de decisión (viernes o martes 12:00 UTC). Así,
un partido del sábado no ve el resultado del viernes por la noche, igual que en vivo.

Equipos ascendidos (o que vuelven tras ausencia): empiezan con el promedio de los equipos
que descendieron de esa liga la temporada anterior.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class EloParams:
    k: float = 20.0
    home_adv: float = 70.0
    init: float = 1500.0
    season_regress: float = 0.0  # fracción hacia la media de la liga al empezar temporada


@dataclass
class PiParams:
    lam: float = 0.035  # tasa de aprendizaje (λ)
    gamma: float = 0.7  # traspaso casa<->visita (γ)
    b: float = 10.0
    c: float = 3.0


def _goal_mult(gd: int) -> float:
    gd = abs(gd)
    if gd <= 1:
        return 1.0
    if gd == 2:
        return 1.5
    return (11 + gd) / 8


def pi_expected(r: float, p: PiParams) -> float:
    """Diferencia de goles esperada asociada a un pi-rating."""
    return math.copysign(p.b ** (abs(r) / p.c) - 1, r)


@dataclass
class _LeagueState:
    elo: dict = field(default_factory=dict)
    pi_h: dict = field(default_factory=dict)
    pi_a: dict = field(default_factory=dict)


def compute_ratings(df: pd.DataFrame, elo: EloParams | None = None,
                    pi: PiParams | None = None,
                    season_teams: dict[tuple[str, int], set] | None = None) -> pd.DataFrame:
    """df: partidos con league, season, date, decision_utc, home, away, fthg, ftag.

    Devuelve por match_id los ratings vigentes en el instante de decisión y
    `disponible_desde` = fin del último día de partidos incorporado.

    `season_teams` (opcional): lista oficial de equipos por (liga, temporada). En backtest se
    deriva del archivo (se conoce antes de la jornada 1); en vivo hay que pasarla desde los
    fixtures, porque Football-Data solo trae partidos jugados.
    """
    elo = elo or EloParams()
    pi = pi or PiParams()
    df = df.sort_values(["date", "match_id"]).reset_index(drop=True)
    df["date"] = pd.to_datetime(df["date"])
    dec_date = pd.to_datetime(df["decision_utc"]).dt.tz_localize(None).dt.normalize()
    out = {}
    states: dict[str, _LeagueState] = defaultdict(_LeagueState)
    teams_by_ls: dict[tuple[str, int], set] = defaultdict(set)
    for r in df[["league", "season", "home", "away"]].itertuples(index=False):
        teams_by_ls[(r.league, r.season)].update([r.home, r.away])
    for k, v in (season_teams or {}).items():
        teams_by_ls[k] = set(v)
    seen_season: set[tuple[str, int]] = set()
    init_vals: dict[str, tuple[float, float, float]] = {}

    def ensure(lg: str, t: str) -> None:
        """Inicialización perezosa: un equipo no previsto entra como ascendido."""
        st = states[lg]
        if t not in st.elo:
            st.elo[t], st.pi_h[t], st.pi_a[t] = init_vals.get(lg, (elo.init, 0.0, 0.0))
    last_processed: dict[str, pd.Timestamp] = {}

    def start_season(lg: str, season: int) -> None:
        st = states[lg]
        cur, prev = teams_by_ls[(lg, season)], teams_by_ls.get((lg, season - 1), set())
        relegated = prev - cur
        if relegated and all(t in st.elo for t in relegated):
            e0 = float(np.mean([st.elo[t] for t in relegated]))
            ph0 = float(np.mean([st.pi_h[t] for t in relegated]))
            pa0 = float(np.mean([st.pi_a[t] for t in relegated]))
        else:
            e0, ph0, pa0 = elo.init, 0.0, 0.0
        init_vals[lg] = (e0, ph0, pa0)
        if elo.season_regress and st.elo:
            mean = np.mean([st.elo[t] for t in prev if t in st.elo]) if prev else elo.init
            for t in list(st.elo):
                st.elo[t] = st.elo[t] + elo.season_regress * (mean - st.elo[t])
        for t in cur:
            if t not in prev or t not in st.elo:  # ascendido o primera aparición
                st.elo[t], st.pi_h[t], st.pi_a[t] = e0, ph0, pa0

    # eventos: snapshots en la fecha de decisión, antes de procesar partidos de esa fecha
    dates = np.unique(np.concatenate([df["date"].values, dec_date.values]))
    by_dec = df.groupby(dec_date).indices
    by_date = df.groupby("date").indices
    for d in dates:
        d = pd.Timestamp(d)
        for i in by_dec.get(d, []):
            row = df.iloc[i]
            lg = row.league
            if (lg, row.season) not in seen_season:
                start_season(lg, row.season)
                seen_season.add((lg, row.season))
            st = states[lg]
            h, a = row.home, row.away
            ensure(lg, h)
            ensure(lg, a)
            ph, pa = st.pi_h[h], st.pi_a[a]
            out[row.match_id] = {
                "elo_home": st.elo[h], "elo_away": st.elo[a],
                "elo_diff": st.elo[h] - st.elo[a],
                "pi_home_h": ph, "pi_home_a": st.pi_a[h],
                "pi_away_h": st.pi_h[a], "pi_away_a": pa,
                "pi_exp_gd": pi_expected(ph, pi) - pi_expected(pa, pi),
                "disponible_desde": last_processed.get(lg),
            }
        for i in by_date.get(d, []):
            row = df.iloc[i]
            if pd.isna(row.fthg) or pd.isna(row.ftag):
                continue
            lg = row.league
            if (lg, row.season) not in seen_season:
                start_season(lg, row.season)
                seen_season.add((lg, row.season))
            st = states[lg]
            h, a = row.home, row.away
            ensure(lg, h)
            ensure(lg, a)
            gd = int(row.fthg) - int(row.ftag)
            # Elo
            exp_h = 1 / (1 + 10 ** (-(st.elo[h] + elo.home_adv - st.elo[a]) / 400))
            w = 1.0 if gd > 0 else 0.5 if gd == 0 else 0.0
            delta = elo.k * _goal_mult(gd) * (w - exp_h)
            st.elo[h] += delta
            st.elo[a] -= delta
            # pi-ratings (paper original)
            pred = pi_expected(st.pi_h[h], pi) - pi_expected(st.pi_a[a], pi)
            err = abs(gd - pred)
            psi = pi.c * math.log10(1 + err)
            psi_h = psi if gd > pred else -psi
            psi_a = psi if gd < pred else -psi
            new_hh = st.pi_h[h] + psi_h * pi.lam
            st.pi_a[h] += (new_hh - st.pi_h[h]) * pi.gamma
            st.pi_h[h] = new_hh
            new_aa = st.pi_a[a] + psi_a * pi.lam
            st.pi_h[a] += (new_aa - st.pi_a[a]) * pi.gamma
            st.pi_a[a] = new_aa
            # el resultado se conoce al terminar el día del partido
            last_processed[lg] = (d + pd.Timedelta(days=1)).tz_localize("UTC")
    res = pd.DataFrame.from_dict(out, orient="index")
    res.index.name = "match_id"
    return res.reset_index()
