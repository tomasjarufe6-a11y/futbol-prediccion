"""Descargas educadas: caché en disco, pausa entre llamadas, registro de fecha de descarga."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from futbol.config import USER_AGENT

_last_call = 0.0
PAUSE_SECONDS = 2.0


def _manifest_path(path: Path) -> Path:
    return path.with_suffix(path.suffix + ".meta.json")


def downloaded_at(path: Path) -> datetime | None:
    meta = _manifest_path(path)
    if not meta.exists():
        return None
    return datetime.fromisoformat(json.loads(meta.read_text("utf-8"))["descargado_el"])


def fetch(url: str, path: Path, max_age: timedelta | None = None, retries: int = 3) -> Path:
    """Descarga `url` a `path` salvo que exista y sea más nueva que `max_age`.

    max_age=None significa "descargar una sola vez" (temporadas cerradas).
    """
    global _last_call
    if path.exists():
        got = downloaded_at(path)
        if max_age is None or (got is not None and datetime.now(UTC) - got < max_age):
            return path
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        wait = PAUSE_SECONDS - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 200:
            path.write_bytes(r.content)
            _manifest_path(path).write_text(
                json.dumps({"url": url, "descargado_el": datetime.now(UTC).isoformat(),
                            "bytes": len(r.content)}),
                "utf-8",
            )
            return path
        if r.status_code == 404:
            raise FileNotFoundError(url)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"No se pudo descargar {url} (último estado {r.status_code})")
