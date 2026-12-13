"""Challenger S-log en vivo (A.8): insumos del apilador y apilador congelado.

    python -m futbol.models.live_inputs freeze   # escribe reports/live_slog_2026.json (una vez)

S-log (ficha 008, declarado en `reports/modelo_puro.json`) combina cuatro insumos. En vivo, para
una decisión C de 2026/27, cada insumo se calcula SOLO con `live_history` de día < C (la historia
se recorta a día < C antes de cualquier cálculo; las filas de día >= C no entran a nada):

- DC-005: `dc_fair.predict_live` con `reports/dc005_params.json`.
- DC-tiros (ficha 006): el mismo ajuste (`dc_fair.fit_dc`) con `reports/dc006_params.json`
  (w_x, c1, c2, rezago de 3 días): los tiros de un partido del día D entran solo si D + 3 <= C y
  no son NaN. Los `scores` de The Odds API no traen tiros: esos partidos aportan solo goles. El
  sello declara `shots_last_date` por liga.
- H1-tiros-r3: H1-tiros (`reports/h1_params_tiros.json`, c1 y c2 de la ficha 006) con el mismo
  rezago de tiros de 3 días (`h1.run_filter(..., shot_lag_days=3)` es la versión de backtest).
  Versión NUEVA posterior a la prueba final: la auditoría encontró que H1-tiros no aplicaba el
  rezago.
- CatBoost+pi: pi-ratings de `features.ratings.compute_ratings` sobre la historia y
  `baselines.catboost_pi_fit_predict` entrenado con los partidos de fecha < R, donde R es el
  punto de reentreno mensual del walk-forward (primera decisión del mes de C con partidos). Se
  reentrena en cada corrida, pero con corte R el ajuste es el mismo durante todo el mes
  (equivale al caché mensual).
- Contexto: `no_crowd` = 0; `rest_diff` del calendario (historia de día < C + fixture de la
  ventana, `features.build.rest_days`); `promoted_*` con `stack.promoted_flags` sobre la lista de
  equipos de la temporada (fixture + historia), como `predict_live`.

Apilador: `stack._fit_predict("s_log", ...)` ajustado UNA vez con todas las filas 2014/15–2025/26
con resultado y los cuatro insumos (predicciones walk-forward de desarrollo y de la prueba final),
guardado en `reports/live_slog_2026.json` (coeficientes, intercepto, media y DE de
estandarización, columnas, SHA de los insumos). En vivo solo se aplica.

DESAJUSTE DECLARADO: el apilador se entrenó con H1-tiros SIN rezago de tiros (la versión de las
predicciones de desarrollo y de la prueba final), y en vivo recibe H1-tiros-r3 (con rezago de 3
días). La diferencia por partido es chica (media |Δp| ≈ 2e-4 en 2014–2023) pero no nula.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.features.build import rest_days
from futbol.features.market import decision_utc
from futbol.features.ratings import compute_ratings
from futbol.models import dc_fair as D
from futbol.models import h1 as H1
from futbol.models import stack as S
from futbol.models.baselines import catboost_pi_fit_predict
from futbol.utils import sha256

ARTIFACT = REPORTS / "live_slog_2026.json"
PF = FEATURES / "prueba_final"
TRAIN_SEASONS = (2014, 2025)
NAME = "s_log"


def _params(name: str) -> dict:
    return json.loads((REPORTS / name).read_text("utf-8"))


# ------------------------------------------------------------------ guardas y recorte
def cut_day(decision: pd.Timestamp) -> pd.Timestamp:
    return pd.Timestamp(decision).tz_convert("UTC").tz_localize(None).normalize()


def check_live(fixtures: pd.DataFrame, decision: pd.Timestamp) -> None:
    """Mismas guardas que `dc_fair.predict_live` (lee `D.LIVE_MAX_LAG` al llamar)."""
    decision = pd.Timestamp(decision)
    if decision.tzinfo is None:
        raise ValueError("decision debe venir en UTC con zona horaria")
    now = pd.Timestamp.now(tz="UTC")
    if decision < now - D.LIVE_MAX_LAG:
        raise ValueError(f"El challenger solo acepta decisiones desde "
                         f"{now - D.LIVE_MAX_LAG:%F %R} UTC (recibí {decision})")
    if len(fixtures) and int(fixtures["season"].min()) < D.LIVE_FIRST_SEASON:
        raise ValueError("El challenger no predice temporadas anteriores a 2026/27")


def past_history(history: pd.DataFrame, decision: pd.Timestamp) -> pd.DataFrame:
    """Partidos jugados de día < día de la decisión: lo ÚNICO que ven los insumos."""
    h = history.copy()
    h["day"] = pd.to_datetime(h["date"]).dt.normalize()
    h = h[h["fthg"].notna() & h["ftag"].notna() & (h["day"] < cut_day(decision))].copy()
    for c in ("fthg", "ftag", "hs", "hst", "as_", "ast"):
        if c in h:
            h[c] = pd.to_numeric(h[c], errors="coerce").astype(float)
    return h.sort_values(["day", "match_id"]).reset_index(drop=True)


def shot_signal(h: pd.DataFrame, c1: float, c2: float) -> tuple[np.ndarray, np.ndarray]:
    """x = c1·tiros al arco + c2·max(tiros − al arco, 0) (igual que `h1.prepare`)."""
    if not {"hs", "hst", "as_", "ast"} <= set(h.columns):
        nan = np.full(len(h), np.nan)
        return nan, nan
    xh = c1 * h["hst"] + c2 * (h["hs"] - h["hst"]).clip(lower=0)
    xa = c1 * h["ast"] + c2 * (h["as_"] - h["ast"]).clip(lower=0)
    return xh.to_numpy(float), xa.to_numpy(float)


def season_lists(hp: pd.DataFrame, fixtures: pd.DataFrame) -> dict[tuple[str, int], set[str]]:
    """Equipos por (liga, temporada) desde la historia; la temporada de los partidos a predecir
    agrega los equipos del fixture (como `predict_live`)."""
    out: dict[tuple[str, int], set[str]] = {}
    for (lg, s), t in hp.groupby(["league", "season"]):
        out[(lg, int(s))] = set(t["home"]) | set(t["away"])
    for (lg, s), t in fixtures.groupby(["league", "season"]):
        out.setdefault((lg, int(s)), set()).update(set(t["home"]) | set(t["away"]))
    return out


def shots_last_date(hp: pd.DataFrame) -> dict[str, str | None]:
    ok = hp[["hs", "hst", "as_", "ast"]].notna().all(axis=1) if "hs" in hp else hp["day"].isna()
    out = {}
    for lg, L in hp.groupby("league"):
        d = L.loc[ok.loc[L.index], "day"]
        out[lg] = None if d.empty else f"{d.max():%Y-%m-%d}"
    return out


# ------------------------------------------------------------------ insumos
def dc005_live(hp: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp) -> pd.DataFrame:
    p = _params("dc005_params.json")
    w = D.window_days(p["window"])
    return D.predict_live(hp, fixtures, decision, p["xi"], p["lam"], p["o"], window_days=w,
                          m=p["m"])


def dc_shots_live(hp: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp,
                  p6: dict | None = None) -> pd.DataFrame:
    """DC-tiros (ficha 006) en vivo: misma lista de equipos y ascendidos que `predict_live`, y el
    término de tiros de `fit_dc` con la regla 1 (D + rezago <= C, tiros no NaN)."""
    p6 = p6 or _params("dc006_params.json")
    p5 = p6["dc005"]
    cut = cut_day(decision)
    lag = pd.Timedelta(days=int(p6["shot_lag_days"]))
    out = []
    for lg, F in fixtures.groupby("league", sort=True):
        L = hp[hp["league"] == lg]
        if p5["window"] is not None:
            L = L[L["day"] >= cut - pd.Timedelta(days=D.window_days(p5["window"]))]
        tr = L[["home", "away", "fthg", "ftag", "day"]].copy()
        xh, xa = shot_signal(L, p6["c1"], p6["c2"])
        usable = ((L["day"] + lag <= cut).to_numpy() & np.isfinite(xh) & np.isfinite(xa))
        s = int(F["season"].iloc[0])
        hl = hp[hp["league"] == lg]
        cur = set(F["home"]) | set(F["away"])
        cur |= set(hl.loc[hl["season"] == s, "home"]) | set(hl.loc[hl["season"] == s, "away"])
        prev = set(hl.loc[hl["season"] == s - 1, "home"]) | set(hl.loc[hl["season"] == s - 1,
                                                                       "away"])
        promoted = cur - (prev or cur)
        teams = sorted(cur | set(tr["home"]) | set(tr["away"]))
        n = len(teams)
        th = D.fit_dc(tr, teams, promoted, cut, p5["xi"], p5["lam"], p5["o"], m=p5["m"],
                      wx=float(p6["w_x"]), shots=(xh, xa, usable))
        idx = {t: i for i, t in enumerate(teams)}
        a, d = th[:n], th[n:2 * n]
        mu, hfa, rho = th[2 * n:2 * n + 3]
        for mid, hm, aw in zip(F["match_id"], F["home"], F["away"], strict=True):
            lh = float(np.exp(mu + hfa + a[idx[hm]] - d[idx[aw]]))
            la = float(np.exp(mu + a[idx[aw]] - d[idx[hm]]))
            out.append((mid, *D.onextwo(lh, la, rho), lh, la, int(usable.sum())))
    return pd.DataFrame(out, columns=["match_id", "p_h", "p_d", "p_a", "lambda_h", "lambda_a",
                                      "n_shots_used"])


def h1_league_predict(L: pd.DataFrame, p: H1.Params, cut: pd.Timestamp, rows: pd.DataFrame,
                      season_teams: dict[int, set[str]], shot_lag_days: int) -> list[tuple]:
    """Estado de H1 de una liga en el corte `cut` y predicción de `rows`.

    `L`: partidos de la liga con columnas de `h1.prepare` (day, fthg, ftag, x_h, x_a), todos de
    día < cut. Recorre en orden cronológico; los de D + rezago > cut entran solo con goles. Es la
    misma regla que `h1.run_filter(..., shot_lag_days=...)` en una sola decisión (lo prueba
    `tests/test_live_challenger.py`).
    """
    L = L.sort_values(["date", "match_id"]).reset_index(drop=True)
    first = L[L["season"] == L["season"].min()]
    mu0 = np.log(np.r_[first["fthg"], first["ftag"]].mean())
    hfa0 = np.log(first["fthg"].mean() / first["ftag"].mean())
    f = H1.LeagueFilter(p, mu0, hfa0)
    f.season_teams = {int(s): set(t["home"]) | set(t["away"]) for s, t in L.groupby("season")}
    f.season_teams.update(season_teams)
    lag = pd.Timedelta(days=int(shot_lag_days))
    for r in L.itertuples(index=False):
        if not (np.isfinite(r.fthg) and np.isfinite(r.ftag)):
            continue
        shots_ok = r.day + lag <= cut
        f.ensure_season(int(r.season))
        f.update(r.home, r.away, pd.Timestamp(r.day), r.fthg, r.ftag,
                 r.x_h if shots_ok else np.nan, r.x_a if shots_ok else np.nan)
    out = []
    for mid, h, v, day, s in zip(rows["match_id"], rows["home"], rows["away"], rows["day"],
                                 rows["season"], strict=True):
        f.ensure_season(int(s))
        lh, la = f.predict(h, v, pd.Timestamp(day))
        out.append((mid, *H1.onextwo(lh, la), lh, la))
    return out


def h1_tiros_r3_live(hp: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp,
                     ) -> pd.DataFrame:
    hpar = H1.Params(**_params("h1_params_tiros.json"))
    p6 = _params("dc006_params.json")
    cut = cut_day(decision)
    h = hp.copy()
    h["x_h"], h["x_a"] = shot_signal(h, p6["c1"], p6["c2"])
    fx = fixtures.copy()
    fx["day"] = pd.to_datetime(fx["date"]).dt.normalize()
    lists = season_lists(hp, fixtures)
    out = []
    for lg, F in fx.groupby("league", sort=True):
        st = {s: t for (lg2, s), t in lists.items() if lg2 == lg}
        out += h1_league_predict(h[h["league"] == lg], hpar, cut, F, st,
                                 int(p6["shot_lag_days"]))
    return pd.DataFrame(out, columns=["match_id", "p_h", "p_d", "p_a", "lambda_h", "lambda_a"])


def refit_point(hp: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp
                ) -> pd.Timestamp:
    """Primera decisión del mes de C con partidos (regla de `walkforward.refit_points`)."""
    dec = pd.concat([decision_utc(hp["date"]), fixtures["decision_utc"]], ignore_index=True)
    dec = pd.to_datetime(dec, utc=True)
    month = dec.dt.tz_localize(None).dt.to_period("M")
    cand = dec[(month == decision.tz_localize(None).to_period("M")) & (dec <= decision)]
    return cand.min() if len(cand) else decision


def catboost_pi_live(hp: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp
                     ) -> tuple[pd.DataFrame, pd.Timestamp]:
    cols = ["match_id", "league", "season", "date", "home", "away", "fthg", "ftag"]
    h = hp[cols].copy()
    h["decision_utc"] = decision_utc(h["date"])
    fx = fixtures[["match_id", "league", "season", "date", "home", "away"]].copy()
    fx["fthg"] = np.nan
    fx["ftag"] = np.nan
    fx["decision_utc"] = decision
    both = pd.concat([h, fx], ignore_index=True)
    both["date"] = pd.to_datetime(both["date"]).dt.normalize()
    rat = compute_ratings(both, season_teams=season_lists(hp, fixtures)).set_index("match_id")
    both = both.set_index("match_id").join(rat).reset_index()
    both["y"] = np.select([both["fthg"] > both["ftag"], both["fthg"] == both["ftag"]], [0, 1],
                          2).astype(float)
    both.loc[both["fthg"].isna(), "y"] = np.nan
    r = refit_point(hp, fixtures, decision)
    train = both[(both["date"] < r.tz_localize(None).normalize()) & both["y"].notna()]
    # mismo orden de filas que la tabla maestra (CatBoost depende del orden)
    train = train.sort_values(["date", "league", "home"], kind="stable")
    pred = both[both["match_id"].isin(fixtures["match_id"])].set_index("match_id")
    pred = pred.loc[fixtures["match_id"]].reset_index()
    p = catboost_pi_fit_predict(train, pred)
    return pd.DataFrame({"match_id": pred["match_id"], "p_h": p[:, 0], "p_d": p[:, 1],
                         "p_a": p[:, 2]}), r


def context(hp: pd.DataFrame, fixtures: pd.DataFrame) -> pd.DataFrame:
    """no_crowd, rest_diff (recortado a ±14, NaN → 0, como `stack.load_inputs`) y promoted_*."""
    cal = pd.concat([hp[["match_id", "league", "season", "date", "home", "away"]],
                     fixtures[["match_id", "league", "season", "date", "home", "away"]]],
                    ignore_index=True)
    cal["date"] = pd.to_datetime(cal["date"]).dt.normalize()
    rest = rest_days(cal).set_index("match_id")
    prom = S.promoted_flags(cal)
    cal = cal.join(prom).set_index("match_id").loc[fixtures["match_id"]]
    out = pd.DataFrame(index=fixtures["match_id"])
    out["no_crowd"] = 0
    rd = rest.reindex(out.index)
    out["rest_diff"] = (rd["rest_home"] - rd["rest_away"]).clip(-14, 14).fillna(0.0)
    out["promoted_home"] = cal["promoted_home"].to_numpy()
    out["promoted_away"] = cal["promoted_away"].to_numpy()
    return out


# ------------------------------------------------------------------ apilador
def add_logodds(tab: pd.DataFrame, model: str, p: np.ndarray) -> None:
    """Columnas `<m>_lhd`, `<m>_lad`, `<m>_ok` exactamente como `stack.load_inputs`."""
    p = np.clip(p, S.CLIP, 1)
    tab[f"{model}_lhd"] = np.log(p[:, 0] / p[:, 1])
    tab[f"{model}_lad"] = np.log(p[:, 2] / p[:, 1])
    tab[f"{model}_ok"] = np.isfinite(p).all(axis=1)


def training_table(max_season: int = TRAIN_SEASONS[1], preds_dir: Path = PF) -> pd.DataFrame:
    """La tabla de `stack.load_inputs` hasta `max_season` (sin la guarda de desarrollo: la prueba
    final ya se evaluó y aquí solo se ENTRENA el apilador del vivo). Con `max_season` <= 2023 y
    `preds_dir` = data/features coincide con `load_inputs` (lo prueba el test)."""
    b = pd.read_parquet(FEATURES / "base.parquet",
                        columns=["match_id", "league", "season", "date", "decision_utc", "home",
                                 "away", "y", "no_crowd", "rest_diff", "matchweek_block"])
    b = b[(b["season"] >= S.TRAIN_FIRST - 1) & (b["season"] <= max_season)].copy()
    b = b.join(S.promoted_flags(b))
    b = b[b["season"] >= S.TRAIN_FIRST].set_index("match_id")
    b["rest_diff"] = b["rest_diff"].clip(-14, 14).fillna(0.0)
    for m in S.BASE_MODELS:
        p = pd.read_parquet(preds_dir / f"preds_{m}.parquet").set_index("match_id")
        add_logodds(b, m, p.reindex(b.index)[["p_h", "p_d", "p_a"]].to_numpy())
    return b


@contextmanager
def _capture_logit():
    """Registra el `LogisticRegression` que ajusta `stack._fit_predict` (sin copiar su código)
    para guardar sus coeficientes con precisión completa. La subclase hereda `__init__`, así que
    recibe los mismos `stack.LOGIT_PARAMS` (alpha = 1/C)."""
    base_cls = S.LogisticRegression
    seen: list = []

    class Recording(base_cls):
        def fit(self, X, y, sample_weight=None):
            out = super().fit(X, y, sample_weight)
            seen.append(self)
            return out

    S.LogisticRegression = Recording
    try:
        yield seen
    finally:
        S.LogisticRegression = base_cls


def _logit_c() -> str:
    return f"{1.0 / S.LOGIT_PARAMS['alpha']:g}"


def _input_files() -> dict[str, str]:
    files = {f"prueba_final/preds_{m}.parquet": sha256(PF / f"preds_{m}.parquet")
             for m in S.BASE_MODELS}
    files.update({f"preds_{m}.parquet": sha256(FEATURES / f"preds_{m}.parquet")
                  for m in S.BASE_MODELS})
    files["base.parquet"] = sha256(FEATURES / "base.parquet")
    return files


def check_inputs() -> None:
    """Los insumos de desarrollo y de la prueba final son los congelados."""
    frozen = _params("modelo_puro.json")["sha256"]
    man = json.loads((PF / "manifest.json").read_text("utf-8"))["sha256"]
    for m in S.BASE_MODELS:
        if sha256(FEATURES / f"preds_{m}.parquet") != frozen[f"{m}.parquet"]:
            raise RuntimeError(f"preds_{m}.parquet no coincide con modelo_puro.json")
        if sha256(PF / f"preds_{m}.parquet") != man[f"preds_{m}.parquet"]:
            raise RuntimeError(f"prueba_final/preds_{m}.parquet no coincide con su manifest")


def fit_artifact() -> dict:
    """Ajusta S-log con `stack._fit_predict` y devuelve el artefacto (sin fecha de generación)."""
    check_inputs()
    tab = training_table()
    cols = S.feature_cols(False)
    ok = [f"{m}_ok" for m in S.BASE_MODELS]
    tr = tab[tab["season"].between(*TRAIN_SEASONS) & tab["y"].notna() & tab[ok].all(axis=1)]
    with _capture_logit() as seen:
        p_fit, info = S._fit_predict(NAME, tr, tr, cols)
    (m,) = seen
    mu = tr[cols].mean()
    sd = tr[cols].std(ddof=0)
    const = (sd <= 0).to_numpy()
    sd[const] = 1.0
    art = {
        "model": NAME, "role": "challenger",
        # texto congelado en reports/live_slog_2026.json: C = 1/alpha de stack.LOGIT_PARAMS
        "spec": f"stack._fit_predict('s_log', ...): LogisticRegression(C={_logit_c()}, "
                f"{S.LOGIT_PARAMS['solver']}, max_iter={S.LOGIT_PARAMS['max_iter']}) "
                "sobre columnas estandarizadas (media y DE poblacional del entrenamiento; "
                "columnas constantes en 0); sin temperatura (ficha 008)",
        "train_seasons": list(TRAIN_SEASONS), "n_train": int(len(tr)),
        "n_train_by_season": {str(int(k)): int(v) for k, v in
                              tr.groupby("season").size().items()},
        "columns": cols, "classes": [int(c) for c in m.classes_],
        "mean": [float(x) for x in mu], "sd": [float(x) for x in sd],
        "constant": [bool(x) for x in const],
        "coef": [[float(x) for x in row] for row in m.coef_],
        "intercept": [float(x) for x in m.intercept_], "n_iter": info["n_iter"],
        "inputs_sha256": _input_files(),
        "params_sha256": {k: sha256(REPORTS / k) for k in
                          ("dc005_params.json", "dc006_params.json", "h1_params_tiros.json",
                           "modelo_puro.json")},
        "live_inputs": {"dc005": "dc_fair.predict_live (reports/dc005_params.json)",
                        "dc006": "DC-tiros en vivo (reports/dc006_params.json; tiros con "
                                 "D + 3 <= C)",
                        "h1_tiros": "H1-tiros-r3 (reports/h1_params_tiros.json; tiros con "
                                    "D + 3 <= C)",
                        "catboost_pi": "pi-ratings sobre live_history + CatBoost reentrenado "
                                       "con fecha < primera decisión del mes"},
        "mismatch": "Entrenado con H1-tiros SIN rezago de tiros (predicciones de desarrollo y "
                    "de la prueba final); en vivo recibe H1-tiros-r3 (rezago de 3 días).",
    }
    p_art = apply_artifact(art, tr)
    art["check_max_abs_diff_vs_fit"] = float(np.abs(p_art - p_fit).max())
    return art


def apply_artifact(art: dict, tab: pd.DataFrame) -> np.ndarray:
    """softmax(((x − media)/DE)·coefᵀ + intercepto): lo mismo que `predict_proba`."""
    x = ((tab[art["columns"]].to_numpy(float) - np.array(art["mean"])) / np.array(art["sd"]))
    x[:, np.array(art["constant"], bool)] = 0.0
    z = x @ np.array(art["coef"]).T + np.array(art["intercept"])
    z -= z.max(axis=1, keepdims=True)
    q = np.exp(z)
    q /= q.sum(axis=1, keepdims=True)
    order = [art["classes"].index(k) for k in (0, 1, 2)]
    return q[:, order]


def load_artifact(path: Path = ARTIFACT) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Falta {path}: python -m futbol.models.live_inputs freeze")
    return json.loads(path.read_text("utf-8"))


# ------------------------------------------------------------------ predicción en vivo
def predict_inputs(history: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp
                   ) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, dict]:
    """Los cuatro insumos y el contexto para `fixtures` en la decisión C (solo día < C)."""
    check_live(fixtures, decision)
    hp = past_history(history, decision)
    fx = fixtures.copy()
    fx["date"] = pd.to_datetime(fx["date"]).dt.normalize()
    if "decision_utc" not in fx:
        fx["decision_utc"] = decision
    t, secs = time.time(), {}
    out = {}
    out["dc005"] = dc005_live(hp, fx, decision)
    secs["dc005"], t = round(time.time() - t, 1), time.time()
    out["dc006"] = dc_shots_live(hp, fx, decision)
    secs["dc006"], t = round(time.time() - t, 1), time.time()
    out["h1_tiros"] = h1_tiros_r3_live(hp, fx, decision)
    secs["h1_tiros_r3"], t = round(time.time() - t, 1), time.time()
    out["catboost_pi"], refit = catboost_pi_live(hp, fx, decision)
    secs["catboost_pi"], t = round(time.time() - t, 1), time.time()
    ctx = context(hp, fx)
    secs["context"] = round(time.time() - t, 1)
    p6 = _params("dc006_params.json")
    lag = int(p6["shot_lag_days"])
    meta = {"training_rule": "partidos jugados con día < día de la decisión",
            "shots_rule": f"tiros solo de partidos con D + {lag} <= C",
            "shots_usable_until": f"{cut_day(decision) - pd.Timedelta(days=lag):%Y-%m-%d}",
            "shots_last_date": shots_last_date(hp),
            "catboost_refit_utc": pd.Timestamp(refit).isoformat(),
            "n_history_before_decision": int(len(hp)),
            "seconds": secs}
    return out, ctx, meta


def predict_slog(history: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp,
                 art: dict | None = None) -> pd.DataFrame:
    """Challenger S-log: aplica el apilador congelado a los insumos en vivo. Un insumo no finito
    hace fallar al challenger (nunca se rellena)."""
    art = art or load_artifact()
    t0 = time.time()
    inputs, ctx, meta = predict_inputs(history, fixtures, decision)
    tab = ctx.copy()
    for m in S.BASE_MODELS:
        p = inputs[m].set_index("match_id").reindex(tab.index)[["p_h", "p_d", "p_a"]]
        add_logodds(tab, m, p.to_numpy())
    bad = ~tab[[f"{m}_ok" for m in S.BASE_MODELS]].all(axis=1)
    if bad.any():
        raise RuntimeError(f"Insumos no finitos para {list(tab.index[bad])[:5]}")
    q = apply_artifact(art, tab)
    res = pd.DataFrame({"match_id": tab.index, "p_h": q[:, 0], "p_d": q[:, 1], "p_a": q[:, 2],
                        "lambda_h": np.nan, "lambda_a": np.nan})
    by = {m: inputs[m].set_index("match_id") for m in S.BASE_MODELS}
    meta["inputs"] = {}
    for mid in tab.index:
        row = {m: {k: round(float(by[m].loc[mid, f"p_{k}"]), 6) for k in "hda"}
               for m in S.BASE_MODELS}
        row["context"] = {c: round(float(ctx.loc[mid, c]), 6) for c in S.CONTEXT}
        meta["inputs"][mid] = row
    meta["seconds"]["total"] = round(time.time() - t0, 1)
    meta["mismatch"] = art["mismatch"]
    res.attrs["meta"] = meta
    return res


# ------------------------------------------------------------------ CLI
def freeze_cmd(path: Path = ARTIFACT) -> None:
    art = fit_artifact()
    art["generated_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    path.write_text(json.dumps(art, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    print(f"{path}: n_train = {art['n_train']}, "
          f"máx |Δp| artefacto vs ajuste = {art['check_max_abs_diff_vs_fit']:.1e}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["freeze"])
    ap.parse_args()
    freeze_cmd()


if __name__ == "__main__":
    main()
