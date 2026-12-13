"""Liquidación de predicciones selladas (fase A7): `python -m futbol.live.settle`.

Para cada `predictions/AAAA-MM-DD.json` con partidos ya terminados:
  1. Resultado: primero `live_history.parquet` (Football-Data refrescado a mano + resultados ya
     traídos). Si falta y se pasa `--scores`, el endpoint `scores` de The Odds API, solo para las
     ligas que lo necesitan (regla de abajo). Los resultados nuevos se agregan a la historia en el
     repo PRIVADO de datos y la respuesta cruda se guarda ahí mismo (`live/scores/`). Ningún job
     automático toca football-data.co.uk.
  2. Cierre: último snapshot propio tomado antes del inicio que tenga el partido (A.7, punto 4),
     con la jerarquía Pinnacle → Betfair Exchange → promedio y Shin.
  3. Métricas por partido: log-loss y RPS del modelo, del mercado al sellar y del cierre.
  4. CLV de la apuesta de papel: PLACEHOLDER desactivado (`PAPER_CLV_ENABLED = False`). La regla
     de apuesta todavía no existe; con el interruptor apagado `clv` es null.
  5. Escribe `predictions/settled/AAAA-MM-DD.json` (derivado: se regenera; el sello es el otro).

Presupuesto de `scores` (The Odds API, plan gratuito 500 créditos/mes): con `daysFrom` cuesta 2
créditos por liga. Una liga se consulta solo si tiene partidos terminados sin resultado en los
últimos 3 días Y (no le quedan partidos de esta ventana en las próximas 20 h, o el pendiente más
antiguo tiene ≥ 48 h y saldría de la ventana de 3 días antes de la próxima corrida diaria). Eso da
≈ 1,5 consultas por liga y jornada: ≈ 5 ligas × 5,5 jornadas × 1,5 × 2 ≈ 80 créditos/mes. Además,
no consulta si los créditos restantes conocidos bajan de `MIN_CREDITS_RESERVE`.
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

from futbol.live import fixtures as FX
from futbol.live import history as H
from futbol.live.market import fair_probs
from futbol.live.odds_snapshot import SPORTS
from futbol.live.predict import PREDICTIONS

SCORES_API = "https://api.the-odds-api.com/v4/sports/{sport}/scores"
SCORES_DAYS_FROM = 3
CREDITS_PER_CALL = 2  # con daysFrom
FINISH_AFTER = pd.Timedelta(hours=2, minutes=30)
WAIT_FOR_ROUND = pd.Timedelta(hours=20)
FORCE_AFTER = pd.Timedelta(hours=48)
GIVE_UP_AFTER = pd.Timedelta(days=10)
MIN_CREDITS_RESERVE = 60
PAPER_CLV_ENABLED = False  # placeholder: la regla de apuesta aún no existe (A.8)
OUTCOMES = "hda"


def logloss(p: np.ndarray, y: int) -> float:
    return float(-np.log(max(p[y], 1e-15)))


def rps(p: np.ndarray, y: int) -> float:
    o = np.zeros(3)
    o[y] = 1
    return float(((np.cumsum(p)[:2] - np.cumsum(o)[:2]) ** 2).sum() / 2)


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


def leagues_to_query(sealed: list[dict], known: dict, now: pd.Timestamp) -> list[str]:
    """Regla de gasto de `scores` (ver docstring del módulo)."""
    out = []
    by_lg: dict[str, list[pd.Timestamp]] = {}
    upcoming: dict[str, bool] = {}
    for doc in sealed:
        for m in doc["matches"]:
            ko = pd.Timestamp(m["kickoff_utc"])
            lg = m["league"]
            if now - FINISH_AFTER < ko <= now + WAIT_FOR_ROUND:
                upcoming[lg] = True
            done = ko <= now - FINISH_AFTER
            fresh = ko >= now - pd.Timedelta(days=SCORES_DAYS_FROM) + pd.Timedelta(hours=1)
            if done and fresh and _key(lg, m["season"], m["home"], m["away"]) not in known:
                by_lg.setdefault(lg, []).append(ko)
    for lg, kos in sorted(by_lg.items()):
        if not upcoming.get(lg) or now - min(kos) >= FORCE_AFTER:
            out.append(lg)
    return out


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


def run(pred_dir: Path = PREDICTIONS, use_scores: bool = False,
        now: pd.Timestamp | None = None, get=requests.get) -> list[Path]:
    now = now or pd.Timestamp(datetime.now(UTC))
    files = sealed_files(pred_dir)
    if not files:
        print(f"No hay predicciones selladas en {pred_dir}")
        return []
    docs = {p: json.loads(p.read_text("utf-8")) for p in files}
    hist = H.load()
    known = results_index(hist)
    if use_scores:
        key = (os.environ.get("ODDS_API_KEY") or "").strip()
        if not key:
            raise SystemExit("--scores requiere ODDS_API_KEY")
        lgs = leagues_to_query(list(docs.values()), known, now)
        credits = last_known_credits()
        need = CREDITS_PER_CALL * len(lgs)
        if lgs and credits is not None and credits - need < MIN_CREDITS_RESERVE:
            print(f"scores omitido: quedan {credits} créditos y la reserva es "
                  f"{MIN_CREDITS_RESERVE} (necesitaba {need})")
            lgs = []
        team_map = FX.load_team_map()
        new = [scores_to_history(lg, fetch_scores(lg, key, now, get), team_map) for lg in lgs]
        if new:
            added = H.append(pd.concat(new, ignore_index=True))
            print(f"scores: {lgs} → {added} resultados nuevos en la historia "
                  f"(≈ {need} créditos)")
            known = results_index(H.load())
        else:
            print("scores: ninguna liga necesitaba consulta")
    snaps = FX.list_snapshots()
    written = []
    sdir = pred_dir / "settled"
    for p, doc in docs.items():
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
