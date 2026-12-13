"""Predicción en vivo sellada (fase A7): `python -m futbol.live.predict`.

En un instante de decisión (viernes o martes 12:00 UTC, misma regla que el backtest):
  a) lee la historia propia `live_history.parquet` (repo privado; ningún job automático descarga
     de Football-Data, ver `live.history`);
  b) arma la base del vivo: partidos jugados con su día, y el fixture futuro desde el último
     snapshot de The Odds API (`live.fixtures`);
  c) predice los partidos de la ventana [decisión, siguiente decisión) con el champion del
     registro (`live.registry`), usando solo partidos de día < día de la decisión;
  d) agrega el mercado sin margen (Shin) del snapshot "decision" de ese día si ya existe, si no del
     último snapshot anterior a la ejecución, con la casa usada (Pinnacle → Betfair Exchange →
     promedio). El mercado NO entra al modelo: solo se muestra al lado;
  e) escribe `predictions/AAAA-MM-DD.json`. Ese archivo se commitea y el commit es el sello:
     si ya existe, aborta (nunca se sobrescribe).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from futbol.config import ROOT
from futbol.live import fixtures as FX
from futbol.live import history as H
from futbol.live import registry
from futbol.live.market import fair_probs

PREDICTIONS = ROOT / "predictions"
MAX_SNAPSHOT_AGE = pd.Timedelta(days=4)
SCHEMA_VERSION = 1


class AlreadySealed(FileExistsError):
    """Ya existe un archivo sellado para esa fecha de decisión."""


def _r(x: float | None, k: int = 6) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def _hda(p) -> dict[str, float] | None:
    return None if p is None else {s: _r(v) for s, v in zip("hda", p, strict=True)}


def sealed_path(out_dir: Path, decision: pd.Timestamp) -> Path:
    return out_dir / f"{decision:%Y-%m-%d}.json"


def write_sealed(path: Path, doc: dict) -> Path:
    """Escritura exclusiva: si el archivo existe, falla (modo 'x')."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
    except FileExistsError:
        raise AlreadySealed(f"{path} ya está sellado; no se sobrescribe") from None
    return path


def market_for(fixtures: pd.DataFrame, decision: pd.Timestamp, now: pd.Timestamp,
               snaps: list[FX.Snapshot]) -> tuple[dict[str, tuple], dict]:
    """match_id → (p, fuente, snapshot). Prefiere el snapshot "decision" del día de la decisión."""
    day_start = decision.normalize()
    dec_snaps = {lg: s for lg, s in FX.latest_per_league(snaps, now, "decision").items()
                 if s.taken_utc >= day_start}
    any_snaps = FX.latest_per_league(snaps, now)
    out, used = {}, {}
    for lg, F in fixtures.groupby("league"):
        s = dec_snaps.get(lg) or any_snaps.get(lg)
        if s is None:
            continue
        used[lg] = {"file": f"{s.path.parent.name}/{s.path.name}", "mode": s.mode,
                    "taken_utc": s.taken_utc.isoformat()}
        events = {ev["id"]: ev for ev in FX.read_snapshot(s)["data"]}
        for mid, eid in zip(F["match_id"], F["event_id"], strict=True):
            ev = events.get(eid)
            if ev is not None:
                p, src = fair_probs(ev)
                if p is not None:
                    out[mid] = (p, src, s)
    return out, used


def build_document(decision: pd.Timestamp, now: pd.Timestamp, spec: registry.ModelSpec,
                   hist: pd.DataFrame, fx: pd.DataFrame, fx_used: dict,
                   snaps: list[FX.Snapshot], dry_run: bool) -> dict:
    preds = spec.predict(hist, fx, decision).set_index("match_id")
    mkt, mkt_used = market_for(fx, decision, now, snaps)
    played = hist[hist["fthg"].notna()]
    cut = decision.tz_localize(None).normalize()
    matches = []
    for r in fx.itertuples():
        pr = preds.loc[r.match_id]
        pm = np.array([pr["p_h"], pr["p_d"], pr["p_a"]])
        mk = mkt.get(r.match_id)
        pmk = None if mk is None else mk[0]
        matches.append({
            "match_id": r.match_id, "league": r.league, "season": int(r.season),
            "kickoff_utc": r.kickoff_utc.isoformat(), "home": r.home, "away": r.away,
            "event_id": r.event_id,
            "p_model": _hda(pm), "lambda_home": _r(pr["lambda_h"], 4),
            "lambda_away": _r(pr["lambda_a"], 4),
            "fair_odds": _hda(1 / pm),
            "p_market": _hda(pmk), "market_source": None if mk is None else mk[1],
            "market_snapshot_utc": None if mk is None else mk[2].taken_utc.isoformat(),
            "diff": None if pmk is None else _hda(pm - pmk),
        })
    sha = os.environ.get("GITHUB_SHA") or None
    repo = os.environ.get("GITHUB_REPOSITORY") or None
    return {
        "schema_version": SCHEMA_VERSION,
        "dry_run": dry_run,
        "model": spec.name,
        "model_version": spec.model_version,
        "generated_utc": now.isoformat(),
        "decision_utc": decision.isoformat(),
        "window_end_utc": FX.next_decision(decision).isoformat(),
        "commit": sha,
        "repository": repo,
        "training": {
            "rule": "partidos jugados con día < día de la decisión",
            "n_played_before_decision": int((pd.to_datetime(played["date"]) < cut).sum()),
            "last_played_date": None if played.empty else
            f"{pd.to_datetime(played['date']).max():%Y-%m-%d}",
            "history_sources": sorted(map(str, played["source"].dropna().unique())),
        },
        "fixtures_snapshots": {lg: {**v, "taken_utc": v["taken_utc"].isoformat()}
                               for lg, v in fx_used.items()},
        "market_snapshots": mkt_used,
        "market_method": "shin",
        "matches": matches,
    }


def run(decision: pd.Timestamp | None = None, model: str | None = None,
        out_dir: Path = PREDICTIONS, dry_run: bool = False,
        now: pd.Timestamp | None = None) -> Path | None:
    now = now or pd.Timestamp(datetime.now(UTC))
    decision = decision or FX.last_decision(now)
    FX.next_decision(decision)  # valida que sea martes o viernes 12:00 UTC
    path = sealed_path(out_dir, decision)
    if path.exists():
        raise AlreadySealed(f"{path} ya está sellado; no se sobrescribe")
    spec = registry.get(model)
    snaps = FX.list_snapshots()
    if not snaps:
        raise SystemExit(f"No hay snapshots en {FX.snapshots_dir()}")
    newest = max(s.taken_utc for s in snaps if s.taken_utc <= now)
    if now - newest > MAX_SNAPSHOT_AGE:
        raise SystemExit(f"El último snapshot es de {newest}: el fixture estaría desactualizado")
    fx, fx_used = FX.upcoming(decision, now, snaps)
    if fx.empty:
        print(f"Sin partidos en la ventana de {decision:%F} (receso o fecha FIFA); no sello nada")
        return None
    hist = H.load()
    doc = build_document(decision, now, spec, hist, fx, fx_used, snaps, dry_run)
    write_sealed(path, doc)
    n_mkt = sum(m["p_market"] is not None for m in doc["matches"])
    print(f"{path}: {len(doc['matches'])} partidos ({n_mkt} con mercado), "
          f"{doc['model_version']}, decisión {decision:%F %R} UTC")
    return path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--decision", help="AAAA-MM-DD (martes o viernes); por defecto, la última "
                    "decisión en o antes de ahora")
    ap.add_argument("--model", default=None, help=f"por defecto {registry.CHAMPION}")
    ap.add_argument("--out-dir", type=Path, default=PREDICTIONS)
    ap.add_argument("--dry-run", action="store_true", help="marca el archivo como ensayo")
    a = ap.parse_args()
    dec = None
    if a.decision:
        dec = pd.Timestamp(a.decision, tz="UTC").normalize() + pd.Timedelta(hours=12)
    try:
        run(dec, a.model, a.out_dir, a.dry_run)
    except AlreadySealed as e:
        raise SystemExit(str(e)) from None


if __name__ == "__main__":
    main()
