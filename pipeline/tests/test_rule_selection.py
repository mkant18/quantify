"""Iteration 02: cross-family pruning and rule selection in DefectDetector.select_rules."""
import json

import pytest

from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval.score import score
from pipeline.tests.test_contract_eval import Client, examples, registry  # noqa: F401 (registry is a fixture)


class SelectingClient(Client):
    """Positive on every rule, then answers the rule-selection question with `pick`."""

    def __init__(self, pick):
        super().__init__("positive")
        self.pick, self.selection_questions = pick, []

    def ask(self, state, questions):
        sel = {k: q for k, q in questions.items() if k.startswith("select_")}
        result = super().ask(state, {k: q for k, q in questions.items() if k not in sel})
        for k, q in sel.items():
            self.selection_questions.append(q)
            choices = q["criteria"]
            result[k] = {"choice": self.pick, "probabilities": {v: float(v == self.pick) for v in choices}}
        return result


@pytest.fixture
def sibling_registry(registry):
    p = registry / "rules.json"
    data = json.loads(p.read_text())
    data["rules"].append({**data["rules"][0], "id": "TRIGGER", "title": "Trigger mismatch",
                          "applicability": "Brief specifies the triggering event"})
    p.write_text(json.dumps(data))
    return registry


@pytest.mark.parametrize("pick,present", [("NOTICE", {"NOTICE"}), ("TRIGGER", {"TRIGGER"}),
                                          ("several_distinct", {"NOTICE", "TRIGGER"})])
def test_rule_selection_keeps_the_picked_sibling(sibling_registry, pick, present):
    client = SelectingClient(pick)
    r = DefectDetector(client, sibling_registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert r["status"] == "completed"
    assert {f["rule_id"] for f in r["findings"] if f["status"] == "present"} == present
    assert len(client.selection_questions) == 1
    assert set(client.selection_questions[0]["criteria"]) == {"NOTICE", "TRIGGER", "several_distinct"}
    dropped = [f for f in r["findings"] if f["status"] == "absent"]
    assert all(f["probability"] is None and f["evidence"] == [] and "reason_code" not in f for f in dropped)
    assert r["raw"][-1]["stage"] == "rule_selection"
    assert all(f["status"] == "present" for fs in r["raw"][-1]["candidates"].values() for f in fs)


def test_rule_selection_skipped_for_single_rule(registry):
    client = SelectingClient("NOTICE")
    r = DefectDetector(client, registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert client.selection_questions == [] and r["raw"][-1]["stage"] == "evidence_and_reason"


def test_rule_selection_low_confidence_keeps_all(sibling_registry):
    class Unsure(SelectingClient):
        def ask(self, state, questions):
            result = super().ask(state, questions)
            for k in result:
                if k.startswith("select_"):
                    result[k] = {"choice": "NOTICE", "probabilities": {"NOTICE": .4, "TRIGGER": .35, "several_distinct": .25}}
            return result
    r = DefectDetector(Unsure("NOTICE"), sibling_registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert {f["rule_id"] for f in r["findings"] if f["status"] == "present"} == {"NOTICE", "TRIGGER"}


def test_rule_selection_output_scores(sibling_registry):
    c, g, _ = examples()
    r = DefectDetector(SelectingClient("NOTICE"), sibling_registry).analyze(DefectInput(**{k: c[k] for k in ("text", "client_side", "brief", "jurisdiction", "facts")}))
    pred = {"id": "a", **r}
    out = score([c], [g], [pred], rule_version="test-1")
    # the fixture flags NOTICE on both clauses; only the sibling TRIGGER extras must be gone
    assert out["summary"]["tp"] == 1 and not [e for e in out["details"][0]["extra"] if e[0] == "TRIGGER"]


def test_rule_selection_prunes_weaker_other_family_first(sibling_registry):
    det = DefectDetector(SelectingClient("NOTICE"), sibling_registry)
    fam = det.rules[0]["families"][0]
    det.rules.append({**det.rules[0], "id": "OTHER", "families": ["zz-" + fam]})
    mk = lambda r: {"rule_id": r, "clause_id": "c1", "status": "present", "probability": .9, "evidence": [{"start": 0, "end": 1}],
                    "reason_code": r, "evidence_kind": "clause", "reason": "x"}
    findings, raw = [mk("NOTICE"), mk("TRIGGER"), mk("OTHER")], []
    strength = {("NOTICE", "c1"): .9, ("TRIGGER", "c1"): .85, ("OTHER", "c1"): .75}  # OTHER loses by > 0.1
    det.select_rules({}, findings, raw, strength)
    assert [f["status"] for f in findings] == ["present", "absent", "absent"]
    assert "family" in findings[2]["reason"] and findings[2]["probability"] is None and "reason_code" not in findings[2]
    assert set(det.client.selection_questions[0]["criteria"]) == {"NOTICE", "TRIGGER", "several_distinct"}
    assert {f["rule_id"] for f in raw[-1]["candidates"]["c1"]} == {"NOTICE", "TRIGGER", "OTHER"}


def test_rule_selection_skips_question_when_pruning_leaves_one(sibling_registry):
    det = DefectDetector(SelectingClient("NOTICE"), sibling_registry)
    det.rules.append({**det.rules[0], "id": "OTHER", "families": ["zz-other"]})
    mk = lambda r: {"rule_id": r, "clause_id": "c1", "status": "present", "probability": .9, "evidence": [], "reason": "x"}
    findings, raw = [mk("NOTICE"), mk("OTHER")], []
    det.select_rules({}, findings, raw, {("NOTICE", "c1"): .5, ("OTHER", "c1"): .9})
    assert [f["status"] for f in findings] == ["absent", "present"]
    assert det.client.selection_questions == [] and raw[-1]["answers"] == {} and len(raw[-1]["candidates"]["c1"]) == 2
