"""Reporte automático de calidad de la tabla maestra (`make data-report`)."""

from __future__ import annotations

import pandas as pd

from futbol.config import INTERIM, REPORTS, TOP5

KEY_BOOKS = ["ps", "bfe", "avg", "max", "b365"]


def overround(df: pd.DataFrame, book: str, phase: str) -> pd.Series:
    cols = [f"odds_{book}_{phase}_{s}" for s in "hda"]
    if not all(c in df for c in cols):
        return pd.Series(float("nan"), index=df.index)
    return (1 / df[cols]).sum(axis=1, min_count=3)


def audit(df: pd.DataFrame) -> dict[str, int]:
    odds_cols = [c for c in df.columns if c.startswith("odds_")]
    o = df[odds_cols]
    issues = {
        "partidos_duplicados": int(df["match_id"].duplicated().sum()),
        "mismo_par_misma_temporada_repetido": int(
            df.duplicated(["league", "season", "home", "away"]).sum()),
        "fecha_invalida": int(df["date"].isna().sum()),
        "resultado_incoherente": int(
            (df["played"] & (df["ftr"] != pd.Series(
                ["H" if h > a else "A" if h < a else "D" for h, a in
                 zip(df["fthg"].fillna(-1), df["ftag"].fillna(-1), strict=True)],
                index=df.index))).sum()),
        "cuotas_menores_1_01": int((o < 1.01).sum().sum()),
        "cuotas_mayores_1000": int((o > 1000).sum().sum()),
    }
    for book in ("ps", "avg", "b365", "max"):
        for ph in ("pre", "close"):
            ov = overround(df, book, ph)
            if book == "max":
                continue  # el máximo de mercado puede tener margen negativo (arbitraje)
            issues[f"margen_negativo_{book}_{ph}"] = int((ov < 1.0).sum())
    return issues


def coverage(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (lg, season), g in df.groupby(["league", "season"]):
        r = {"liga": lg, "temporada": season, "partidos": len(g), "jugados": int(g.played.sum()),
             "hora": round(g.kickoff_utc.notna().mean(), 3),
             "tiros": round(g.hs.notna().mean(), 3),
             "xg": round(g.hxg.notna().mean(), 3)}
        for b in KEY_BOOKS:
            for ph in ("pre", "close"):
                c = f"odds_{b}_{ph}_h"
                r[f"{b}_{ph}"] = round(g[c].notna().mean(), 3) if c in g else 0.0
        r["ah_pre"] = round(g["ah_line_pre"].notna().mean(), 3) if "ah_line_pre" in g else 0.0
        r["ah_close"] = round(g["ah_line_close"].notna().mean(), 3) if "ah_line_close" in g else 0
        r["ou_ps_close"] = round(g["odds_ps_close_o25"].notna().mean(), 3)
        rows.append(r)
    return pd.DataFrame(rows)


def main() -> None:
    df = pd.read_parquet(INTERIM / "matches.parquet")
    cov = coverage(df)
    issues = audit(df)
    REPORTS.mkdir(exist_ok=True)
    cov.to_csv(REPORTS / "cobertura_football_data.csv", index=False)
    piv = cov.groupby("temporada")[[c for c in cov.columns if c not in ("liga", "temporada")]]
    by_season = piv.mean(numeric_only=True).round(2)
    by_season["partidos"] = cov.groupby("temporada")["partidos"].sum()
    by_season["jugados"] = cov.groupby("temporada")["jugados"].sum()
    lines = ["# Reporte de calidad — Football-Data (top 5)", "",
             f"Partidos: {len(df)} · jugados: {int(df.played.sum())} · ligas: "
             f"{', '.join(TOP5)}", "", "## Auditoría", ""]
    lines += [f"- {k}: {v}" for k, v in issues.items()]
    limp = INTERIM / "matches_limpieza.json"
    if limp.exists():
        import json
        lines += [f"- (limpieza en ingesta) {k}: {v}"
                  for k, v in json.loads(limp.read_text("utf-8")).items()]
    lines += ["", "## Cobertura por temporada (fracción de partidos con el dato, "
              "promedio de las 5 ligas)", "", by_season.to_markdown(), "",
              "Detalle por liga: `reports/cobertura_football_data.csv`."]
    (REPORTS / "calidad_datos.md").write_text("\n".join(lines), "utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
