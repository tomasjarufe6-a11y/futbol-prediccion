"""H1: fuerza de equipo como proceso latente (ficha docs/experimentos/003-h1-estados.md).

Estado por equipo: ataque `a` y defensa `d` (escala log) con covarianza 2x2; paseo aleatorio de
varianza q por día. Estado por liga: [mu, hfa, ox] (nivel, ventaja de local, desplazamiento de la
señal x), paseo aleatorio de varianza q_liga por día.

Log-tasas del partido local h vs. visita v:
    eta_h = mu + hfa + a_h - d_v        eta_v = mu + a_v - d_h
Observaciones: goles ~ Poisson (peso w_g = 1) y señal x (no entera) con cuasi-verosimilitud de
Poisson de peso w_x sobre eta + ox. Actualización: un paso de Newton (Laplace) sobre los 7 estados
que intervienen, desde la media previa. Entre temporadas: centrado, encogimiento phi y varianza
extra v_temp; ascendidos parten en (a0, d0).

Predicción en cada fecha de decisión con los partidos de fecha anterior al día de la decisión:
lambda = exp(eta + var/2) y grilla de Dixon-Coles con rho = -0,10 -> 1X2.
"""

from __future__ import annotations

import argparse
import copy
import json
import time
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

from futbol.config import FEATURES, INTERIM
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST, dev_limit

RHO = -0.10
MAXG = 11
FIT_SEASONS = (2014, 2018)  # ajuste de hiperparámetros (ficha 003); nunca validación
X_COEF_SEASONS = (2005, 2018)  # regresión goles ~ tiros para la señal de H1-tiros
P0_NEW = 0.10  # varianza inicial de un equipo nuevo (constante, no se ajusta)
LEAGUE_V0 = 0.01  # varianza inicial de los estados de liga
VARIANTS = ("goles", "tiros")

_Z_GH = np.array([1, 0, 0, -1, 1, 1, 0], float)
_Z_GV = np.array([0, -1, 1, 0, 1, 0, 0], float)
_Z_OX = np.array([0, 0, 0, 0, 0, 0, 1], float)
_G = np.arange(MAXG)
_GD = np.subtract.outer(_G, _G)


@dataclass
class Params:
    log_q: float = np.log(2e-5)
    log_q_league: float = np.log(1e-6)
    w_x: float = 0.0
    phi: float = 0.8
    v_season: float = 0.01
    a0: float = -0.2
    d0: float = -0.2

    @property
    def q(self) -> float:
        return float(np.exp(self.log_q))

    @property
    def q_league(self) -> float:
        return float(np.exp(self.log_q_league))


def onextwo(lh: float, la: float) -> np.ndarray:
    g = np.outer(poisson.pmf(_G, lh), poisson.pmf(_G, la))
    g[0, 0] *= 1 - lh * la * RHO
    g[0, 1] *= 1 + lh * RHO
    g[1, 0] *= 1 + la * RHO
    g[1, 1] *= 1 - RHO
    g = np.clip(g, 0, None)
    p = np.array([g[_GD > 0].sum(), g[_GD == 0].sum(), g[_GD < 0].sum()])
    return p / p.sum()


def shot_coefficients(m: pd.DataFrame) -> tuple[float, float]:
    """x = c1·tiros_al_arco + c2·tiros_fuera: Poisson con enlace identidad, temporadas 2005–2018."""
    t = m[m["season"].between(*X_COEF_SEASONS)].dropna(subset=["hs", "hst", "as_", "ast"])
    sot = np.r_[t["hst"], t["ast"]].astype(float)
    off = np.clip(np.r_[t["hs"] - t["hst"], t["as_"] - t["ast"]].astype(float), 0, None)
    g = np.r_[t["fthg"], t["ftag"]].astype(float)

    def nll(c):
        lam = np.clip(c[0] * sot + c[1] * off, 1e-9, None)
        return (lam - g * np.log(lam)).sum()

    res = minimize(nll, [0.3, 0.02], bounds=[(0, None), (0, None)], method="L-BFGS-B")
    return float(res.x[0]), float(res.x[1])


def prepare(variant: str, max_season: int) -> pd.DataFrame:
    """Tabla para el filtro: base + señal x. Nunca incluye temporadas > max_season."""
    if max_season > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    if variant not in VARIANTS:
        raise ValueError(variant)
    base = pd.read_parquet(FEATURES / "base.parquet",
                           columns=["match_id", "league", "season", "date", "decision_utc",
                                    "home", "away", "fthg", "ftag", "y"])
    base = base[base["season"] <= max_season].copy()
    base["x_h"] = np.nan
    base["x_a"] = np.nan
    if variant == "tiros":
        m = pd.read_parquet(INTERIM / "matches.parquet",
                            columns=["match_id", "season", "fthg", "ftag", "hs", "as_", "hst",
                                     "ast"])
        c1, c2 = shot_coefficients(m)
        m = m.set_index("match_id").reindex(base["match_id"])
        base["x_h"] = (c1 * m["hst"] + c2 * (m["hs"] - m["hst"]).clip(lower=0)).to_numpy()
        base["x_a"] = (c1 * m["ast"] + c2 * (m["as_"] - m["ast"]).clip(lower=0)).to_numpy()
    base["day"] = pd.to_datetime(base["date"]).dt.normalize()
    return base.sort_values(["date", "match_id"]).reset_index(drop=True)


class LeagueFilter:
    def __init__(self, p: Params, mu0: float, hfa0: float):
        self.p = p
        self.teams: dict[str, list] = {}  # nombre -> [m(2), P(2x2), último día]
        self.lm = np.array([mu0, hfa0, 0.0])
        self.lv = np.full(3, LEAGUE_V0)
        self.l_day: pd.Timestamp | None = None
        self.season: int | None = None
        self.season_teams: dict[int, set[str]] = {}

    def new_season(self, season: int, teams: set[str]) -> None:
        p = self.p
        if self.teams:
            a = np.mean([s[0][0] for s in self.teams.values()])
            d = np.mean([s[0][1] for s in self.teams.values()])
            self.lm[0] += a - d
            for s in self.teams.values():
                s[0] = s[0] - np.array([a, d])
        new = {}
        for t in teams:
            if t in self.teams:
                m, P, day = self.teams[t]
                new[t] = [p.phi * m, P + p.v_season * np.eye(2), day]
            else:
                new[t] = [np.array([p.a0, p.d0]), P0_NEW * np.eye(2), None]
        self.teams = new
        self.season = season

    def ensure_season(self, season: int) -> None:
        """La lista de equipos de una temporada se conoce antes de que empiece (fixture)."""
        if self.season is None or season > self.season:
            self.new_season(season, self.season_teams[season])

    def _team(self, t: str, day: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
        if t not in self.teams:  # equipo no previsto en la lista de la temporada
            self.teams[t] = [np.array([self.p.a0, self.p.d0]), P0_NEW * np.eye(2), None]
        m, P, last = self.teams[t]
        dt = 0.0 if last is None else (day - last).days
        return m, P + self.p.q * dt * np.eye(2)

    def _league(self, day: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
        dt = 0.0 if self.l_day is None else (day - self.l_day).days
        return self.lm, self.lv + self.p.q_league * dt

    def _prior(self, h: str, v: str, day: pd.Timestamp):
        mh, Ph = self._team(h, day)
        mv, Pv = self._team(v, day)
        lm, lv = self._league(day)
        m0 = np.r_[mh, mv, lm]
        S = np.zeros((7, 7))
        S[:2, :2], S[2:4, 2:4] = Ph, Pv
        S[4:, 4:] = np.diag(lv)
        return m0, S

    def predict(self, h: str, v: str, day: pd.Timestamp) -> tuple[float, float]:
        m0, S = self._prior(h, v, day)
        lh = np.exp(_Z_GH @ m0 + 0.5 * _Z_GH @ S @ _Z_GH)
        la = np.exp(_Z_GV @ m0 + 0.5 * _Z_GV @ S @ _Z_GV)
        return float(lh), float(la)

    def update(self, h: str, v: str, day: pd.Timestamp, gh: float, ga: float,
               xh: float, xa: float) -> None:
        p = self.p
        m0, S = self._prior(h, v, day)
        obs = [(_Z_GH, gh, 1.0), (_Z_GV, ga, 1.0)]
        if p.w_x > 0 and np.isfinite(xh) and np.isfinite(xa):
            obs += [(_Z_GH + _Z_OX, xh, p.w_x), (_Z_GV + _Z_OX, xa, p.w_x)]
        Lam = np.linalg.inv(S)
        g = np.zeros(7)
        for z, y, w in obs:
            mu = np.exp(z @ m0)
            g += w * (y - mu) * z
            Lam += w * mu * np.outer(z, z)
        C = np.linalg.inv(Lam)
        m1 = m0 + C @ g
        self.teams[h] = [m1[:2], C[:2, :2], day]
        self.teams[v] = [m1[2:4], C[2:4, 2:4], day]
        self.lm, self.lv, self.l_day = m1[4:], np.diag(C)[4:].copy(), day


def run_filter(df: pd.DataFrame, p: Params, pred_seasons: tuple[int, int],
               season_teams: dict[tuple[str, int], set[str]] | None = None,
               shot_lag_days: int | None = None) -> pd.DataFrame:
    """Filtra liga por liga y predice cada partido de `pred_seasons` en su fecha de decisión.

    `season_teams[(liga, temporada)]`: lista de equipos conocida antes de la temporada. En vivo
    debe pasarse explícita (el archivo de la temporada en curso está incompleto); si falta, se
    deriva de los partidos de `df` (válido en backtest, donde el fixture completo se conoce).

    `shot_lag_days` (H1-tiros-r3, posterior a la prueba final): con un entero L, los tiros de un
    partido del día D entran al estado de la decisión del día C solo si D + L <= C (regla 1 de la
    ficha 006); sus goles siguen entrando con D < C. Los partidos con D < C < D + L se aplican
    solo con goles sobre una copia del filtro (son siempre los últimos antes de C, así que el
    orden cronológico se conserva) y se reaplican completos cuando sus tiros están disponibles.
    Con `None` (por defecto) es exactamente el comportamiento de siempre (sin rezago), el que
    generó `preds_h1_tiros.parquet`.
    """
    if pred_seasons[1] > dev_limit() or df["season"].max() > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    out = []
    for _, L in df.groupby("league", sort=True):
        L = L.sort_values(["date", "match_id"]).reset_index(drop=True)
        first = L[L["season"] == L["season"].min()]
        g0 = np.r_[first["fthg"], first["ftag"]].mean()
        mu0 = np.log(g0)
        hfa0 = np.log(first["fthg"].mean() / first["ftag"].mean())
        f = LeagueFilter(p, mu0, hfa0)
        f.season_teams = {s: set(t["home"]) | set(t["away"]) for s, t in L.groupby("season")}
        if season_teams:
            f.season_teams.update({s: t for (lg, s), t in season_teams.items()
                                   if lg == L["league"].iloc[0]})
        days = L["day"].to_numpy()
        ptr = 0
        cols = [L[c].to_numpy() for c in ("home", "away", "fthg", "ftag", "x_h", "x_a",
                                          "season")]

        lag = None if shot_lag_days is None else np.timedelta64(int(shot_lag_days), "D")
        for dec, rows in L.groupby("decision_utc", sort=True):
            cut = np.datetime64(dec.tz_localize(None).normalize())
            while ptr < len(L) and days[ptr] < cut and (lag is None or days[ptr] + lag <= cut):
                h, v, gh, ga, xh, xa, s = (c[ptr] for c in cols)
                if np.isfinite(gh) and np.isfinite(ga):
                    f.ensure_season(s)
                    f.update(h, v, pd.Timestamp(days[ptr]), gh, ga, xh, xa)
                ptr += 1
            s = rows["season"].iloc[0]
            if not pred_seasons[0] <= s <= pred_seasons[1]:
                continue
            fp = f
            if lag is not None:  # partidos con D < C < D + L: solo goles, sobre una copia
                fp = copy.deepcopy(f)
                j = ptr
                while j < len(L) and days[j] < cut:
                    h, v, gh, ga, _, _, s2 = (c[j] for c in cols)
                    if np.isfinite(gh) and np.isfinite(ga):
                        fp.ensure_season(s2)
                        fp.update(h, v, pd.Timestamp(days[j]), gh, ga, np.nan, np.nan)
                    j += 1
            fp.ensure_season(s)
            for mid, h, v, day in zip(rows["match_id"], rows["home"], rows["away"],
                                      rows["day"], strict=True):
                lh, la = fp.predict(h, v, day)
                out.append((mid, *onextwo(lh, la), lh, la))
    return pd.DataFrame(out, columns=["match_id", "p_h", "p_d", "p_a", "lambda_h", "lambda_a"])


# ---------- ajuste de hiperparámetros (solo 2014/15–2018/19) ----------

_NAMES = ["log_q", "log_q_league", "w_x", "phi", "v_season", "a0", "d0"]


def _to_params(theta: np.ndarray, variant: str) -> Params:
    lq, lql, lwx, lphi, lv, a0, d0 = theta
    return Params(log_q=lq, log_q_league=lql,
                  w_x=float(np.exp(lwx)) if variant != "goles" else 0.0,
                  phi=float(1 / (1 + np.exp(-lphi))), v_season=float(np.exp(lv)),
                  a0=a0, d0=d0)


def fit_logloss(df: pd.DataFrame, p: Params) -> float:
    fit = df[df["season"] <= FIT_SEASONS[1]]
    pr = run_filter(fit, p, FIT_SEASONS).set_index("match_id")
    y = fit.set_index("match_id").loc[pr.index, "y"]
    ok = y.notna()
    pp = pr.loc[ok, ["p_h", "p_d", "p_a"]].to_numpy()
    return float(-np.log(pp[np.arange(ok.sum()), y[ok].astype(int)]).mean())


def fit(variant: str, maxiter: int = 300) -> Params:
    df = prepare(variant, FIT_SEASONS[1])
    theta0 = np.array([np.log(2e-5), np.log(1e-6), np.log(0.5), np.log(0.8 / 0.2),
                       np.log(0.01), -0.2, -0.2])
    hist = []

    def obj(th):
        ll = fit_logloss(df, _to_params(th, variant))
        hist.append(ll)
        if len(hist) % 20 == 0:
            print(f"  eval {len(hist)}: mejor {min(hist):.5f}", flush=True)
        return ll

    res = minimize(obj, theta0, method="Nelder-Mead",
                   options={"maxiter": maxiter, "xatol": 1e-3, "fatol": 1e-6})
    p = _to_params(res.x, variant)
    print(f"{variant}: log-loss de ajuste {res.fun:.5f} en {len(hist)} evaluaciones")
    return p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="*", default=list(VARIANTS))
    ap.add_argument("--maxiter", type=int, default=300)
    args = ap.parse_args()
    for v in args.variants:
        t = time.time()
        p = fit(v, args.maxiter)
        (FEATURES / f"h1_params_{v}.json").write_text(json.dumps(asdict(p), indent=2), "utf-8")
        df = prepare(v, MAX_DEV_SEASON)
        preds = run_filter(df, p, (TRAIN_FIRST, MAX_DEV_SEASON))
        preds.to_parquet(FEATURES / f"preds_h1_{v}.parquet", index=False)
        print(f"h1_{v}: {len(preds)} predicciones en {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
