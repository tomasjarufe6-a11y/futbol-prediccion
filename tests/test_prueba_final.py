"""Protocolo de la prueba final (auditoría previa, B1/B2/M1/M3). Ninguno abre la prueba final."""

import json
import subprocess

import numpy as np
import pytest

from futbol.evaluation import prueba_final as PFm
from futbol.models import walkforward as W


class FakeGit:
    def __init__(self, push_fails: int = 0):
        self.calls, self.push_fails = [], push_fails

    def __call__(self, *args):
        self.calls.append(args)
        if args[0] == "push" and self.push_fails > 0:
            self.push_fails -= 1
            raise subprocess.CalledProcessError(1, "git push")
        return "abc"


def test_json_accepts_numpy_bool():
    res = {"cumple": np.bool_(False), "x": np.float64(0.1), "n": np.int64(3),
           "a": np.array([1, 2])}
    out = json.loads(json.dumps(res, default=PFm.to_jsonable))
    assert out == {"cumple": False, "x": 0.1, "n": 3, "a": [1, 2]}


def test_register_look_ok_after_retry(tmp_path):
    g = FakeGit(push_fails=1)
    assert PFm.register_look(tmp_path, {"miradas": 1}, g)
    assert (tmp_path / "miradas.json").exists()
    assert sum(c[0] == "push" for c in g.calls) == 2


def test_register_look_rolls_back_when_push_fails(tmp_path):
    g = FakeGit(push_fails=10)
    assert not PFm.register_look(tmp_path, {"miradas": 1}, g)
    assert not (tmp_path / "miradas.json").exists()
    assert ("reset", "--soft", "HEAD~1") in g.calls


def test_evaluar_refuses_second_look(tmp_path, monkeypatch):
    monkeypatch.setattr(PFm, "OUT", tmp_path)
    (tmp_path / "miradas.json").write_text("{}", "utf-8")
    with pytest.raises(SystemExit):
        PFm.evaluar_cmd(PFm.CONFIRM, FakeGit())
    with pytest.raises(SystemExit):
        PFm.evaluar_cmd("otra cosa", FakeGit())


def test_preflight_detects_changed_files(tmp_path, monkeypatch):
    monkeypatch.setattr(PFm, "PF", tmp_path)
    (tmp_path / "preds_declarado.parquet").write_bytes(b"x")
    man = {"sha256": {"preds_declarado.parquet": "0" * 64}}
    with pytest.raises(RuntimeError):
        PFm.preflight(man, FakeGit())


def test_dev_limit_closed_outside_context():
    assert W.dev_limit() == W.MAX_DEV_SEASON
    with pytest.raises(PermissionError):
        with W.final_test_open("no"):
            pass
    assert W.dev_limit() == W.MAX_DEV_SEASON
