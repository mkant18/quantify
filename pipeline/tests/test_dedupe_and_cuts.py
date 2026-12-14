"""Iteration 03: evidence-pointer dedupe and per-stage cut-offs in DefectDetector."""
import pipeline.defects as D
from pipeline.defects import DefectDetector, DefectInput
from pipeline.tests.test_contract_eval import Client, registry  # noqa: F401 (registry is a fixture)


def present(rule, clause):
    return {"rule_id": rule, "clause_id": clause, "status": "present", "probability": .9,
            "evidence": [{"start": 0, "end": 1}], "evidence_kind": "clause", "reason_code": rule, "reason": "x"}


def test_dedupe_drops_the_copy_whose_evidence_points_at_the_other_reported_clause():
    findings, raw = [present("R", "c1"), present("R", "c2"), present("S", "c1")], []
    DefectDetector.dedupe(findings, raw, {("R", "c1"): "c2", ("R", "c2"): "c2", ("S", "c1"): "c1"})
    assert [f["status"] for f in findings] == ["absent", "present", "present"]
    gone = findings[0]
    assert gone["probability"] is None and gone["evidence"] == [] and "reason_code" not in gone and "c2" in gone["reason"]
    assert raw[-1]["stage"] == "dedupe" and [f["clause_id"] for f in raw[-1]["dropped"]] == ["c1"]


def test_dedupe_keeps_both_when_signal_is_missing_or_mutual():
    # (a two-clause mutual cycle is no longer here: it collapses to one holder, see test_defects_dedupe.py)
    cases = [{("R", "c1"): "c2", ("R", "c2"): "c3"},           # c2's own evidence is elsewhere
             {("R", "c1"): "missing_protection", ("R", "c2"): "c2"}]
    for located in cases:
        findings = [present("R", "c1"), present("R", "c2")]
        DefectDetector.dedupe(findings, [], located)
        assert all(f["status"] == "present" for f in findings), located
    findings = [present("R", "c1")]  # the other clause is not reported
    DefectDetector.dedupe(findings, [], {("R", "c1"): "c2"})
    assert findings[0]["status"] == "present"


def test_raised_defect_cut_turns_a_weak_positive_into_absent_without_probability(registry, monkeypatch):
    monkeypatch.setitem(D.CUTS, "defect", 1.01)  # above any probability: every defect check fails the cut
    r = DefectDetector(Client("positive"), registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert r["status"] == "completed"
    assert {f["status"] for f in r["findings"]} == {"absent"}
    assert all(f["probability"] is None or f["probability"] < .5 for f in r["findings"])


def test_tuned_defaults():
    assert D.DEDUPE is True and D.PRUNE_MARGIN == .05 and set(D.CUTS.values()) == {.5}
