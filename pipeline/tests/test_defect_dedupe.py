"""A rule that fires on two targets is reported once, on the clause its own evidence answer points to."""
import json

import pytest

from pipeline.defects import DefectDetector, DefectInput

TEXT = "Customer may terminate immediately.\n\nThe notice period is zero days."


@pytest.fixture
def registry(tmp_path):
    rule = {"id": "NOTICE", "basis": "contract", "families": ["termination"], "question": "q", "applicability": "a",
            "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": ["NY"]}
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": [rule]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


class Client:
    """Flags the rule on both clauses; `locations` says where each target's evidence answer points."""
    name = "fixture"

    def __init__(self, locations):
        self.locations = locations

    def ask(self, state, questions):
        out = {}
        for key, q in questions.items():
            if q["type"] == "noul":
                out[key] = {"noul": .9}
                continue
            options = q["criteria"]
            if "assessable" in options:
                pick = "assessable"
            elif "rule_reason" in options:
                pick = "rule_reason"
            elif "none" in options:
                pick = "none"
            else:
                pick = self.locations["c1" if "target c1" in q["instructions"] else "c2"]
            out[key] = {"choice": pick, "probabilities": {o: float(o == pick) for o in options}}
        return out


def statuses(registry, locations):
    result = DefectDetector(Client(locations), registry).analyze(DefectInput(text=TEXT, jurisdiction="NY"))
    assert result["status"] == "completed"
    return {f["clause_id"]: f for f in result["findings"]}


def test_duplicate_is_moved_to_the_clause_both_answers_point_to(registry):
    got = statuses(registry, {"c1": "c1", "c2": "c1"})
    assert got["c1"]["status"] == "present"
    assert got["c2"]["status"] == "absent" and got["c2"]["probability"] is None and got["c2"]["evidence"] == []
    assert "reason_code" not in got["c2"]


@pytest.mark.parametrize("locations", [{"c1": "c1", "c2": "c2"},                  # two separate defects
                                       {"c1": "c2", "c2": "c1"},                  # they point at each other: no owner
                                       {"c1": "missing_protection", "c2": "c1"}]) # the other one is an omission finding
def test_findings_are_kept_when_no_clause_owns_the_defect(registry, locations):
    got = statuses(registry, locations)
    assert got["c1"]["status"] == got["c2"]["status"] == "present"
