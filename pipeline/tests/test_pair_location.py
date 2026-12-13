"""defects-2.6: pair-mass location grounding and the pair note at the applicability gate. Schema fields only (basis, families, clause
order), never a rule ID; the screen only widens where the model's own location mass may sit and never decides a verdict (INV-3). Synthetic fixtures."""
import json

import pytest

from pipeline import cross_clause, defects
from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval.common import clauses

CONFLICT = ("Lessor may terminate a lease for unpaid rent only if the rent remains unpaid 10 days after written notice to Lessee.\n\n"
            "Lessor may terminate the lease immediately when rent is not received by the first of the month.")
RESOLVED = CONFLICT.replace("Lessor may terminate the lease immediately", "Notwithstanding Section 1, Lessor may terminate the lease immediately")
LABELS = {"c1", "c2", "missing_protection", "ungrounded"}


def rule(basis="drafting", families=("termination",), rule_id="X"):
    return {"id": rule_id, "title": "t", "basis": basis, "families": list(families), "question": "q", "applicability": "a",
            "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": ["NY"]}


def answer(**probs):
    probs = {k: probs.get(k, 0.0) for k in LABELS} | {k: v for k, v in probs.items() if k in LABELS}
    return {"choice": max(probs, key=lambda k: (probs[k], k)), "probabilities": probs}


def cands(text):
    return cross_clause.find_conflict_candidates(clauses(text))


C2, C1 = {"id": "c2"}, {"id": "c1"}
SPLIT = answer(c1=0.40, c2=0.35, missing_protection=0.15, ungrounded=0.10)


def test_the_split_answer_fails_the_standard_check_but_grounds_on_the_pair():
    assert defects.accepted_location(SPLIT, LABELS) is None
    assert defects.pair_location(cands(CONFLICT), rule(), C2, SPLIT, LABELS) == ("c2", "c1")


def test_only_the_later_clause_of_the_pair_is_grounded():
    assert defects.pair_location(cands(CONFLICT), rule(), C1, SPLIT, LABELS) is None


@pytest.mark.parametrize("probs", [
    dict(c1=0.20, c2=0.25, missing_protection=0.35, ungrounded=0.20),   # pair mass 0.45 < cut
    dict(c1=0.25, c2=0.30, missing_protection=0.10, ungrounded=0.35),   # top label is ungrounded
    dict(c1=0.28, c2=0.27, missing_protection=0.05, ungrounded=0.40),   # pair mass does not beat ungrounded by the margin
])
def test_weak_or_ungrounded_mass_is_rejected(probs):
    assert defects.pair_location(cands(CONFLICT), rule(), C2, answer(**probs), LABELS) is None


def test_requires_a_drafting_rule_and_an_unresolved_candidate_in_its_families():
    found = cands(CONFLICT)
    assert defects.pair_location(found, rule(basis="brief"), C2, SPLIT, LABELS) is None
    assert defects.pair_location(found, rule(families=("payment",)), C2, SPLIT, LABELS) is None
    assert defects.pair_location([], rule(), C2, SPLIT, LABELS) is None
    resolved = cands(RESOLVED)
    assert resolved and all(c.precedence_status == "resolved" for c in resolved)
    assert defects.pair_location(resolved, rule(), C2, SPLIT, LABELS) is None


def test_decision_does_not_depend_on_the_rule_id():
    found = cands(CONFLICT)
    assert defects.pair_location(found, rule(rule_id="ONE"), C2, SPLIT, LABELS) == defects.pair_location(found, rule(rule_id="TWO"), C2, SPLIT, LABELS)


def test_switch_off_restores_the_standard_check(monkeypatch):
    monkeypatch.setattr(defects, "CROSS_CLAUSE", False)
    assert defects.pair_location(cands(CONFLICT), rule(), C2, SPLIT, LABELS) is None


def test_radius_is_the_distance_to_the_nearest_boundary():
    found = cands(CONFLICT)
    near = answer(c1=0.40, c2=0.11, missing_protection=0.4, ungrounded=0.09)   # pair mass 0.51: 0.01 from the cut
    assert defects.pair_location_radius(found, rule(), C2, near, LABELS, 0.3) == pytest.approx(0.01)
    assert defects.pair_location_radius(found, rule(), C1, near, LABELS, 0.3) == 0.3       # no pair for the earlier clause
    assert defects.pair_location_radius([], rule(), C2, near, LABELS, 0.3) == 0.3


# --- end to end with a fake client ---------------------------------------------------------------------------------------

class Client:
    name = "fixture"

    def __init__(self, location):
        self.location, self.gate_questions = location, []

    def ask(self, state, questions):
        out = {}
        for key, q in questions.items():
            crit = list(q.get("criteria", ()))
            if q["type"] == "noul":
                out[key] = {"noul": 0.95}
            elif "_reason" in key:
                out[key] = {"choice": "rule_reason", "probabilities": {"rule_reason": 0.9, "unsubstantiated": 0.1}}
            elif "assessable" in crit:
                self.gate_questions.append(q["instructions"])
                out[key] = {"choice": "assessable", "probabilities": {"not_applicable": 0.0, "insufficient_context": 0.0, "assessable": 1.0}}
            elif "_support" in key:
                out[key] = {"choice": "none", "probabilities": {c: float(c == "none") for c in crit}}
            else:
                probs = {c: self.location.get(c, 0.0) for c in crit}
                out[key] = {"choice": max(probs, key=probs.get), "probabilities": probs}
        return out


@pytest.fixture
def registry(tmp_path):
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": [rule()]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


def run(registry, text, location):
    client = Client(location)
    result = DefectDetector(client, registry).analyze(DefectInput(text=text, jurisdiction="NY", brief="", facts={}))
    assert result["status"] == "completed", result["findings"]
    return {f["clause_id"]: f for f in result["findings"]}, client


def test_split_location_on_a_conflict_pair_reports_the_later_clause_with_both_spans(registry):
    found, _ = run(registry, CONFLICT, {"c1": 0.40, "c2": 0.35, "missing_protection": 0.15, "ungrounded": 0.10})
    assert found["c2"]["status"] == "present"
    parts = {p["id"]: p for p in clauses(CONFLICT)}
    assert {(s["start"], s["end"]) for s in found["c2"]["evidence"]} == {(parts[c]["start"], parts[c]["end"]) for c in ("c1", "c2")}
    assert found["c1"]["status"] != "present"


def test_the_same_split_without_a_screen_candidate_stays_ungrounded(registry):
    quiet = "The Initial Term is two years from the Effective Date.\n\nFees are invoiced monthly in arrears and are payable by wire transfer."
    found, _ = run(registry, quiet, {"c1": 0.40, "c2": 0.35, "missing_protection": 0.15, "ungrounded": 0.10})
    assert found["c2"]["status"] == "insufficient_context" and "grounded" in found["c2"]["reason"]


def test_weak_pair_mass_stays_ungrounded_end_to_end(registry):
    found, _ = run(registry, CONFLICT, {"c1": 0.20, "c2": 0.25, "missing_protection": 0.35, "ungrounded": 0.20})
    assert found["c2"]["status"] == "insufficient_context"


def test_the_pair_note_reaches_the_gate_only_when_the_screen_has_a_candidate(registry):
    _, with_pair = run(registry, CONFLICT, {"c2": 1.0})
    assert any("deterministic screen paired" in q for q in with_pair.gate_questions)
    quiet = "The Initial Term is two years from the Effective Date.\n\nFees are invoiced monthly in arrears and are payable by wire transfer."
    _, without = run(registry, quiet, {"c2": 1.0})
    assert not any("deterministic screen" in q for q in without.gate_questions)
