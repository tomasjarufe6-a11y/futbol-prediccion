"""Datos del Explorador de equipos (PLAN, sección 2, página 5): `python -m futbol.export.teams`.

Escribe en `web/public/data/teams/` (contrato en `web/public/data/teams/SCHEMA.md`):
  - index.json    lista de equipos con su último ataque/defensa y su puesto actual en la liga;
  - {slug}.json   por equipo: serie de ataque a, defensa d y fuerza neta con su DE aproximada en
                  cada fecha de decisión 2014/15–2025/26, y agregados propios por temporada.

Modelo: DC-005, el baseline congelado (ficha 005; `reports/dc005_params.json`). En cada (liga,
fecha de decisión) reajusto con `dc_fair.fit_dc` exactamente como `dc_fair.predict` (mismos
partidos de día < día de decisión, misma lista de equipos, mismo prior de ascendidos y el mismo
reintento/respaldo si L-BFGS no converge). `dc_fair.py` no se toca: el bucle se reimplementa aquí
para guardar θ en vez de probabilidades. Varias decisiones del mismo día comparten ajuste (el corte
es el día), así que hay un punto por (liga, día).

Prueba final: 2024/25 y 2025/26 ya se miraron (ficha 008). Para exportar esos parámetros abro
`walkforward.final_test_open` SOLO dentro de `_export_league` (cada proceso de la pool lo abre para
su liga y lo cierra al terminar); el bucle de ajuste respeta `walkforward.dev_limit()` y se niega a
pasar de esa temporada. Nada de 2026/27 (ficha 012): la base se corta en 2025/26 antes de todo.

Signos: log λ_local = μ + hfa + a_local − d_visita. a alto = marca más; d alto = recibe MENOS
(d es fortaleza defensiva). Por eso a − d no mide fuerza: la fuerza neta es a + d. Publico
`net_i = (a_i + d_i) − media_j(a_j + d_j)` sobre los equipos de la liga en esa temporada:
log(goles a favor / goles en contra) esperados ante un rival medio en campo neutro, centrado en la
liga. El puesto (`rank`) se ordena por `net`.

Incertidumbre (DE): aproximación de Laplace, Cov ≈ H⁻¹ con H la Hessiana del objetivo penalizado
en θ = (a, d, μ, hfa), ρ fijo en su estimación y sin la corrección τ de Dixon-Coles:
H = Σ_t w_t [λ_h,t x_h,t x_h,tᵀ + λ_v,t x_v,t x_v,tᵀ] + diag(2·λ_i) (x = diseño de log λ, λ_i la
penalización L2, λ·m en ascendidos; con enlace log la Hessiana Poisson no depende de los goles).
Matriz completa, no solo la diagonal.
  - DE(a), DE(d): del bloque (a, d) de H invertido (condicionales a μ, hfa). Aún incluyen el
    desplazamiento común (a + c, d + c), que no cambia ningún λ y solo lo fija el prior.
  - DE(net): sqrt(vᵀ H⁻¹ v) con v el contraste de `net`; es invariante a los dos desplazamientos
    no identificados (nivel común y a ↔ μ), así que es la banda informativa para el gráfico.

Agregados por equipo y temporada: partidos, puntos, goles y tiros al arco a favor/en contra por
partido, y tiros ponderados por partido (c1·al arco + c2·fuera, coeficientes congelados de la ficha
006; proxy de xG porque no hay xG en la base). Nunca exporta filas crudas de Football-Data.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from futbol.config import FEATURES, INTERIM, REPORTS, ROOT, TOP5, season_label
from futbol.models import walkforward as W
from futbol.models.dc_fair import FitFailed, fit_dc

OUT = ROOT / "web" / "public" / "data" / "teams"
FIRST_SEASON = 2014  # 2014/15
LAST_SEASON = 2025  # 2025/26; 2026/27 no se mira (ficha 012)
CONFIRM = "abro la prueba final una sola vez"
DC005 = REPORTS / "dc005_params.json"
DC006 = REPORTS / "dc006_params.json"
NDEC = 4
BASE_COLS = ["match_id", "league", "season", "date", "decision_utc", "home", "away", "fthg",
             "ftag"]


def params() -> dict:
    p = json.loads(DC005.read_text("utf-8"))
    return {k: p[k] for k in ("xi", "window", "lam", "m", "o")}


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_base(max_season: int = LAST_SEASON) -> pd.DataFrame:
    """Base de partidos (solo columnas propias del ajuste) hasta `max_season` ≤ 2025/26."""
    if max_season > LAST_SEASON or max_season > W.dev_limit():
        raise ValueError("Temporada fuera de lo permitido (prueba final cerrada o 2026/27)")
    b = pd.read_parquet(FEATURES / "base.parquet", columns=BASE_COLS)
    return b[b["season"] <= max_season].copy()


def laplace_sd(tr: pd.DataFrame, teams: list[str], promoted: set[str], cut: pd.Timestamp,
               theta: np.ndarray, xi: float, lam: float, m: float,
               cur: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """(net, DE) para los equipos `cur` (en ese orden): net shape (k,), DE shape (k, 3) con
    columnas DE(a), DE(d), DE(net). Ver docstring del módulo."""
    n = len(teams)
    idx = {t: i for i, t in enumerate(teams)}
    hi = tr["home"].map(idx).to_numpy()
    ai = tr["away"].map(idx).to_numpy()
    w = np.exp(-xi * (cut - tr["day"]).dt.days.to_numpy())
    a, d = theta[:n], theta[n:2 * n]
    mu, hfa = theta[2 * n], theta[2 * n + 1]
    lh = np.exp(mu + hfa + a[hi] - d[ai])
    la = np.exp(mu + a[ai] - d[hi])
    p = 2 * n + 2
    h = np.zeros(p * p)
    one = np.ones(len(tr), int)
    # x_h: +1 en a_local, −1 en d_visita, +1 en μ y hfa; x_v: +1 en a_visita, −1 en d_local, +1 μ
    for u, cols in ((w * lh, [(hi, 1.0), (n + ai, -1.0), (2 * n * one, 1.0),
                              ((2 * n + 1) * one, 1.0)]),
                    (w * la, [(ai, 1.0), (n + hi, -1.0), (2 * n * one, 1.0)])):
        for ci_, si in cols:
            for cj, sj in cols:
                h += np.bincount(ci_ * p + cj, u * (si * sj), p * p)
    h = h.reshape(p, p)
    lamv = np.full(2 * n, 2.0 * lam)
    for t in promoted:
        if t in idx:
            lamv[idx[t]] = lamv[n + idx[t]] = 2.0 * lam * m
    h[np.arange(2 * n), np.arange(2 * n)] += lamv
    ci = np.array([idx[t] for t in cur])
    cb = np.diag(np.linalg.inv(h[:2 * n, :2 * n]))  # bloque (a, d): μ, hfa fijos
    k = len(ci)
    v = np.zeros((k, p))
    v[:, ci] = v[:, n + ci] = -1.0 / k
    v[np.arange(k), ci] += 1.0
    v[np.arange(k), n + ci] += 1.0
    var_net = np.einsum("ij,ij->i", v @ np.linalg.inv(h), v)
    s = a[ci] + d[ci]
    return s - s.mean(), np.sqrt(np.c_[cb[ci], cb[n + ci], np.clip(var_net, 0, None)])


def fit_league(base: pd.DataFrame, league: str, seasons: tuple[int, int], p: dict,
               limit: int | None = None) -> tuple[pd.DataFrame, list[tuple]]:
    """Bucle de `dc_fair.predict` para una liga, guardando θ y la DE.

    Devuelve (puntos, ajustes): puntos = una fila por (día de decisión, equipo de la temporada);
    ajustes = [(decision_utc, temporada, equipos, θ, respaldo)] por decisión (para los tests).
    `limit` corta tras ese número de días de decisión (solo tests).
    """
    if seasons[1] > W.dev_limit() or seasons[1] > LAST_SEASON or base["season"].max() > max(
            W.dev_limit(), seasons[1]):
        raise ValueError("La prueba final solo se abre con walkforward.final_test_open")
    xi, lam, o, m = p["xi"], p["lam"], p["o"], p["m"]
    window_days = None if p["window"] is None else int(p["window"]) * 365
    L = base[base["league"] == league].copy()
    L["day"] = pd.to_datetime(L["date"]).dt.normalize()
    st = {s: sorted(set(t["home"]) | set(t["away"])) for s, t in L.groupby("season")}
    target = L[L["season"].between(*seasons)]
    played = L[L["fthg"].notna() & L["ftag"].notna()]
    last = None
    cache: dict[tuple, tuple] = {}
    rows, fits = [], []
    for dec, r in target.groupby("decision_utc", sort=True):
        cut = dec.tz_localize(None).normalize()
        s = int(r["season"].iloc[0])
        key = (cut, s)
        if key in cache:
            fits.append((dec, s, *cache[key]))
            continue
        if limit is not None and len(cache) >= limit:
            break
        win = played["day"] < cut
        if window_days is not None:
            win &= played["day"] >= cut - pd.Timedelta(days=window_days)
        tr = played[win]
        cur = set(st[s])
        promoted = cur - set(st.get(s - 1, cur))
        teams = sorted(cur | set(tr["home"]) | set(tr["away"]))
        n = len(teams)
        fb = False
        try:
            th = fit_dc(tr, teams, promoted, cut, xi, lam, o, m=m)
        except FitFailed:
            if last is None:
                raise
            ad, glob = last
            prior = {t: (o, o) if t in promoted else (0.0, 0.0) for t in teams}
            x0 = np.r_[[ad.get(t, prior[t])[0] for t in teams],
                       [ad.get(t, prior[t])[1] for t in teams], glob]
            try:
                th = fit_dc(tr, teams, promoted, cut, xi, lam, o, x0=x0, m=m)
            except FitFailed:
                th, fb = x0, True
        if not fb:
            last = ({t: (th[i], th[n + i]) for i, t in enumerate(teams)},
                    th[2 * n:2 * n + 3].copy())
        cache[key] = (teams, th, fb)
        fits.append((dec, s, teams, th, fb))
        cl = sorted(cur)
        net, sd = laplace_sd(tr, teams, promoted, cut, th, xi, lam, m, cl)
        for j, t in enumerate(cl):
            i = teams.index(t)
            rows.append((league, s, cut, t, th[i], th[n + i], net[j], *sd[j], fb))
    pts = pd.DataFrame(rows, columns=["league", "season", "date", "team", "a", "d", "net",
                                      "sd_a", "sd_d", "sd_net", "fallback"])
    return pts, fits


def _export_league(league: str) -> pd.DataFrame:
    """Proceso de la pool: abre la prueba final SOLO aquí (ya mirada; solo exporta parámetros)."""
    with W.final_test_open(CONFIRM):
        base = load_base(LAST_SEASON)
        pts, _ = fit_league(base, league, (FIRST_SEASON, LAST_SEASON), params())
    return pts


def season_aggregates(base: pd.DataFrame) -> pd.DataFrame:
    """Agregados propios por (liga, temporada, equipo): nunca filas de partidos."""
    b = base[base["season"].between(FIRST_SEASON, LAST_SEASON)
             & base["fthg"].notna() & base["ftag"].notna()].copy()
    m = pd.read_parquet(INTERIM / "matches.parquet",
                        columns=["match_id", "hs", "as_", "hst", "ast"]).set_index("match_id")
    m = m.reindex(b["match_id"])
    p6 = json.loads(DC006.read_text("utf-8"))
    c1, c2 = p6["c1"], p6["c2"]
    hst, ast = m["hst"].to_numpy(float), m["ast"].to_numpy(float)
    hs, as_ = m["hs"].to_numpy(float), m["as_"].to_numpy(float)
    xh = c1 * hst + c2 * np.clip(hs - hst, 0, None)
    xa = c1 * ast + c2 * np.clip(as_ - ast, 0, None)
    gh, ga = b["fthg"].to_numpy(float), b["ftag"].to_numpy(float)
    ph = np.where(gh > ga, 3, np.where(gh == ga, 1, 0))
    pa = np.where(ga > gh, 3, np.where(gh == ga, 1, 0))
    side = []
    for team, gf, gc, sf, sc, xf, xc, pts in (
            (b["home"], gh, ga, hst, ast, xh, xa, ph), (b["away"], ga, gh, ast, hst, xa, xh, pa)):
        side.append(pd.DataFrame({"league": b["league"].to_numpy(), "season": b["season"]
                                  .to_numpy(), "team": team.to_numpy(), "gf": gf, "ga": gc,
                                  "sotf": sf, "sota": sc, "xsf": xf, "xsa": xc, "pts": pts}))
    t = pd.concat(side, ignore_index=True)
    g = t.groupby(["league", "season", "team"])
    out = g.agg(played=("gf", "size"), points=("pts", "sum"), gf=("gf", "mean"),
                ga=("ga", "mean"), sotf=("sotf", "mean"), sota=("sota", "mean"),
                xsf=("xsf", "mean"), xsa=("xsa", "mean"),
                shots_n=("sotf", "count")).reset_index()
    return out


def _r(x) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), NDEC)


def _rl(v) -> list:
    return [_r(x) for x in v]


def build(pts: pd.DataFrame, agg: pd.DataFrame, p: dict) -> tuple[dict, dict[str, dict]]:
    if pts["season"].max() > LAST_SEASON or agg["season"].max() > LAST_SEASON:
        raise ValueError("Nada de 2026/27 en la exportación")
    gen = datetime.now(UTC).isoformat(timespec="seconds")
    pts = pts.sort_values(["team", "date"])
    lastday = pts[pts["season"] == LAST_SEASON].groupby("league")["date"].max()
    cur = pts[pts["date"].eq(pts["league"].map(lastday))].copy()
    cur["rank"] = cur.groupby("league")["net"].rank(ascending=False, method="min").astype(int)
    rank = cur.set_index("team")["rank"].to_dict()
    slugs: dict[str, str] = {}
    files, teams = {}, []
    for team, T in pts.groupby("team", sort=True):
        slug = slugify(team)
        if slug in slugs.values():
            raise ValueError(f"slug repetido: {slug}")
        slugs[team] = slug
        A = agg[agg["team"] == team].sort_values("season")
        leagues = sorted(T["league"].unique())
        seasons = sorted(int(s) for s in T["season"].unique())
        lt = T.iloc[-1]
        files[slug] = {
            "id": slug, "name": team, "generated_utc": gen, "model": "DC-005",
            "leagues": leagues, "seasons": seasons,
            "series": {
                "date": [d.strftime("%Y-%m-%d") for d in T["date"]],
                "season": [int(s) for s in T["season"]],
                "league": [str(x) for x in T["league"]] if len(leagues) > 1 else None,
                "a": _rl(T["a"]), "d": _rl(T["d"]), "net": _rl(T["net"]),
                "sd_a": _rl(T["sd_a"]), "sd_d": _rl(T["sd_d"]), "sd_net": _rl(T["sd_net"]),
                "fallback": [i for i, f in enumerate(T["fallback"]) if f],
            },
            "by_season": {
                "season": [int(s) for s in A["season"]],
                "label": [season_label(int(s)) for s in A["season"]],
                "league": [str(x) for x in A["league"]],
                "played": [int(x) for x in A["played"]],
                "points": [int(x) for x in A["points"]],
                "gf_pg": _rl(A["gf"]), "ga_pg": _rl(A["ga"]),
                "sot_for_pg": _rl(A["sotf"]), "sot_against_pg": _rl(A["sota"]),
                "xs_for_pg": _rl(A["xsf"]), "xs_against_pg": _rl(A["xsa"]),
            },
        }
        teams.append({"id": slug, "name": team, "leagues": leagues, "seasons": seasons,
                      "last_date": lt["date"].strftime("%Y-%m-%d"), "last_season":
                          int(lt["season"]), "last_league": str(lt["league"]),
                      "a": _r(lt["a"]), "d": _r(lt["d"]), "net": _r(lt["net"]),
                      "rank": rank.get(team) if int(lt["season"]) == LAST_SEASON else None})
    index = {"generated_utc": gen, "model": {"name": "DC-005", "params": p,
                                             "ficha": "005"},
             "seasons": [FIRST_SEASON, LAST_SEASON],
             "leagues": {k: TOP5[k] for k in sorted(TOP5)},
             "current": {lg: d.strftime("%Y-%m-%d") for lg, d in lastday.items()},
             "n_points": int(len(pts)), "n_fallback": int(pts["fallback"].sum()),
             "teams": teams}
    return index, files


def write(index: dict, files: dict[str, dict], out: Path = OUT) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.json"):
        f.unlink()
    total = 0
    for name, obj in [("index", index), *files.items()]:
        txt = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        (out / f"{name}.json").write_text(txt, "utf-8")
        total += len(txt.encode("utf-8"))
    return total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    leagues = sorted(TOP5)
    with ProcessPoolExecutor(min(a.workers, len(leagues))) as ex:
        pts = pd.concat(ex.map(_export_league, leagues), ignore_index=True)
    t1 = time.time()
    agg = season_aggregates(_final_base())
    index, files = build(pts, agg, params())
    size = write(index, files)
    print(f"teams: {len(files)} equipos, {len(pts)} puntos ({int(pts['fallback'].sum())} de "
          f"respaldo); ajustes {t1 - t0:.0f} s, total {time.time() - t0:.0f} s; "
          f"{size / 1e6:.2f} MB en {OUT}")


def _final_base() -> pd.DataFrame:
    with W.final_test_open(CONFIRM):
        return load_base(LAST_SEASON)


if __name__ == "__main__":
    main()
