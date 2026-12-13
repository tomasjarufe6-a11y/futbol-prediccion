import json

import pytest

from futbol.config import FEATURES, REPORTS
from futbol.export import paper

NEEDED = [FEATURES / "preds_mezcla.parquet", FEATURES / "prueba_final" / "preds_mezcla.parquet",
          FEATURES / "base.parquet", REPORTS / "prueba_final" / "resultado.json",
          REPORTS / "mercado_validacion.json"]
pytestmark = pytest.mark.skipif(not all(p.exists() for p in NEEDED), reason="faltan datos")


@pytest.fixture(scope="module")
def data():
    return paper.build()


def test_final_matches_report(data):
    ref = json.loads((REPORTS / "prueba_final" / "resultado.json").read_text("utf-8"))["oro"]
    s = data["splits"]["prueba_final"]["summary"]
    assert s["n"] == ref["n"] and s["clv"] == ref["clv"] and s["clv_ci"] == ref["clv_ic"]


def test_validation_matches_report(data):
    ref = json.loads((REPORTS / "mercado_validacion.json").read_text("utf-8"))["h5"]
    s = data["splits"]["validacion"]["summary"]
    assert s["n"] == ref["n"] and s["clv"] == ref["clv"] and s["clv_ci"] == ref["clv_ic"]


def test_curves_and_no_2627(data):
    for s in data["splits"].values():
        n = s["n_bets"]
        c = s["curve"]
        assert len(c["cum_profit"]) == len(c["lo"]) == len(c["hi"]) == n
        assert all(a <= b for a, b in zip(c["lo"], c["hi"], strict=True))
        assert all(b["date"] < "2026-07-01" for b in s["bets"])


def test_no_raw_odds_and_notes(data):
    for s in data["splits"].values():
        assert all("odds_taken" not in b and "fair_close_odds" not in b for b in s["bets"])
        assert s["band_note"].startswith("Banda puntual (no simultánea) de 2.000 ")
        c = s["curve"]
        assert s["n_below_band"] == sum(a < lo for a, lo in zip(c["cum_profit"], c["lo"],
                                                                 strict=True))
    f = data["splits"]["prueba_final"]
    assert f["n_note"] == "Solo 20 apuestas; ROI +51 % es ruido: CLV −7,4 % con IC bajo cero."
    assert "n_note" not in data["splits"]["validacion"]
