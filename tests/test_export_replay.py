import json

import pytest

from futbol.config import REPORTS, ROOT

REPLAY = ROOT / "web" / "public" / "data" / "replay"
FINAL = REPORTS / "prueba_final" / "resultado.json"
STACK = REPORTS / "stack_seleccion.json"

pytestmark = pytest.mark.skipif(
    not (REPLAY / "index.json").exists() or not FINAL.exists() or not STACK.exists(),
    reason="sin datos exportados",
)


def _load():
    idx = json.loads((REPLAY / "index.json").read_text(encoding="utf-8"))
    return idx, {
        s["season"]: json.loads((REPLAY / s["file"]).read_text(encoding="utf-8"))
        for s in idx["seasons"]
    }


def _mean(seasons, which, key="model"):
    tot = n = 0
    for s in seasons:
        if s["season"] in which:
            tot += s["summary"]["logloss_sum"][key]
            n += s["summary"]["n"]
    return tot / n, n


def test_final_logloss_matches_report():
    idx, _ = _load()
    ref = json.loads(FINAL.read_text(encoding="utf-8"))["logloss"]
    m, _ = _mean(idx["seasons"], {2024, 2025})
    assert abs(m - ref["declarado"]) < 1e-6
    c, _ = _mean(idx["seasons"], {2024, 2025}, "close")
    assert abs(c - ref["cierre"]) < 1e-6


def test_validation_logloss_matches_report():
    idx, _ = _load()
    ref = json.loads(STACK.read_text(encoding="utf-8"))
    m, n = _mean(idx["seasons"], set(range(2019, 2024)))
    assert n == ref["n"]
    assert abs(m - ref["logloss"]["s_log"]) < 1e-6


def test_no_2026_and_roles():
    idx, seasons = _load()
    assert max(s["season"] for s in idx["seasons"]) == 2025
    for s in idx["seasons"]:
        assert ("prueba final" in s["role"]) == (s["season"] >= 2024)
    for doc in seasons.values():
        for d in doc["dates"]:
            assert not d["date"].startswith("2026-0") or d["date"] < "2026-07"
            for m in d["matches"]:
                assert abs(sum(m["p_model"]) - 1) < 1e-3
                assert abs(sum(m["p_close"]) - 1) < 1e-3
    assert sum(p.stat().st_size for p in REPLAY.glob("*.json")) < 15e6


def test_reserva_nota_roles_and_n_pre():
    from futbol.config import FEATURES
    from futbol.export import replay as R

    if not (FEATURES / "base.parquet").exists():
        pytest.skip("Falta base.parquet (CI sin datos)")

    idx, seasons = _load()
    txt = R.reserva()
    assert "685 de 3.504 partidos" in txt and "3 días" in txt
    assert idx["reserva"] == txt and idx["nota_roles"] == R.NOTA_ROLES
    df = R.load()
    usable = df["pre_odds_usable"].fillna(False).astype(bool) & df["p_avg_pre_shin_h"].notna()
    for s in idx["seasons"]:
        doc = seasons[s["season"]]
        assert doc["reserva"] == txt
        n_pre = s["summary"]["n_pre"]
        assert n_pre == int(usable[df["season"] == s["season"]].sum()) < s["summary"]["n"]
        assert n_pre == sum(d["n_pre"] for d in doc["dates"])
