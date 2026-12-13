"""Ficha de partido (`futbol.export.match_cards`): reconstrucción de S-log, descomposición del
logit, nada de 2026/27 y contrato de `web/public/data/matches/`."""

import json
import re
import warnings

import numpy as np
import pytest

from futbol.config import FEATURES
from futbol.export import match_cards as MC
from futbol.models import stack as S
from futbol.models import walkforward as W

NEEDED = [FEATURES / "base.parquet", FEATURES / "preds_s_log.parquet",
          MC.PF / "preds_declarado.parquet", *[MC.PF / f"preds_{m}.parquet"
                                                for m in S.BASE_MODELS]]


@pytest.fixture(scope="module")
def fits():
    if not all(p.exists() for p in NEEDED):
        pytest.skip("Faltan datos")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        return MC.slog_tables()


def test_slog_reconstruction_1e9(fits):
    fit, stored = fits
    assert sorted(fit) == MC.VALID_SEASONS + MC.FINAL_SEASONS
    for s, f in fit.items():
        d = MC.decompose(f)
        p = MC.softmax_from_logits(d["logit_hd"], d["logit_ad"])
        ref = stored[s].reindex(f["index"])[["p_h", "p_d", "p_a"]].to_numpy()
        assert np.isfinite(ref).all()
        assert np.abs(p - ref).max() < 1e-9
        assert np.abs(f["p"] - ref).max() < 1e-9


def test_contributions_sum_to_logit(fits):
    fit, _ = fits
    for f in fit.values():
        d = MC.decompose(f)
        p = f["p"]
        assert np.allclose(d["b_hd"] + d["c_hd"].sum(axis=1), np.log(p[:, 0] / p[:, 1]),
                           atol=1e-9)
        assert np.allclose(d["b_ad"] + d["c_ad"].sum(axis=1), np.log(p[:, 2] / p[:, 1]),
                           atol=1e-9)
        # las familias cubren cada variable exactamente una vez
        fam_vars = [v for _, _, vs in MC.FAMILIES for v in vs]
        assert sorted(fam_vars) == sorted(S.feature_cols(False))


def test_final_test_gate_closed_after_export(fits):
    assert W.dev_limit() == W.MAX_DEV_SEASON


def test_dc_rho_recovery():
    lh, la, rho = np.array([1.4, 0.7]), np.array([1.1, 2.3]), np.array([-0.08, 0.05])
    p = MC.onextwo(MC.dc_grid(lh, la, rho))
    assert np.allclose(MC.recover_rho(lh, la, p[:, 1]), rho, atol=1e-12)


# ------------------------------------------------------------------ contrato de los JSON
def _files():
    idx = MC.OUT / "index.json"
    if not idx.exists():
        pytest.skip("Sin exportación (python -m futbol.export.match_cards)")
    return idx, sorted(MC.OUT.glob("*_*.json"))


def _p3_ok(p, tol=2e-4):
    return (p is None) or (set(p) == {"h", "d", "a"} and all(0 <= v <= 1 for v in p.values())
                           and abs(sum(p.values()) - 1) <= tol)


def test_no_2026_and_contract():
    idx, files = _files()
    index = json.loads(idx.read_text("utf-8"))
    res = MC.reserva()
    assert index["reserva"] == res and "685 de 3.504" in res
    seasons = [s["season"] for s in index["seasons"]]
    assert seasons == list(range(2019, 2026))
    names = {lg["file"] for s in index["seasons"] for lg in s["leagues"]}
    assert names == {f.name for f in files}
    total = idx.stat().st_size
    nvars = len(S.feature_cols(False))
    for f in files:
        total += f.stat().st_size
        assert re.fullmatch(r"20(19|2[0-5])_(E0|SP1|I1|D1|F1)\.json", f.name)
        d = json.loads(f.read_text("utf-8"))
        assert d["season"] <= 2025 and d["split"] == ("validacion" if d["season"] <= 2023
                                                      else "prueba_final")
        assert len(d["variables"]) == nvars
        keys = [fam["key"] for fam in d["families"]]
        assert d["reserva"] == res and d["note"] == MC.CONTRIB_NOTE
        assert [c["key"] for c in d["combined"]] == ["dixon_coles_total"]
        assert d["combined"][0]["families"] == ["dc005", "dc006"]
        for m in d["matches"]:
            assert "_2026_" not in m["id"]
            assert m["date"] < "2026-07-01"
            assert _p3_ok(m["p_model"]) and m["p_model"] is not None
            assert all(_p3_ok(v) for v in m["inputs"].values())
            assert _p3_ok(m["p_market_pre"]) and _p3_ok(m["p_close"])
            if not m["market_pre_usable"]:
                assert m["p_market_pre"] is None
            assert len(m["top_scores"]) == MC.TOP_SCORES
            assert all(len(t) == 3 for t in m["top_scores"])
            assert m["result"] in ("H", "D", "A") and len(m["score"]) == 2
            e = m["explain"]
            assert set(e["families"]) == set(keys)
            for k in ("hd", "ad"):
                # combinada = dc005 + dc006 (cada una redondeada a 4 decimales)
                tot = e["families"]["dc005"][k] + e["families"]["dc006"][k]
                assert abs(e["combined"]["dixon_coles_total"][k] - tot) <= 1.5e-4
                assert len(e["vars"][k]) == nvars
                fam_sum = sum(v[k] for v in e["families"].values()) + e["intercept"][k]
                assert abs(fam_sum - e["logit"][k]) < 1e-3
            ph, pd_, pa = (m["p_model"][k] for k in "hda")
            assert abs(np.log(ph / pd_) - e["logit"]["hd"]) < 5e-3
            assert abs(np.log(pa / pd_) - e["logit"]["ad"]) < 5e-3
    assert total < 25 * 2**20
