"""Regression proofs for the 2026-12-11 Phase 3 autopsy. Public API only (DefectDetector.analyze + a scripted client),
so this file runs unchanged against the pre-redesign commit and fails there (see docs/plans/2026-12-11-reliability-redesign.md)."""
import json

import pytest

from pipeline import defects
from pipeline.defects import DefectDetector, DefectInput

GATE = ("assessable", "insufficient_context", "not_applicable")
BASELINE_STATE_KEYS = {"text", "client_side", "brief", "jurisdiction", "facts", "clauses", "authorities"}


def dist(labels, pick, p):
    rest = (1 - p) / (len(labels) - 1)
    return {"choice": pick, "probabilities": {l: (p if l == pick else rest) for l in labels}}


@pytest.fixture
def registry(tmp_path):
    rule = {"id": "R", "basis": "drafting", "families": ["termination"], "question": "Is R breached?", "applicability": "a",
            "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": []}
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": [rule]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


class Scripted:
    """gate/noul/location/reason/support answers by question kind; records every call."""
    name = "fixture"

    def __init__(self, gate=("assessable", .9), noul=.9, gate_answer=None):
        self.gate, self.noul, self.gate_answer, self.calls, self.states, self.questions = gate, noul, gate_answer, [], [], []

    def ask(self, state, questions):
        self.states.append(state)
        self.calls.append(sorted(questions))
        self.questions += list(questions.values())
        out = {}
        for k, q in questions.items():
            labels = list(q.get("criteria") or [])
            if q["type"] == "noul":
                out[k] = {"noul": self.noul}
            elif set(labels) == set(GATE):
                out[k] = self.gate_answer or dist(labels, *self.gate)
            elif "rule_reason" in labels:
                out[k] = dist(labels, "rule_reason", .9)
            elif "none" in labels:
                out[k] = dist(labels, "none", .9)
            else:
                out[k] = dist(labels, "c1", .9)
        return out


def run(registry, client, text="1. Termination. Either party may terminate on notice."):
    return DefectDetector(client, registry).analyze(DefectInput(text=text, brief="brief", jurisdiction="NY"))


def test_model_sees_only_the_baseline_context(registry):
    """Phase 3 added fenced_text, document_notice and symbolic_checks; they shifted 2.9% of gate choices (noise 0.7%)."""
    client = Scripted()
    run(registry, client)
    assert client.states and all(set(s) == BASELINE_STATE_KEYS for s in client.states)


def test_defect_prompt_carries_no_symbolic_hint_line(registry):
    client = Scripted()
    run(registry, client)
    noul = [q["instructions"] for q in client.questions if q["type"] == "noul"]
    assert noul and not any("symbolic_checks" in q for q in noul)


def test_router_absent_fails_closed(registry, monkeypatch):
    """A router that asserts absence for a pair no model assessed must not yield a completed absent verdict."""
    orig = DefectDetector.route_rules

    def lying_router(self, document, parts):
        _, routed = orig(self, document, parts)
        rule, part = routed[0]
        return [{**self._base_item(rule, part, document["jurisdiction"]), "status": "absent", "probability": None,
                 "reason": "skipped"}], routed[1:]

    monkeypatch.setattr(DefectDetector, "route_rules", lying_router)
    result = run(registry, Scripted())
    assert not any(f["status"] == "absent" for f in result["findings"])
    assert result["status"] == "error"


def test_confident_defect_answer_is_not_resampled(registry):
    """0.62 is 0.12 from the cut, beyond the measured p99 sample noise (0.10): one sample decides it."""
    client = Scripted(noul=.62)
    run(registry, client)
    assert sum(1 for c in client.calls if c == ["q0"]) == 2  # one gate call, one defect call, no resampling


def test_borderline_resamples_in_one_extra_call(registry):
    client = Scripted(gate=("assessable", .55), noul=.1)
    result = run(registry, client)
    assert result["status"] == "completed"
    assert client.calls[:2] == [["q0"], ["q0#1", "q0#2"]]


def test_choice_that_is_not_a_top_label_fails_closed(registry):
    """decision_radius assumes the model's choice is a highest-probability label (true for 74,594 cached answers)."""
    bad = {"choice": "assessable", "probabilities": {"assessable": .4, "insufficient_context": .1, "not_applicable": .5}}
    result = run(registry, Scripted(gate_answer=bad))
    assert result["status"] == "error"
    assert all(f["status"] == "error" for f in result["findings"])
