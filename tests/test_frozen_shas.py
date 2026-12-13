"""Las predicciones congeladas en data/features coinciden con los SHA-256 de
reports/modelo_puro.json (ficha 008). Barato: solo lee y hashea; salta sin datos."""

from __future__ import annotations

import json

import pytest

from futbol.config import FEATURES, REPORTS
from futbol.utils import sha256

FROZEN = REPORTS / "modelo_puro.json"


def _frozen_preds() -> dict[str, str]:
    if not FROZEN.exists():
        return {}
    return json.loads(FROZEN.read_text("utf-8"))["sha256"]


@pytest.mark.parametrize("name, digest", sorted(_frozen_preds().items()))
def test_frozen_preds_sha(name: str, digest: str):
    path = FEATURES / ("preds_" + name if not name.startswith("h2_features") else name)
    if not path.exists():
        pytest.skip(f"Falta {path.name}")
    assert sha256(path) == digest, f"{path.name} no coincide con modelo_puro.json"


def test_frozen_params_sha():
    if not FROZEN.exists():
        pytest.skip("Falta modelo_puro.json")
    frozen = json.loads(FROZEN.read_text("utf-8"))
    for name in ("h1_params_tiros.json", "dc005_params.json", "dc006_params.json"):
        assert sha256(REPORTS / name) == frozen[name], name
