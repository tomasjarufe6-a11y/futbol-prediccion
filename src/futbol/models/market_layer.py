"""Ficha 009: capa de mercado (H3 mezcla M0/M1, regla H5 de apuesta de papel, CLV, Plata, Oro).

    python -m futbol.models.market_layer validate   # informe descriptivo 2019/20–2023/24

M0: log p ∝ a·log p_mkt_pre + b_k        M1: log p ∝ a·log p_mkt_pre + w·log p_puro + b_k
(k ∈ {H, D, A}, b_H = 0, softmax). Máxima verosimilitud sin regularización, L-BFGS, arranque
a = 1, w = 0, b = 0; error si no converge. Walk-forward por temporada: para s, ajuste con
2017/18..s−1 (muestra usable con resultado). Diseño completo en
docs/experimentos/009-capa-mercado-plata-oro.md.
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from futbol.config import FEATURES, INTERIM, REPORTS
from futbol.evaluation.metrics import block_bootstrap
from futbol.models.walkforward import MAX_DEV_SEASON, VALID, dev_limit

FIRST_FIT = 2017
CLIP = 1e-12
TAU = 0.03
MAX_ODDS = 6.0
KELLY_FRAC = 0.25
BANK0 = 100.0
N_RANDOM = 2000
B = 2000
SEED = 0


class BlendFailed(RuntimeError):
    """El ajuste de M0/M1 no convergió."""


def load_market(max_season: int) -> pd.DataFrame:
    """Mercado pre (promedio, Shin), cuota tomada reconstruida, Max pre, cierre de referencia."""
    if max_season > dev_limit():
        raise ValueError("La prueba final solo se evalúa con /prueba-final")
    cols = (["match_id", "league", "season", "decision_utc", "matchweek_block", "y",
             "pre_odds_usable", "margin_avg_pre"]
            + [f"p_avg_pre_shin_{k}" for k in "hda"]
            + [f"p_avg_pre_multiplicative_{k}" for k in "hda"]
            + [f"p_ref_close_{k}" for k in "hda"] + ["ref_close_src"])
    b = pd.read_parquet(FEATURES / "base.parquet", columns=cols)
    b = b[(b["season"] >= FIRST_FIT) & (b["season"] <= max_season)].set_index("match_id")
    for k in "hda":  # cuota tomada = 1 / (p_mult · (1 + margen))
        b[f"odds_{k}"] = 1 / (b[f"p_avg_pre_multiplicative_{k}"] * (1 + b["margin_avg_pre"]))
    mx = pd.read_parquet(INTERIM / "matches.parquet",
                         columns=["match_id"] + [f"odds_max_pre_{k}" for k in "hda"]
                         + [f"odds_bbmax_pre_{k}" for k in "hda"]).set_index("match_id")
    mx = mx.reindex(b.index)
    for k in "hda":
        b[f"max_{k}"] = mx[f"odds_max_pre_{k}"].fillna(mx[f"odds_bbmax_pre_{k}"])
    pm = b[[f"p_avg_pre_shin_{k}" for k in "hda"]].to_numpy()
    b["usable"] = b["pre_odds_usable"].fillna(False).astype(bool) & np.isfinite(pm).all(axis=1)
    return b


def _design(p_mkt: np.ndarray, p_puro: np.ndarray | None):
    lm = np.log(np.clip(p_mkt, CLIP, 1))
    lp = None if p_puro is None else np.log(np.clip(p_puro, CLIP, 1))
    return lm, lp


def _probs(theta, lm, lp):
    a = theta[0]
    if lp is None:
        bd, ba = theta[1], theta[2]
        z = a * lm
    else:
        w, bd, ba = theta[1], theta[2], theta[3]
        z = a * lm + w * lp
    z = z + np.array([0.0, bd, ba])
    z = z - z.max(axis=1, keepdims=True)
    q = np.exp(z)
    return q / q.sum(axis=1, keepdims=True)


def fit_blend(p_mkt, y, p_puro=None) -> np.ndarray:
    """M0 si p_puro es None; M1 si no. Devuelve θ = (a, [w,] b_D, b_A)."""
    lm, lp = _design(p_mkt, p_puro)
    yy = np.asarray(y, int)
    x0 = np.array([1.0, 0.0, 0.0] if lp is None else [1.0, 0.0, 0.0, 0.0])

    def nll(t):
        q = _probs(t, lm, lp)
        return -np.log(np.clip(q[np.arange(len(yy)), yy], CLIP, 1)).sum()

    res = minimize(nll, x0, method="L-BFGS-B")
    if not res.success:
        raise BlendFailed(str(res.message))
    return res.x


def predict_blend(theta, p_mkt, p_puro=None) -> np.ndarray:
    lm, lp = _design(p_mkt, p_puro)
    return _probs(theta, lm, lp)


def blend_walkforward(mk: pd.DataFrame, p_puro: pd.DataFrame, seasons: list[int]):
    """Predicciones de M0 y M1 para cada s en `seasons`, ajustando con FIRST_FIT..s−1."""
    pm = mk[[f"p_avg_pre_shin_{k}" for k in "hda"]].to_numpy()
    pp = p_puro.reindex(mk.index)[["p_h", "p_d", "p_a"]].to_numpy()
    ok = mk["usable"].to_numpy() & np.isfinite(pp).all(axis=1)
    out = pd.DataFrame(index=mk.index, columns=[f"{m}_{k}" for m in ("m0", "m1") for k in "hda"],
                       dtype=float)
    params = {}
    for s in seasons:
        tr = ok & (mk["season"] < s).to_numpy() & mk["y"].notna().to_numpy()
        te = ok & (mk["season"] == s).to_numpy()
        if not te.any():
            continue
        y = mk["y"].to_numpy()[tr].astype(int)
        t0 = fit_blend(pm[tr], y)
        t1 = fit_blend(pm[tr], y, pp[tr])
        out.loc[te, ["m0_h", "m0_d", "m0_a"]] = predict_blend(t0, pm[te])
        out.loc[te, ["m1_h", "m1_d", "m1_a"]] = predict_blend(t1, pm[te], pp[te])
        params[int(s)] = {"m0": dict(zip(["a", "b_D", "b_A"], t0.round(6).tolist(), strict=True)),
                          "m1": dict(zip(["a", "w", "b_D", "b_A"], t1.round(6).tolist(),
                                         strict=True)), "n_train": int(tr.sum())}
    return out, params


def h5_bets(mk: pd.DataFrame, p_m1: pd.DataFrame) -> pd.DataFrame:
    """Regla H5: EV = p·c − 1 > τ, c ≤ 6, muestra usable; una por partido (mayor EV; empate → menor
    cuota). Devuelve una fila por apuesta con CLV y resultado."""
    p = p_m1.reindex(mk.index)[["m1_h", "m1_d", "m1_a"]].to_numpy()
    c = mk[["odds_h", "odds_d", "odds_a"]].to_numpy()
    ev = p * c - 1
    elig = (ev > TAU) & (c <= MAX_ODDS) & mk["usable"].to_numpy()[:, None] & np.isfinite(ev)
    rows = []
    for i in np.flatnonzero(elig.any(axis=1)):
        ks = np.flatnonzero(elig[i])
        k = min(ks, key=lambda j: (-ev[i, j], c[i, j]))
        rows.append((mk.index[i], k, c[i, k], p[i, k], ev[i, k]))
    bets = pd.DataFrame(rows, columns=["match_id", "k", "odds", "p", "ev"]).set_index("match_id")
    if bets.empty:
        return bets
    m = mk.loc[bets.index]
    ref = m[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    kk = bets["k"].to_numpy()
    bets["clv"] = bets["odds"].to_numpy() * ref[np.arange(len(kk)), kk] - 1
    bets["win"] = (m["y"].to_numpy() == kk)
    bets["profit"] = np.where(bets["win"], bets["odds"] - 1, -1.0)
    mx = m[["max_h", "max_d", "max_a"]].to_numpy()[np.arange(len(kk)), kk]
    bets["profit_max"] = np.where(bets["win"], mx - 1, -1.0)
    bets["block"] = m["matchweek_block"].to_numpy()
    bets["decision_utc"] = m["decision_utc"].to_numpy()
    bets["season"] = m["season"].to_numpy()
    return bets.sort_values(["decision_utc", "match_id"])


def kelly_bank(bets: pd.DataFrame) -> tuple[float, float]:
    """¼ Kelly; banco actualizado al cierre de cada bloque, en orden cronológico."""
    bank, peak, dd = BANK0, BANK0, 0.0
    for _, g in bets.groupby("decision_utc", sort=True):
        f = KELLY_FRAC * (g["p"] * g["odds"] - 1) / (g["odds"] - 1)
        stake = bank * f.clip(lower=0)
        bank += float((stake * g["profit"]).sum())
        peak = max(peak, bank)
        dd = max(dd, (peak - bank) / peak)
    return bank, dd


def random_strategies(mk: pd.DataFrame, n: int, rng: np.random.Generator):
    """N partidos sin reemplazo de la muestra usable con ≥ 1 resultado de cuota ≤ 6; resultado al
    azar entre esos. Devuelve arrays (CLV medio, ROI plano) de N_RANDOM estrategias."""
    c = mk[["odds_h", "odds_d", "odds_a"]].to_numpy()
    ok = (c <= MAX_ODDS) & mk["usable"].to_numpy()[:, None]
    pool = np.flatnonzero(ok.any(axis=1))
    ref = mk[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    y = mk["y"].to_numpy()
    clv, roi = np.empty(N_RANDOM), np.empty(N_RANDOM)
    for r in range(N_RANDOM):
        idx = rng.choice(pool, size=min(n, len(pool)), replace=False)
        ks = np.array([rng.choice(np.flatnonzero(ok[i])) for i in idx])
        cc = c[idx, ks]
        clv[r] = (cc * ref[idx, ks] - 1).mean()
        roi[r] = np.where(y[idx] == ks, cc - 1, -1.0).mean()
    return clv, roi


def bet_summary(bets: pd.DataFrame, mk: pd.DataFrame) -> dict:
    n = len(bets)
    if n == 0:
        return {"n": 0}
    e, lo, hi = block_bootstrap(bets["clv"].to_numpy(), bets["block"].to_numpy(), n=B, seed=SEED)
    bank, dd = kelly_bank(bets)
    cum = bets["profit"].cumsum()
    rc, rr = random_strategies(mk, n, np.random.default_rng(SEED))
    return {"n": n, "clv": float(e), "clv_ic": [float(lo), float(hi)],
            "roi_plano": float(bets["profit"].mean()),
            "roi_max_cota": float(bets["profit_max"].mean()),
            "drawdown_plano": float((cum.cummax() - cum).max()),
            "banco_kelly": bank, "drawdown_kelly": dd,
            "percentil_clv_azar": float((rc < e).mean() * 100),
            "percentil_roi_azar": float((rr < bets["profit"].mean()).mean() * 100),
            "por_temporada": {int(s): {"n": len(g), "clv": float(g["clv"].mean()),
                                       "roi": float(g["profit"].mean())}
                              for s, g in bets.groupby("season")}}


def validate_cmd() -> None:
    from futbol.evaluation.h1_compare import paired
    from futbol.evaluation.metrics import logloss_rows
    sel = json.loads((REPORTS / "modelo_puro.json").read_text("utf-8"))
    decl = sel["declarado"]
    mk = load_market(MAX_DEV_SEASON)
    puro = pd.read_parquet(FEATURES / f"preds_{decl}.parquet").set_index("match_id")
    blend, params = blend_walkforward(mk, puro, list(range(2018, VALID[1] + 1)))
    blend.reset_index().to_parquet(FEATURES / "preds_mezcla.parquet", index=False)
    v = mk[(mk["season"] >= VALID[0]) & mk["usable"] & mk["y"].notna()]
    v = v[blend.reindex(v.index)[["m1_h"]].notna().to_numpy().ravel()]
    y = v["y"].astype(int).to_numpy()
    bl = v["matchweek_block"].to_numpy()
    llm = logloss_rows(v[[f"p_avg_pre_shin_{k}" for k in "hda"]].to_numpy(), y)
    ll0 = logloss_rows(blend.loc[v.index, ["m0_h", "m0_d", "m0_a"]].to_numpy(), y)
    ll1 = logloss_rows(blend.loc[v.index, ["m1_h", "m1_d", "m1_a"]].to_numpy(), y)
    d1 = paired(ll1 - llm, bl, n=B, seed=SEED)[:3]
    d10 = paired(ll1 - ll0, bl, n=B, seed=SEED)[:3]
    bets = h5_bets(mk[mk["season"] >= VALID[0]], blend)
    summ = bet_summary(bets, mk[(mk["season"] >= VALID[0]) & mk["y"].notna()])
    out = {"declarado": decl, "n_usable": int(len(v)), "params": params,
           "logloss": {"mercado_pre": float(llm.mean()), "m0": float(ll0.mean()),
                       "m1": float(ll1.mean())},
           "m1_menos_mercado": [float(x) for x in d1], "m1_menos_m0": [float(x) for x in d10],
           "h5": summ}
    (REPORTS / "mercado_validacion.json").write_text(json.dumps(out, indent=2,
                                                                ensure_ascii=False), "utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["validate"])
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    validate_cmd()


if __name__ == "__main__":
    main()
