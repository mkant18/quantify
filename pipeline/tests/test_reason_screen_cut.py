"""defects-2.5: a drafting-basis positive that the cross-clause screen does not support needs a higher reason cut. Schema fields only
(basis, families), never a rule ID; the screen raises the model's own bar and never decides a verdict (INV-3). Synthetic fixtures."""
import json

import pytest

from pipeline import cross_clause, defects
from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval.common import clauses

CONFLICT = ("Lessor may terminate a lease for unpaid rent only if the rent remains unpaid 10 days after written notice to Lessee.\n\n"
            "Lessor may terminate the lease immediately when rent is not received by the first of the month.")
QUIET = ("The Initial Term is two years from the Effective Date.\n\n"
         "Fees are invoiced monthly in arrears and are payable by wire transfer.")


def rule(basis="drafting", families=("termination",), rule_id="X"):
    return {"id": rule_id, "title": "t", "basis": basis, "families": list(families), "question": "q", "applicability": "a",
            "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": ["NY"]}


def cands(text):
    return cross_clause.find_conflict_candidates(clauses(text))


def test_screen_supports_a_drafting_rule_with_an_unresolved_candidate_in_its_family():
    found = cands(CONFLICT)
    assert found and defects.screen_supports(found, rule())
    assert defects.reason_cut(found, rule()) == defects.CUTS["reason"]


def test_screen_does_not_support_a_drafting_rule_without_a_candidate():
    found = cands(QUIET)
    assert not defects.screen_supports(found, rule())
    assert defects.reason_cut(found, rule()) == defects.UNSCREENED_REASON_CUT > defects.CUTS["reason"]


def test_candidate_in_another_family_does_not_support_the_rule():
    assert not defects.screen_supports(cands(CONFLICT), rule(families=("payment",)))


def test_non_drafting_basis_is_never_raised():
    for basis in ("brief", "legal", "contract"):
        assert defects.reason_cut([], rule(basis=basis)) == defects.CUTS["reason"]


def test_cut_depends_on_schema_fields_not_the_rule_id():
    found = cands(QUIET)
    assert defects.reason_cut(found, rule(rule_id="ONE")) == defects.reason_cut(found, rule(rule_id="TWO"))


def test_resolved_candidate_alone_does_not_support():
    text = ("Lessor may terminate a lease for unpaid rent only if the rent remains unpaid 10 days after written notice to Lessee.\n\n"
            "Notwithstanding Section 1, Lessor may terminate the lease immediately when rent is not received by the first of the month.")
    found = cands(text)
    assert found and all(c.precedence_status == "resolved" for c in found)
    assert not defects.screen_supports(found, rule())


def test_switch_off_restores_the_plain_cut(monkeypatch):
    monkeypatch.setattr(defects, "CROSS_CLAUSE", False)
    assert defects.reason_cut([], rule()) == defects.CUTS["reason"]


# --- end to end with a fake client ---------------------------------------------------------------------------------------

class Client:
    name = "fixture"

    def __init__(self, p_reason):
        self.p_reason = p_reason

    def ask(self, state, questions):
        out = {}
        for key, q in questions.items():
            if q["type"] == "noul":
                out[key] = {"noul": 0.95}
            elif "_reason" in key:
                out[key] = {"choice": "rule_reason" if self.p_reason >= 0.5 else "unsubstantiated", "probabilities": {"rule_reason": self.p_reason, "unsubstantiated": 1 - self.p_reason}}
            elif "assessable" in q["criteria"]:
                out[key] = {"choice": "assessable", "probabilities": {"not_applicable": 0.0, "insufficient_context": 0.0, "assessable": 1.0}}
            else:
                pick = "none" if "_support" in key else "c2"
                out[key] = {"choice": pick, "probabilities": {c: (1.0 if c == pick else 0.0) for c in q["criteria"]}}
        return out


@pytest.fixture
def registry(tmp_path):
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": [rule()]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


def status(registry, text, p_reason):
    result = DefectDetector(Client(p_reason), registry).analyze(DefectInput(text=text, jurisdiction="NY", brief="", facts={}))
    assert result["status"] == "completed", result["findings"]
    return {f["clause_id"]: f["status"] for f in result["findings"]}["c2"]


def test_unscreened_drafting_positive_needs_the_higher_reason_cut(registry):
    assert status(registry, QUIET, 0.80) == "insufficient_context"
    assert status(registry, QUIET, 0.95) == "present"


def test_screened_drafting_positive_keeps_the_ordinary_cut(registry):
    assert status(registry, CONFLICT, 0.80) == "present"
    assert status(registry, CONFLICT, 0.40) == "insufficient_context"
