"""Liquidación de predicciones selladas (fase A7): `python -m futbol.live.settle`.

Corre cada día, haya o no predicciones selladas:
  0. Historia: con `--scores`, el endpoint `scores` de The Odds API completa
     `live_history.parquet` con TODOS los partidos terminados (no solo los sellados) de las ligas
     que, según los snapshots, tuvieron partidos en los últimos 3 días y aún les falta resultado
     (regla de gasto de abajo). Así la historia no queda con huecos y `predict` puede exigirla al
     día. Los resultados nuevos van al repo PRIVADO de datos y la respuesta cruda se guarda ahí
     mismo (`live/scores/`). Ningún job automático toca football-data.co.uk.
Luego, para cada `predictions/AAAA-MM-DD.json` con partidos ya terminados:
  1. Resultado: desde `live_history.parquet` (Football-Data refrescado a mano + `scores`).
  2. Cierre: último snapshot propio tomado antes del inicio que tenga el partido (A.7, punto 4),
     con la jerarquía Pinnacle → Betfair Exchange → promedio y Shin.
  3. Métricas por partido: log-loss y RPS del modelo, del mercado al sellar y del cierre.
  4. CLV de la apuesta de papel: PLACEHOLDER desactivado (`PAPER_CLV_ENABLED = False`). La regla
     de apuesta todavía no existe; con el interruptor apagado `clv` es null.
  5. Escribe `predictions/settled/AAAA-MM-DD.json` (derivado: se regenera; el sello es el otro).
Lo mismo para el challenger (A.8): `predictions/challenger/AAAA-MM-DD.json` →
`predictions/settled/challenger/AAAA-MM-DD.json` (dentro de `settled/`, que es lo que commitea el
workflow `settle`), con el mismo resultado y el mismo cierre. Un
sello de challenger con `status: "error"` no tiene partidos y no se liquida.

Presupuesto de `scores` (The Odds API, plan gratuito 500 créditos/mes): con `daysFrom` cuesta 2
créditos por liga. Una liga se consulta solo si tiene partidos terminados sin resultado en los
últimos 3 días (según los snapshots) Y (no le quedan partidos en las próximas 20 h, o el pendiente
más antiguo tiene ≥ 48 h y saldría de la ventana de 3 días antes de la próxima corrida diaria). Eso
da ≈ 1,5 consultas por liga y jornada: ≈ 5 ligas × 5,5 jornadas × 1,5 × 2 ≈ 80 créditos/mes.

Reserva: no consulta si después de la consulta quedarían menos de
min(`MIN_CREDITS_RESERVE` = 60, créditos que los snapshots programados gastan hasta el próximo
reinicio del cupo). 60 créditos ≈ 4,5 días de snapshots en el peor caso (415 en 31 días). El tope
por lo programado evita que la reserva corte `scores` en los últimos días de un mes normal, cuando
lo que queda ya alcanza para los snapshots restantes. Día de reinicio: `ODDS_API_RESET_DAY`
(1 por defecto; verificarlo en el panel de The Odds API). Detalle en `docs/operacion_vivo.md`.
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
import requests

from futbol.evaluation.metrics import logloss_rows, rps_rows
from futbol.live import fixtures as FX
from futbol.live import history as H
from futbol.live.market import fair_probs
from futbol.live.odds_snapshot import SPORTS
from futbol.live.predict import CHALLENGER_SUBDIR, PREDICTIONS

SCORES_API = "https://api.the-odds-api.com/v4/sports/{sport}/scores"
SCORES_DAYS_FROM = 3
CREDITS_PER_CALL = 2  # con daysFrom
FINISH_AFTER = pd.Timedelta(hours=2, minutes=30)
WAIT_FOR_ROUND = pd.Timedelta(hours=20)
FORCE_AFTER = pd.Timedelta(hours=36)  # revisión del 13/12: los cron de GitHub llegan tarde
GIVE_UP_AFTER = pd.Timedelta(days=10)
MIN_CREDITS_RESERVE = 60
# Calendario de .github/workflows/odds-snapshot.yml (día de semana de Python, lunes = 0):
# (días, horas UTC, créditos por corrida de las 5 ligas).
SNAPSHOT_SCHEDULE = (
    ((1, 4), (16,), 15),               # decision: martes y viernes 16:00 (h2h+spreads+totals)
    ((5, 6), (13, 15, 17, 19), 5),     # close fin de semana
    ((0, 1, 2, 3), (18,), 5),          # close lunes a jueves
)
PAPER_CLV_ENABLED = False  # placeholder: la regla de apuesta aún no existe (A.8)
OUTCOMES = "hda"


def logloss(p: np.ndarray, y: int) -> float:
    """Log-loss de un partido (`metrics.logloss_rows`, recorte EPS = 1e-12)."""
    return float(logloss_rows(np.asarray(p, float)[None, :], np.array([y]))[0])


def rps(p: np.ndarray, y: int) -> float:
    """RPS de un partido (`metrics.rps_rows`)."""
    return float(rps_rows(np.asarray(p, float)[None, :], np.array([y]))[0])


def paper_clv(p_model: np.ndarray, p_pre: np.ndarray | None, p_close: np.ndarray | None,
              enabled: bool = PAPER_CLV_ENABLED) -> dict | None:
    """PLACEHOLDER (desactivado): "seguir al modelo en el resultado de mayor edge" frente al
    mercado al sellar; CLV = cuota justa tomada / cuota justa de cierre − 1 = p_close/p_pre − 1.
    No es la regla de apuesta (no existe todavía) y no usa la cuota realmente disponible."""
    if not enabled or p_pre is None or p_close is None:
        return None
    edge = p_model - p_pre
    k = int(np.argmax(edge))
    if edge[k] <= 0:
        return None
    return {"rule": "placeholder_max_edge", "pick": OUTCOMES[k],
            "clv": round(float(p_close[k] / p_pre[k] - 1), 6)}


def _arr(d: dict | None) -> np.ndarray | None:
    return None if d is None else np.array([d[s] for s in OUTCOMES], dtype=float)


def _hda(p: np.ndarray | None) -> dict | None:
    return None if p is None else {s: round(float(v), 6) for s, v in zip(OUTCOMES, p,
                                                                        strict=True)}


def close_market(match: dict, snaps: list[FX.Snapshot]) -> dict | None:
    """Último snapshot de la liga antes del inicio que contenga el partido."""
    ko = pd.Timestamp(match["kickoff_utc"])
    cands = [s for s in snaps if s.league == match["league"] and s.taken_utc < ko]
    for s in reversed(cands):
        for ev in FX.read_snapshot(s)["data"]:
            if ev["id"] == match.get("event_id"):
                p, src = fair_probs(ev)
                if p is not None:
                    return {"p": p, "source": src, "snapshot_utc": s.taken_utc.isoformat(),
                            "mode": s.mode,
                            "minutes_before": int((ko - s.taken_utc).total_seconds() // 60)}
    return None


def _key(league: str, season: int, home: str, away: str) -> tuple:
    return (league, int(season), home, away)


def results_index(hist: pd.DataFrame) -> dict[tuple, tuple[int, int, str]]:
    h = hist[hist["fthg"].notna() & hist["ftag"].notna()]
    return {_key(r.league, r.season, r.home, r.away): (int(r.fthg), int(r.ftag), r.source)
            for r in h.itertuples()}


def scores_window(now: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Inicios que importan a la regla de gasto: los que `scores` todavía devuelve (3 días) y los
    de las próximas 20 h."""
    return (now - pd.Timedelta(days=SCORES_DAYS_FROM) + pd.Timedelta(hours=1),
            now + WAIT_FOR_ROUND + pd.Timedelta(seconds=1))


def leagues_to_query(events: pd.DataFrame, known: dict, now: pd.Timestamp,
                     all_pending: bool = False) -> list[str]:
    """Regla de gasto de `scores` (ver docstring del módulo). `events`: partidos de los snapshots
    (`fixtures.expected_events`) con league, season, home, away y kickoff_utc."""
    out = []
    by_lg: dict[str, list[pd.Timestamp]] = {}
    upcoming: dict[str, bool] = {}
    lo, _ = scores_window(now)
    for m in events.itertuples():
        ko = pd.Timestamp(m.kickoff_utc)
        lg = m.league
        if now - FINISH_AFTER < ko <= now + WAIT_FOR_ROUND:
            upcoming[lg] = True
        done = ko <= now - FINISH_AFTER
        if done and ko >= lo and _key(lg, m.season, m.home, m.away) not in known:
            by_lg.setdefault(lg, []).append(ko)
    for lg, kos in sorted(by_lg.items()):
        if all_pending or not upcoming.get(lg) or now - min(kos) >= FORCE_AFTER:
            out.append(lg)
    return out


def next_reset(now: pd.Timestamp, day: int | None = None) -> pd.Timestamp:
    """Próximo reinicio del cupo mensual (00:00 UTC del día `ODDS_API_RESET_DAY`)."""
    day = day or int(os.environ.get("ODDS_API_RESET_DAY") or 1)
    if not 1 <= day <= 28:
        raise SystemExit(f"ODDS_API_RESET_DAY debe estar entre 1 y 28 (recibí {day})")
    cand = pd.Timestamp(year=now.year, month=now.month, day=day, tz="UTC")
    while cand <= now:
        cand = (cand + pd.offsets.MonthBegin(1)).replace(day=day)
    return cand


def snapshot_credits(start: pd.Timestamp, end: pd.Timestamp) -> int:
    """Créditos que gastan los snapshots programados en (start, end]."""
    total = 0
    t = start.floor("h") + pd.Timedelta(hours=1)
    while t <= end:
        for days, hours, cost in SNAPSHOT_SCHEDULE:
            if t.day_of_week in days and t.hour in hours:
                total += cost
        t += pd.Timedelta(hours=1)
    return total


def credit_reserve(now: pd.Timestamp) -> int:
    """min(60, lo que los snapshots programados gastan hasta el reinicio del cupo)."""
    return min(MIN_CREDITS_RESERVE, snapshot_credits(now, next_reset(now)))


def last_known_credits() -> int | None:
    """Créditos restantes según el registro más reciente (snapshot o consulta de scores)."""
    best: tuple[pd.Timestamp, int] | None = None
    snaps = FX.list_snapshots()
    if snaps:
        s = snaps[-1]
        rem = FX.read_snapshot(s).get("remaining")
        if rem is not None:
            best = (s.taken_utc, int(rem))
    log = H.live_dir() / "scores" / "credits.json"
    if log.exists():
        c = json.loads(log.read_text("utf-8"))
        ts = pd.Timestamp(c["utc"])
        if best is None or ts > best[0]:
            best = (ts, int(c["remaining"]))
    return None if best is None else best[1]


def fetch_scores(league: str, key: str, now: pd.Timestamp, get=requests.get) -> list[dict]:
    """Una consulta (2 créditos). Guarda la respuesta cruda en el repo privado."""
    r = get(SCORES_API.format(sport=SPORTS[league]), timeout=60,
            params={"apiKey": key, "daysFrom": SCORES_DAYS_FROM, "dateFormat": "iso"})
    if r.status_code != 200:
        raise SystemExit(f"scores {league}: HTTP {r.status_code} {r.text[:200]}")
    data = r.json()
    rem = r.headers.get("x-requests-remaining")
    d = H.live_dir() / "scores" / f"{now:%Y-%m-%d}"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{now:%H%M%S}_{league}.json").write_text(json.dumps(
        {"descargado_el": now.isoformat(), "league": league, "remaining": rem, "data": data}),
        "utf-8")
    if rem is not None:
        (H.live_dir() / "scores" / "credits.json").write_text(
            json.dumps({"utc": now.isoformat(), "remaining": int(float(rem))}), "utf-8")
    return data


def scores_to_history(league: str, events: list[dict], team_map: dict) -> pd.DataFrame:
    rows = []
    for ev in events:
        if not ev.get("completed") or not ev.get("scores"):
            continue
        sc = {s["name"]: s["score"] for s in ev["scores"]}
        try:
            hg, ag = int(sc[ev["home_team"]]), int(sc[ev["away_team"]])
        except (KeyError, TypeError, ValueError):
            continue
        rows.append({"league": league, "kickoff_utc": ev["commence_time"],
                     "home": FX.to_canonical(league, ev["home_team"], team_map),
                     "away": FX.to_canonical(league, ev["away_team"], team_map),
                     "fthg": hg, "ftag": ag, "source": "oddsapi_scores"})
    df = pd.DataFrame(rows, columns=["league", "kickoff_utc", "home", "away", "fthg", "ftag",
                                     "source"])
    return FX.add_ids(df).drop(columns="decision_utc", errors="ignore")


def settle_document(doc: dict, known: dict, snaps: list[FX.Snapshot], now: pd.Timestamp,
                    sealed_name: str) -> dict:
    out = []
    for m in doc["matches"]:
        ko = pd.Timestamp(m["kickoff_utc"])
        res = known.get(_key(m["league"], m["season"], m["home"], m["away"]))
        row = {k: m[k] for k in ("match_id", "league", "kickoff_utc", "home", "away")}
        row.update({"p_model": m["p_model"], "p_market_pre": m.get("p_market"),
                    "market_pre_source": m.get("market_source")})
        if res is None:
            status = "pending" if ko > now - GIVE_UP_AFTER else "no_result"
            out.append({**row, "status": status})
            continue
        hg, ag, src = res
        y = 0 if hg > ag else 1 if hg == ag else 2
        pm, pre = _arr(m["p_model"]), _arr(m.get("p_market"))
        cl = close_market(m, snaps)
        pc = None if cl is None else cl["p"]
        row.update({
            "status": "settled",
            "result": {"home_goals": hg, "away_goals": ag, "outcome": "HDA"[y]},
            "result_source": src,
            "p_market_close": _hda(pc),
            "close_source": None if cl is None else cl["source"],
            "close_snapshot_utc": None if cl is None else cl["snapshot_utc"],
            "close_minutes_before": None if cl is None else cl["minutes_before"],
            "logloss_model": round(logloss(pm, y), 6),
            "rps_model": round(rps(pm, y), 6),
            "logloss_market_pre": None if pre is None else round(logloss(pre, y), 6),
            "rps_market_pre": None if pre is None else round(rps(pre, y), 6),
            "logloss_market_close": None if pc is None else round(logloss(pc, y), 6),
            "rps_market_close": None if pc is None else round(rps(pc, y), 6),
            "clv": paper_clv(pm, pre, pc),
        })
        out.append(row)
    return {
        "schema_version": 1,
        "dry_run": bool(doc.get("dry_run", False)),
        "sealed_file": sealed_name,
        "model": doc["model"],
        "model_version": doc["model_version"],
        "decision_utc": doc["decision_utc"],
        "generated_utc": doc["generated_utc"],
        "commit": doc.get("commit"),
        "repository": doc.get("repository"),
        "paper_clv_enabled": PAPER_CLV_ENABLED,
        "n_matches": len(out),
        "n_settled": sum(r["status"] == "settled" for r in out),
        "settled_utc": now.isoformat(),
        "matches": out,
    }


def sealed_files(pred_dir: Path) -> list[Path]:
    return sorted(p for p in pred_dir.glob("????-??-??.json"))


def update_history(now: pd.Timestamp, snaps: list[FX.Snapshot], get=requests.get) -> dict:
    """Paso 0: completa la historia con `scores` para las ligas que lo necesitan. Devuelve el
    índice de resultados ya actualizado."""
    known = results_index(H.load())
    # Una clave propia para `scores` (ODDS_API_KEY_SCORES) tiene su cupo aparte: entonces no se
    # aplica la reserva que protege a los snapshots de cuotas de la clave principal.
    own = (os.environ.get("ODDS_API_KEY_SCORES") or "").strip()
    key = own or (os.environ.get("ODDS_API_KEY") or "").strip()
    if not key:
        raise SystemExit("--scores requiere ODDS_API_KEY u ODDS_API_KEY_SCORES")
    team_map = FX.load_team_map()
    events = FX.expected_events(snaps, *scores_window(now), team_map)
    # SCORES_ALL_PENDING=1 (paso previo de predict.yml): toda liga con resultados pendientes,
    # para que la historia quede al día justo antes de sellar aunque settle no haya corrido.
    lgs = leagues_to_query(events, known, now,
                           all_pending=os.environ.get("SCORES_ALL_PENDING") == "1")
    credits = None if own else last_known_credits()
    need = CREDITS_PER_CALL * len(lgs)
    reserve = credit_reserve(now)
    if lgs and credits is not None and credits - need < reserve:
        print(f"scores omitido: quedan {credits} créditos y la reserva es {reserve} "
              f"(necesitaba {need})")
        lgs = []
    new = [scores_to_history(lg, fetch_scores(lg, key, now, get), team_map) for lg in lgs]
    if not new:
        print("scores: ninguna liga necesitaba consulta")
        return known
    added = H.append(pd.concat(new, ignore_index=True))
    print(f"scores: {lgs} → {added} resultados nuevos en la historia (≈ {need} créditos)")
    return results_index(H.load())


def run(pred_dir: Path = PREDICTIONS, use_scores: bool = False,
        now: pd.Timestamp | None = None, get=requests.get) -> list[Path]:
    now = now or pd.Timestamp(datetime.now(UTC))
    snaps = FX.list_snapshots()
    # la historia se actualiza aunque no haya ningún sello (predict la exige al día)
    known = update_history(now, snaps, get) if use_scores else results_index(H.load())
    written = settle_dir(pred_dir, pred_dir / "settled", known, snaps, now)
    ch = pred_dir / CHALLENGER_SUBDIR
    if ch.is_dir():
        written += settle_dir(ch, pred_dir / "settled" / CHALLENGER_SUBDIR, known, snaps, now)
    return written


def settle_dir(pred_dir: Path, sdir: Path, known: dict, snaps: list[FX.Snapshot],
               now: pd.Timestamp) -> list[Path]:
    files = sealed_files(pred_dir)
    if not files:
        print(f"No hay predicciones selladas en {pred_dir}")
        return []
    docs = {p: json.loads(p.read_text("utf-8")) for p in files}
    written = []
    for p, doc in docs.items():
        if doc.get("status") == "error" or not doc.get("matches"):
            continue
        st = settle_document(doc, known, snaps, now, p.name)
        if st["n_settled"] == 0:
            continue
        out = sdir / p.name
        if out.exists():
            old = json.loads(out.read_text("utf-8"))
            old.pop("settled_utc", None)
            if old == {k: v for k, v in st.items() if k != "settled_utc"}:
                continue
        sdir.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", "utf-8")
        written.append(out)
        print(f"{out}: {st['n_settled']}/{st['n_matches']} liquidados")
    return written


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions-dir", type=Path, default=PREDICTIONS)
    ap.add_argument("--scores", action="store_true",
                    help="consulta el endpoint scores de The Odds API (gasta créditos)")
    a = ap.parse_args()
    run(a.predictions_dir, a.scores)


if __name__ == "__main__":
    main()
