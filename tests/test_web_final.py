"""El bloque `final_test` de metrics.json es una copia fiel de reports/prueba_final/."""

from __future__ import annotations

import json

import pytest

from futbol.export import web_data as W

RES = W.FINAL_DIR / "resultado.json"
R3 = W.FINAL_DIR / "correctiva_r3.json"


def _load(p):
    return json.loads(p.read_text("utf-8"))


def _check(ft: dict) -> None:
    res, r3 = _load(RES), _load(R3)
    assert ft["seasons"] == res["seasons"] == [2024, 2025]
    assert ft["period"] == "2024/25–2025/26"
    assert ft["n"] == res["n_bronce"] and ft["declared_model"] == res["declarado"]
    assert ft["logloss"] == res["logloss"]
    assert ft["verdict"] == {"bronce": True, "plata": False, "oro": False}
    assert ft["verdict"] == {k: res[k]["cumple"] for k in ("bronce", "plata", "oro")}
    for k in ("bronce", "plata", "oro"):
        assert ft[k] == res[k]
    assert ft["phrases"] == res["frases"]
    # Los cuatro baselines, con Δ log-loss, IC y Δ RPS idénticos a la fuente.
    by = {c["baseline"]: c for c in ft["bronce"]["comparaciones"]}
    assert set(by) == {"dixon_coles", "dc_justo", "dc005", "catboost_pi"}
    for c in res["bronce"]["comparaciones"]:
        for f in ("d", "lo", "hi", "d_rps"):
            assert by[c["baseline"]][f] == c[f]
    # Brecha con el cierre: 1,53 %.
    assert ft["plata"]["brecha_cierre"] == res["plata"]["brecha_cierre"]
    assert round(ft["plata"]["brecha_cierre"] * 100, 2) == 1.53
    assert ft["oro"]["n"] == res["oro"]["n"] == 20
    assert ft["oro"]["clv_ic"] == res["oro"]["clv_ic"]
    # Corrida correctiva (S-log-r3).
    cor = ft["corrective"]
    assert cor["comparisons"] == r3["comparaciones"]
    assert cor["n"] == r3["n"] and cor["confirms"] is r3["confirma"] is True
    assert cor["logloss"] == r3["logloss"] and cor["phrase"] == r3["frase"]
    assert cor["minus_declared"] == r3["s_log_r3_menos_s_log"]
    assert "sha256" not in cor
    # Frase pública definitiva y reserva.
    card = W.FINAL_CARD.read_text("utf-8")
    assert ft["public_phrase"].startswith("En la prueba final (2024/25–2025/26")
    assert ft["public_phrase"].endswith("(sin Plata ni Oro).")
    assert ft["public_phrase"].split(" ")[0:4] == ["En", "la", "prueba", "final"]
    assert ft["public_phrase"][:40] in " ".join(card.split())
    assert ft["reservation"] == ("Un insumo (H1-tiros) usaba tiros sin el rezago de publicación; "
                                 "la versión corregida da lo mismo.")


def test_final_test_matches_sources():
    if not RES.exists() or not R3.exists():
        pytest.skip("Sin reports/prueba_final")
    _check(W.final_test())


def test_published_final_test_matches_sources():
    met = W.WEB_DATA / "metrics.json"
    if not RES.exists() or not met.exists():
        pytest.skip("Sin datos")
    _check(_load(met)["final_test"])


def test_public_phrase_parser():
    text = ('x\n**Frase pública definitiva:** "Uno dos,\ntres (Δ = −0,1 [−0,2; 0,0])." Base: '
            '"otra cosa más larga que no va"\n\nfin')
    assert W.public_phrase(text) == "Uno dos, tres (Δ = −0,1 [−0,2; 0,0])."
    assert W.public_phrase("sin frase") is None


def test_final_test_missing(tmp_path):
    assert W.final_test(tmp_path, tmp_path / "no.md") is None


def test_status_drops_bold_note():
    lines = ["- Estado: cerrada (sin Plata ni Oro). **Enmendada el 2026-12-13 después"]
    assert W._status(lines) == "cerrada (sin Plata ni Oro)"
