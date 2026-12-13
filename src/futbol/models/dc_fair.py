"""DC-justo (ficha docs/experimentos/004-dixon-coles-justo.md).

Dixon-Coles propio con decaimiento exp(−ξ·días), ventana de 3 temporadas y encogimiento L2 de
ataque/defensa hacia un prior: (o, o) para recién ascendidos (no jugaron en la liga la temporada
anterior), (0, 0) para el resto. Reajuste en cada (liga, fecha de decisión) con partidos de fecha
anterior al día de la decisión. Hiperparámetros (ξ, λ, o) por grilla en 2014/15–2018/19.

log λ_h = mu + hfa + a_h − d_v     log λ_v = mu + a_v − d_h     + corrección τ(ρ) de Dixon-Coles.
"""

from __future__ import annotations

import argparse
import itertools
import json
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

from futbol.config import FEATURES
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST, dev_limit

WINDOW_DAYS = 3 * 365


def window_days(window: int | None) -> int | None:
    """Ventana en temporadas -> días (365 por temporada); None = sin ventana."""
    return None if window is None else int(window) * 365

FIT_SEASONS = (2014, 2018)
GRID = {"xi": [0.0009, 0.0018, 0.0036], "lam": [0.5, 2.0, 8.0], "o": [0.0, -0.15, -0.30]}
MAXG = 11
_G = np.arange(MAXG)
_GD = np.subtract.outer(_G, _G)


def onextwo(lh: float, la: float, rho: float) -> np.ndarray:
    g = np.outer(poisson.pmf(_G, lh), poisson.pmf(_G, la))
    g[0, 0] *= 1 - lh * la * rho
    g[0, 1] *= 1 + lh * rho
    g[1, 0] *= 1 + la * rho
    g[1, 1] *= 1 - rho
    g = np.clip(g, 0, None)
    p = np.array([g[_GD > 0].sum(), g[_GD == 0].sum(), g[_GD < 0].sum()])
    return p / p.sum()


def _negll(theta, hi, ai, gh, ga, w, n, prior, lam):
    a, d = theta[:n], theta[n:2 * n]
    mu, hfa, rho = theta[2 * n:]
    eh = mu + hfa + a[hi] - d[ai]
    ea = mu + a[ai] - d[hi]
    lh, la = np.exp(eh), np.exp(ea)
    ll = gh * eh - lh + ga * ea - la
    # derivadas de la parte Poisson respecto de eh, ea
    deh, dea = gh - lh, ga - la
    drho = np.zeros_like(lh)
    m00 = (gh == 0) & (ga == 0)
    m01 = (gh == 0) & (ga == 1)
    m10 = (gh == 1) & (ga == 0)
    m11 = (gh == 1) & (ga == 1)
    t = np.ones_like(lh)
    t[m00] = 1 - lh[m00] * la[m00] * rho
    t[m01] = 1 + lh[m01] * rho
    t[m10] = 1 + la[m10] * rho
    t[m11] = 1 - rho
    t = np.clip(t, 1e-10, None)
    ll = ll + np.log(t)
    x = -lh[m00] * la[m00] * rho / t[m00]
    deh[m00] += x
    dea[m00] += x
    drho[m00] = -lh[m00] * la[m00] / t[m00]
    deh[m01] += lh[m01] * rho / t[m01]
    drho[m01] = lh[m01] / t[m01]
    dea[m10] += la[m10] * rho / t[m10]
    drho[m10] = la[m10] / t[m10]
    drho[m11] = -1 / t[m11]
    wdeh, wdea = w * deh, w * dea
    ga_ = np.bincount(hi, wdeh, n) + np.bincount(ai, wdea, n)
    gd_ = -np.bincount(ai, wdeh, n) - np.bincount(hi, wdea, n)
    diff = theta[:2 * n] - prior
    f = -(w * ll).sum() + (lam * diff ** 2).sum()
    grad = np.empty_like(theta)
    grad[:n] = -ga_
    grad[n:2 * n] = -gd_
    grad[:2 * n] += 2 * lam * diff
    grad[2 * n] = -(wdeh.sum() + wdea.sum())
    grad[2 * n + 1] = -wdeh.sum()
    grad[2 * n + 2] = -(w * drho).sum()
    return f, grad


def _negll_x(theta, hi, ai, gh, ga, w, n, prior, lam, xh, xa, ws, wx):
    """Ficha 006: DC + w_x·cuasi-Poisson de tiros con desplazamientos o_h, o_v (últimos 2).

    `ws` = w_t de los partidos con tiros disponibles y 0 en el resto. Los goles son idénticos a
    `_negll`; con w_x = 0 no se usa esta función (anidamiento exacto con DC-005).
    """
    f, g = _negll(theta[:-2], hi, ai, gh, ga, w, n, prior, lam)
    a, d = theta[:n], theta[n:2 * n]
    mu, hfa = theta[2 * n], theta[2 * n + 1]
    oh, ov = theta[-2], theta[-1]
    eh = mu + hfa + a[hi] - d[ai] + oh
    ea = mu + a[ai] - d[hi] + ov
    lh, la = np.exp(eh), np.exp(ea)
    f = f - wx * (ws * (xh * eh - lh + xa * ea - la)).sum()
    sh, sa = wx * ws * (xh - lh), wx * ws * (xa - la)  # derivadas de −f respecto de eh, ea
    grad = np.empty_like(theta)
    grad[:-2] = g
    grad[:n] -= np.bincount(hi, sh, n) + np.bincount(ai, sa, n)
    grad[n:2 * n] += np.bincount(ai, sh, n) + np.bincount(hi, sa, n)
    grad[2 * n] -= sh.sum() + sa.sum()
    grad[2 * n + 1] -= sh.sum()
    grad[-2] = -sh.sum()
    grad[-1] = -sa.sum()
    return f, grad


class FitFailed(RuntimeError):
    """L-BFGS no convergió (ni con el reintento)."""


def fit_dc(tr: pd.DataFrame, teams: list[str], promoted: set[str], cut: pd.Timestamp,
           xi: float, lam: float, o: float, x0: np.ndarray | None = None,
           m: float = 1.0, wx: float = 0.0, shots: tuple | None = None) -> np.ndarray:
    """λ_asc = λ·m para los recién ascendidos (ficha 005); m = 1 es DC-justo (ficha 004).

    Ficha 006: con `wx` > 0 y `shots = (x_h, x_a, usable)` alineados con `tr` y algún partido
    usable, agrega el término de tiros y devuelve θ con 2 componentes más (o_h, o_v). Si no, es
    exactamente el ajuste de antes (2n + 3 componentes).
    """
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    hi = tr["home"].map(idx).to_numpy()
    ai = tr["away"].map(idx).to_numpy()
    days = (cut - tr["day"]).dt.days.to_numpy()
    w = np.exp(-xi * days)
    prior = np.zeros(2 * n)
    lamv = np.full(2 * n, float(lam))
    for t in promoted:
        if t in idx:
            prior[idx[t]] = o
            prior[n + idx[t]] = o
            lamv[idx[t]] = lamv[n + idx[t]] = lam * m
    use_x = wx > 0 and shots is not None and bool(np.any(shots[2]))
    if x0 is None:
        x0 = np.r_[prior, np.log(1.35), 0.25, -0.05]
        if use_x:
            x0 = np.r_[x0, 0.0, 0.0]
    gh, ga = tr["fthg"].to_numpy(float), tr["ftag"].to_numpy(float)
    bounds = [(None, None)] * (2 * n + 2) + [(-0.3, 0.3)]
    if use_x:
        usable = np.asarray(shots[2], bool)
        xh = np.where(usable, np.asarray(shots[0], float), 0.0)
        xa = np.where(usable, np.asarray(shots[1], float), 0.0)
        res = minimize(_negll_x, x0, jac=True, method="L-BFGS-B",
                       args=(hi, ai, gh, ga, w, n, prior, lamv, xh, xa, w * usable, wx),
                       bounds=bounds + [(None, None)] * 2)
    else:
        res = minimize(_negll, x0, jac=True, method="L-BFGS-B",
                       args=(hi, ai, gh, ga, w, n, prior, lamv), bounds=bounds)
    if not res.success:  # auditoría 004, hallazgo 3: nunca devolver un ajuste fallido
        raise FitFailed(f"Dixon-Coles no convergió en {cut.date()}: {res.message}")
    return res.x


def predict(base: pd.DataFrame, seasons: tuple[int, int], xi: float, lam: float,
            o: float, leagues: list[str] | None = None,
            season_teams: dict[tuple[str, int], set[str]] | None = None,
            window_days: int | None = WINDOW_DAYS, m: float = 1.0,
            on_fail: str = "raise", wx: float = 0.0, shot_lag_days: int = 3) -> pd.DataFrame:
    """`season_teams[(liga, temporada)]`: fixture conocido antes de la temporada (obligatorio en
    vivo, donde el archivo de la temporada en curso está incompleto).

    Ficha 005: `window_days=None` usa toda la historia; `m` multiplica λ de los ascendidos. Si un
    ajuste no converge se reintenta una vez desde el último ajuste convergido de la liga; si vuelve
    a fallar, `on_fail="raise"` lanza `FitFailed` (grilla) y `on_fail="fallback"` predice con ese
    último ajuste convergido (equipos nuevos en su prior) y marca `fallback=True`.

    Ficha 006: con `wx` > 0, `base` debe traer `x_h`, `x_a`. Los tiros de un partido del día D
    entran al ajuste de la decisión del día C solo si D + `shot_lag_days` ≤ C (regla 1) y no son
    NaN; los goles siguen la regla de siempre (D < C).
    """
    if wx > 0 and not {"x_h", "x_a"} <= set(base.columns):
        raise ValueError("wx > 0 requiere las columnas x_h, x_a")
    if seasons[1] > dev_limit() or base["season"].max() > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    out = []
    for lg, L in base.groupby("league", sort=True):
        if leagues and lg not in leagues:
            continue
        L = L.copy()
        L["day"] = pd.to_datetime(L["date"]).dt.normalize()
        st = {s: sorted(set(t["home"]) | set(t["away"])) for s, t in L.groupby("season")}
        if season_teams:
            st.update({s: sorted(t) for (lg2, s), t in season_teams.items() if lg2 == lg})
        target = L[L["season"].between(*seasons)]
        played = L[L["fthg"].notna() & L["ftag"].notna()]
        last: tuple[dict[str, tuple[float, float]], np.ndarray, np.ndarray] | None = None
        for dec, rows in target.groupby("decision_utc", sort=True):
            cut = dec.tz_localize(None).normalize()
            s = rows["season"].iloc[0]
            win = played["day"] < cut
            if window_days is not None:
                win &= played["day"] >= cut - pd.Timedelta(days=window_days)
            tr = played[win]
            cur = set(st[s])
            promoted = cur - set(st.get(s - 1, cur))
            teams = sorted(cur | set(tr["home"]) | set(tr["away"]))
            n = len(teams)
            shots = None
            if wx > 0:
                usable = ((tr["day"] + pd.Timedelta(days=shot_lag_days) <= cut)
                          & tr["x_h"].notna() & tr["x_a"].notna()).to_numpy()
                shots = (tr["x_h"].to_numpy(float), tr["x_a"].to_numpy(float), usable)
            use_x = shots is not None and bool(shots[2].any())
            fb = False
            try:
                th = fit_dc(tr, teams, promoted, cut, xi, lam, o, m=m, wx=wx, shots=shots)
            except FitFailed:
                if last is None:
                    raise
                ad, glob, ox = last
                x0 = np.r_[[ad.get(t, (o, o) if t in promoted else (0.0, 0.0))[0] for t in teams],
                           [ad.get(t, (o, o) if t in promoted else (0.0, 0.0))[1] for t in teams],
                           glob]
                if use_x:
                    x0 = np.r_[x0, ox]
                try:
                    th = fit_dc(tr, teams, promoted, cut, xi, lam, o, x0=x0, m=m, wx=wx,
                                shots=shots)
                except FitFailed:
                    if on_fail != "fallback":
                        raise
                    th, fb = x0, True
            if not fb:
                ox = th[2 * n + 3:].copy() if use_x else np.zeros(2)
                last = ({t: (th[i], th[n + i]) for i, t in enumerate(teams)},
                        th[2 * n:2 * n + 3].copy(), ox)
            idx = {t: i for i, t in enumerate(teams)}
            a, d = th[:n], th[n:2 * n]
            mu, hfa, rho = th[2 * n:2 * n + 3]
            for mid, h, v in zip(rows["match_id"], rows["home"], rows["away"], strict=True):
                lh = np.exp(mu + hfa + a[idx[h]] - d[idx[v]])
                la = np.exp(mu + a[idx[v]] - d[idx[h]])
                out.append((mid, *onextwo(lh, la, rho), lh, la, fb))
    return pd.DataFrame(out, columns=["match_id", "p_h", "p_d", "p_a", "lambda_h", "lambda_a",
                                      "fallback"])


def load_base(max_season: int) -> pd.DataFrame:
    if max_season > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    b = pd.read_parquet(FEATURES / "base.parquet",
                        columns=["match_id", "league", "season", "date", "decision_utc", "home",
                                 "away", "fthg", "ftag", "y"])
    return b[b["season"] <= max_season].copy()


def _fit_score(args) -> tuple[tuple, float, int]:
    xi, lam, o, league = args
    b = load_base(FIT_SEASONS[1])
    pr = predict(b, FIT_SEASONS, xi, lam, o, [league]).set_index("match_id")
    y = b.set_index("match_id").loc[pr.index, "y"].astype(int).to_numpy()
    p = pr[["p_h", "p_d", "p_a"]].to_numpy()
    return (xi, lam, o, league), float(-np.log(p[np.arange(len(y)), y]).sum()), len(y)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    t0 = time.time()
    leagues = sorted(load_base(FIT_SEASONS[1])["league"].unique())
    combos = list(itertools.product(GRID["xi"], GRID["lam"], GRID["o"]))
    jobs = [(*c, lg) for c in combos for lg in leagues]
    tot: dict[tuple, list[float]] = {c: [0.0, 0] for c in combos}
    with ProcessPoolExecutor(args.workers) as ex:
        for (xi, lam, o, _), s, n in ex.map(_fit_score, jobs):
            tot[(xi, lam, o)][0] += s
            tot[(xi, lam, o)][1] += n
    grid = pd.DataFrame([{"xi": c[0], "lam": c[1], "o": c[2], "logloss_ajuste": v[0] / v[1]}
                         for c, v in tot.items()]).sort_values("logloss_ajuste")
    print(grid.to_string(index=False))
    best = grid.iloc[0]
    params = {k: float(best[k]) for k in ("xi", "lam", "o")}
    params["logloss_ajuste"] = float(best["logloss_ajuste"])
    grid.to_csv(FEATURES / "dc_fair_grid.csv", index=False)
    (FEATURES / "dc_fair_params.json").write_text(json.dumps(params, indent=2), "utf-8")
    with ProcessPoolExecutor(min(args.workers, len(leagues))) as ex:
        parts = list(ex.map(_predict_league, [(lg, params) for lg in leagues]))
    preds = pd.concat(parts, ignore_index=True)
    preds.to_parquet(FEATURES / "preds_dc_justo.parquet", index=False)
    print(f"dc_justo: {params} · {len(preds)} predicciones en {time.time() - t0:.0f} s")


def _predict_league(args) -> pd.DataFrame:
    lg, params = args
    b = load_base(MAX_DEV_SEASON)
    return predict(b, (TRAIN_FIRST, MAX_DEV_SEASON), params["xi"], params["lam"], params["o"],
                   [lg])


if __name__ == "__main__":
    main()


# --- Vivo (fase A7) ---------------------------------------------------------------------------
# Ruta separada del backtest: `predict` y `load_base` siguen negándose a tocar temporadas
# > MAX_DEV_SEASON. `predict_live` solo predice partidos FUTUROS de temporadas posteriores a la
# prueba final y nunca devuelve ni evalúa nada de 2024/25–2025/26 (esas temporadas solo entran
# como historia de ajuste, igual que cualquier partido jugado antes del día de la decisión).
LIVE_FIRST_SEASON = 2026  # 2026/27: primera temporada del registro en vivo
LIVE_MAX_LAG = pd.Timedelta(days=1)


def predict_live(history: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp,
                 xi: float, lam: float, o: float, window_days: int | None = None,
                 m: float = 1.0) -> pd.DataFrame:
    """Predice `fixtures` (match_id, league, season, home, away) en el instante `decision`.

    Misma regla que el backtest: ajuste por liga con partidos jugados de día < día de la decisión
    (`fit_dc`, mismo prior de ascendidos y misma lista de equipos). Guardas:
      - `decision` ≥ ahora − 1 día (no sirve para reconstruir el pasado);
      - todos los partidos a predecir son de temporada ≥ LIVE_FIRST_SEASON.
    Si un ajuste no converge, lanza `FitFailed` (el workflow queda en rojo).
    """
    decision = pd.Timestamp(decision)
    if decision.tzinfo is None:
        raise ValueError("decision debe venir en UTC con zona horaria")
    now = pd.Timestamp.now(tz="UTC")
    if decision < now - LIVE_MAX_LAG:
        raise ValueError(f"predict_live solo acepta decisiones desde {now - LIVE_MAX_LAG:%F %R} "
                         f"UTC (recibí {decision}); el pasado se evalúa con el backtest")
    if len(fixtures) and int(fixtures["season"].min()) < LIVE_FIRST_SEASON:
        raise ValueError("predict_live no predice temporadas anteriores a 2026/27 "
                         "(la prueba final solo se evalúa con /prueba-final)")
    cut = decision.tz_convert("UTC").tz_localize(None).normalize()
    h = history.copy()
    h["day"] = pd.to_datetime(h["date"]).dt.normalize()
    played = h[h["fthg"].notna() & h["ftag"].notna() & (h["day"] < cut)]
    out = []
    for lg, F in fixtures.groupby("league", sort=True):
        L = played[played["league"] == lg]
        if window_days is not None:
            L = L[L["day"] >= cut - pd.Timedelta(days=window_days)]
        tr = L[["home", "away", "fthg", "ftag", "day"]].copy()
        tr["fthg"] = tr["fthg"].astype(float)
        tr["ftag"] = tr["ftag"].astype(float)
        s = int(F["season"].iloc[0])
        hl = h[h["league"] == lg]
        cur = set(F["home"]) | set(F["away"])
        cur |= set(hl.loc[hl["season"] == s, "home"]) | set(hl.loc[hl["season"] == s, "away"])
        prev = set(hl.loc[hl["season"] == s - 1, "home"]) | set(hl.loc[hl["season"] == s - 1,
                                                                       "away"])
        promoted = cur - (prev or cur)
        teams = sorted(cur | set(tr["home"]) | set(tr["away"]))
        n = len(teams)
        th = fit_dc(tr, teams, promoted, cut, xi, lam, o, m=m)
        idx = {t: i for i, t in enumerate(teams)}
        a, d = th[:n], th[n:2 * n]
        mu, hfa, rho = th[2 * n:2 * n + 3]
        for mid, hm, aw in zip(F["match_id"], F["home"], F["away"], strict=True):
            lh = float(np.exp(mu + hfa + a[idx[hm]] - d[idx[aw]]))
            la = float(np.exp(mu + a[idx[aw]] - d[idx[hm]]))
            out.append((mid, *onextwo(lh, la, rho), lh, la, len(tr)))
    return pd.DataFrame(out, columns=["match_id", "p_h", "p_d", "p_a", "lambda_h", "lambda_a",
                                      "n_train"])
