"""Phase 4 selective escalation: Jev-first, a hard <=5% per-run cap, schema-only selection, BudgetTransport accounting.
Everything is a fake transport: no network, no model call."""
from __future__ import annotations

import pytest

from pipeline.defects import DefectDetector
from pipeline.escalation import EscalationGovernor, EscalationPolicy
from pipeline.eval.budget import BudgetExceeded, BudgetTransport
from pipeline.models.systemone import SystemOne


class FakeClient:
    """SystemOne-shaped: answers each question from probs (resample keys 'k#i' answer like 'k'); logs every asked key."""
    max_questions = 64

    def __init__(self, name, probs):
        self.name, self.probs, self.asked = name, probs, []

    def ask(self, state, questions):
        self.asked.append(list(questions))
        return {k: {"type": "noul", "noul": self.probs[k.split("#")[0]]} for k in questions}


def qs(n):
    return {f"q{i}": {"type": "noul", "instructions": f"is {i}?"} for i in range(n)}


DECIDERS = lambda qq: {k: ((lambda a: a["noul"] >= 0.5), False) for k in qq}


def detector(first, strong, **policy):
    return DefectDetector(first, escalation_client=strong, escalation_policy=EscalationPolicy(**policy))


def test_policy_enforces_the_jev_first_cap():
    with pytest.raises(ValueError):
        EscalationPolicy(max_rate=0.06)
    with pytest.raises(ValueError):
        EscalationPolicy(max_rate=0)
    with pytest.raises(ValueError):
        EscalationPolicy(band_radius=0)
    with pytest.raises(ValueError):
        EscalationPolicy(stages=("applicability",))
    assert EscalationPolicy().max_rate == 0.05


def test_client_and_policy_come_together():
    with pytest.raises(ValueError):
        DefectDetector(FakeClient("jev", {}), escalation_client=FakeClient("s", {}))
    with pytest.raises(ValueError):
        DefectDetector(FakeClient("jev", {}), escalation_policy=EscalationPolicy())


def test_off_by_default_changes_nothing_and_fingerprint_has_no_escalation_term():
    q = qs(40)
    first = FakeClient("jev", {k: 0.52 for k in q})
    d = DefectDetector(first)
    pooled, _ = d.ask_voted({}, q, DECIDERS(q), "defect")
    assert d.escalation_summary() is None
    assert all(not p.escalated and "escalated" not in p.raw() for p in pooled.values())
    assert all(p.decision is True for p in pooled.values())


def test_fingerprint_includes_policy_and_model_when_on():
    base = DefectDetector(FakeClient("jev", {})).fingerprint
    a = detector(FakeClient("jev", {}), FakeClient("strong-a", {})).fingerprint
    b = detector(FakeClient("jev", {}), FakeClient("strong-b", {})).fingerprint
    c = detector(FakeClient("jev", {}), FakeClient("strong-a", {}), band_radius=0.10).fingerprint
    assert len({base, a, b, c}) == 4


def test_closest_questions_escalate_first_under_the_five_percent_cap_and_strong_decides():
    q = qs(40)  # 40 asked -> floor(0.05 x 40) = 2 slots
    probs = {k: 0.9 for k in q}
    probs["q3"], probs["q7"], probs["q9"] = 0.49, 0.53, 0.56  # radii .01 .03 .06, all inside the band
    first, strong = FakeClient("jev", probs), FakeClient("strong", {"q3": 0.10, "q7": 0.95, "q9": 0.1})
    d = detector(first, strong)
    pooled, _ = d.ask_voted({}, q, DECIDERS(q), "defect")
    assert sorted(k for kk in strong.asked for k in kk) == ["q3", "q7"]
    assert pooled["q3"].escalated and pooled["q3"].decision is False  # strong overrode Jev through the same decider
    assert pooled["q3"].raw()["pre_escalation"]["decision"] is False and pooled["q7"].decision is True
    assert not pooled["q9"].escalated  # cap reached; Jev keeps it
    assert d.escalation_summary()["escalated"] == 2 and d.escalation_summary()["rate"] <= 0.05


def test_nothing_escalates_outside_the_band_or_a_non_escalating_stage_or_ineligible_keys():
    q = qs(40)
    near = {k: 0.51 for k in q}
    strong = FakeClient("strong", near)
    d = detector(FakeClient("jev", near), strong)
    d.ask_voted({}, q, DECIDERS(q), "applicability")
    d.ask_voted({}, q, DECIDERS(q), "rule-selection")
    assert strong.asked == []
    d.ask_voted({}, q, DECIDERS(q), "defect", escalable={"q1"})
    assert [k for kk in strong.asked for k in kk] == ["q1"]
    far = FakeClient("strong", {})
    d2 = detector(FakeClient("jev", {k: 0.95 for k in q}), far)
    d2.ask_voted({}, q, DECIDERS(q), "defect")
    assert far.asked == []


def test_running_cap_holds_across_many_calls():
    g = EscalationGovernor(EscalationPolicy())
    asked = escalated = 0
    for _ in range(200):
        g.register(7)
        asked += 7
        escalated += g.grant(5)
        assert escalated <= 0.05 * asked
    assert g.summary()["rate"] <= 0.05 and escalated > 0


class StubTransport:
    name, model = "jev", "jev-1.13.0"

    def __init__(self, probs):
        self.probs, self.sent = probs, 0

    def post(self, body, tries=1):
        self.sent += 1
        return {"model": self.model, "answers": {k: {"type": "noul", "noul": self.probs[k.split("#")[0]]} for k in body["questions"]},
                "usage": {"input_tokens": 500, "output_tokens": 5}}


def test_escalated_calls_are_accounted_in_the_budget_ledger(tmp_path):
    q = qs(40)
    probs = {k: 0.9 for k in q}
    probs["q1"] = probs["q2"] = 0.5
    stub = StubTransport({k: 0.2 for k in q})
    bt = BudgetTransport(stub, tmp_path / "esc.sqlite", 1.0, max_calls=5)
    d = detector(FakeClient("jev", probs), SystemOne(bt))
    pooled, _ = d.ask_voted({}, q, DECIDERS(q), "defect")
    s = bt.summary()
    assert stub.sent == 1 and s["calls"] == 1 and s["reported_input_tokens"] == 500 and s["states"] == {"completed": 1}
    assert pooled["q1"].escalated and pooled["q1"].decision is False


def test_escalation_budget_exhaustion_halts_instead_of_silently_skipping(tmp_path):
    q = qs(40)
    stub = StubTransport({k: 0.2 for k in q})
    bt = BudgetTransport(stub, tmp_path / "esc.sqlite", 1.0, max_calls=1)
    d = detector(FakeClient("jev", {k: 0.5 for k in q}), SystemOne(bt))
    d.ask_voted({}, q, DECIDERS(q), "defect")
    with pytest.raises(BudgetExceeded):
        d.ask_voted({}, q, DECIDERS(q), "defect")
