"""Phase 0 regression: dedupe collapses same-rule duplicates to ONE canonical holder, including 2-clause cycles."""
from __future__ import annotations

from pipeline.defects import DEDUPE_STRENGTH_MARGIN, DefectDetector

R = "SYNTH_DEDUPE"


def present(clause, rule=R, start=0, end=1):
    return {"rule_id": rule, "clause_id": clause, "status": "present", "probability": .9,
            "evidence": [{"start": start, "end": end}], "evidence_kind": "clause", "reason_code": rule, "reason": "x"}


def status(findings):
    return {f["clause_id"]: f["status"] for f in findings}


def test_two_clause_cycle_with_c2_marginally_stronger_collapses_to_c2():
    findings, raw = [present("c1", start=0, end=5), present("c2", start=10, end=15)], []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c1"}, {(R, "c1"): .80, (R, "c2"): .81})
    assert status(findings) == {"c1": "absent", "c2": "present"}
    assert "c2" in findings[0]["reason"]
    # the dropped copy is not silently lost: its clause is carried on the holder as a support span
    assert findings[1]["evidence"] == [{"start": 10, "end": 15}, {"start": 0, "end": 5}]
    assert raw[-1]["stage"] == "dedupe" and [f["clause_id"] for f in raw[-1]["dropped"]] == ["c1"]
    assert raw[-1]["dropped"][0]["status"] == "present"  # pre-mutation snapshot


def test_two_clause_cycle_is_order_independent_and_the_later_clause_wins_even_when_weaker():
    # defects-2.3: the later (operative) clause holds a 2-cycle regardless of strength (diagnosis.md, dev-fast 25/25).
    for order in (("c1", "c2"), ("c2", "c1")):
        findings = [present(c) for c in order]
        DefectDetector.dedupe(findings, [], {(R, "c1"): "c2", (R, "c2"): "c1"}, {(R, "c1"): .83, (R, "c2"): .82})
        assert status(findings) == {"c1": "absent", "c2": "present"}, order


def test_exact_tie_in_a_cycle_keeps_the_later_clause_deterministically():
    for strength in ({(R, "c1"): .9, (R, "c2"): .9}, None):
        for order in (("c1", "c2"), ("c2", "c1")):
            findings = [present(c) for c in order]
            DefectDetector.dedupe(findings, [], {(R, "c1"): "c2", (R, "c2"): "c1"}, strength)
            assert status(findings) == {"c1": "absent", "c2": "present"}, (strength, order)
    # natural clause order, not string order: c10 is later than c9
    findings = [present("c9"), present("c10")]
    DefectDetector.dedupe(findings, [], {(R, "c9"): "c10", (R, "c10"): "c9"}, None)
    assert status(findings) == {"c9": "absent", "c10": "present"}


def test_a_chain_that_ends_in_a_two_clause_cycle_resolves_to_the_cycle_winner():
    findings = [present("c1"), present("c2"), present("c3")]
    DefectDetector.dedupe(findings, [], {(R, "c1"): "c2", (R, "c2"): "c3", (R, "c3"): "c2"}, {(R, "c1"): .5, (R, "c2"): .6, (R, "c3"): .7})
    assert status(findings) == {"c1": "absent", "c2": "absent", "c3": "present"}


def test_cycles_longer_than_two_still_drop_nothing():
    findings = [present("c1"), present("c2"), present("c3")]
    raw = []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c3", (R, "c3"): "c1"}, {(R, "c1"): .9, (R, "c2"): .9, (R, "c3"): .9})
    assert set(status(findings).values()) == {"present"} and raw == []


def test_chain_copy_is_dropped_when_the_holder_is_only_marginally_weaker():
    """The old guard dropped a copy only if strength[holder] >= strength[copy] (zero margin): a 0.01 deficit kept both."""
    findings, raw = [present("c1"), present("c2")], []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c2"}, {(R, "c1"): .81, (R, "c2"): .80})
    assert status(findings) == {"c1": "absent", "c2": "present"}


def test_a_clearly_stronger_copy_is_still_kept_beyond_the_margin():
    findings, raw = [present("c1"), present("c2")], []
    s1 = .5 + DEDUPE_STRENGTH_MARGIN + .01
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c2"}, {(R, "c1"): s1, (R, "c2"): .5})
    assert status(findings) == {"c1": "present", "c2": "present"} and raw == []


def test_cycle_never_crosses_rules_and_dangling_pointers_keep_everything():
    findings = [present("c1"), present("c2", rule="OTHER")]
    DefectDetector.dedupe(findings, [], {(R, "c1"): "c2", ("OTHER", "c2"): "c1"}, None)
    assert set(status(findings).values()) == {"present"}
    findings = [present("c1"), present("c2")]
    DefectDetector.dedupe(findings, [], {(R, "c1"): "c2", (R, "c2"): "missing_protection"}, None)
    assert set(status(findings).values()) == {"present"}


def test_dedupe_called_with_the_three_argument_form_still_works():
    findings = [present("c1"), present("c2")]
    DefectDetector.dedupe(findings, [], {(R, "c1"): "c2", (R, "c2"): "c2"})
    assert status(findings) == {"c1": "absent", "c2": "present"}
