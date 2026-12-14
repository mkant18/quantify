"""defects-2.9: the keyed clause is always part of a present finding's evidence (post-answer, schema-driven, zero added questions).
Synthetic fixtures only: fake clients, no model, no network."""
from __future__ import annotations

import inspect

from pipeline import defects as D
from pipeline.eval.common import clauses
from pipeline.tests.test_defects_27 import CURE, Client, make_registry, rule, run


def test_prompt_version_and_flag():
    assert D.PROMPT_VERSION == "defects-2.9"
    assert D.EVIDENCE_KEYED_CLAUSE is True


def spans_of(parts, ids):
    by = {p["id"]: p for p in parts}
    return [{"start": by[c]["start"], "end": by[c]["end"]} for c in ids]


def test_evidence_spans_adds_the_keyed_clause_after_location_and_support():
    parts = clauses(CURE)
    by = {p["id"]: p for p in parts}
    assert D.evidence_spans(by, parts[1], "c1", None) == spans_of(parts, ["c1", "c2"])
    assert D.evidence_spans(by, parts[1], "c1", "c1") == spans_of(parts, ["c1", "c2"])


def test_evidence_spans_does_not_duplicate_the_keyed_clause():
    parts = clauses(CURE)
    by = {p["id"]: p for p in parts}
    assert D.evidence_spans(by, parts[1], "c2", None) == spans_of(parts, ["c2"])
    assert D.evidence_spans(by, parts[1], "c1", "c2") == spans_of(parts, ["c1", "c2"])


def test_evidence_spans_omission_scope_is_the_keyed_clause_only():
    parts = clauses(CURE)
    by = {p["id"]: p for p in parts}
    assert D.evidence_spans(by, parts[1], "missing_protection", None) == spans_of(parts, ["c2"])


def test_evidence_spans_flag_off_keeps_the_2_8_shape(monkeypatch):
    monkeypatch.setattr(D, "EVIDENCE_KEYED_CLAUSE", False)
    parts = clauses(CURE)
    by = {p["id"]: p for p in parts}
    assert D.evidence_spans(by, parts[1], "c1", None) == spans_of(parts, ["c1"])


def test_helper_has_no_rule_id_branching():
    assert 'rule_id"] ==' not in inspect.getsource(D.evidence_spans)


class ElsewhereClient(Client):
    """c1 is not grounded anywhere; c2's evidence answer points at c1 (its conflict partner)."""

    def ask(self, state, questions):
        out = super().ask(state, questions)
        for key, q in questions.items():
            base = key.split("#")[0]
            if base.endswith(("_support", "_reason", "_pair")) or q["type"] == "noul" or "ungrounded" not in q["criteria"]:
                continue
            target = "c2" if "target c2" in q["instructions"] else "c1"
            pick = "c1" if target == "c2" else "ungrounded"
            out[key] = {"choice": pick, "probabilities": {c: float(c == pick) for c in q["criteria"]}}
        return out


def test_present_finding_keyed_on_c2_cites_c2_when_the_model_located_it_on_c1(tmp_path):
    _, found = run(tmp_path, ElsewhereClient(), text=CURE)
    f = found[("TERM_X", "c2")]
    assert f["status"] == "present"
    parts = clauses(CURE)
    assert {(s["start"], s["end"]) for s in f["evidence"]} == {(p["start"], p["end"]) for p in parts}


def test_fingerprint_covers_the_flag(tmp_path, monkeypatch):
    reg = make_registry(tmp_path, [rule()])
    a = D.DefectDetector(Client(), reg).fingerprint
    monkeypatch.setattr(D, "EVIDENCE_KEYED_CLAUSE", False)
    assert D.DefectDetector(Client(), reg).fingerprint != a
