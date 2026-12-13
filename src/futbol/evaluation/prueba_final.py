"""Prueba final (fichas 008 y 009): ensayo general, fase A (predecir) y fase B (evaluar).

    python -m futbol.evaluation.prueba_final ensayo    # pseudo-prueba 2022/23–2023/24
    python -m futbol.evaluation.prueba_final predecir    # fase A: 2024/25–2025/26, sin métricas
    python -m futbol.evaluation.prueba_final evaluar --confirmo "abro la prueba final una sola vez"

Reglas (ficha 008):
- La única vía a 2024+ es `walkforward.final_test_open`, que solo se abre aquí.
- Fase A: genera predicciones de los 4 baselines, los insumos, el declarado y la mezcla; solo
  controles estructurales (filas, suma 1, NaN). Los resultados de la prueba entran solo como
  entrenamiento walk-forward de fechas posteriores; no se calcula nada contra resultados.
- Fase B: escribe reports/prueba_final/miradas.json y lo sube (commit + push) ANTES de calcular
  cualquier métrica; se niega si ya existe una mirada. Calcula Bronce, Plata y Oro en un paso.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from futbol.config import FEATURES, REPORTS
from futbol.evaluation.h1_compare import paired
from futbol.evaluation.metrics import block_bootstrap, logloss_rows, rps_rows
from futbol.evaluation.run import ratio_ci
from futbol.models import walkforward as W

CONFIRM = "abro la prueba final una sola vez"
OUT = REPORTS / "prueba_final"
PF = FEATURES / "prueba_final"
SCRATCH_ENSAYO = FEATURES / "ensayo"
BASELINES = ["dixon_coles", "dc_justo", "dc005", "catboost_pi"]
INPUTS = ["dc005", "dc006", "h1_tiros", "catboost_pi"]
NAMES = {"dixon_coles": "Dixon-Coles de referencia", "dc_justo": "DC-justo",
         "dc005": "DC-005", "catboost_pi": "CatBoost + pi"}


def _sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


# ------------------------------------------------------------------ predicciones (fase A / ensayo)

def predict_baselines_and_inputs(seasons: tuple[int, int],
                                 max_season: int) -> dict[str, pd.DataFrame]:
    """Predicciones con código e hiperparámetros congelados para `seasons` (walk-forward)."""
    from futbol.models import baselines as B
    from futbol.models import dc006, h1
    from futbol.models import dc_fair as D

    full = pd.read_parquet(FEATURES / "base.parquet")
    full = full[full["season"] <= max_season]
    out = {"dixon_coles": B.dixon_coles_predict(full, seasons),
           "catboost_pi": W.walk_forward(full, B.catboost_pi_fit_predict, seasons)}
    b = D.load_base(max_season)
    pj = json.loads((REPORTS / "dc_justo_params.json").read_text("utf-8"))
    p5 = json.loads((REPORTS / "dc005_params.json").read_text("utf-8"))
    p6 = json.loads((REPORTS / "dc006_params.json").read_text("utf-8"))
    parts = {"dc_justo": [], "dc005": [], "dc006": []}
    for lg in sorted(b["league"].unique()):
        parts["dc_justo"].append(D.predict(b, seasons, pj["xi"], pj["lam"], pj["o"], [lg],
                                           window_days=3 * 365, m=1.0, on_fail="fallback"))
        parts["dc005"].append(D.predict(b, seasons, p5["xi"], p5["lam"], p5["o"], [lg],
                                        window_days=None if p5["window"] is None
                                        else int(p5["window"]) * 365,
                                        m=p5["m"], on_fail="fallback"))
        parts["dc006"].append(dc006._predict(b, seasons, lg, p6["dc005"], p6["w_x"], p6["c1"],
                                             p6["c2"], p6["shot_lag_days"], on_fail="fallback"))
    for k, v in parts.items():
        out[k] = pd.concat(v, ignore_index=True)
    hp = json.loads((REPORTS / "h1_params_tiros.json").read_text("utf-8"))
    df = h1.prepare("tiros", max_season)
    out["h1_tiros"] = h1.run_filter(df, h1.Params(**hp), seasons)
    return out


def structural_checks(preds: dict[str, pd.DataFrame], ids: pd.Index) -> dict:
    """Sin resultados: filas, suma 1, NaN. Un NaN en un baseline detiene la fase A."""
    rep = {}
    for k, p in preds.items():
        q = p.set_index("match_id").reindex(ids)[["p_h", "p_d", "p_a"]].to_numpy()
        nan = int((~np.isfinite(q).all(axis=1)).sum())
        rep[k] = {"filas": int(len(p)), "esperadas": int(len(ids)), "nan": nan,
                  "max_desvio_suma": float(np.nanmax(np.abs(q.sum(axis=1) - 1)))}
        if k in BASELINES and (nan or len(p) != len(ids)):
            raise RuntimeError(f"Baseline {k} con NaN o filas faltantes: {rep[k]}")
    return rep


def merged(name: str, new: pd.DataFrame, seasons: tuple[int, int],
           old_dir: Path = FEATURES) -> pd.DataFrame:
    """Predicciones previas (≤ temporada previa a `seasons`) + las nuevas de `seasons`.
    `old_dir` = FEATURES (desarrollo) o PF (desarrollo + prueba final, ficha 012)."""
    src = old_dir / f"preds_{name}.parquet"
    frozen = json.loads((REPORTS / "modelo_puro.json").read_text("utf-8"))["sha256"]
    if old_dir == FEATURES:
        if f"{name}.parquet" in frozen and _sha(src) != frozen[f"{name}.parquet"]:
            raise RuntimeError(f"preds_{name}.parquet no coincide con modelo_puro.json")
    else:
        man = json.loads((OUT / "fase_a_manifest.json").read_text("utf-8"))["sha256"]
        if _sha(src) != man[f"preds_{name}.parquet"]:
            raise RuntimeError(f"preds_{name}.parquet no coincide con la fase A")
    old = pd.read_parquet(src)
    b = pd.read_parquet(FEATURES / "base.parquet", columns=["match_id", "season"])
    keep = old["match_id"].isin(b.loc[b["season"] < seasons[0], "match_id"])
    return pd.concat([old[keep], new], ignore_index=True)


def run_pipeline(seasons: tuple[int, int], max_season: int, dest: Path,
                 old_dir: Path = FEATURES) -> dict:
    """Todo el flujo de 008/009 sobre `seasons`; escribe predicciones en `dest`."""
    from futbol.models import market_layer as ML
    from futbol.models import stack as S

    dest.mkdir(parents=True, exist_ok=True)
    sel = json.loads((REPORTS / "modelo_puro.json").read_text("utf-8"))
    decl, use_h2 = sel["declarado"], sel["use_h2"]
    b = pd.read_parquet(FEATURES / "base.parquet", columns=["match_id", "season"])
    ids = pd.Index(b.loc[b["season"].between(*seasons), "match_id"])
    new = predict_baselines_and_inputs(seasons, max_season)
    for k, v in new.items():
        merged(k, v, seasons, old_dir).to_parquet(dest / f"preds_{k}.parquet", index=False)
    if use_h2:
        from futbol.features import h2
        h2.build_all(max_season).to_parquet(dest / "h2_features.parquet", index=False)
    tab = S.load_inputs(max_season, use_h2, preds_dir=dest)
    pred, log = S.season_predictions(tab, list(range(S.FIRST_PRED, seasons[1] + 1)), use_h2)
    stack_preds = {}
    for c in S.CANDIDATES:
        p = pred[[f"{c}_h", f"{c}_d", f"{c}_a"]].rename(columns=lambda k: "p_" + k[-1])
        stack_preds[c] = p.reset_index()
        stack_preds[c].to_parquet(dest / f"preds_{c}.parquet", index=False)
    if decl in S.CANDIDATES:
        puro = stack_preds[decl]
    else:
        puro = pd.read_parquet(dest / f"preds_{decl}.parquet")
    puro.to_parquet(dest / "preds_declarado.parquet", index=False)
    mk = ML.load_market(max_season)
    blend, bparams = ML.blend_walkforward(mk, puro.set_index("match_id"),
                                          list(range(2018, seasons[1] + 1)))
    blend.reset_index().to_parquet(dest / "preds_mezcla.parquet", index=False)
    checks = structural_checks({**new, "declarado": puro[puro["match_id"].isin(ids)]}, ids)
    manifest = {"seasons": list(seasons), "declarado": decl, "use_h2": use_h2,
                "commit": _git("rev-parse", "HEAD"),
                "generado_utc": datetime.now(UTC).isoformat(timespec="seconds"),
                "controles": checks, "stack_log": {c: log[c] for c in log},
                "fallback": {k: int(v["fallback"].sum()) for k, v in new.items()
                             if "fallback" in v},
                "base_parquet_sha256": _sha(FEATURES / "base.parquet"),
                "mezcla_params": bparams,
                "sha256": {f.name: _sha(f) for f in sorted(dest.glob("*.parquet"))}}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False),
                                        "utf-8")
    return manifest


# ------------------------------------------------------------------------------ evaluación

def _n(x: float, nd: int = 5, sign: bool = True) -> str:
    return (f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}").replace(".", ",")


def _ci_str(lo: float, hi: float, nd: int = 5) -> str:
    return f"[{lo:+.{nd}f}; {hi:+.{nd}f}]".replace(".", ",")


def bronze_sentence(model: str, rows: list[dict]) -> str:
    ok = all(r["hi"] < 0 and r["d_rps"] <= 0 for r in rows)
    d5 = next(r for r in rows if r["baseline"] == "dc005")
    if ok:
        return (f"En la prueba final (2024/25–2025/26), {model} le gana a los cuatro baselines "
                f"congelados (Δ contra DC-005 = {_n(d5['d'])} {_ci_str(d5['lo'], d5['hi'])}): "
                "Bronce.")
    parts = []
    any_worse = False
    for r in rows:
        fails = []
        if not r["hi"] < 0:
            fails.append("IC")
        if not r["d_rps"] <= 0:
            fails.append("RPS")
        s = (f"{NAMES[r['baseline']]}: Δ = {_n(r['d'])} {_ci_str(r['lo'], r['hi'])}, "
             f"Δ RPS = {_n(r['d_rps'])}")
        s += f" (falla: {' y '.join(fails)})" if fails else " (cumple)"
        if r["lo"] > 0:
            any_worse = True
            s += f"; queda peor que {NAMES[r['baseline']]}"
        parts.append(s)
    txt = (f"En la prueba final, {model} no le gana a todos los baselines congelados; no "
           f"alcanza Bronce. " + " · ".join(parts) + ".")
    if not any_worse:
        txt += (" La potencia esperada era ≈ 0,0035 contra DC-005; no concluyo que no haya "
                "ventaja.")
    return txt


def to_jsonable(o):
    """Para json.dumps: numpy bool/int/float y arrays (auditoría B1)."""
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(f"No serializable: {type(o)}")


def evaluate(seasons: tuple[int, int], src: Path, man: dict) -> tuple[dict, str]:
    from futbol.models import market_layer as ML

    sel = json.loads((REPORTS / "modelo_puro.json").read_text("utf-8"))
    decl = sel["declarado"]
    base = pd.read_parquet(FEATURES / "base.parquet")
    base = base[base["season"].between(*seasons)].set_index("match_id")
    ref = base[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    samp = base[base["y"].notna() & np.isfinite(ref).all(axis=1)]
    y = samp["y"].astype(int).to_numpy()
    blocks = samp["matchweek_block"].to_numpy()

    def probs(name):
        return pd.read_parquet(src / f"preds_{name}.parquet").set_index("match_id") \
            .reindex(samp.index)[["p_h", "p_d", "p_a"]].to_numpy()

    from futbol.models.stack import invalid_to_uniform
    pdecl, n_bad = invalid_to_uniform(probs("declarado"))
    ll_d, rps_d = logloss_rows(pdecl, y), rps_rows(pdecl, y)
    close = samp[["p_ref_close_h", "p_ref_close_d", "p_ref_close_a"]].to_numpy()
    ll_c = logloss_rows(close, y)
    rows = []
    for bname in BASELINES:
        pb_ = probs(bname)
        if not np.isfinite(pb_).all():
            raise RuntimeError(f"Baseline {bname} con NaN en la muestra")
        d = ll_d - logloss_rows(pb_, y)
        e, lo, hi = block_bootstrap(d, blocks, n=2000, seed=0)
        _, lo10, hi10, _ = paired(d, blocks, n=10_000, seed=0)
        drps = float((rps_d - rps_rows(pb_, y)).mean())
        per = {int(s): float(d[(samp["season"] == s).to_numpy()].mean())
               for s in range(seasons[0], seasons[1] + 1)}
        rows.append({"baseline": bname, "d": float(e), "lo": float(lo), "hi": float(hi),
                     "lo_B10000": float(lo10), "hi_B10000": float(hi10), "d_rps": drps,
                     "por_temporada": per})
    bronze = bool(all(r["hi"] < 0 and r["d_rps"] <= 0 for r in rows))
    # Plata, condición 1 (muestra de Bronce)
    gap = float(ll_d.mean() / ll_c.mean() - 1)
    sk, slo, shi = ratio_ci(ll_d, ll_c, blocks)
    gap_ci = (float(-shi), float(-slo))
    gap_season = {int(s): float(ll_d[m].mean() / ll_c[m].mean() - 1)
                  for s in range(seasons[0], seasons[1] + 1)
                  if (m := (samp["season"] == s).to_numpy()).any()}
    # Plata, condición 2 (muestra usable)
    mk = ML.load_market(seasons[1])
    mk = mk[mk["season"].between(*seasons)]
    bl = pd.read_parquet(src / "preds_mezcla.parquet").set_index("match_id")
    u = mk[mk["usable"] & mk["y"].notna()]
    u = u[bl.reindex(u.index)["m1_h"].notna().to_numpy()]
    yu, bu = u["y"].astype(int).to_numpy(), u["matchweek_block"].to_numpy()
    llm = logloss_rows(u[[f"p_avg_pre_shin_{k}" for k in "hda"]].to_numpy(), yu)
    ll0 = logloss_rows(bl.loc[u.index, ["m0_h", "m0_d", "m0_a"]].to_numpy(), yu)
    ll1 = logloss_rows(bl.loc[u.index, ["m1_h", "m1_d", "m1_a"]].to_numpy(), yu)
    c2a = block_bootstrap(ll1 - llm, bu, n=2000, seed=0)
    c2b = block_bootstrap(ll1 - ll0, bu, n=2000, seed=0)
    w_test = {s: man["mezcla_params"][str(s)]["m1"]["w"]
              for s in range(seasons[0], seasons[1] + 1)}
    c2c = bool(all(w > 0 for w in w_test.values()))
    silver = bool(gap < 0.01 and c2a[2] < 0 and c2b[2] < 0 and c2c)
    # Pinnacle pre en la primera temporada (descriptivo)
    ps = base.loc[u.index, ["p_ps_pre_shin_h", "p_ps_pre_shin_d", "p_ps_pre_shin_a"]].to_numpy()
    okps = np.isfinite(ps).all(axis=1) & (u["season"] == seasons[0]).to_numpy()
    ps_desc = {"n": int(okps.sum()),
               "logloss_pinnacle_pre": float(logloss_rows(ps[okps], yu[okps]).mean())
               if okps.any() else None,
               "logloss_promedio_pre": float(llm[okps].mean()) if okps.any() else None}
    # Oro
    bets = ML.h5_bets(mk[mk["y"].notna()], bl)
    gold_s = ML.bet_summary(bets, mk[mk["y"].notna()])
    n = gold_s["n"]
    gold = bool(n >= 500 and gold_s["clv_ic"][0] > 0)
    # Redacciones pre-escritas
    f_bronze = bronze_sentence(decl, rows)
    f_silver = (f"El modelo puro queda a {_n(gap * 100, 2, False)} % del log-loss del cierre de "
                f"referencia [{_n(gap_ci[0] * 100, 2, False)}; {_n(gap_ci[1] * 100, 2, False)}] %. "
                "La mezcla con el mercado pre "
                f"{'mejora' if c2a[2] < 0 else 'no mejora'} al mercado pre "
                f"(Δ = {_n(c2a[0])} {_ci_str(c2a[1], c2a[2])}) y "
                f"{'agrega' if c2b[2] < 0 else 'no agrega'} información sobre el mercado "
                f"recalibrado (Δ M1 − M0 = {_n(c2b[0])} {_ci_str(c2b[1], c2b[2])}); w = "
                + " y ".join(f"{_n(w, 3)} ({s}/{(s + 1) % 100:02d})" for s, w in w_test.items())
                + ". ")
    fails = [x for x, ok in (("1", gap < 0.01), ("2a", c2a[2] < 0), ("2b", c2b[2] < 0),
                             ("2c", c2c)) if not ok]
    f_silver += "Plata." if silver else f"No alcanza Plata: falla la condición {', '.join(fails)}."
    if n == 0:
        f_gold = "La regla no hizo ninguna apuesta."
    elif n < 500:
        f_gold = (f"Hubo {n} apuestas, menos de 500: no se reclama Oro. El CLV de "
                  f"{_n(gold_s['clv'] * 100, 2)} % [{_n(gold_s['clv_ic'][0] * 100, 2)}; "
                  f"{_n(gold_s['clv_ic'][1] * 100, 2)}] % es solo descriptivo.")
    else:
        f_gold = (f"Con la regla H5 hubo {n} apuestas de papel; CLV promedio = "
                  f"{_n(gold_s['clv'] * 100, 2)} % [{_n(gold_s['clv_ic'][0] * 100, 2)}; "
                  f"{_n(gold_s['clv_ic'][1] * 100, 2)}] %. {'Oro' if gold else 'No alcanza Oro'}. "
                  f"Contra 2.000 estrategias al azar queda en el percentil "
                  f"{gold_s['percentil_clv_azar']:.0f}.")
    res = {"seasons": list(seasons), "declarado": decl, "n_bronce": int(len(y)),
           "predicciones_invalidas_declarado": n_bad,
           "logloss": {"declarado": float(ll_d.mean()), "cierre": float(ll_c.mean())},
           "bronce": {"cumple": bronze, "comparaciones": rows},
           "plata": {"cumple": silver, "brecha_cierre": gap, "brecha_ic": gap_ci,
                     "brecha_por_temporada": gap_season, "n_usable": int(len(yu)),
                     "m1_menos_mercado": [float(x) for x in c2a],
                     "m1_menos_m0": [float(x) for x in c2b], "w_prueba": w_test,
                     "pinnacle_pre_descriptivo": ps_desc},
           "oro": {"cumple": gold, **gold_s},
           "frases": {"bronce": f_bronze, "plata": f_silver, "oro": f_gold}}
    md = ["# Prueba final (fichas 008 y 009)" if seasons[0] >= 2024 else
          f"# Ensayo general (pseudo-prueba {seasons[0]}–{seasons[1]}; descriptivo)", "",
          f"Modelo puro declarado: **{decl}** · n = {len(y)} · predicciones inválidas del "
          f"declarado: {n_bad}", "", "## Bronce", "", f_bronze, "",
          pd.DataFrame([{k: v for k, v in r.items() if k != "por_temporada"} for r in rows])
          .to_markdown(index=False, floatfmt=".5f"), "",
          "Δ log-loss por temporada (descriptivo):", "",
          pd.DataFrame({NAMES[r["baseline"]]: r["por_temporada"] for r in rows})
          .to_markdown(floatfmt=".5f"), "",
          "## Plata", "", f_silver, "",
          "Brecha con el cierre por temporada: " + " · ".join(
              f"{k}: {_n(v * 100, 2, False)} %" for k, v in gap_season.items()), "",
          f"Pinnacle pre (descriptivo, {seasons[0]}): {ps_desc}", "",
          "## Oro", "", f_gold, "", "```json",
          json.dumps(gold_s, indent=1, ensure_ascii=False, default=to_jsonable), "```", ""]
    return res, "\n".join(md)


# ------------------------------------------------------------------------------ comandos

def ensayo_cmd() -> None:
    seasons, dest = (2022, 2023), SCRATCH_ENSAYO
    man = run_pipeline(seasons, 2023, dest)
    # control: con la vía cerrada, los baselines reproducen sus predicciones de desarrollo
    ctrl = {}
    for k in BASELINES + INPUTS:
        old = pd.read_parquet(FEATURES / f"preds_{k}.parquet").set_index("match_id")
        new = pd.read_parquet(dest / f"preds_{k}.parquet").set_index("match_id")
        ids = new.index.intersection(old.index)
        b = pd.read_parquet(FEATURES / "base.parquet", columns=["match_id", "season"])
        ids = ids[ids.isin(b.loc[b["season"].between(*seasons), "match_id"])]
        diff = np.abs(new.loc[ids, ["p_h", "p_d", "p_a"]].to_numpy()
                      - old.loc[ids, ["p_h", "p_d", "p_a"]].to_numpy())
        ctrl[k] = {"n": int(len(ids)), "max_abs_diff": float(diff.max())}
    res, md = evaluate(seasons, dest, json.loads((dest / "manifest.json").read_text("utf-8")))
    res["control_reproduccion"] = ctrl
    (REPORTS / "prueba_final_ensayo.json").write_text(json.dumps(
        {"manifest": man, "resultado": res}, indent=1, ensure_ascii=False,
        default=to_jsonable), "utf-8")
    (REPORTS / "prueba_final_ensayo.md").write_text(
        md + "\n## Control de reproducción (vía cerrada)\n\n```json\n"
        + json.dumps(ctrl, indent=1) + "\n```\n", "utf-8")
    print(md)
    print(json.dumps(ctrl, indent=1))


def predecir_cmd() -> None:
    if (OUT / "miradas.json").exists():
        sys.exit("Ya hubo una mirada a la prueba final: no se regenera nada.")
    with W.final_test_open(CONFIRM):
        man = run_pipeline(W.TEST, W.TEST[1], PF)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fase_a_manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False),
                                              "utf-8")
    print(json.dumps(man["controles"], indent=1))
    print("Fase A lista. Commit y push de reports/prueba_final/fase_a_manifest.json antes de la "
          "fase B.")


def preflight(man: dict, git=None) -> None:
    """Todo lo que la fase B necesita, comprobado ANTES de registrar la mirada (auditoría M1/M2).
    No lee ninguna métrica ni resultado."""
    git = git or _git
    for name, h in man["sha256"].items():
        if _sha(PF / name) != h:
            raise RuntimeError(f"{name} no coincide con el manifiesto de la fase A")
    if _sha(FEATURES / "base.parquet") != man["base_parquet_sha256"]:
        raise RuntimeError("base.parquet cambió desde la fase A")
    for s in range(W.TEST[0], W.TEST[1] + 1):
        if str(s) not in man["mezcla_params"]:
            raise RuntimeError(f"Faltan parámetros de la mezcla para {s}")
    for k in BASELINES + ["declarado"]:
        c = man["controles"].get(k)
        if c is None or (k in BASELINES and c["nan"]):
            raise RuntimeError(f"Control estructural ausente o con NaN: {k}")
    git("fetch", "-q")
    git("pull", "--rebase", "-q")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Hay cambios sin commitear en el repo")
    git("ls-files", "--error-unmatch", "reports/prueba_final/fase_a_manifest.json")
    if git("rev-parse", "HEAD") != git("rev-parse", "@{u}"):
        raise RuntimeError("HEAD no coincide con el remoto: falta push")


def register_look(out: Path, record: dict, git=None, tries: int = 3) -> bool:
    """Escribe miradas.json, commit y push con reintentos (pull --rebase entre intentos).
    Si el push no sale, deshace el registro (no se leyó ninguna métrica) y devuelve False."""
    git = git or _git
    mir = out / "miradas.json"
    mir.write_text(json.dumps(record, indent=2), "utf-8")
    git("add", str(mir))
    git("commit", "-m", "Prueba final: mirada 1 registrada antes de calcular métricas\n\n"
        "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    for _ in range(tries):
        try:
            git("push", "-q")
            return True
        except subprocess.CalledProcessError:
            try:
                git("pull", "--rebase", "-q")
            except subprocess.CalledProcessError:
                break
    git("reset", "--soft", "HEAD~1")
    git("restore", "--staged", str(mir))
    mir.unlink()
    return False


def evaluar_cmd(confirm: str, git=None) -> None:
    git = git or _git
    if confirm != CONFIRM:
        sys.exit("Falta la confirmación exacta.")
    if (OUT / "miradas.json").exists():
        sys.exit("Ya hubo una mirada a la prueba final. No se repite.")
    man = json.loads((OUT / "fase_a_manifest.json").read_text("utf-8"))
    preflight(man, git)
    sel = json.loads((REPORTS / "modelo_puro.json").read_text("utf-8"))
    record = {"miradas": 1, "fecha_utc": datetime.now(UTC).isoformat(timespec="seconds"),
              "declarado": sel["declarado"], "commit": git("rev-parse", "HEAD"),
              "fase_a": man["commit"]}
    if not register_look(OUT, record, git):
        sys.exit("No se pudo subir el registro de la mirada: se deshizo y no se leyó ninguna "
                 "métrica. Reintentar.")
    try:
        with W.final_test_open(CONFIRM):
            res, md = evaluate(W.TEST, PF, man)
    except Exception:
        import traceback
        (OUT / "error.txt").write_text(traceback.format_exc(), "utf-8")
        raise
    (OUT / "informe.md").write_text(md, "utf-8")
    print(md)
    (OUT / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False,
                                                   default=to_jsonable), "utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ensayo", "predecir", "evaluar"])
    ap.add_argument("--confirmo", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    {"ensayo": ensayo_cmd, "predecir": predecir_cmd,
     "evaluar": lambda: evaluar_cmd(a.confirmo)}[a.cmd]()


if __name__ == "__main__":
    main()
