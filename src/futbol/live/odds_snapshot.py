"""Recolector de cuotas en vivo (A0): The Odds API v4.

Presupuesto del plan gratuito: 500 créditos/mes. Costo = deportes × regiones × mercados.
  - modo "decision" (martes y viernes 16:00 UTC): h2h + spreads + totals, región eu → 15 créditos
  - modo "close": solo h2h, región eu → 5 créditos; sáb y dom 13, 15, 17 y 19 UTC, lun–jue 18 UTC
Por semana: 2 × 15 + 12 × 5 = 90 créditos. En 31 días: 385–415 según el día de inicio (peor
caso 415). Con `scores` de `settle` (≈ 80) el peor mes queda en ≈ 495 de 500. Detalle y reserva en
docs/operacion_vivo.md; calendario en .github/workflows/odds-snapshot.yml.

Si una liga falla (HTTP o red), las demás se guardan igual y al final sale con error.

Guarda la respuesta cruda en data/raw/odds_snapshots/AAAA-MM-DD/HHMMSS_<deporte>_<modo>.json
y registra los créditos restantes (cabecera x-requests-remaining).
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime

import requests

from futbol.config import RAW

API = "https://api.the-odds-api.com/v4/sports/{sport}/odds"
SPORTS = {"E0": "soccer_epl", "SP1": "soccer_spain_la_liga", "I1": "soccer_italy_serie_a",
          "D1": "soccer_germany_bundesliga", "F1": "soccer_france_ligue_one"}
MODES = {"decision": "h2h,spreads,totals", "close": "h2h"}
OUT = RAW / "odds_snapshots"


def snapshot(mode: str, key: str, regions: str = "eu") -> list[str]:
    now = datetime.now(UTC)
    day = OUT / now.strftime("%Y-%m-%d")
    day.mkdir(parents=True, exist_ok=True)
    log = []
    for lg, sport in SPORTS.items():
        try:
            r = requests.get(API.format(sport=sport), timeout=60, params={
                "apiKey": key, "regions": regions, "markets": MODES[mode],
                "oddsFormat": "decimal", "dateFormat": "iso"})
        except requests.RequestException as e:  # guarda las demás ligas igual
            log.append(f"{lg}: HTTP error de red {type(e).__name__}")
            continue
        remaining = r.headers.get("x-requests-remaining")
        if r.status_code != 200:
            log.append(f"{lg}: HTTP {r.status_code} {r.text[:200]}")
            continue
        payload = {"descargado_el": now.isoformat(), "mode": mode, "league": lg,
                   "regions": regions, "remaining": remaining, "data": r.json()}
        p = day / f"{now:%H%M%S}_{lg}_{mode}.json"
        p.write_text(json.dumps(payload), "utf-8")
        books = {b["key"] for ev in payload["data"] for b in ev.get("bookmakers", [])}
        log.append(f"{lg}: {len(payload['data'])} partidos, casas={sorted(books)}, "
                   f"créditos restantes={remaining}")
    return log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=list(MODES), default="close")
    args = ap.parse_args()
    key = (os.environ.get("ODDS_API_KEY") or "").strip()
    if not key:
        raise SystemExit("Falta ODDS_API_KEY (crear cuenta gratis en the-odds-api.com)")
    log = snapshot(args.mode, key)
    print("\n".join(log))
    failed = [x for x in log if "HTTP" in x]
    if failed:  # que el workflow quede en rojo: un snapshot perdido no se recupera
        raise SystemExit(f"{len(failed)} de {len(log)} ligas fallaron")


if __name__ == "__main__":
    main()
