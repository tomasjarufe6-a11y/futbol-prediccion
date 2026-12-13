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
     si ya existe, aborta (nunca se sobrescribe);
  f) DESPUÉS de sellar al champion, sella cada challenger del registro (A.8: S-log) en
     `predictions/challenger/AAAA-MM-DD.json` con el mismo mecanismo exclusivo, los mismos
     partidos y el mismo mercado del sello del champion. Un challenger nunca reemplaza ni bloquea
     al champion: si falla, el champion ya está sellado y el error queda sellado en el archivo
     del challenger (`status: "error"`). `--no-challenger` sella solo al champion y
     `--challenger-only` sella solo al challenger de un champion ya sellado (el workflow usa los
     dos pasos por separado, así ni un cuelgue del challenger detiene el commit del champion).

Guardas antes de calcular nada:
  - la decisión cumple ahora − 1 día ≤ decisión ≤ ahora (no se sella el futuro ni el pasado);
  - historia al día: todo partido de los snapshots con inicio anterior a decisión − 1 día y fecha
    posterior al último día de la historia de su liga debe tener resultado. Si falta alguno, la
    historia está desactualizada y aborta (`StaleHistory`), salvo `--allow-stale-history`, que
    queda registrado en el sello (`history_check`);
  - `--dry-run` nunca escribe en `predictions/`: sin `--out-dir` va a una carpeta temporal.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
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
MAX_DECISION_LAG = pd.Timedelta(days=1)
HISTORY_GRACE = pd.Timedelta(days=1)
SCHEMA_VERSION = 1
CHALLENGER_SUBDIR = "challenger"


class AlreadySealed(FileExistsError):
    """Ya existe un archivo sellado para esa fecha de decisión."""


class InvalidDecision(ValueError):
    """La decisión está en el futuro o pasó hace más de un día."""


class StaleHistory(RuntimeError):
    """A la historia le faltan resultados de partidos ya jugados (según los snapshots)."""


def check_decision_time(decision: pd.Timestamp, now: pd.Timestamp) -> None:
    if decision > now:
        raise InvalidDecision(f"La decisión {decision} está en el futuro (ahora {now:%F %R} UTC): "
                              "solo se sella en o después del instante de decisión")
    if decision < now - MAX_DECISION_LAG:
        raise InvalidDecision(f"La decisión {decision} pasó hace más de 1 día; el pasado se "
                              "evalúa con el backtest")


def missing_results(hist: pd.DataFrame, snaps: list[FX.Snapshot], decision: pd.Timestamp,
                    team_map: dict | None = None) -> pd.DataFrame:
    """Partidos de los snapshots con inicio < decisión − 1 día, fecha posterior al último día de
    la historia de su liga y sin resultado en la historia."""
    played = hist[hist["fthg"].notna() & hist["ftag"].notna()]
    last = pd.to_datetime(played["date"]).groupby(played["league"]).max()
    if last.empty:
        return pd.DataFrame(columns=["match_id", "league", "kickoff_utc"])
    since = pd.Timestamp(last.min()).tz_localize("UTC")
    ev = FX.expected_events(snaps, since, decision - HISTORY_GRACE, team_map)
    if ev.empty:
        return ev
    known = set(zip(played["league"], played["season"].astype(int), played["home"],
                    played["away"], strict=True))
    lg_last = ev["league"].map(last)
    after = lg_last.isna() | (pd.to_datetime(ev["date"]) > lg_last)
    has = [(r.league, int(r.season), r.home, r.away) in known for r in ev.itertuples()]
    return ev[after & ~pd.Series(has, index=ev.index)].reset_index(drop=True)


def _r(x: float | None, k: int = 6) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def _hda(p) -> dict[str, float] | None:
    return None if p is None else {s: _r(v) for s, v in zip("hda", p, strict=True)}


def sealed_path(out_dir: Path, decision: pd.Timestamp) -> Path:
    return out_dir / f"{decision:%Y-%m-%d}.json"


def challenger_path(out_dir: Path, decision: pd.Timestamp) -> Path:
    return sealed_path(Path(out_dir) / CHALLENGER_SUBDIR, decision)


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
                   snaps: list[FX.Snapshot], dry_run: bool,
                   history_check: dict | None = None) -> dict:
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
    extra = {}
    if spec.role != "champion":
        extra = {"role": spec.role, "status": "ok", "model_meta": preds.attrs.get("meta")}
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
        "history_check": history_check or {"allow_stale_history": False, "missing": []},
        **extra,
        "matches": matches,
    }


def copy_market(doc: dict, champion: dict) -> dict:
    """El challenger muestra exactamente el mercado del sello del champion (misma comparación)."""
    by = {m["match_id"]: m for m in champion["matches"]}
    for m in doc["matches"]:
        c = by[m["match_id"]]
        m.update({k: c.get(k) for k in ("p_market", "market_source", "market_snapshot_utc")})
        m["diff"] = (None if c.get("p_market") is None else
                     {k: _r(m["p_model"][k] - c["p_market"][k]) for k in "hda"})
    doc["market_snapshots"] = champion.get("market_snapshots", {})
    return doc


def error_document(decision: pd.Timestamp, now: pd.Timestamp, spec: registry.ModelSpec,
                   dry_run: bool, err: BaseException, champion_file: str) -> dict:
    try:
        version = spec.model_version
    except OSError:
        version = f"{spec.name}+sin_parametros"
    return {"schema_version": SCHEMA_VERSION, "dry_run": dry_run, "model": spec.name,
            "model_version": version, "role": spec.role, "status": "error",
            "error": f"{type(err).__name__}: {err}"[:2000],
            "generated_utc": now.isoformat(), "decision_utc": decision.isoformat(),
            "window_end_utc": FX.next_decision(decision).isoformat(),
            "commit": os.environ.get("GITHUB_SHA") or None,
            "repository": os.environ.get("GITHUB_REPOSITORY") or None,
            "champion_file": champion_file, "matches": []}


def seal_challengers(decision: pd.Timestamp, now: pd.Timestamp, out_dir: Path,
                     hist: pd.DataFrame, fx: pd.DataFrame, fx_used: dict,
                     snaps: list[FX.Snapshot], dry_run: bool, history_check: dict,
                     champion: dict) -> list[Path]:
    """Sella cada challenger. Nunca lanza: un error queda sellado en el archivo del challenger
    (o, si ese archivo ya existe, solo se informa). Nunca toca el archivo del champion."""
    out = []
    champ_name = sealed_path(Path(out_dir), decision).name
    for spec in registry.challengers():
        path = challenger_path(out_dir, decision)
        if path.exists():
            print(f"AVISO: {path} ya está sellado; el challenger no se recalcula")
            continue
        try:
            doc = build_document(decision, now, spec, hist, fx, fx_used, snaps, dry_run,
                                 history_check)
            doc = copy_market(doc, champion)
            doc["champion_file"] = champ_name
        except Exception as e:  # noqa: BLE001  (el champion ya está sellado)
            print(f"AVISO: el challenger {spec.name} falló; queda sellado el error: {e}")
            doc = error_document(decision, now, spec, dry_run, e, champ_name)
        try:
            out.append(write_sealed(path, doc))
        except (AlreadySealed, OSError) as e:
            print(f"AVISO: no pude sellar el challenger {spec.name}: {e}")
            continue
        print(f"{path}: challenger {doc['model_version']} ({doc['status']}, "
              f"{len(doc['matches'])} partidos)")
    return out


def fixtures_from_document(doc: dict) -> pd.DataFrame:
    """Los partidos del sello del champion, con las mismas reglas de ids de `live.fixtures`."""
    m = pd.DataFrame(doc["matches"])
    fx = FX.add_ids(m[["event_id", "league", "kickoff_utc", "home", "away"]])
    if list(fx["match_id"]) != list(m["match_id"]):
        raise RuntimeError("Los partidos reconstruidos no coinciden con el sello del champion")
    return fx


def run_challenger_only(decision: pd.Timestamp | None = None, out_dir: Path = PREDICTIONS,
                        dry_run: bool = False, now: pd.Timestamp | None = None) -> list[Path]:
    """Sella el challenger de una decisión cuyo champion ya está sellado en `out_dir`."""
    now = now or pd.Timestamp(datetime.now(UTC))
    decision = decision or FX.last_decision(now)
    FX.next_decision(decision)
    if dry_run and Path(out_dir).resolve() == PREDICTIONS.resolve():
        raise SystemExit("Un ensayo (--dry-run) nunca escribe en predictions/; usa --out-dir")
    champ = sealed_path(Path(out_dir), decision)
    if not champ.exists():
        print(f"Sin sello del champion en {champ} (ventana sin partidos o no corrió); "
              "no hay challenger que sellar")
        return []
    if challenger_path(out_dir, decision).exists():
        raise AlreadySealed(f"{challenger_path(out_dir, decision)} ya está sellado")
    check_decision_time(decision, now)
    doc = json.loads(champ.read_text("utf-8"))
    if not doc["matches"]:
        return []
    fx = fixtures_from_document(doc)
    snaps = [s for s in FX.list_snapshots() if s.taken_utc <= now]
    fx_used = {lg: {**v, "taken_utc": pd.Timestamp(v["taken_utc"])}
               for lg, v in doc["fixtures_snapshots"].items()}
    return seal_challengers(decision, now, out_dir, H.load(), fx, fx_used, snaps, dry_run,
                            doc["history_check"], doc)


def run(decision: pd.Timestamp | None = None, model: str | None = None,
        out_dir: Path = PREDICTIONS, dry_run: bool = False,
        now: pd.Timestamp | None = None, allow_stale_history: bool = False,
        with_challenger: bool = True) -> Path | None:
    now = now or pd.Timestamp(datetime.now(UTC))
    decision = decision or FX.last_decision(now)
    FX.next_decision(decision)  # valida que sea martes o viernes 12:00 UTC
    if dry_run and Path(out_dir).resolve() == PREDICTIONS.resolve():
        raise SystemExit("Un ensayo (--dry-run) nunca escribe en predictions/; usa --out-dir")
    path = sealed_path(out_dir, decision)
    if path.exists():
        raise AlreadySealed(f"{path} ya está sellado; no se sobrescribe")
    check_decision_time(decision, now)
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
    miss = missing_results(hist, [s for s in snaps if s.taken_utc <= now], decision)
    if len(miss) and not allow_stale_history:
        lst = ", ".join(f"{r.match_id} ({r.kickoff_utc:%F %R})" for r in miss.head(10).itertuples())
        raise StaleHistory(
            f"Historia desactualizada: {len(miss)} partidos jugados antes de "
            f"{decision - HISTORY_GRACE:%F %R} UTC no tienen resultado en {H.history_path()}: "
            f"{lst}. Corre settle --scores o refresca Football-Data a mano "
            "(docs/operacion_vivo.md); --allow-stale-history sella igual y lo registra.")
    check = {"allow_stale_history": bool(allow_stale_history),
             "missing": sorted(miss["match_id"].tolist()) if len(miss) else []}
    if len(miss):
        print(f"AVISO: sello con historia desactualizada ({len(miss)} partidos sin resultado)")
    doc = build_document(decision, now, spec, hist, fx, fx_used, snaps, dry_run, check)
    write_sealed(path, doc)
    n_mkt = sum(m["p_market"] is not None for m in doc["matches"])
    print(f"{path}: {len(doc['matches'])} partidos ({n_mkt} con mercado), "
          f"{doc['model_version']}, decisión {decision:%F %R} UTC")
    if with_challenger and spec.name == registry.CHAMPION:  # después del sello del champion
        seal_challengers(decision, now, out_dir, hist, fx, fx_used,
                         [s for s in snaps if s.taken_utc <= now], dry_run, check, doc)
    return path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--decision", help="AAAA-MM-DD (martes o viernes); por defecto, la última "
                    "decisión en o antes de ahora")
    ap.add_argument("--model", default=None, help=f"por defecto {registry.CHAMPION}")
    ap.add_argument("--out-dir", type=Path, default=None,
                    help="por defecto predictions/ (o una carpeta temporal con --dry-run)")
    ap.add_argument("--dry-run", action="store_true",
                    help="ensayo: marca el archivo y nunca escribe en predictions/")
    ap.add_argument("--allow-stale-history", action="store_true",
                    help="sella aunque falten resultados en la historia (queda en el sello)")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--no-challenger", action="store_true",
                     help="sella solo al champion")
    grp.add_argument("--challenger-only", action="store_true",
                     help="sella solo al challenger de un champion ya sellado")
    a = ap.parse_args()
    dec = None
    if a.decision:
        dec = pd.Timestamp(a.decision, tz="UTC").normalize() + pd.Timedelta(hours=12)
    out_dir = a.out_dir
    if out_dir is None:
        out_dir = (Path(tempfile.mkdtemp(prefix="futbol_dryrun_")) if a.dry_run
                   else PREDICTIONS)
    try:
        if a.challenger_only:
            run_challenger_only(dec, out_dir, a.dry_run)
            return
        kw = {"allow_stale_history": a.allow_stale_history}
        if a.no_challenger:
            kw["with_challenger"] = False
        run(dec, a.model, out_dir, a.dry_run, **kw)
    except (AlreadySealed, InvalidDecision, StaleHistory) as e:
        raise SystemExit(str(e)) from None


if __name__ == "__main__":
    main()
