import json
from pathlib import Path

import pytest

from eval import implementation_regression as runner, preflight as pf


def test_create_once_refuses_repeat_and_manifest_mismatch_before_worker(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "RUNS", tmp_path)
    calls = []
    def snapshot(split, ids, modes, policy, index, folder):
        return {"split": split, "ids": ids, "modes": modes, "policy": policy,
                "prepared_index": None, "root": str(folder), "candidate": {"commit": "unit"}, "version": len(calls)}
    monkeypatch.setattr(pf, "snapshot", snapshot)
    path = pf.freeze("unit", "dev", [], ["embedding"], "frozen")
    assert pf.verify(path)["version"] == 0
    with pytest.raises(FileExistsError):
        pf.freeze("unit", "dev", [], ["embedding"], "frozen")
    calls.append("model mismatch")
    monkeypatch.setattr(runner.subprocess, "run", lambda *a, **kw: pytest.fail("worker dispatch on bad preflight"))
    with pytest.raises(ValueError, match="preflight mismatch"):
        runner.execute(path)
    assert json.loads((path.parent / "failure.json").read_bytes())["error"] == "ValueError"
    with pytest.raises(FileExistsError):
        runner.execute(path)


def test_no_final_split_or_unbound_output(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "RUNS", tmp_path)
    for split in ("test", "challenge", "reserved"):
        with pytest.raises(ValueError):
            pf.exposed(split)
    for name in ("../old", "old/path", str(Path('/absolute'))):
        with pytest.raises(ValueError):
            pf.run_dir(name)
    with pytest.raises(ValueError):
        pf.safe_index(tmp_path / "arbitrary.npz")
