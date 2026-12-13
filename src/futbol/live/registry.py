"""Registro de modelos para el vivo (champion / challenger, A.8).

Cada entrada: nombre → función `predict(history, fixtures, decision) -> DataFrame` con columnas
match_id, p_h, p_d, p_a, lambda_h, lambda_a, y una `model_version` estable que identifica el
modelo y sus parámetros congelados (hash del JSON de parámetros). Para cambiar de champion basta
con registrar el modelo nuevo y cambiar `CHAMPION` (o pasar `--model` a `live.predict`).

`role`: "champion" (sello oficial en `predictions/`) o "challenger" (sello paralelo en
`predictions/challenger/`, que nunca reemplaza ni bloquea al del champion). Un modelo puede dejar
metadatos para el sello en `DataFrame.attrs["meta"]`.

Challenger S-log (A.8): `models.live_inputs.predict_slog` con el apilador congelado
`reports/live_slog_2026.json` (que guarda el SHA de los parámetros de sus cuatro insumos).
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
    role: str = "champion"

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


def _s_log(history: pd.DataFrame, fixtures: pd.DataFrame, decision: pd.Timestamp
           ) -> pd.DataFrame:
    from futbol.models import live_inputs as LI  # importación diferida (CatBoost, sklearn)
    return LI.predict_slog(history, fixtures, decision)


MODEL_REGISTRY: dict[str, ModelSpec] = {
    "dc005": ModelSpec("dc005", REPORTS / "dc005_params.json", _dc005,
                       "Dixon-Coles congelado de la ficha 005 (baseline)"),
    "s_log": ModelSpec("s_log", REPORTS / "live_slog_2026.json", _s_log,
                       "S-log de la ficha 008 (modelo puro declarado), apilador congelado "
                       "2014/15–2025/26 sobre DC-005, DC-tiros, H1-tiros-r3 y CatBoost+pi",
                       role="challenger"),
}
CHAMPION = "dc005"


def challengers() -> list[ModelSpec]:
    return [s for s in MODEL_REGISTRY.values() if s.role == "challenger"]


def get(name: str | None = None) -> ModelSpec:
    name = name or CHAMPION
    if name not in MODEL_REGISTRY:
        raise SystemExit(f"Modelo desconocido '{name}'. Registrados: {sorted(MODEL_REGISTRY)}")
    return MODEL_REGISTRY[name]
