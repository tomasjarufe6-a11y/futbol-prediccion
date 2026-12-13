"""Explorador de equipos (`futbol.export.teams`): reproducibilidad de DC-005 y contrato JSON."""

import json

import numpy as np
import pandas as pd
import pytest

from futbol.config import FEATURES
from futbol.export import teams as T

LEAGUE, SEASON, NDAYS = "I1", 2018, 6
SERIES_KEYS = ["date", "season", "a", "d", "net", "sd_a", "sd_d", "sd_net"]
SEASON_KEYS = ["season", "label", "league", "played", "points", "gf_pg", "ga_pg", "sot_for_pg",
               "sot_against_pg", "xs_for_pg", "xs_against_pg"]


@pytest.fixture(scope="module")
def fitted():
    if not (FEATURES / "base.parquet").exists() or not (FEATURES / "preds_dc005.parquet").exists():
        pytest.skip("Faltan base.parquet o preds_dc005.parquet")
    base = T.load_base(SEASON)
    pts, fits = T.fit_league(base, LEAGUE, (SEASON, SEASON), T.params(), limit=NDAYS)
    return base, pts, fits


@pytest.fixture(scope="module")
def exported():
    if not (T.OUT / "index.json").exists():
        pytest.skip("Falta la exportación (python -m futbol.export.teams)")
    index = json.loads((T.OUT / "index.json").read_text("utf-8"))
    files = {t["id"]: json.loads((T.OUT / f"{t['id']}.json").read_text("utf-8"))
             for t in index["teams"]}
    return index, files


def test_reproduces_dc005_lambdas(fitted):
    """λ = exp(μ + hfa + a_h − d_v) con los a, d del exportador = preds_dc005 a 1e-9."""
    base, _, fits = fitted
    preds = pd.read_parquet(FEATURES / "preds_dc005.parquet").set_index("match_id")
    checked = 0
    for dec, _, teams, th, fb in fits:
        assert not fb
        n, idx = len(teams), {t: i for i, t in enumerate(teams)}
        mu, hfa = th[2 * n], th[2 * n + 1]
        rows = base[(base["league"] == LEAGUE) & (base["decision_utc"] == dec)]
        for mid, h, v in zip(rows["match_id"], rows["home"], rows["away"], strict=True):
            lh = np.exp(mu + hfa + th[idx[h]] - th[n + idx[v]])
            la = np.exp(mu + th[idx[v]] - th[n + idx[h]])
            assert abs(lh - preds.loc[mid, "lambda_h"]) < 1e-9
            assert abs(la - preds.loc[mid, "lambda_a"]) < 1e-9
            checked += 1
    assert checked >= 20


def test_exported_values_match_fit(fitted, exported):
    """Lo publicado es el mismo ajuste, redondeado a 4 decimales."""
    _, pts, _ = fitted
    _, files = exported
    for r in pts.itertuples():
        s = files[T.slugify(r.team)]["series"]
        i = s["date"].index(r.date.strftime("%Y-%m-%d"))
        for k in ("a", "d", "net", "sd_a", "sd_d", "sd_net"):
            assert s[k][i] == pytest.approx(getattr(r, k), abs=6e-5)


def test_uncertainty_sane(fitted):
    _, pts, _ = fitted
    sd = pts[["sd_a", "sd_d", "sd_net"]].to_numpy()
    assert np.isfinite(sd).all() and (sd > 0).all() and (sd < 1).all()
    # net está centrado en la liga en cada fecha
    assert np.allclose(pts.groupby("date")["net"].mean(), 0, atol=1e-12)


def test_no_2026_27():
    with pytest.raises(ValueError):
        T.load_base(2026)


def test_no_2026_27_in_export(exported):
    index, files = exported
    assert index["seasons"][1] <= 2025
    for t in index["teams"]:
        assert max(t["seasons"]) <= 2025 and t["last_season"] <= 2025
    for f in files.values():
        assert max(f["series"]["season"]) <= 2025
        assert max(f["series"]["date"]) < "2026-07-01"
        assert not f["by_season"]["season"] or max(f["by_season"]["season"]) <= 2025


def test_json_contract(exported):
    index, files = exported
    assert set(index) >= {"generated_utc", "model", "seasons", "leagues", "current", "teams"}
    assert len({t["id"] for t in index["teams"]}) == len(index["teams"])
    ranks: dict[str, list[int]] = {}
    for t in index["teams"]:
        assert set(t) >= {"id", "name", "leagues", "seasons", "last_date", "a", "d", "net", "rank"}
        if t["rank"] is not None:
            ranks.setdefault(t["last_league"], []).append(t["rank"])
        f = files[t["id"]]
        s = f["series"]
        n = len(s["date"])
        assert n > 0 and all(len(s[k]) == n for k in SERIES_KEYS)
        assert s["date"] == sorted(s["date"])
        assert all(isinstance(x, float | int) for k in SERIES_KEYS[2:] for x in s[k])
        b = f["by_season"]
        assert all(len(b[k]) == len(b["season"]) for k in SEASON_KEYS)
        assert t["a"] == s["a"][-1] and t["d"] == s["d"][-1]
    assert set(ranks) == set(index["leagues"])
    for r in ranks.values():
        assert min(r) == 1 and len(r) in (18, 20)
    total = sum(p.stat().st_size for p in T.OUT.glob("*.json"))
    assert total < 8e6
