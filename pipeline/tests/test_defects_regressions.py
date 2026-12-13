"""Phase 0 regressions in the detector prompts: the _reason verification question and the select_rules contrast."""
from __future__ import annotations

import json

import pipeline.defects as D
from pipeline.defects import SEVERAL, DefectDetector

REASON = "Synthetic mechanism sentinel MECHANISM_R."


def _rule(rule_id, *, title, applicability, reason, basis="brief", families=("alpha",)):
    return {"id": rule_id, "basis": basis, "families": list(families), "title": title, "question": f"Q for {rule_id}?",
            "applicability": applicability, "context_requirements": "Complete context.", "reason": reason,
            "authority_ids": [], "jurisdictions": []}


def _registry(base, rules):
    base.mkdir(parents=True, exist_ok=True)
    (base / "rules.json").write_text(json.dumps({"version": "test-phase0", "rules": rules}), encoding="utf-8")
    (base / "authorities.json").write_text(json.dumps({"version": "test-phase0", "authorities": []}), encoding="utf-8")
    return base


class Recorder:
    name = "fixture:phase0"
    served_by = "fixture"
    max_questions = 64

    def __init__(self):
        self.asked: list[tuple[str, dict]] = []

    def ask(self, state, questions):
        out = {}
        for key, question in questions.items():
            self.asked.append((key, question))
            if question["type"] == "noul":
                out[key] = {"noul": .9}
                continue
            labels = list(question["criteria"])
            if "rule_reason" in labels:
                pick = "rule_reason"
            elif "none" in labels:
                pick = "none"
            elif "ungrounded" in labels:
                pick = next(c for c in labels if c not in ("ungrounded", "missing_protection"))
            else:
                pick = "assessable" if "assessable" in labels else labels[0]
            out[key] = {"choice": pick, "probabilities": {c: float(c == pick) for c in labels}}
        return out


def test_reason_question_requires_independent_verification_not_a_rubber_stamp(tmp_path):
    rule = _rule("SYNTH_REASON_1", title="Reason sentinel", applicability="Synthetic applicability.", reason=REASON)
    client = Recorder()
    result = DefectDetector(client, _registry(tmp_path, [rule])).analyze(
        D.DefectInput(text="Alpha obligation text.\n\nBeta second clause.", brief="A brief", jurisdiction="NY"))
    assert result["status"] == "completed"
    questions = [q for k, q in client.asked if k.endswith("_reason")]
    assert questions, "the reason question was never asked"
    text = questions[0]["instructions"]
    low = text.lower()
    # independence: the model must establish the reason itself from the whole document
    assert "select rule_reason only when that reason is established" in low
    assert "using the entire document, brief, facts and authority exceptions" in low
    assert "do not infer a reason from clause type alone" in low
    # no rubber-stamp phrasing: it may not be told the defect is already settled
    for phrase in ("already been found", "already found", "re-litigate", "do not re-", "consistent with that mechanism"):
        assert phrase not in low, phrase
    assert questions[0]["criteria"]["unsubstantiated"] == "The supplied context does not establish this reason."
    assert questions[0]["criteria"]["rule_reason"] == REASON


def test_select_rules_contrast_is_the_title_and_applicability_pair(tmp_path):
    """b129dbd offered each rule as '<title>: <applicability>'. The comparative question must discriminate by when each
    rule applies; the long defect-mechanism text and the basis tag (which blur sibling rules together) are not offered."""
    r1 = _rule("SYNTH_R1", title="TITLE_R1", applicability="APPLIC_R1", reason="REASON_R1", basis="drafting")
    r2 = _rule("SYNTH_R2", title="TITLE_R2", applicability="APPLIC_R2", reason="REASON_R2")
    client = Recorder()
    detector = DefectDetector(client, _registry(tmp_path, [r1, r2]))
    present = lambda rid: {"rule_id": rid, "clause_id": "c1", "status": "present", "probability": .9, "evidence": [{"start": 0, "end": 1}],
                           "evidence_kind": "clause", "reason_code": rid, "reason": "x"}
    detector.select_rules({}, [present("SYNTH_R1"), present("SYNTH_R2")], [], {("SYNTH_R1", "c1"): .9, ("SYNTH_R2", "c1"): .9})
    (question,) = [q for _, q in client.asked if set(q.get("criteria", ())) == {"SYNTH_R1", "SYNTH_R2", SEVERAL}]
    assert question["criteria"]["SYNTH_R1"] == "TITLE_R1: APPLIC_R1"
    assert question["criteria"]["SYNTH_R2"] == "TITLE_R2: APPLIC_R2"
    assert "REASON_R" not in json.dumps(question["criteria"])


def test_contrast_is_schema_only_no_rule_id_lookup():
    """INV-9: the contrast is a pure function of schema fields; renaming the rule id changes nothing."""
    a = _rule("ANY_ID_ONE", title="T", applicability="A", reason="R")
    b = {**a, "id": "TOTALLY_DIFFERENT_ID"}
    assert D.schema_contrast(a) == D.schema_contrast(b) == "T: A"
