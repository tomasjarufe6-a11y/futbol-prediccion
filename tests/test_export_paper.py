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
        c = s["curve"]
        assert all(len(c[k]) == len(c["season"])
                   for k in ("n", "cum_profit", "lo", "hi", "bank_kelly"))
        assert sum(c["n"]) == len(s["bets"]) == s["n_bets"] == s["summary"]["n"]
        assert all(a <= b for a, b in zip(c["lo"], c["hi"], strict=True))
        assert all(b["month"] < "2026-07" for b in s["bets"])


def test_no_per_bet_field_reveals_odds(data):
    for s in data["splits"].values():
        for b in s["bets"]:
            # sin selección ni resultado: con el resultado público y el acumulado se deduciría
            assert set(b) == {"month", "league", "match"}
            assert len(b["month"]) == 7
        # ningún corte de la curva con una sola apuesta (su diferencia daría la cuota)
        assert all(n >= paper.MIN_PER_CUT >= 2 for n in s["curve"]["n"])


def test_season_groups_merge_singletons():
    assert paper.season_groups({2019: 1, 2020: 3}) == [[2019, 2020]]
    assert paper.season_groups({2019: 3, 2020: 1}) == [[2019, 2020]]
    # MIN_PER_CUT = 3: 2019 (2) se une con 2020 (1); 2021 (1) con 2022 (5)
    assert paper.season_groups({2019: 2, 2020: 1, 2021: 1, 2022: 5}) == [[2019, 2020],
                                                                         [2021, 2022]]
    assert paper.season_groups({2024: 1}) == [[2024]]


def test_no_raw_odds_and_notes(data):
    for s in data["splits"].values():
        assert s["band_note"].startswith("Banda puntual (no simultánea) de 2.000 ")
        c = s["curve"]
        assert s["n_below_band"] == sum(a < lo for a, lo in zip(c["cum_profit"], c["lo"],
                                                                 strict=True))
    f = data["splits"]["prueba_final"]
    assert f["n_note"] == "Solo 20 apuestas; ROI +51 % es ruido: CLV −7,4 % con IC bajo cero."
    assert "n_note" not in data["splits"]["validacion"]
