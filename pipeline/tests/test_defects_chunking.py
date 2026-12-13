"""Phase 0 regression: the ask_voted resample batch honours the same max-questions limit as the first pass."""
from __future__ import annotations

import pytest

from pipeline.defects import DefectDetector, defect_decision, pool


class FakeClient:
    """Deterministic noul client: every first-pass answer is borderline (0.52); resample answer i is 0.40 + 0.05*i."""

    name = "fixture:chunking"
    served_by = "fixture"

    def __init__(self, max_questions=None):
        if max_questions is not None:
            self.max_questions = max_questions
        self.calls: list[list[str]] = []

    def ask(self, state, questions):
        self.calls.append(list(questions))
        return {k: {"noul": self.answer(k)} for k in questions}

    @staticmethod
    def answer(key):
        if "#" not in key:
            return 0.52
        return round(0.40 + 0.05 * int(key.rsplit("#", 1)[1]), 4)


def _run(n, max_questions=None, stage="defect"):
    detector = DefectDetector(None)
    detector.client = FakeClient(max_questions)
    keys = [f"q{i}" for i in range(n)]
    questions = {k: {"type": "noul", "instructions": k} for k in keys}
    deciders = {k: (defect_decision, False) for k in keys}
    answers, runs = detector.ask_voted({}, questions, deciders, stage,
                                       radius_fns={k: (lambda a: 0.01) for k in keys})
    return detector.client, keys, answers, runs


def _expected(keys, samples_per_key):
    return {k: pool([{"noul": FakeClient.answer(k)}] + [{"noul": FakeClient.answer(f"{k}#{i}")} for i in range(1, samples_per_key)],
                    defect_decision, False) for k in keys}


@pytest.mark.parametrize("n", [1, 13, 64, 70, 130])
def test_every_ask_call_has_at_most_64_questions_and_results_match_the_unchunked_merge(n):
    client, keys, answers, runs = _run(n)
    assert client.calls and all(len(call) <= 64 for call in client.calls), [len(c) for c in client.calls]
    # defects stage: 5 samples -> the first pass plus 4 resamples per key, every one of them asked exactly once
    asked = [k for call in client.calls for k in call]
    assert len(asked) == len(set(asked)) == n * 5
    expected = _expected(keys, 5)
    assert {k: (a.decision, a.answer, a.samples_used) for k, a in answers.items()} == \
           {k: (a.decision, a.answer, a.samples_used) for k, a in expected.items()}


def test_resample_runs_record_the_full_merged_batch_once():
    client, keys, _, runs = _run(70)
    assert len(runs) == 2 and set(runs[1]) == {f"{k}#{i}" for k in keys for i in range(1, 5)}


def test_resample_respects_a_backends_smaller_declared_limit():
    client, keys, answers, _ = _run(30, max_questions=16)
    assert all(len(call) <= 16 for call in client.calls)
    assert {k: a.samples_used for k, a in answers.items()} == {k: 5 for k in keys}


def test_a_small_resample_is_still_one_call():
    """The contract that matters: no extra round-trips below the limit (existing kernel test pins this at 3 keys)."""
    client, _, _, _ = _run(10)
    assert len(client.calls) == 2


def test_chunked_resample_rejects_missing_answers():
    class Dropper(FakeClient):
        def ask(self, state, questions):
            out = super().ask(state, questions)
            if any("#" in k for k in questions):
                out.pop(next(iter(out)))
            return out

    detector = DefectDetector(None)
    detector.client = Dropper()
    questions = {"q0": {"type": "noul", "instructions": "x"}}
    with pytest.raises(ValueError, match="missing or unexpected"):
        detector.ask_voted({}, questions, {"q0": (defect_decision, False)}, "defect", radius_fns={"q0": lambda a: 0.0})
