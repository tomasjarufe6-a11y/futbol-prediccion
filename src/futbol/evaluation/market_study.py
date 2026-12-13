"""Fase A3 — estudio de eficiencia del mercado (fichas 001 y 002).

Período: 2012/13–2023/24 (la prueba final 2024/25–2025/26 NO se usa aquí).
Salida: reports/a3_mercado.md + CSV de apoyo.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

from futbol.config import FEATURES, INTERIM, REPORTS
from futbol.evaluation.metrics import ece, logloss_rows
from futbol.features.ah_implied import implied_1x2
from futbol.models.walkforward import MAX_DEV_SEASON, VALID

FIRST, LAST = 2012, MAX_DEV_SEASON
AH_FIRST = 2019  # cierre promedio y Bet365 desde 2019/20 (disponibilidad de datos)
BUCKETS = [1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 1000.0]
SEED = 0


def load() -> pd.DataFrame:
    m = pd.read_parquet(INTERIM / "matches.parquet")
    k = pd.read_parquet(INTERIM / "market.parquet").drop(
        columns=["league", "season", "date", "kickoff_utc", "home", "away", "fthg", "ftag",
                 "ftr"])
    df = m.merge(k, on="match_id")
    df = df[df["season"].between(FIRST, LAST) & df["played"]].copy()
    df["y"] = df["ftr"].map({"H": 0, "D": 1, "A": 2}).astype(int)
    df["block"] = df["decision_utc"].dt.strftime("%Y-%m-%d")
    return df.reset_index(drop=True)


def boot_mean(values: np.ndarray, blocks: np.ndarray, n: int = 2000, seed: int = SEED):
    """Media y IC 95 % con bootstrap de bloques; también p-valor bilateral (aprox. normal)."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(blocks, return_inverse=True)
    s, c = np.bincount(inv, values), np.bincount(inv)
    d = rng.integers(0, len(uniq), (n, len(uniq)))
    b = s[d].sum(1) / c[d].sum(1)
    mean = values.mean()
    se = b.std(ddof=1)
    p = 2 * (1 - norm.cdf(abs(mean) / se)) if se > 0 else np.nan
    lo, hi = np.percentile(b, [2.5, 97.5])
    return mean, lo, hi, p


def P(df, book, phase, method="shin"):
    return df[[f"p_{book}_{phase}_{method}_{s}" for s in "hda"]].to_numpy()


def odds_mat(df, book, phase):
    return df[[f"odds_{book}_{phase}_{s}" for s in "hda"]].to_numpy()


# ---------- 001-c: métodos para quitar el margen ----------
def methods_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for book, phase, f in [("ps", "close", FIRST), ("ps", "pre", FIRST), ("avg", "pre", FIRST),
                           ("b365", "pre", FIRST), ("avg", "close", AH_FIRST),
                           ("b365", "close", AH_FIRST)]:
        sub = df[df["season"] >= f]
        for m in ("multiplicative", "power", "shin"):
            p = P(sub, book, phase, m)
            ok = np.isfinite(p).all(1)
            y = sub["y"].to_numpy()[ok]
            rows.append({"casa": book, "momento": phase, "desde": f, "metodo": m,
                         "n": int(ok.sum()), "log_loss": logloss_rows(p[ok], y).mean(),
                         "ece": ece(p[ok], y)})
    return pd.DataFrame(rows)


# ---------- 001-a: sesgo favorito-longshot ----------
def flb_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for book, phase, f in [("ps", "close", FIRST), ("ps", "pre", FIRST), ("avg", "pre", FIRST),
                           ("b365", "pre", FIRST), ("avg", "close", AH_FIRST),
                           ("b365", "close", AH_FIRST)]:
        sub = df[df["season"] >= f]
        o = odds_mat(sub, book, phase)
        ok = np.isfinite(o).all(1)
        o, y, blk = o[ok], sub["y"].to_numpy()[ok], sub["block"].to_numpy()[ok]
        odds = o.ravel()
        win = (np.eye(3)[y]).ravel()
        blocks = np.repeat(blk, 3)
        ret = win * odds - 1
        cut = pd.cut(odds, BUCKETS, right=False)
        for b in cut.categories:
            mask = np.asarray(cut == b)
            if mask.sum() < 100:
                continue
            mean, lo, hi, _ = boot_mean(ret[mask], blocks[mask])
            rows.append({"casa": book, "momento": phase, "rango_cuota": str(b),
                         "n": int(mask.sum()), "p_implicita_bruta": (1 / odds[mask]).mean(),
                         "frecuencia": win[mask].mean(), "roi": mean,
                         "roi_ic": f"[{lo:+.3f}, {hi:+.3f}]"})
    return pd.DataFrame(rows)


def flb_slope(df: pd.DataFrame, book: str, phase: str, first: int, n_boot: int = 500,
              method: str = "multiplicative"):
    """Pendiente de la regresión logística resultado ~ logit(p sin margen, multiplicativo).
    Pendiente > 1 ⇒ las probabilidades reales son más extremas ⇒ FLB."""
    sub = df[df["season"] >= first]
    p = P(sub, book, phase, method)
    ok = np.isfinite(p).all(1)
    p, y, blk = p[ok], sub["y"].to_numpy()[ok], sub["block"].to_numpy()[ok]
    x = np.log(p / (1 - p)).ravel()
    w = np.eye(3)[y].ravel()
    blocks = np.repeat(blk, 3)

    def fit(xx, ww):
        def nll(th):
            z = th[0] + th[1] * xx
            return np.sum(np.logaddexp(0, z) - ww * z)
        return minimize(nll, [0.0, 1.0], method="BFGS").x[1]

    est = fit(x, w)
    rng = np.random.default_rng(SEED)
    uniq, inv = np.unique(blocks, return_inverse=True)
    idx_by = [np.flatnonzero(inv == i) for i in range(len(uniq))]
    boots = []
    for _ in range(n_boot):
        pick = np.concatenate([idx_by[i] for i in rng.integers(0, len(uniq), len(uniq))])
        boots.append(fit(x[pick], w[pick]))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return est, lo, hi


# ---------- 001-b y 001-d: pre vs. cierre y movimiento ----------
def pre_vs_close(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for book, f in [("ps", FIRST), ("avg", AH_FIRST), ("b365", AH_FIRST)]:
        sub = df[df["season"] >= f]
        pp, pc = P(sub, book, "pre"), P(sub, book, "close")
        ok = np.isfinite(pp).all(1) & np.isfinite(pc).all(1)
        y = sub["y"].to_numpy()[ok]
        d = logloss_rows(pp[ok], y) - logloss_rows(pc[ok], y)
        mean, lo, hi, p = boot_mean(d, sub["block"].to_numpy()[ok])
        mv = (pc[ok] - pp[ok]).ravel()
        resid = (np.eye(3)[y] - pp[ok]).ravel()
        rows.append({"casa": book, "desde": f, "n": int(ok.sum()),
                     "ll_pre": logloss_rows(pp[ok], y).mean(),
                     "ll_cierre": logloss_rows(pc[ok], y).mean(),
                     "dif_pre_menos_cierre": mean, "ic": f"[{lo:+.5f}, {hi:+.5f}]", "p": p,
                     "corr_movimiento_residuo": np.corrcoef(mv, resid)[0, 1]})
    return pd.DataFrame(rows)


# ---------- 002: H4 ----------
def ah_1x2(df: pd.DataFrame, line_col, h_col, a_col, o_col, u_col, rho) -> np.ndarray:
    out = np.full((len(df), 3), np.nan)
    cols = df[[line_col, h_col, a_col, o_col, u_col]].to_numpy(dtype=float)
    for i, (ln, oh, oa, oo, ou) in enumerate(cols):
        p, _, _, err = implied_1x2(ln, oh, oa, oo, ou, rho)
        if np.isfinite(err) and err < 1e-3:
            out[i] = p
    return out


def tune_rho(df: pd.DataFrame) -> tuple[float, pd.DataFrame]:
    """ρ de Dixon-Coles para la grilla, elegido en 2012/13–2018/19 con cuotas promedio pre
    (BetBrain) de AH y O/U: minimiza el log-loss del 1X2 derivado. No toca validación."""
    sub = df[df["season"].between(FIRST, VALID[0] - 1)].sample(4000, random_state=SEED)
    rows = []
    for rho in (-0.15, -0.10, -0.05, 0.0, 0.05):
        p = ah_1x2(sub, "ah_line_pre", "odds_avg_pre_ahh", "odds_avg_pre_aha",
                   "odds_avg_pre_o25", "odds_avg_pre_u25", rho)
        ok = np.isfinite(p).all(1)
        rows.append({"rho": rho, "n": int(ok.sum()),
                     "log_loss": logloss_rows(p[ok], sub["y"].to_numpy()[ok]).mean()})
    t = pd.DataFrame(rows)
    return float(t.loc[t["log_loss"].idxmin(), "rho"]), t


def h4(df: pd.DataFrame, rho: float):
    sub = df[df["season"] >= AH_FIRST].copy()
    res = {}
    for phase, lc, h, a, o, u in [
        ("pre", "ah_line_pre", "odds_ps_pre_ahh", "odds_ps_pre_aha", "odds_ps_pre_o25",
         "odds_ps_pre_u25"),
        ("close", "ah_line_close", "odds_ps_close_ahh", "odds_ps_close_aha",
         "odds_ps_close_o25", "odds_ps_close_u25")]:
        res[phase] = ah_1x2(sub, lc, h, a, o, u, rho)
    y = sub["y"].to_numpy()
    blk = sub["block"].to_numpy()
    rows = []
    for phase in ("pre", "close"):
        pa, p1 = res[phase], P(sub, "ps", phase)
        ok = np.isfinite(pa).all(1) & np.isfinite(p1).all(1)
        d = logloss_rows(pa[ok], y[ok]) - logloss_rows(p1[ok], y[ok])
        mean, lo, hi, p = boot_mean(d, blk[ok])
        rows.append({"momento": phase, "n": int(ok.sum()),
                     "ll_1x2_desde_AH": logloss_rows(pa[ok], y[ok]).mean(),
                     "ll_1x2_pinnacle": logloss_rows(p1[ok], y[ok]).mean(),
                     "dif": mean, "ic": f"[{lo:+.5f}, {hi:+.5f}]", "p": p})
    ha = pd.DataFrame(rows)

    # H4-b: nichos declarados en la ficha 002
    fair_close = P(sub, "ps", "close")
    pa = res["pre"]
    niches = []
    rng = np.random.default_rng(SEED)
    for book in ("avg", "b365"):
        o = odds_mat(sub, book, "pre")
        for k, sel in enumerate("HDA"):
            base_ok = np.isfinite(o[:, k]) & np.isfinite(pa[:, k]) & np.isfinite(
                fair_close[:, k])
            clv_all = o[:, k] * fair_close[:, k] - 1
            for thr in (0.02, 0.05):
                value = o[:, k] * pa[:, k] - 1
                pick = base_ok & (value > thr)
                n = int(pick.sum())
                if n < 30:
                    # sin datos suficientes: cuenta como nicho declarado (p = 1) para Holm
                    niches.append({"casa": book, "resultado": sel, "umbral": thr, "n": n,
                                   "p": 1.0})
                    continue
                clv = clv_all[pick]
                mean, lo, hi, p = boot_mean(clv, blk[pick])
                roi = (y[pick] == k) * o[pick, k] - 1
                rmean, rlo, rhi, _ = boot_mean(roi, blk[pick])
                pool = clv_all[base_ok]
                rand = np.array([rng.choice(pool, n, replace=False).mean()
                                 for _ in range(2000)])
                niches.append({"casa": book, "resultado": sel, "umbral": thr, "n": n,
                               "clv": mean, "clv_ic": f"[{lo:+.4f}, {hi:+.4f}]", "p": p,
                               "pct_vs_azar": (rand < mean).mean(), "roi": rmean,
                               "roi_ic": f"[{rlo:+.3f}, {rhi:+.3f}]"})
    nb = pd.DataFrame(niches)
    # Holm
    valid = nb["p"].notna()
    order = nb.loc[valid, "p"].sort_values().index
    m = len(order)
    adj, running = {}, 0.0
    for i, ix in enumerate(order):
        running = max(running, min(1.0, (m - i) * nb.loc[ix, "p"]))
        adj[ix] = running
    nb["p_holm"] = pd.Series(adj)
    return ha, nb, sub.assign(**{f"p_ah_pre_{s}": res["pre"][:, j] for j, s in
                                 enumerate("hda")},
                              **{f"p_ah_close_{s}": res["close"][:, j] for j, s in
                                 enumerate("hda")})


def main() -> None:
    df = load()
    REPORTS.mkdir(exist_ok=True)
    meth = methods_table(df)
    flb = flb_table(df)
    slopes = []
    for book, phase, f in [("ps", "close", FIRST), ("ps", "pre", FIRST), ("avg", "pre", FIRST),
                           ("b365", "pre", FIRST), ("avg", "close", AH_FIRST),
                           ("b365", "close", AH_FIRST)]:
        for method in ("multiplicative", "shin"):
            est, lo, hi = flb_slope(df, book, phase, f, method=method)
            slopes.append({"casa": book, "momento": phase, "desde": f, "metodo": method,
                           "pendiente": est, "ic": f"[{lo:.3f}, {hi:.3f}]"})
    slopes = pd.DataFrame(slopes)
    pvc = pre_vs_close(df)
    rho, rho_t = tune_rho(df)
    ha, nb, ah_df = h4(df, rho)
    cols = ["match_id"] + [c for c in ah_df if c.startswith("p_ah_")]
    ah_df[cols].to_parquet(FEATURES / "ah_implied.parquet", index=False)
    f4 = "{:.4f}".format
    md = [
        "# A3 — Eficiencia del mercado (top 5, 2012/13–2023/24)", "",
        "Prueba final (2024/25–2025/26) excluida. IC 95 % por bootstrap de jornadas.", "",
        "## 001-c · Métodos para quitar el margen", "",
        meth.to_markdown(index=False, floatfmt=".5f"), "",
        "## 001-a · Sesgo favorito-longshot: pendiente de calibración (>1 ⇒ FLB)", "",
        slopes.to_markdown(index=False, floatfmt=".3f"), "",
        "### ROI de apuesta plana por rango de cuota", "",
        flb.to_markdown(index=False, floatfmt=".4f"), "",
        "## 001-b/d · Pre (viernes/martes) vs. cierre", "",
        pvc.to_markdown(index=False, floatfmt=".5f"), "",
        "## 002 · H4: 1X2 derivado de AH + O/U de Pinnacle", "",
        f"ρ de Dixon-Coles elegido en 2012/13–2018/19 (cuotas promedio pre): **{rho}**", "",
        rho_t.to_markdown(index=False, floatfmt=".5f"), "",
        "### H4-a · log-loss (2019/20–2023/24)", "",
        ha.to_markdown(index=False, floatfmt=".5f"), "",
        "### H4-b · nichos declarados (cuota pre de la casa vs. valor justo desde AH pre; "
        "CLV contra cierre Pinnacle Shin)", "",
        nb.to_markdown(index=False, floatfmt=".4f"),
    ]
    (REPORTS / "a3_mercado.md").write_text("\n".join(md), "utf-8")
    for name, t in [("metodos", meth), ("flb", flb), ("flb_pendiente", slopes),
                    ("pre_vs_cierre", pvc), ("h4a", ha), ("h4b_nichos", nb)]:
        t.to_csv(REPORTS / f"a3_{name}.csv", index=False)
    _ = f4
    print("\n".join(md))


if __name__ == "__main__":
    main()
