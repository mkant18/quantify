"""defects-2.7: post-answer fixes validated by offline replay (consolidation off, rejects resolve to absent, family-gate skip
resolves to absent, unscreened reason cut .95) and the live-answer promotions (pairwise conflict question, gate-probe promotion).
Synthetic fixtures only: fake clients, no model, no network."""
from __future__ import annotations

import json
import re

import pytest

from pipeline import cross_clause, defects as D
from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval.common import clauses

CURE = ("Lessor may terminate a lease for unpaid rent only if the rent remains unpaid 10 days after written notice to Lessee.\n\n"
        "Lessor may terminate the lease immediately when rent is not received by the first of the month.")


def rule(rid="TERM_X", basis="drafting", families=("termination",)):
    return {"id": rid, "title": "Cure window overridden", "basis": basis, "families": list(families), "question": "Does a later clause void the cure window?",
            "applicability": "A cure period is promised and another clause ends the lease without it.",
            "context_requirements": "Both clauses.", "reason": "The immediate-termination clause defeats the promised cure period.",
            "authority_ids": [], "jurisdictions": ["NY"]}


def make_registry(tmp_path, rules):
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": rules}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


class Client:
    """Scripted typed answers. noul: per-key value (suffix _pair has its own); location: the target clause unless told otherwise."""
    name = "fixture"

    def __init__(self, gate=(.1, .1, .8), noul=.9, pair=None, location="target", reason="rule_reason", probe_noul=None):
        self.gate = {"not_applicable": gate[0], "insufficient_context": gate[1], "assessable": gate[2]}
        self.noul, self.pair, self.location, self.reason = noul, pair, location, reason
        self.calls = []

    def ask(self, state, questions):
        self.calls.append(dict(questions))
        out = {}
        for key, q in questions.items():
            base = key.split("#")[0]
            if q["type"] == "noul":
                out[key] = {"noul": self.pair if base.endswith("_pair") else self.noul}
            elif "assessable" in q["criteria"]:
                out[key] = {"choice": max(self.gate, key=self.gate.get), "probabilities": dict(self.gate)}
            elif base.endswith("_reason"):
                pick = self.reason
                out[key] = {"choice": pick, "probabilities": {c: float(c == pick) for c in q["criteria"]}}
            elif base.endswith("_support"):
                out[key] = {"choice": "none", "probabilities": {c: float(c == "none") for c in q["criteria"]}}
            elif "ungrounded" in q["criteria"]:
                target = re.search(r"target (c\d+)", q["instructions"]).group(1)
                pick = "ungrounded" if self.location == "ungrounded" else target
                out[key] = {"choice": pick, "probabilities": {c: float(c == pick) for c in q["criteria"]}}
            else:
                pick = next(iter(q["criteria"]))
                out[key] = {"choice": pick, "probabilities": {c: float(c == pick) for c in q["criteria"]}}
        return out

    def asked(self, suffix):
        return [k for call in self.calls for k in call if k.split("#")[0].endswith(suffix)]


def run(tmp_path, client, text=CURE, rules=None):
    reg = make_registry(tmp_path, rules or [rule()])
    r = DefectDetector(client, reg).analyze(DefectInput(text=text, jurisdiction="NY", brief="", facts={}))
    assert r["status"] == "completed", r["findings"]
    return r, {(f["rule_id"], f["clause_id"]): f for f in r["findings"]}


# ---------------------------------------------------------------- Part A
def test_prompt_version_and_constants():
    assert D.PROMPT_VERSION.startswith("defects-2.")
    assert D.CONSOLIDATE_DOC_SIBLINGS is False
    assert D.REJECT_STATUS == "absent"
    assert D.ROUTER_FAMILY_SKIP_STATUS == "absent"
    assert D.UNSCREENED_REASON_CUT == 0.95


def test_unscreened_drafting_rule_needs_the_higher_reason_cut():
    assert D.reason_cut([], rule()) == 0.95
    assert D.reason_cut([], rule(basis="brief")) == D.CUTS["reason"]


def test_consolidation_is_skipped_unless_enabled(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(DefectDetector, "consolidate_doc_siblings", lambda self, *a, **k: calls.append(1))
    run(tmp_path, Client())
    assert calls == []
    monkeypatch.setattr(D, "CONSOLIDATE_DOC_SIBLINGS", True)
    run(tmp_path, Client())
    assert calls == [1]


def test_location_reject_resolves_to_absent_not_insufficient_context(tmp_path):
    _, found = run(tmp_path, Client(location="ungrounded"), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"absent"}
    assert all(f["probability"] is None and f["evidence"] == [] for f in found.values())


def test_reason_reject_resolves_to_absent_not_insufficient_context(tmp_path):
    _, found = run(tmp_path, Client(reason="unsubstantiated"), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"absent"}


def test_reject_status_constant_can_restore_insufficient_context(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "REJECT_STATUS", "insufficient_context")
    _, found = run(tmp_path, Client(reason="unsubstantiated"), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"insufficient_context"}


def test_family_gate_skip_is_absent_and_stays_sound(tmp_path):
    rules = [rule(f"R{i}", basis="brief", families=("coc",)) for i in range(3)] + \
            [rule("PAY", basis="brief", families=("payment",)), rule("TERM", basis="brief", families=("termination",))]
    reg = make_registry(tmp_path, rules)
    text = "Each party will keep accurate records of deliveries and review them jointly at quarter end."
    r = DefectDetector(Client(noul=.1), reg).analyze(DefectInput(text=text, jurisdiction="NY", brief="Routine administration only.", facts={}))
    assert r["status"] == "completed"
    skipped = [f for f in r["findings"] if f["reason"].startswith("No basis for this rule")]
    assert {f["rule_id"] for f in skipped} == {"PAY", "TERM"} and {f["status"] for f in skipped} == {"absent"}


# ---------------------------------------------------------------- Part B: pairwise conflict question
def test_pair_prompt_shows_both_clauses_and_schema_fields():
    parts = clauses(CURE)
    found = cross_clause.find_conflict_candidates(parts)
    q = D.compile_pair_prompt(found, rule(), parts[1], parts)
    assert "10 days after written notice" in q and "immediately when rent is not received" in q
    assert "Cure window overridden" in q and "defeats the promised cure period" in q and "A cure period is promised" in q
    assert "c1" in q and "c2" in q


def test_pair_prompt_is_empty_without_an_unresolved_pair_for_the_target():
    parts = clauses(CURE)
    found = cross_clause.find_conflict_candidates(parts)
    assert D.compile_pair_prompt(found, rule(), parts[0], parts) == ""  # the earlier clause is not the operative override
    assert D.compile_pair_prompt(found, rule(basis="brief"), parts[1], parts) == ""
    assert D.compile_pair_prompt(found, rule(families=("payment",)), parts[1], parts) == ""
    assert D.compile_pair_prompt([], rule(), parts[1], parts) == ""
    resolved = cross_clause.find_conflict_candidates(clauses(CURE.replace("Lessor may terminate the lease immediately",
                                                                         "Notwithstanding any notice period, Lessor may terminate the lease immediately")))
    assert resolved and D.compile_pair_prompt(resolved, rule(), clauses(CURE)[1], clauses(CURE)) == ""


def test_pair_prompt_has_no_rule_id_branching():
    import inspect
    src = inspect.getsource(D.compile_pair_prompt)
    assert "rule[\"id\"]" not in src and "rule['id']" not in src


def test_below_cut_target_in_a_pair_is_asked_once_and_a_yes_replaces_the_probability(tmp_path):
    client = Client(noul=.3, pair=.8)
    _, found = run(tmp_path, client)
    assert len(client.asked("_pair")) == 1  # c2 only: c1 is the earlier clause
    assert found[("TERM_X", "c2")]["status"] == "present" and found[("TERM_X", "c2")]["probability"] == pytest.approx(.8)
    assert found[("TERM_X", "c1")]["status"] == "absent"


def test_a_no_pair_answer_keeps_the_original_verdict(tmp_path):
    client = Client(noul=.3, pair=.2)
    _, found = run(tmp_path, client)
    assert len(client.asked("_pair")) == 1
    assert found[("TERM_X", "c2")]["status"] == "absent" and found[("TERM_X", "c2")]["probability"] == pytest.approx(.3)


@pytest.mark.parametrize("noul", [.02, .6, .95])
def test_pair_question_only_between_the_floor_and_the_cut(tmp_path, noul):
    client = Client(noul=noul, pair=.9)
    run(tmp_path, client)
    assert client.asked("_pair") == []


def test_pair_question_can_be_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "PAIR_QUESTION", False)
    client = Client(noul=.3, pair=.9)
    _, found = run(tmp_path, client)
    assert client.asked("_pair") == [] and found[("TERM_X", "c2")]["status"] == "absent"


def test_pair_question_is_a_model_answer_through_the_defect_decider(tmp_path):
    # a promoted key still goes through location and reason; a rejected reason keeps it from becoming present
    client = Client(noul=.3, pair=.9, reason="unsubstantiated")
    _, found = run(tmp_path, client)
    assert found[("TERM_X", "c2")]["status"] == "absent"


def test_pair_stage_is_recorded_raw(tmp_path):
    r, _ = run(tmp_path, Client(noul=.3, pair=.8))
    stage = next(e for e in r["raw"] if e["stage"] == "defects_pair")
    assert set(stage["answers"]) == {k for k in stage["answers"] if k.endswith("_pair")} and len(stage["answers"]) == 1


def test_pair_boundaries_are_in_the_defect_resample_radius(tmp_path):
    # INV-5: a first defect answer near the pair floor is resampled, so the floor decision rests on a pooled answer
    client = Client(noul=D.PAIR_QUESTION_FLOOR + .01, pair=.9)
    run(tmp_path, client)
    assert any(k.endswith("#1") and k.startswith("q") and "_pair" not in k for call in client.calls for k in call)


def test_fingerprint_covers_the_new_knobs(tmp_path, monkeypatch):
    det = DefectDetector(Client(), make_registry(tmp_path, [rule()]))
    base = det.fingerprint
    for name, value in (("PAIR_QUESTION_FLOOR", .2), ("PAIR_QUESTION", False), ("CONSOLIDATE_DOC_SIBLINGS", True), ("REJECT_STATUS", "insufficient_context"),
                        ("ROUTER_FAMILY_SKIP_STATUS", "insufficient_context"), ("PROBE_PROMOTE_NOUL", .5), ("PROBE_PROMOTE_GATE_FLOOR", .3)):
        with monkeypatch.context() as m:
            m.setattr(D, name, value)
            assert det.fingerprint != base, name


# ---------------------------------------------------------------- Part B: gate-probe promotion
PROBED = (.38, .15, .47)  # assessable plurality, no insufficient_context support: the abstention probe


def test_probe_with_a_strong_defect_answer_just_under_the_gate_cut_is_promoted(tmp_path):
    _, found = run(tmp_path, Client(gate=PROBED, noul=.92), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"present"}


def test_probe_with_a_moderate_defect_answer_stays_insufficient_context(tmp_path):
    _, found = run(tmp_path, Client(gate=PROBED, noul=.7), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"insufficient_context"}


def test_probe_below_the_gate_floor_is_not_promoted(tmp_path):
    _, found = run(tmp_path, Client(gate=(.35, .25, .40), noul=.95), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"insufficient_context"}


def test_promoted_probe_still_needs_grounded_location_and_reason(tmp_path):
    _, found = run(tmp_path, Client(gate=PROBED, noul=.92, reason="unsubstantiated"), rules=[rule(basis="brief", families=("payment",))])
    assert {f["status"] for f in found.values()} == {"absent"}
