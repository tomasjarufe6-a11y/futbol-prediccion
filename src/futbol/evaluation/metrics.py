"""Métricas de predicción 1X2 (A.7) e intervalos por bootstrap de bloques de jornada."""

from __future__ import annotations

import numpy as np

EPS = 1e-12


def logloss_rows(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return -np.log(np.clip(p[np.arange(len(y)), y], EPS, 1))


def brier_rows(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    onehot = np.eye(3)[y]
    return ((p - onehot) ** 2).sum(axis=1)


def rps_rows(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Ranked probability score para resultados ordenados H < D < A."""
    onehot = np.eye(3)[y]
    cp, co = np.cumsum(p, axis=1)[:, :2], np.cumsum(onehot, axis=1)[:, :2]
    return ((cp - co) ** 2).sum(axis=1) / 2


def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    """Error de calibración esperado, promediado sobre las tres clases (one-vs-rest)."""
    onehot = np.eye(3)[y]
    total = 0.0
    for k in range(3):
        idx = np.minimum((p[:, k] * bins).astype(int), bins - 1)
        for b in range(bins):
            m = idx == b
            if m.any():
                total += m.sum() * abs(p[m, k].mean() - onehot[m, k].mean())
    return total / (3 * len(y))


def block_bootstrap(values: np.ndarray, blocks: np.ndarray, n: int = 2000,
                    seed: int = 0, stat=np.mean) -> tuple[float, float, float]:
    """IC 95 % remuestreando bloques completos (jornadas). `values` puede ser 1D o 2D."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(blocks, return_inverse=True)
    sums = np.zeros((len(uniq),) + values.shape[1:])
    np.add.at(sums, inv, values)
    counts = np.bincount(inv, minlength=len(uniq))
    est = stat(values, axis=0) if values.ndim > 1 else stat(values)
    draws = rng.integers(0, len(uniq), (n, len(uniq)))
    boot = sums[draws].sum(axis=1) / counts[draws].sum(axis=1).reshape(
        (n,) + (1,) * (values.ndim - 1))
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
    return est, lo, hi


def calibration_table(p: np.ndarray, y: np.ndarray, bins: int = 10):
    import pandas as pd
    onehot = np.eye(3)[y]
    rows = []
    for k, name in enumerate("HDA"):
        idx = np.minimum((p[:, k] * bins).astype(int), bins - 1)
        for b in range(bins):
            m = idx == b
            if m.sum() >= 20:
                rows.append({"resultado": name, "bin": b, "n": int(m.sum()),
                             "p_media": p[m, k].mean(), "frecuencia": onehot[m, k].mean()})
    return pd.DataFrame(rows)
