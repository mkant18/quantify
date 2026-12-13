"""The applicability gate is asked once when confident and, when borderline, pooled with two extra samples in one
call, so one stray answer cannot flip a finding."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline import defects
from pipeline.defects import DefectDetector, DefectInput, gate_decision, mean_answer, pool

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


def gate(choice, na, ic, asm):
    return {"choice": choice, "probabilities": {"not_applicable": na, "insufficient_context": ic, "assessable": asm}}


class Client:
    """Gate sample i is gate_script[i]: the first call's key 'q0' is sample 0 and a resample's 'q0#i' is sample i.
    Defect questions answer 'no defect'. Records the key set of every client call in self.calls."""
    name = "fixture"

    def __init__(self, gate_script):
        self.gate_script, self.calls = list(gate_script), []

    def ask(self, state, questions):
        self.calls.append(set(questions))
        out = {}
        for key, q in questions.items():
            if q["type"] == "noul":
                out[key] = {"noul": .1}
            elif "assessable" in q["criteria"]:
                out[key] = self.gate_script[int(key.partition("#")[2] or 0)]
            else:
                out[key] = answer(next(iter(q["criteria"])))
        return out


def run(registry, script):
    client = Client(script)
    result = DefectDetector(client, registry).analyze(DefectInput(text="A clause", jurisdiction="NY"))
    assert result["status"] == "completed"
    return client, result


def test_confident_gate_is_asked_once(registry):
    client, result = run(registry, [answer("not_applicable")])
    assert client.calls == [{"q0"}]
    stage = result["raw"][0]
    assert len(stage["samples"]) == 1 and stage["answers"]["q0"]["samples_used"] == 1
    assert result["applicability_samples"] == defects.APPLICABILITY_SAMPLES == 3
    assert result["findings"][0]["status"] == "absent"


def test_borderline_gate_gets_exactly_one_extra_call_and_the_pooled_decision(registry):
    script = [gate("not_applicable", .55, .225, .225), gate("not_applicable", .9, .05, .05), gate("not_applicable", .9, .05, .05)]
    client, result = run(registry, script)
    assert client.calls == [{"q0"}, {"q0#1", "q0#2"}]
    expected = gate_decision(mean_answer(script))
    assert expected == "absent"
    assert result["raw"][0]["answers"]["q0"]["decision"] == expected
    assert result["findings"][0]["status"] == "absent"


def test_one_stray_sample_is_outvoted(registry):
    # First sample is borderline (0.55); the resample brings one confident insufficient_context and one confident
    # not_applicable. Mean P(not_applicable) is about 0.52, so the finding stays absent.
    script = [gate("not_applicable", .55, .225, .225), gate("insufficient_context", .1, .8, .1), gate("not_applicable", .9, .05, .05)]
    _, result = run(registry, script)
    gate_answer = result["raw"][0]["answers"]["q0"]
    assert gate_answer["choice"] == "not_applicable" and gate_answer["decision"] == "absent"
    assert result["findings"][0]["status"] == "absent"


def test_pooled_probability_must_still_clear_the_threshold(registry):
    # Mean P(not_applicable) is 0.4 and is the top label, but it is below 0.5, so the status is insufficient_context.
    script = [gate("not_applicable", .55, .225, .225), gate("assessable", .3, .1, .6), gate("insufficient_context", .35, .6, .05)]
    _, result = run(registry, script)
    gate_answer = result["raw"][0]["answers"]["q0"]
    assert gate_answer["choice"] == "not_applicable"
    assert gate_answer["probabilities"]["not_applicable"] == pytest.approx(.4)
    # The pooled gate still does not clear the cut (stage decision stays insufficient_context), but defects-2.4 abstention
    # calibration refuses to turn a fragmented gate (IC mass .33 < .5, no missing-context signal) into an IC claim: the
    # not_applicable plurality resolves to absent (pipeline/tests/test_abstention_calibration.py).
    assert gate_answer["decision"] == "insufficient_context"
    assert result["findings"][0]["status"] == "absent"


def test_pool_decides_the_mean_of_a_majority(registry):
    samples = [gate("not_applicable", .9, .05, .05), gate("not_applicable", .9, .05, .05), gate("insufficient_context", .05, .9, .05)]
    out = pool(samples, gate_decision, "insufficient_context")
    assert out.decision == "absent" and out.samples_used == 3
    assert pool(list(reversed(samples)), gate_decision, "insufficient_context") == out


def test_exact_tie_does_not_silence_the_finding():
    a = gate("not_applicable", .5, .5, 0)
    b = gate("insufficient_context", .5, .5, 0)
    assert pool([a, b], gate_decision, "insufficient_context").decision == "insufficient_context"


def test_borderline_raw_samples_keep_each_original_answer(registry):
    script = [gate("not_applicable", .55, .225, .225), gate("insufficient_context", .2, .6, .2), gate("assessable", .1, .1, .8)]
    _, result = run(registry, script)
    samples = result["raw"][0]["samples"]
    assert samples == [{"q0": script[0]}, {"q0#1": script[1], "q0#2": script[2]}]


def test_zero_samples_raise():
    with pytest.raises(ValueError, match="no samples to pool"):
        pool([], gate_decision, "insufficient_context")


@pytest.mark.parametrize("bad", [
    {"choice": "maybe", "probabilities": {label: 1 / 3 for label in LABELS}},
    {"choice": "assessable", "probabilities": {"assessable": 1.0}},
    {"choice": "assessable", "probabilities": {"not_applicable": .9, "insufficient_context": .9, "assessable": .9}},
])
def test_any_invalid_sample_fails_the_case(registry, bad):
    script = [gate("not_applicable", .55, .225, .225), bad, answer("assessable")]
    result = DefectDetector(Client(script), registry).analyze(DefectInput(text="A clause", jurisdiction="NY"))
    assert result["status"] == "error" and result["findings"][0]["status"] == "error"


def test_surplus_probability_key_is_rejected():
    # The extra key keeps the total at 1.0, so only the key-set check can reject this sample.
    sample = {"choice": "assessable", "probabilities": {**answer("assessable", .6)["probabilities"], "maybe": 0.0}}
    assert sum(sample["probabilities"].values()) == pytest.approx(1)
    with pytest.raises(ValueError, match="probability keys"):
        pool([sample], gate_decision, "insufficient_context")


def test_pooled_output_keys_are_sorted_and_hash_seed_independent():
    sample = gate("assessable", .2, .2, .6)
    assert list(pool([sample], gate_decision, "insufficient_context").answer["probabilities"]) == sorted(LABELS)
    # A fresh interpreter per seed makes the check independent of this process's hash order.
    script = '''
import json
from pipeline.defects import gate_decision, pool

sample = {"choice": "assessable", "probabilities": {"not_applicable": 0.2, "insufficient_context": 0.2, "assessable": 0.6}}
out = pool([sample], gate_decision, "insufficient_context")
print(json.dumps([list(out.answer["probabilities"]), out.decision]))
'''
    root = Path(__file__).resolve().parents[2]
    for seed in ("0", "1", "2", "3"):
        done = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, check=False, timeout=60,
                              cwd=root, env={**os.environ, "PYTHONHASHSEED": seed})
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == [sorted(LABELS), "assessable"]


def test_sample_count_is_part_of_the_fingerprint(registry, monkeypatch):
    det = DefectDetector(Client([]), registry)
    before = det.fingerprint
    monkeypatch.setattr(defects, "APPLICABILITY_SAMPLES", 5)
    assert det.fingerprint != before
