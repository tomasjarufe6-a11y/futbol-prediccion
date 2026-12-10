"""H4: goles esperados implícitos desde hándicap asiático + over/under 2,5 → 1X2 "limpio".

Convención de Football-Data: la línea `AHh` es el hándicap del local (−0,75 = el local da 0,75).
Una apuesta al local con línea L gana si gd + L > 0, empata (devolución) si = 0, pierde si < 0.
Líneas de cuarto (±0,25, ±0,75…) se dividen en dos medias apuestas: L−0,25 y L+0,25.

Cuota justa del local con distribución P(gd): EV = 0 ⇔ o* = 1 + P_pierde / P_gana, donde
P_gana y P_pierde promedian las dos mitades. Por eso q = 1/o* = P_gana / (P_gana + P_pierde).
El mercado (dos vías) se des-margina con el método multiplicativo y se busca (λ_h, λ_a) que
iguala q_AH y P(over 2,5).
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import poisson

MAXG = 12


def score_grid(lh: float, la: float, rho: float = 0.0) -> np.ndarray:
    g = np.outer(poisson.pmf(np.arange(MAXG), lh), poisson.pmf(np.arange(MAXG), la))
    if rho:
        g[0, 0] *= 1 - lh * la * rho
        g[0, 1] *= 1 + lh * rho
        g[1, 0] *= 1 + la * rho
        g[1, 1] *= 1 - rho
        g = np.clip(g, 0, None)
    return g / g.sum()


_GD = np.subtract.outer(np.arange(MAXG), np.arange(MAXG))
_TOT = np.add.outer(np.arange(MAXG), np.arange(MAXG))


def split_line(line: float) -> tuple[float, float]:
    if abs((line * 4) % 2 - 1) < 1e-9:  # cuarto de gol
        return line - 0.25, line + 0.25
    return line, line


def ah_home_q(grid: np.ndarray, line: float) -> float:
    pw = pl = 0.0
    for half in split_line(line):
        r = _GD + half
        pw += 0.5 * grid[r > 1e-9].sum()
        pl += 0.5 * grid[r < -1e-9].sum()
    return pw / (pw + pl)


def onextwo(grid: np.ndarray) -> np.ndarray:
    return np.array([grid[_GD > 0].sum(), grid[_GD == 0].sum(), grid[_GD < 0].sum()])


def two_way_fair(o1: float, o2: float) -> float:
    """Probabilidad justa de la vía 1 (multiplicativo)."""
    a, b = 1 / o1, 1 / o2
    return a / (a + b)


def solve_lambdas(line: float, q_home: float, p_over: float, rho: float = 0.0,
                  x0=(1.5, 1.1)) -> tuple[float, float, float]:
    def resid(x):
        lh, la = np.exp(x)
        g = score_grid(lh, la, rho)
        return [ah_home_q(g, line) - q_home, g[_TOT > 2.5].sum() - p_over]

    sol = least_squares(resid, np.log(x0), bounds=(np.log(0.05), np.log(6.0)), xtol=1e-10,
                        ftol=1e-10)
    lh, la = np.exp(sol.x)
    return lh, la, float(np.abs(sol.fun).max())


def implied_1x2(line, oh, oa, oover, ounder, rho: float = 0.0) -> tuple[np.ndarray, float,
                                                                         float, float]:
    """Devuelve (p_1x2, λ_h, λ_a, error_ajuste). NaN si faltan datos."""
    vals = np.array([line, oh, oa, oover, ounder], dtype=float)
    if not np.isfinite(vals).all() or (vals[1:] <= 1).any():
        return np.full(3, np.nan), np.nan, np.nan, np.nan
    q = two_way_fair(oh, oa)
    po = two_way_fair(oover, ounder)
    lh, la, err = solve_lambdas(line, q, po, rho)
    return onextwo(score_grid(lh, la, rho)), lh, la, err
