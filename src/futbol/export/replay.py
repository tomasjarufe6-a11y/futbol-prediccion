"""Datos de la "Máquina del tiempo": `python -m futbol.export.replay`.

Escribe en `web/public/data/replay/` (contrato en `SCHEMA.md`): `index.json` y `{season}.json`.
Muestra, por fecha de decisión (`matchweek_block`) y liga, lo que el modelo puro S-log predijo
con información anterior a esa fecha (walk-forward), junto a DC-005, el mercado pre (promedio,
Shin) y el cierre. Temporadas 2019/20-2025/26 (año de inicio 2019-2025); 2026/27 NO entra.
Solo predicciones propias, probabilidades sin margen y resultados agregados: ninguna fila cruda
de Football-Data ni cuota cruda.

Muestra, igual que los informes: con cierre (`p_ref_close_*`); en validación además con mercado
pre (`p_avg_pre_shin_*`; excluye Torino-Fiorentina 2022-01-10). En prueba final el pre puede
faltar (`null`). El log-loss del pre se calcula solo con partidos `pre_odds_usable` (el pre se
toma unas 6 horas después de la decisión del modelo); `n_pre` cuenta esos partidos.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from futbol.config import REPORTS, ROOT

FEATURES = ROOT / "data" / "features"
OUT = ROOT / "web" / "public" / "data" / "replay"
FIRST_SEASON, LAST_SEASON = 2019, 2025
FINAL_TEST = (2024, 2025)
ROLE_VAL = "validación (aquí se eligió el modelo)"
ROLE_FINAL = "prueba final (una sola mirada)"
LEAGUES = {
    "E0": "Premier League",
    "SP1": "LaLiga",
    "D1": "Bundesliga",
    "I1": "Serie A",
    "F1": "Ligue 1",
}
NOTA_ROLES = ("2019/20–2023/24: validación, donde se eligió el modelo (cifras optimistas). "
              "2024/25–2025/26: prueba final, una sola mirada (ver reserva).")
# Partidos de la prueba final cuyo insumo H1-tiros cambia por el rezago (ficha 008, auditoría):
# no está guardado en ningún JSON de reports/, se copia de la ficha.
H1_AFFECTED = 685
OUTCOMES = ("H", "D", "A")
SETS = ("model", "dc005", "pre", "close")


def _num(x: float, nd: int) -> str:
    s = f"{abs(x):,.{nd}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if x < 0 else "") + s


def reserva() -> str:
    """Reserva de la prueba final, con números de reports/prueba_final/{resultado,correctiva_r3}."""
    from futbol.models.dc006 import LAG

    pf = REPORTS / "prueba_final"
    res = json.loads((pf / "resultado.json").read_text("utf-8"))
    cor = json.loads((pf / "correctiva_r3.json").read_text("utf-8"))

    def d005(comps: list[dict]) -> float:
        return next(c["d"] for c in comps if c["baseline"] == "dc005")

    n = cor["n"]
    if n != res["n_bronce"]:
        raise RuntimeError("correctiva_r3 y resultado con distinto n")
    s0, s1 = res["seasons"][0], res["seasons"][-1]
    return (f"En la prueba final ({_season_label(s0)}–{_season_label(s1)}), el insumo H1-tiros "
            f"del modelo usaba tiros sin el rezago de publicación de {LAG} días "
            f"({_num(H1_AFFECTED, 0)} de {_num(n, 0)} partidos). La versión corregida da lo mismo "
            f"(Δ contra DC-005 {_num(d005(cor['comparaciones']), 5)} en vez de "
            f"{_num(d005(res['bronce']['comparaciones']), 5)}).")


def _season_label(s: int) -> str:
    return f"{s}/{str(s + 1)[-2:]}"


def load() -> pd.DataFrame:
    base = pd.read_parquet(FEATURES / "base.parquet")
    base = base[base["season"].between(FIRST_SEASON, LAST_SEASON)]
    cols = ["match_id", "league", "season", "date", "home", "away", "fthg", "ftag", "ftr"]
    cols += ["matchweek_block"] + [f"p_ref_close_{o}" for o in "hda"]
    cols += [f"p_avg_pre_shin_{o}" for o in "hda"] + ["pre_odds_usable"]
    base = base[cols].dropna(subset=[f"p_ref_close_{o}" for o in "hda"])
    # Muestra de cada informe: validación exige también mercado pre; la prueba final solo cierre.
    no_pre = base[[f"p_avg_pre_shin_{o}" for o in "hda"]].isna().any(axis=1)
    base = base[~(no_pre & (base["season"] < FINAL_TEST[0]))]

    def pick(val_file: str, fin_file: str) -> pd.DataFrame:
        val = pd.read_parquet(FEATURES / val_file)[["match_id", "p_h", "p_d", "p_a"]]
        fin = pd.read_parquet(FEATURES / "prueba_final" / fin_file)[
            ["match_id", "p_h", "p_d", "p_a"]
        ]
        sea = base.set_index("match_id")["season"]
        val = val[val["match_id"].map(sea).between(FIRST_SEASON, FINAL_TEST[0] - 1)]
        fin = fin[fin["match_id"].map(sea).isin(FINAL_TEST)]
        return pd.concat([val, fin]).set_index("match_id")

    for tag, (vf, ff) in {
        "m": ("preds_s_log.parquet", "preds_declarado.parquet"),
        "dc": ("preds_dc005.parquet", "preds_dc005.parquet"),
    }.items():
        p = pick(vf, ff).rename(columns={f"p_{o}": f"{tag}_{o}" for o in "hda"})
        base = base.merge(p, left_on="match_id", right_index=True, how="inner")
    return base.sort_values(["matchweek_block", "date", "league", "match_id"]).reset_index(
        drop=True
    )


def _probs(df: pd.DataFrame, prefix: str) -> np.ndarray:
    return df[[f"{prefix}_{o}" for o in "hda"]].to_numpy(float)


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    y = df["ftr"].map({"H": 0, "D": 1, "A": 2}).to_numpy()
    idx = np.arange(len(df))
    sources = {
        "model": _probs(df, "m"),
        "dc005": _probs(df, "dc"),
        "pre": _probs(df, "p_avg_pre_shin"),
        "close": _probs(df, "p_ref_close"),
    }
    for k, p in sources.items():
        df[f"ll_{k}"] = -np.log(p[idx, y])
    # El pre se toma ~6 h después de la decisión: solo cuenta si el partido es `pre_odds_usable`.
    df.loc[~df["pre_odds_usable"].fillna(False).astype(bool), "ll_pre"] = np.nan
    df["hit_model"] = (sources["model"].argmax(1) == y).astype(int)
    df["hit_close"] = (sources["close"].argmax(1) == y).astype(int)
    return df


def _r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def _summary(g: pd.DataFrame) -> dict:
    n = len(g)
    out: dict = {"n": n, "logloss": {}, "logloss_sum": {}}
    for k in SETS:
        v = g[f"ll_{k}"].dropna()
        out["logloss"][k] = _r(v.mean()) if len(v) else None
        out["logloss_sum"][k] = round(float(v.sum()), 8)
    out["n_pre"] = int(g["ll_pre"].notna().sum())
    out["hits"] = {"model": int(g["hit_model"].sum()), "close": int(g["hit_close"].sum())}
    return out


def _match(r: pd.Series) -> dict:
    return {
        "league": r["league"],
        "date": str(r["date"]),
        "home": r["home"],
        "away": r["away"],
        "score": f"{int(r['fthg'])}-{int(r['ftag'])}",
        "result": r["ftr"],
        "p_model": [_r(r[f"m_{o}"]) for o in "hda"],
        "p_dc005": [_r(r[f"dc_{o}"]) for o in "hda"],
        "p_close": [_r(r[f"p_ref_close_{o}"]) for o in "hda"],
    }


def _cumulative(g: pd.DataFrame) -> dict:
    """Log-loss acumulado (media desde la primera fecha) tras cada fecha de decisión."""
    out: dict = {"dates": [], "n": []}
    for k in ("model", "dc005", "close"):
        out[k] = []
    s = {k: 0.0 for k in out if k not in ("dates", "n")}
    n = 0
    for d, gd in g.groupby("matchweek_block", sort=True):
        n += len(gd)
        out["dates"].append(str(d))
        out["n"].append(n)
        for k in s:
            s[k] += float(gd[f"ll_{k}"].sum())
            out[k].append(_r(s[k] / n))
    return out


def build(df: pd.DataFrame) -> tuple[dict, dict[int, dict]]:
    df = prepare(df)
    seasons: dict[int, dict] = {}
    index_seasons = []
    res = reserva()
    for s, gs in df.groupby("season"):
        s = int(s)
        role = ROLE_FINAL if s in FINAL_TEST else ROLE_VAL
        dates, idx_dates = [], []
        for d, gd in gs.groupby("matchweek_block", sort=True):
            summ = _summary(gd)
            leagues = {lg: _summary(gl) for lg, gl in gd.groupby("league", sort=True)}
            matches = [_match(r) for _, r in gd.iterrows()]
            dates.append({"date": str(d), **summ, "leagues": leagues, "matches": matches})
            idx_dates.append({"date": str(d), **summ, "leagues": sorted(leagues)})
        cum = {"all": _cumulative(gs)}
        cum.update({lg: _cumulative(gl) for lg, gl in gs.groupby("league", sort=True)})
        seasons[s] = {
            "season": s,
            "label": _season_label(s),
            "role": role,
            "reserva": res,
            "summary": _summary(gs),
            "cumulative": cum,
            "dates": dates,
        }
        index_seasons.append(
            {
                "season": s,
                "label": _season_label(s),
                "role": role,
                "file": f"{s}.json",
                "summary": _summary(gs),
                "dates": idx_dates,
            }
        )
    index = {
        "schema_version": 1,
        "reserva": res,
        "nota_roles": NOTA_ROLES,
        "leagues": [{"code": k, "name": v} for k, v in LEAGUES.items()],
        "models": {
            "model": "S-log (modelo puro declarado)",
            "dc005": "DC-005 (Dixon-Coles)",
            "pre": "Mercado pre (promedio, Shin)",
            "close": "Mercado al cierre (referencia)",
        },
        "seasons": index_seasons,
    }
    return index, seasons


def export() -> dict:
    index, seasons = build(load())
    OUT.mkdir(parents=True, exist_ok=True)
    for s, doc in seasons.items():
        (OUT / f"{s}.json").write_text(
            json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
    (OUT / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    return index


def main() -> None:
    index = export()
    total = sum(p.stat().st_size for p in OUT.glob("*.json"))
    n = sum(s["summary"]["n"] for s in index["seasons"])
    print(f"replay: {len(index['seasons'])} temporadas, {n} partidos, {total / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
