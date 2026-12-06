"""Findings from a rule family that trails the document's leading family are dropped."""
import json

import pytest

from pipeline.defects import DefectDetector, DefectInput

TEXT = "Customer may terminate immediately.\n\nThe notice period is zero days."


def registry(tmp_path, families):
    rules = [{"id": name, "basis": "contract", "families": [family], "question": name, "applicability": "a",
              "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": ["NY"]}
             for name, family in families.items()]
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": rules}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


class Client:
    """`probs` maps (rule, clause) to the defect probability; everything is assessable and self-grounded."""
    name = "fixture"

    def __init__(self, probs):
        self.probs = probs

    def ask(self, state, questions):
        out = {}
        for key, q in questions.items():
            text = q["instructions"]
            clause = "c1" if "target c1" in text else "c2"
            if q["type"] == "noul":
                out[key] = {"noul": self.probs[next(r for r in ("TERM", "NOTICE", "CAP") if f": {r} " in text), clause]}
                continue
            options = q["criteria"]
            pick = next(o for o in ("assessable", "rule_reason", "none", clause) if o in options)
            out[key] = {"choice": pick, "probabilities": {o: float(o == pick) for o in options}}
        return out


def present(tmp_path, families, probs):
    result = DefectDetector(Client(probs), registry(tmp_path, families)).analyze(DefectInput(text=TEXT, jurisdiction="NY"))
    assert result["status"] == "completed"
    return {(f["rule_id"], f["clause_id"]) for f in result["findings"] if f["status"] == "present"}


FAMILIES = {"TERM": "termination", "NOTICE": "termination", "CAP": "liability"}
LOW = {("TERM", "c1"): .1, ("TERM", "c2"): .1, ("NOTICE", "c1"): .1, ("NOTICE", "c2"): .1, ("CAP", "c1"): .1, ("CAP", "c2"): .1}


def test_trailing_family_is_dropped_and_same_family_findings_are_kept(tmp_path):
    got = present(tmp_path, FAMILIES, {**LOW, ("TERM", "c1"): .9, ("NOTICE", "c2"): .6, ("CAP", "c1"): .8})
    assert got == {("TERM", "c1"), ("NOTICE", "c2")}


def test_families_within_the_margin_are_both_kept(tmp_path):
    got = present(tmp_path, FAMILIES, {**LOW, ("TERM", "c1"): .8, ("CAP", "c2"): .77})
    assert got == {("TERM", "c1"), ("CAP", "c2")}


def test_single_finding_is_untouched(tmp_path):
    assert present(tmp_path, FAMILIES, {**LOW, ("CAP", "c2"): .6}) == {("CAP", "c2")}
