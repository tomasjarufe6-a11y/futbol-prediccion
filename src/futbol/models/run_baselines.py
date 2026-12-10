"""Genera predicciones walk-forward de los baselines -> data/features/preds_<modelo>.parquet."""

from __future__ import annotations

import argparse
import time

import pandas as pd

from futbol.config import FEATURES
from futbol.models import baselines as B
from futbol.models.walkforward import MAX_DEV_SEASON, TRAIN_FIRST, walk_forward

MODELS = {
    "freq": B.freq_fit_predict,
    "elo_logit": B.elo_fit_predict,
    "catboost_pi": B.catboost_pi_fit_predict,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*", default=[*MODELS, "dixon_coles"])
    args = ap.parse_args()
    base = pd.read_parquet(FEATURES / "base.parquet")
    seasons = (TRAIN_FIRST, MAX_DEV_SEASON)
    for name in args.models:
        t = time.time()
        if name == "dixon_coles":
            preds = B.dixon_coles_predict(base, seasons)
        else:
            preds = walk_forward(base, MODELS[name], seasons)
        preds.to_parquet(FEATURES / f"preds_{name}.parquet", index=False)
        print(f"{name}: {len(preds)} predicciones en {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
