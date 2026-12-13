"""JSON de la web (fase A7): `python -m futbol.export.web_data`.

Escribe en `web/public/data/` (contrato en `web/public/data/SCHEMA.md`):
  - upcoming.json     última ventana sellada (modelo, mercado, cuota justa, diferencia);
  - record.json       todas las predicciones selladas con enlace al commit, resultado y métricas;
  - metrics.json      `live` (desde predicciones liquidadas) y `validation` (copiada SOLO de los
                      informes ya auditados en reports/; aquí no se calcula ninguna métrica nueva
                      de validación y nada de 2024/25–2025/26 entra);
  - experiments.json  fichas de docs/experimentos/.
Nunca exporta CSV ni filas crudas de Football-Data ni cuotas crudas de The Odds API: solo
predicciones, métricas y agregados propios.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from futbol.config import REPORTS, ROOT
from futbol.live.predict import PREDICTIONS

WEB_DATA = ROOT / "web" / "public" / "data"
EXPERIMENTS = ROOT / "docs" / "experimentos"
DEFAULT_REPO = "tomasjarufe6-a11y/futbol-prediccion"
FINAL_TEST_SEASONS = (2024, 2025)
VALIDATION_LABEL = "2019/20–2023/24"


# ---------------------------------------------------------------- utilidades
def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write(path: Path, obj) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, allow_nan=False) + "\n", "utf-8")
    return path


def _num(s: str):
    s = s.strip()
    if s.lower() in ("nan", ""):
        return None
    try:
        return int(s) if re.fullmatch(r"[+-]?\d+", s) else float(s)
    except ValueError:
        return s


def md_tables(text: str) -> list[tuple[str, list[dict]]]:
    """Tablas markdown → [(último encabezado anterior, filas)]. Valores numéricos convertidos."""
    out, heading, lines = [], "", text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("#"):
            heading = ln.lstrip("#").strip()
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$",
                                                                    lines[i + 1].strip()):
            cols = [c.strip() for c in ln.strip().strip("|").split("|")]
            rows = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                vals = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append({c or "grupo": _num(v) for c, v in zip(cols, vals, strict=False)})
                i += 1
            out.append((heading, rows))
            continue
        i += 1
    return out


def _no_final_test(rows: list[dict], keys=("grupo", "season", "temporada")) -> list[dict]:
    """Defensa extra: ninguna fila de una temporada de la prueba final."""
    for r in rows:
        for k in keys:
            if r.get(k) in FINAL_TEST_SEASONS:
                raise ValueError(f"Fila de la prueba final en un informe de validación: {r}")
    return rows


def _csv_records(path: Path) -> list[dict]:
    df = pd.read_csv(path).astype(object)
    df = df.where(df.notna(), None)
    return [{k: (round(v, 6) if isinstance(v, float) and abs(v) >= 1e-3 else v)
             for k, v in r.items()} for r in df.to_dict(orient="records")]


def _commit_url(repo: str | None, sha: str | None) -> str | None:
    return f"https://github.com/{repo or DEFAULT_REPO}/commit/{sha}" if sha else None


def seal_commit(path: Path) -> str | None:
    """Commit que agregó el archivo sellado (solo lectura de git; None si no hay git)."""
    try:
        r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%H", "--", str(path)],
                           cwd=ROOT, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    shas = r.stdout.split()
    return shas[-1] if r.returncode == 0 and shas else None


def _sealed(pred_dir: Path) -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text("utf-8"))) for p in sorted(pred_dir.glob("????-??-??.json"))]


# ---------------------------------------------------------------- upcoming
def refresh_market(doc: dict) -> dict:
    """Si ya existe el snapshot "decision" (16:00 UTC) del día de la decisión, muestra ese mercado
    en la web. El archivo sellado no se toca; el modelo nunca lo usa."""
    from futbol.live import fixtures as FX
    from futbol.live.market import fair_probs

    dec = pd.Timestamp(doc["decision_utc"])
    try:
        snaps = FX.list_snapshots()
    except OSError:
        return {}
    now = pd.Timestamp(datetime.now(UTC))
    dsn = {lg: s for lg, s in FX.latest_per_league(snaps, now, "decision").items()
           if dec.normalize() <= s.taken_utc < FX.next_decision(dec)}
    out = {}
    for lg, s in dsn.items():
        events = {ev["id"]: ev for ev in FX.read_snapshot(s)["data"]}
        for m in doc["matches"]:
            ev = events.get(m.get("event_id")) if m["league"] == lg else None
            if ev is not None and pd.Timestamp(m["kickoff_utc"]) > s.taken_utc:
                p, src = fair_probs(ev)
                if p is not None:
                    out[m["match_id"]] = (p, src, s.taken_utc.isoformat())
    return out


def upcoming(pred_dir: Path) -> dict:
    sealed = _sealed(pred_dir)
    if not sealed:
        return {"generated_utc": _now(), "decision_utc": None, "model_version": None,
                "commit": None, "dry_run": False, "matches": []}
    path, doc = max(sealed, key=lambda t: t[1]["decision_utc"])
    fresh = refresh_market(doc)
    matches = []
    for m in doc["matches"]:
        pmk, src, snap = m.get("p_market"), m.get("market_source"), m.get("market_snapshot_utc")
        if m["match_id"] in fresh:
            p, src, snap = fresh[m["match_id"]]
            pmk = {s: round(float(v), 6) for s, v in zip("hda", p, strict=True)}
        diff = None if pmk is None else {
            s: round(m["p_model"][s] - pmk[s], 6) for s in "hda"}
        matches.append({
            "match_id": m["match_id"], "league": m["league"], "kickoff_utc": m["kickoff_utc"],
            "home": m["home"], "away": m["away"], "p_model": m["p_model"], "p_market": pmk,
            "market_source": src, "market_snapshot_utc": snap, "fair_odds": m["fair_odds"],
            "lambda_home": m["lambda_home"], "lambda_away": m["lambda_away"], "diff": diff})
    sha = seal_commit(path)
    return {"generated_utc": _now(), "decision_utc": doc["decision_utc"],
            "window_end_utc": doc.get("window_end_utc"), "model_version": doc["model_version"],
            "commit": sha or doc.get("commit"),
            "commit_url": _commit_url(doc.get("repository"), sha or doc.get("commit")),
            "dry_run": bool(doc.get("dry_run", False)), "matches": matches}


# ---------------------------------------------------------------- record + live
def record(pred_dir: Path) -> list[dict]:
    out = []
    for path, doc in _sealed(pred_dir):
        if doc.get("dry_run"):
            continue  # un ensayo nunca entra al registro sellado
        st_path = pred_dir / "settled" / path.name
        st = json.loads(st_path.read_text("utf-8")) if st_path.exists() else {"matches": []}
        by_id = {m["match_id"]: m for m in st["matches"]}
        sha = seal_commit(path)
        kind = "seal" if sha else ("code" if doc.get("commit") else None)
        sha = sha or doc.get("commit")
        for m in doc["matches"]:
            s = by_id.get(m["match_id"], {})
            clv = s.get("clv")
            out.append({
                "match_id": m["match_id"], "league": m["league"], "kickoff_utc": m["kickoff_utc"],
                "home": m["home"], "away": m["away"], "decision_utc": doc["decision_utc"],
                "model_version": doc["model_version"], "sealed_file": f"predictions/{path.name}",
                "commit": sha, "commit_kind": kind,
                "commit_url": _commit_url(doc.get("repository"), sha),
                "dry_run": bool(doc.get("dry_run", False)),
                "status": s.get("status", "pending"), "result": s.get("result"),
                "p_model": m["p_model"], "p_market_pre": m.get("p_market"),
                "p_market_close": s.get("p_market_close"), "close_source": s.get("close_source"),
                "logloss": s.get("logloss_model"), "rps": s.get("rps_model"),
                "logloss_market_close": s.get("logloss_market_close"),
                "rps_market_close": s.get("rps_market_close"),
                "clv": None if clv is None else clv.get("clv")})
    return out


def _mean(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(float(np.mean(xs)), 6) if xs else None


def live_metrics(rec: list[dict]) -> dict:
    done = [r for r in rec if r["status"] == "settled" and not r["dry_run"]]
    both = [r for r in done if r["logloss_market_close"] is not None]

    def block(rows, both_rows):
        return {"n": len(rows), "n_with_market": len(both_rows),
                "logloss_model": _mean(r["logloss"] for r in rows),
                "rps_model": _mean(r["rps"] for r in rows),
                "logloss_model_same_matches": _mean(r["logloss"] for r in both_rows),
                "rps_model_same_matches": _mean(r["rps"] for r in both_rows),
                "logloss_market": _mean(r["logloss_market_close"] for r in both_rows),
                "rps_market": _mean(r["rps_market_close"] for r in both_rows)}

    by_date = []
    for dec in sorted({r["decision_utc"] for r in done}):
        rows = [r for r in done if r["decision_utc"] == dec]
        by_date.append({"decision_utc": dec, **block(rows, [r for r in rows if r in both])})
    return {**block(done, both), "market": "cierre propio (último snapshot antes del inicio), "
            "Pinnacle → Betfair Exchange → promedio, Shin", "by_date": by_date}


# ---------------------------------------------------------------- validation (solo informes)
def validation() -> dict:
    t5 = md_tables((REPORTS / "dc005_validacion.md").read_text("utf-8"))
    t6 = md_tables((REPORTS / "dc006_validacion.md").read_text("utf-8"))
    th1 = md_tables((REPORTS / "h1_validacion.md").read_text("utf-8"))
    models = {r["modelo"]: r for r in t5[0][1]}
    for r in t6[0][1]:
        models.setdefault(r["modelo"], r)
    n = re.search(r"n = (\d+) partidos", (REPORTS / "dc005_validacion.md").read_text("utf-8"))
    dc6 = (REPORTS / "dc006_validacion.md").read_text("utf-8")
    crit = [{"comparacion": "dc006 − dc005", "medida": m.group(1).strip(),
             "delta": None if m.group(2) is None else float(m.group(2)), "ic_95": m.group(3)}
            for m in re.finditer(r"^- (Δ [^:]+): (?:([+-]?\d\.\d+) )?(\[[^\]]+\])", dc6,
                                 re.M)]
    by = {h: rows for h, rows in th1}
    return {
        "period": VALIDATION_LABEL,
        "n": int(n.group(1)) if n else None,
        "note": "Copiado de informes auditados en reports/; no se calcula nada nuevo. Sin "
                "2024/25–2025/26 (prueba final intocable). Validación no ciega para DC-005.",
        "sources": ["reports/dc005_validacion.md", "reports/dc006_validacion.md",
                    "reports/h1_validacion.md", "reports/a3_mercado.md", "reports/a3_*.csv"],
        "models": [{"model": k, "logloss": v["log_loss"], "rps": v["rps"]}
                   for k, v in models.items()],
        "comparisons": {
            "dc005": t5[1][1],
            "h1_vs_dc005_dependence": t5[2][1],
            "dc006_criterion": crit,
            "h1": th1[0][1],
        },
        "h1_by_league": by.get("Log-loss por liga", []),
        "h1_by_season": _no_final_test(by.get("Log-loss por temporada", [])),
        "market_a3": {
            "period": "2012/13–2023/24 (Pinnacle desde 2012/13; promedio y Bet365 de cierre "
                      "desde 2019/20)",
            "devig_methods": _csv_records(REPORTS / "a3_metodos.csv"),
            "flb_slope": _csv_records(REPORTS / "a3_flb_pendiente.csv"),
            "flb_roi_by_odds": _csv_records(REPORTS / "a3_flb.csv"),
            "pre_vs_close": _csv_records(REPORTS / "a3_pre_vs_cierre.csv"),
        },
    }


# ---------------------------------------------------------------- experiments
def _plain(s: str) -> str:
    s = re.sub(r"\*\*|`|\*", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _first_sentence(s: str, min_len: int = 40) -> str:
    for m in re.finditer(r"\.(\s|$)", s):
        if m.start() >= min_len:
            return s[:m.start() + 1].strip()
    return s


def experiment_card(path: Path) -> dict:
    text = path.read_text("utf-8")
    lines = text.splitlines()
    title = re.sub(r"^#\s*\d+\s*[—-]\s*", "", lines[0]).strip()
    status = next((ln.split(":", 1)[1].strip() for ln in lines
                   if ln.startswith("- Estado:")), None)
    # última sección "## Decisión" (la de después del resultado); si no hay, la frase
    idx = [i for i, ln in enumerate(lines) if ln.strip() == "## Decisión"]
    line = None
    if idx:
        buf = []
        for ln in lines[idx[-1] + 1:]:
            if ln.startswith("## "):
                break
            if not ln.strip():
                if buf:
                    break
                continue
            if ln.startswith("- ") and buf:
                break
            buf.append(ln.removeprefix("- "))
        line = _first_sentence(_plain(" ".join(buf))) if buf else None
    if line is None:
        m = re.search(r"Frase[^\n]*\n?(.*?)(\n\n|$)", text, re.S)
        line = _first_sentence(_plain(m.group(0))) if m else None
    return {"number": path.name[:3], "title": title, "status": status, "result": line,
            "file": f"docs/experimentos/{path.name}"}


def experiments() -> list[dict]:
    return [experiment_card(p) for p in sorted(EXPERIMENTS.glob("[0-9][0-9][0-9]-*.md"))]


# ---------------------------------------------------------------- main
def export(pred_dir: Path = PREDICTIONS, out: Path = WEB_DATA) -> list[Path]:
    rec = record(pred_dir)
    up = upcoming(pred_dir)
    files = [_write(out / "upcoming.json", up), _write(out / "record.json", rec)]
    files.append(_write(out / "metrics.json", {"generated_utc": _now(),
                                               "live": live_metrics(rec),
                                               "validation": validation()}))
    files.append(_write(out / "experiments.json", experiments()))
    return files


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions-dir", type=Path,
                    default=Path(os.environ.get("PREDICTIONS_DIR") or PREDICTIONS))
    ap.add_argument("--out", type=Path, default=WEB_DATA)
    a = ap.parse_args()
    for f in export(a.predictions_dir, a.out):
        print(f)


if __name__ == "__main__":
    main()
