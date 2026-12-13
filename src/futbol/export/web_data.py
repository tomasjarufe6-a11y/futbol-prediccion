"""JSON de la web (fase A7): `python -m futbol.export.web_data`.

Escribe en `web/public/data/` (contrato en `web/public/data/SCHEMA.md`):
  - upcoming.json     última ventana sellada de verdad (nunca un ensayo; sin sello real:
                      `matches: []` y `status: "sin_sello"`);
  - record.json       todas las predicciones selladas con enlace al commit, resultado y métricas;
  - metrics.json      `live` (desde predicciones liquidadas; `live.challenger`, las mismas métricas
                      del challenger sellado en `predictions/challenger/`, A.8) y
                      `validation` (copiada SOLO de los
                      informes ya auditados en reports/; aquí no se calcula ninguna métrica nueva
                      de validación y nada de 2024/25–2025/26 entra), y `final_test`
                      (copiado SOLO de reports/prueba_final/resultado.json y correctiva_r3.json,
                      más la frase pública definitiva de la ficha 008);
  - experiments.json  fichas de docs/experimentos/.
Nunca exporta CSV ni filas crudas de Football-Data ni cuotas crudas de The Odds API: solo
predicciones, métricas y agregados propios.

Antes de exportar un sello verifica que `predictions/AAAA-MM-DD.json` sigue idéntico al contenido
del commit que lo agregó (`git show <sha>:<ruta>`); si difiere, falla (`SealTampered`).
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

from futbol.config import REPORTS, ROOT, season_label
from futbol.live.predict import CHALLENGER_SUBDIR, PREDICTIONS
from futbol.models.walkforward import TEST, VALID

WEB_DATA = ROOT / "web" / "public" / "data"
EXPERIMENTS = ROOT / "docs" / "experimentos"
DEFAULT_REPO = "tomasjarufe6-a11y/futbol-prediccion"
FINAL_TEST_SEASONS = TEST
VALIDATION_LABEL = f"{season_label(VALID[0])}–{season_label(VALID[1])}"
# Ficha de cada modelo de la validación y si cumple el criterio pre-registrado de esa ficha.
# None = la ficha no tiene criterio sobre ese modelo (baseline o referencia).
MODEL_CARDS = {
    "mercado_pre": {"ficha": "001", "cumple_criterio": None},
    "mercado_cierre": {"ficha": "001", "cumple_criterio": None},
    "dixon_coles": {"ficha": None, "cumple_criterio": None},
    "catboost_pi": {"ficha": None, "cumple_criterio": None},
    "h1_tiros": {"ficha": "003", "cumple_criterio": True},
    "dc_justo": {"ficha": "004", "cumple_criterio": None},
    "dc005": {"ficha": "005", "cumple_criterio": None},
    "dc006": {"ficha": "006", "cumple_criterio": False},
}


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


class SealTampered(RuntimeError):
    """El archivo sellado ya no es idéntico al del commit que lo agregó."""


def seal_commit(path: Path) -> str | None:
    """Commit que agregó el archivo sellado (solo lectura de git; None si no hay git o el
    archivo no está commiteado)."""
    try:
        r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%H", "--", path.name],
                           cwd=path.parent, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    shas = r.stdout.split()
    return shas[-1] if r.returncode == 0 and shas else None


def committed_content(path: Path, sha: str) -> bytes:
    """`git show <sha>:./<archivo>` (ruta relativa a la carpeta del archivo)."""
    r = subprocess.run(["git", "show", f"{sha}:./{path.name}"], cwd=path.parent,
                       capture_output=True, timeout=30)
    if r.returncode != 0:
        raise SealTampered(f"No pude leer {path.name} en el commit {sha}: "
                           f"{r.stderr.decode('utf-8', 'replace')[:200]}")
    return r.stdout


def verify_seal(path: Path) -> str | None:
    """SHA del commit que selló `path`, tras comprobar que el contenido actual es idéntico al de
    ese commit (finales de línea normalizados, por autocrlf). None si no está commiteado."""
    sha = seal_commit(path)
    if sha is None:
        return None
    norm = lambda b: b.replace(b"\r\n", b"\n")  # noqa: E731
    if norm(path.read_bytes()) != norm(committed_content(path, sha)):
        raise SealTampered(f"{path} difiere del contenido sellado en el commit {sha}: un sello "
                           "nunca se modifica")
    return sha


def _sealed(pred_dir: Path) -> list[tuple[Path, dict, str | None]]:
    """(ruta, documento, commit del sello verificado) de cada archivo sellado."""
    return [(p, json.loads(p.read_text("utf-8")), verify_seal(p))
            for p in sorted(pred_dir.glob("????-??-??.json"))]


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


def upcoming(sealed: list[tuple[Path, dict, str | None]]) -> dict:
    """Solo a partir de un sello real: un ensayo (`dry_run`) nunca llega a la web."""
    real = [t for t in sealed if not t[1].get("dry_run")]
    if not real:
        return {"generated_utc": _now(), "status": "sin_sello", "decision_utc": None,
                "window_end_utc": None, "model_version": None, "commit": None,
                "commit_url": None, "dry_run": False, "matches": []}
    path, doc, sha = max(real, key=lambda t: t[1]["decision_utc"])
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
    return {"generated_utc": _now(), "status": "sellado", "decision_utc": doc["decision_utc"],
            "window_end_utc": doc.get("window_end_utc"), "model_version": doc["model_version"],
            "commit": sha or doc.get("commit"),
            "commit_url": _commit_url(doc.get("repository"), sha or doc.get("commit")),
            "dry_run": bool(doc.get("dry_run", False)), "matches": matches}


# ---------------------------------------------------------------- record + live
def record(pred_dir: Path, sealed: list[tuple[Path, dict, str | None]],
           prefix: str = "predictions/", settled_dir: Path | None = None) -> list[dict]:
    settled_dir = settled_dir or pred_dir / "settled"
    out = []
    for path, doc, sha in sealed:
        if doc.get("dry_run"):
            continue  # un ensayo nunca entra al registro sellado
        st_path = settled_dir / path.name
        st = json.loads(st_path.read_text("utf-8")) if st_path.exists() else {"matches": []}
        by_id = {m["match_id"]: m for m in st["matches"]}
        kind = "seal" if sha else ("code" if doc.get("commit") else None)
        sha = sha or doc.get("commit")
        for m in doc["matches"]:
            s = by_id.get(m["match_id"], {})
            clv = s.get("clv")
            out.append({
                "match_id": m["match_id"], "league": m["league"], "kickoff_utc": m["kickoff_utc"],
                "home": m["home"], "away": m["away"], "decision_utc": doc["decision_utc"],
                "model_version": doc["model_version"], "sealed_file": f"{prefix}{path.name}",
                "commit": sha, "commit_kind": kind,
                "commit_url": _commit_url(doc.get("repository"), sha),
                "dry_run": bool(doc.get("dry_run", False)),
                "status": s.get("status", "pending"), "result": s.get("result"),
                "p_model": m["p_model"], "p_market_pre": m.get("p_market"),
                "p_market_pre_source": m.get("market_source"),
                "p_market_pre_snapshot_utc": m.get("market_snapshot_utc"),
                "p_market_close": s.get("p_market_close"), "close_source": s.get("close_source"),
                "close_snapshot_utc": s.get("close_snapshot_utc"),
                "close_minutes_before": s.get("close_minutes_before"),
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


def challenger_metrics(pred_dir: Path) -> dict:
    """Mismas métricas que `live`, para el challenger (A.8). Sus sellos se verifican igual que
    los del champion; un ensayo o un sello con `status: "error"` no aporta partidos."""
    cdir = pred_dir / CHALLENGER_SUBDIR
    sealed = _sealed(cdir) if cdir.is_dir() else []
    real = [t for t in sealed if not t[1].get("dry_run")]
    rec = record(cdir, sealed, f"predictions/{CHALLENGER_SUBDIR}/",
                 pred_dir / "settled" / CHALLENGER_SUBDIR)
    versions = sorted({d.get("model_version") for _, d, _ in real if d.get("model_version")})
    return {"model": real[-1][1].get("model") if real else None, "model_versions": versions,
            "n_sealed": len(real), "n_errors": sum(d.get("status") == "error" for _, d, _ in real),
            **live_metrics(rec)}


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
        "models": [{"model": k, "logloss": v["log_loss"], "rps": v["rps"],
                    **MODEL_CARDS.get(k, {"ficha": None, "cumple_criterio": None})}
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


# ---------------------------------------------------------------- final_test (solo informes)
FINAL_DIR = REPORTS / "prueba_final"
FINAL_CARD = EXPERIMENTS / "008-combinador-modelo-puro.md"
FINAL_RESERVATION = ("Un insumo (H1-tiros) usaba tiros sin el rezago de publicación; la versión "
                     "corregida da lo mismo.")
_PUBLIC_PHRASE = "**Frase pública definitiva:**"


def public_phrase(text: str) -> str | None:
    """Primera cita del párrafo que empieza con `**Frase pública definitiva:**`."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith(_PUBLIC_PHRASE)), None)
    if start is None:
        return None
    buf = []
    for ln in lines[start:]:
        if buf and not ln.strip():
            break
        buf.append(ln)
    m = re.search(r"[\"“]([^\"”]*)[\"”]", " ".join(buf)[len(_PUBLIC_PHRASE):])
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else None


def _season_label(seasons: list[int]) -> str:
    return "–".join(f"{s}/{(s + 1) % 100:02d}" for s in (min(seasons), max(seasons)))


def final_test(src: Path = FINAL_DIR, card: Path = FINAL_CARD) -> dict | None:
    """Prueba final (una sola mirada, ya auditada): copia de los JSON de reports/prueba_final/.
    No calcula nada; None si el resultado todavía no existe."""
    res_path, r3_path = src / "resultado.json", src / "correctiva_r3.json"
    if not res_path.exists():
        return None
    res = json.loads(res_path.read_text("utf-8"))
    r3 = json.loads(r3_path.read_text("utf-8")) if r3_path.exists() else None
    corrective = None if r3 is None else {
        "model": "s_log_r3", "n": r3["n"], "invalid": r3["invalidas"], "confirms": r3["confirma"],
        "logloss": r3["logloss"], "comparisons": r3["comparaciones"],
        "minus_declared": r3["s_log_r3_menos_s_log"], "phrase": r3["frase"]}
    return {
        "period": _season_label(res["seasons"]), "seasons": res["seasons"],
        "note": "Una sola mirada a la prueba final, auditada. Copiado de reports/prueba_final/; "
                "aquí no se calcula nada.",
        "sources": ["reports/prueba_final/resultado.json",
                    "reports/prueba_final/correctiva_r3.json",
                    f"docs/experimentos/{card.name}"],
        "declared_model": res["declarado"], "n": res["n_bronce"],
        "invalid": res["predicciones_invalidas_declarado"], "logloss": res["logloss"],
        "verdict": {"bronce": res["bronce"]["cumple"], "plata": res["plata"]["cumple"],
                    "oro": res["oro"]["cumple"]},
        "bronce": res["bronce"], "plata": res["plata"], "oro": res["oro"],
        "phrases": res["frases"], "corrective": corrective,
        "public_phrase": public_phrase(card.read_text("utf-8")) if card.exists() else None,
        "reservation": FINAL_RESERVATION,
    }


# ---------------------------------------------------------------- experiments
def _plain(s: str) -> str:
    s = re.sub(r"\*\*|`|\*", "", s)
    return re.sub(r"\s+", " ", s).strip()


_REPLACED_BY_NOTE = re.compile(r"queda\s+reemplazada\*{0,2}\s+por\s+la\s+de\s+la\s+ficha\s+(\d{3})")
_REPLACED_BY_LATER = re.compile(r"la\s+ficha\s+(\d{3})\s+los\s+reemplaza")
_REPLACES = re.compile(r"reemplaza\s+a\s+la\s+de\s+la\s+ficha\s+(\d{3})")
_FRASE = re.compile(r"\*\*Frase[^*]*\*\*")


def _status(lines: list[str]) -> str | None:
    """Texto de "- Estado:" sin notas en negrita posteriores (p. ej. "**Enmendada …")."""
    s = next((ln.split(":", 1)[1] for ln in lines if ln.startswith("- Estado:")), None)
    return None if s is None else s.split("**", 1)[0].strip().rstrip(".").strip()


def last_phrase(text: str) -> str | None:
    """Última "Frase" de la ficha (frase pública o regla pre-escrita): la cita más larga de su
    párrafo o viñeta."""
    ms = list(_FRASE.finditer(text))
    if not ms:
        return None
    buf = []
    for k, ln in enumerate(text[ms[-1].start():].splitlines()):
        if k and (not ln.strip() or ln.lstrip().startswith("- ") or ln.startswith("#")):
            break
        buf.append(ln)
    quotes = re.findall(r"[\"“]([^\"”]*)[\"”]", " ".join(buf))
    return _plain(max(quotes, key=len)) if quotes else None


def superseded(texts: dict[str, str]) -> dict[str, str]:
    """número → ficha que la reemplaza, por "Nota posterior" / "la ficha N los reemplaza" en la
    propia ficha o por "reemplaza a la de la ficha N" en una posterior."""
    out = {}
    for num, t in texts.items():
        for rx in (_REPLACED_BY_NOTE, _REPLACED_BY_LATER):
            for m in rx.finditer(re.sub(r"\s+", " ", t)):
                if m.group(1) != num:
                    out[num] = m.group(1)
        for m in _REPLACES.finditer(re.sub(r"\s+", " ", t)):
            if m.group(1) != num:
                out.setdefault(m.group(1), num)
    return out


def experiment_card(path: Path, texts: dict[str, str] | None = None) -> dict:
    """Estado: la línea "- Estado:". Resultado: "en curso" si la ficha está abierta; si no, la
    última frase vigente (siguiendo los reemplazos hasta la ficha que manda)."""
    text = path.read_text("utf-8")
    num = path.name[:3]
    texts = texts or {num: text}
    lines = text.splitlines()
    title = re.sub(r"^#\s*\d+\s*[—-]\s*", "", lines[0]).strip()
    status = _status(lines)
    rep_by = superseded(texts)
    vigente, seen = num, {num}
    while vigente in rep_by and rep_by[vigente] in texts and rep_by[vigente] not in seen:
        vigente = rep_by[vigente]
        seen.add(vigente)
    if status is None or status.lower().startswith("abierta"):
        result = "en curso"
    elif status.lower().startswith("diseñada"):
        result = "diseñada, sin correr"
    else:
        result = last_phrase(texts[vigente]) or _decision_sentence(texts[vigente])
    return {"number": num, "title": title, "status": status, "result": result,
            "result_from": vigente if vigente != num else None,
            "file": f"docs/experimentos/{path.name}"}


def _decision_sentence(text: str) -> str | None:
    """Respaldo sin "Frase": primera oración de la última sección "## Decisión"."""
    lines = text.splitlines()
    idx = [i for i, ln in enumerate(lines) if ln.strip() == "## Decisión"]
    if not idx:
        return None
    buf = []
    for ln in lines[idx[-1] + 1:]:
        if ln.startswith("## ") or (not ln.strip() and buf) or (ln.startswith("- ") and buf):
            break
        if ln.strip():
            buf.append(ln.removeprefix("- "))
    if not buf:
        return None
    s = _plain(" ".join(buf))
    m = next((m for m in re.finditer(r"\.(\s|$)", s) if m.start() >= 40), None)
    return s[:m.start() + 1].strip() if m else s


def experiments() -> list[dict]:
    paths = sorted(EXPERIMENTS.glob("[0-9][0-9][0-9]-*.md"))
    texts = {p.name[:3]: p.read_text("utf-8") for p in paths}
    return [experiment_card(p, texts) for p in paths]


# ---------------------------------------------------------------- main
def export(pred_dir: Path = PREDICTIONS, out: Path = WEB_DATA) -> list[Path]:
    sealed = _sealed(pred_dir)  # verifica cada sello contra su commit antes de exportar nada
    rec = record(pred_dir, sealed)
    up = upcoming(sealed)
    files = [_write(out / "upcoming.json", up), _write(out / "record.json", rec)]
    live = {**live_metrics(rec), "challenger": challenger_metrics(pred_dir)}
    files.append(_write(out / "metrics.json", {"generated_utc": _now(), "live": live,
                                               "validation": validation(),
                                               "final_test": final_test()}))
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
