"""Registro de modelos para el vivo (champion / challenger, A.8).

Cada entrada: nombre → función `predict(history, fixtures, decision) -> DataFrame` con columnas
match_id, p_h, p_d, p_a, lambda_h, lambda_a, y una `model_version` estable que identifica el
modelo y sus parámetros congelados (hash del JSON de parámetros). Para cambiar de champion basta
con registrar el modelo nuevo y cambiar `CHAMPION` (o pasar `--model` a `live.predict`).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from futbol.config import REPORTS
from futbol.models import dc_fair as D

PredictFn = Callable[[pd.DataFrame, pd.DataFrame, pd.Timestamp], pd.DataFrame]


@dataclass(frozen=True)
class ModelSpec:
    name: str
    params_path: Path
    predict: PredictFn
    description: str

    @property
    def model_version(self) -> str:
        digest = hashlib.sha256(self.params_path.read_bytes()).hexdigest()[:10]
        return f"{self.name}+{digest}"


def _dc005(history: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp
           ) -> pd.DataFrame:
    p = json.loads((REPORTS / "dc005_params.json").read_text("utf-8"))
    window = None if p["window"] is None else int(p["window"]) * 365
    return D.predict_live(history, fixtures, decision, p["xi"], p["lam"], p["o"],
                          window_days=window, m=p["m"])


MODEL_REGISTRY: dict[str, ModelSpec] = {
    "dc005": ModelSpec("dc005", REPORTS / "dc005_params.json", _dc005,
                       "Dixon-Coles congelado de la ficha 005 (baseline)"),
}
CHAMPION = "dc005"


def get(name: str | None = None) -> ModelSpec:
    name = name or CHAMPION
    if name not in MODEL_REGISTRY:
        raise SystemExit(f"Modelo desconocido '{name}'. Registrados: {sorted(MODEL_REGISTRY)}")
    return MODEL_REGISTRY[name]
