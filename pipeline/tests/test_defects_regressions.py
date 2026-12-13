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


def test_select_rules_contrast_is_the_full_schema(tmp_path):
    """defects-2.3 keeps main's full contrast (title, basis, applicability, mechanism): the short b129dbd form was measured
    on dev-fast to flip COC_REORG/COC_TRIGGER consolidation picks away from gold (docs/evidence/2026-12-12-phase0)."""
    r1 = _rule("SYNTH_R1", title="TITLE_R1", applicability="APPLIC_R1", reason="REASON_R1", basis="drafting")
    r2 = _rule("SYNTH_R2", title="TITLE_R2", applicability="APPLIC_R2", reason="REASON_R2")
    client = Recorder()
    detector = DefectDetector(client, _registry(tmp_path, [r1, r2]))
    present = lambda rid: {"rule_id": rid, "clause_id": "c1", "status": "present", "probability": .9, "evidence": [{"start": 0, "end": 1}],
                           "evidence_kind": "clause", "reason_code": rid, "reason": "x"}
    detector.select_rules({}, [present("SYNTH_R1"), present("SYNTH_R2")], [], {("SYNTH_R1", "c1"): .9, ("SYNTH_R2", "c1"): .9})
    (question,) = [q for _, q in client.asked if set(q.get("criteria", ())) == {"SYNTH_R1", "SYNTH_R2", SEVERAL}]
    for rid, n in (("SYNTH_R1", "1"), ("SYNTH_R2", "2")):
        assert all(s in question["criteria"][rid] for s in (f"TITLE_R{n}", f"APPLIC_R{n}", f"REASON_R{n}")), question["criteria"]
    assert "drafting" in question["criteria"]["SYNTH_R1"]


def test_contrast_is_schema_only_no_rule_id_lookup():
    """INV-9: the contrast is a pure function of schema fields; renaming the rule id changes nothing."""
    a = _rule("ANY_ID_ONE", title="T", applicability="A", reason="R")
    b = {**a, "id": "TOTALLY_DIFFERENT_ID"}
    assert D.schema_contrast(a) == D.schema_contrast(b)
    assert "ANY_ID_ONE" not in D.schema_contrast(a)
