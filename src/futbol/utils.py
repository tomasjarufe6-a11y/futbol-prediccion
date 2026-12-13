"""Utilidades pequeñas compartidas (sin dependencias del resto del paquete)."""

from __future__ import annotations

import hashlib
from pathlib import Path


def sha256(path) -> str:
    """SHA-256 hexadecimal del contenido del archivo."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
