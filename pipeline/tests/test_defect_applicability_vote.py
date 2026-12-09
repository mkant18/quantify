"""The applicability gate is asked APPLICABILITY_SAMPLES times and pooled, so one stray answer cannot flip a finding."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline import defects
from pipeline.defects import DefectDetector, DefectInput, pooled

LABELS = {"not_applicable", "insufficient_context", "assessable"}


@pytest.fixture
def registry(tmp_path):
    rule = {"id": "NOTICE", "basis": "contract", "families": ["termination"], "question": "q", "applicability": "a",
            "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": ["NY"]}
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": [rule]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


def answer(pick, p=1.0):
    rest = (1 - p) / 2
    return {"choice": pick, "probabilities": {label: (p if label == pick else rest) for label in LABELS}}


class Client:
    """Gives the applicability answers in `gate_script` in turn (one per applicability call); later stages say no defect."""
    name = "fixture"

    def __init__(self, gate_script):
        self.gate_script, self.gate_calls, self.calls = list(gate_script), 0, 0

    def ask(self, state, questions):
        self.calls += 1
        out = {}
        for key, q in questions.items():
            if q["type"] == "noul":
                out[key] = {"noul": .1}
            elif "assessable" in q["criteria"]:
                out[key] = self.gate_script[self.gate_calls]
            else:
                out[key] = answer(next(iter(q["criteria"])))
        if any("assessable" in q.get("criteria", {}) for q in questions.values()):
            self.gate_calls += 1
        return out


def run(registry, script):
    client = Client(script)
    result = DefectDetector(client, registry).analyze(DefectInput(text="A clause", jurisdiction="NY"))
    assert result["status"] == "completed"
    return client, result


def test_gate_is_asked_once_per_sample(registry):
    client, result = run(registry, [answer("not_applicable")] * defects.APPLICABILITY_SAMPLES)
    assert client.gate_calls == defects.APPLICABILITY_SAMPLES
    stage = result["raw"][0]
    assert stage["stage"] == "applicability" and len(stage["samples"]) == defects.APPLICABILITY_SAMPLES
    assert result["applicability_samples"] == defects.APPLICABILITY_SAMPLES
    assert result["findings"][0]["status"] == "absent"


def test_one_stray_sample_is_outvoted(registry):
    # Two confident not_applicable answers and one insufficient_context: the finding stays absent.
    script = [answer("not_applicable", .9), answer("insufficient_context", .9), answer("not_applicable", .9)]
    _, result = run(registry, script)
    assert result["findings"][0]["status"] == "absent"
    pooled_gate = result["raw"][0]["answers"]["q0"]
    assert pooled_gate["choice"] == "not_applicable" and pooled_gate["votes"]["not_applicable"] == 2


def test_pooled_probability_must_still_clear_the_threshold(registry):
    # Split three ways: not_applicable wins on the mean but at 0.4, below 0.5, so the status is insufficient_context.
    script = [answer("not_applicable", .6), answer("assessable", .6), answer("insufficient_context", .6)]
    script[1]["probabilities"] = {"not_applicable": .3, "insufficient_context": .1, "assessable": .6}
    script[2]["probabilities"] = {"not_applicable": .3, "insufficient_context": .6, "assessable": .1}
    _, result = run(registry, script)
    gate = result["raw"][0]["answers"]["q0"]
    assert gate["choice"] == "not_applicable" and gate["probabilities"]["not_applicable"] == pytest.approx(.4)
    assert result["findings"][0]["status"] == "insufficient_context"


def test_exact_tie_breaks_toward_insufficient_context():
    a = {"choice": "not_applicable", "probabilities": {"not_applicable": .5, "insufficient_context": .5, "assessable": 0}}
    b = {"choice": "insufficient_context", "probabilities": {"not_applicable": .5, "insufficient_context": .5, "assessable": 0}}
    assert pooled([a, b], LABELS)["choice"] == "insufficient_context"


def test_majority_breaks_a_tie_in_mean_probability():
    a = answer("not_applicable", .5)
    a["probabilities"] = {"not_applicable": .5, "insufficient_context": .5, "assessable": 0}
    b = dict(a, choice="not_applicable")
    c = {"choice": "insufficient_context", "probabilities": dict(a["probabilities"])}
    assert pooled([a, b, c], LABELS)["choice"] == "not_applicable"


def test_pooled_rejects_a_surplus_probability_key():
    # The extra key keeps the total at 1.0, so only the key-set check can reject this sample.
    sample = {"choice": "assessable", "probabilities": {**answer("assessable", .6)["probabilities"], "maybe": 0.0}}
    assert sum(sample["probabilities"].values()) == pytest.approx(1)
    with pytest.raises(ValueError, match="probability keys"):
        pooled([sample], LABELS)


def test_pooled_output_keys_are_sorted_and_hash_seed_independent():
    out = pooled([answer("assessable", .6)], LABELS)
    assert list(out["probabilities"]) == sorted(LABELS)
    assert list(out["votes"]) == sorted(LABELS)
    # A fresh interpreter per seed makes the check independent of this process's hash order.
    script = '''
import json
from pipeline.defects import pooled

labels = {"not_applicable", "insufficient_context", "assessable"}
sample = {"choice": "assessable", "probabilities": {"not_applicable": 0.2, "insufficient_context": 0.2, "assessable": 0.6}}
out = pooled([sample], labels)
print(json.dumps([list(out["probabilities"]), list(out["votes"])]))
'''
    root = Path(__file__).resolve().parents[2]
    for seed in ("0", "1", "2", "3"):
        done = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, check=False, timeout=60,
                              cwd=root, env={**os.environ, "PYTHONHASHSEED": seed})
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == [sorted(LABELS), sorted(LABELS)]


def test_raw_samples_keep_each_original_answer(registry):
    script = [answer("not_applicable", .9), answer("insufficient_context", .6), answer("assessable", .8)]
    _, result = run(registry, script)
    stage = result["raw"][0]
    assert [sample["q0"] for sample in stage["samples"]] == script
    assert stage["samples"][2]["q0"]["probabilities"]["assessable"] == .8
    assert all(stage["answers"]["q0"] is not sample["q0"] for sample in stage["samples"])


def test_zero_samples_is_not_treated_as_the_default(registry):
    det = DefectDetector(Client([]), registry)
    with pytest.raises(ValueError, match="no samples to pool"):
        det.ask_pooled({}, {"q0": {"type": "choice", "criteria": list(LABELS)}}, samples=0)
    assert det.client.calls == 0


@pytest.mark.parametrize("bad", [
    {"choice": "maybe", "probabilities": {label: 1 / 3 for label in LABELS}},
    {"choice": "assessable", "probabilities": {"assessable": 1.0}},
    {"choice": "assessable", "probabilities": {"not_applicable": .9, "insufficient_context": .9, "assessable": .9}},
])
def test_any_invalid_sample_fails_the_case(registry, bad):
    client = Client([answer("assessable"), bad, answer("assessable")])
    result = DefectDetector(client, registry).analyze(DefectInput(text="A clause", jurisdiction="NY"))
    assert result["status"] == "error" and result["findings"][0]["status"] == "error"


def test_sample_count_is_part_of_the_fingerprint(registry, monkeypatch):
    det = DefectDetector(Client([]), registry)
    before = det.fingerprint
    monkeypatch.setattr(defects, "APPLICABILITY_SAMPLES", 5)
    assert det.fingerprint != before
