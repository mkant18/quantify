"""DefectDetector.select_rules / dedupe fixes: multi-family rules, deferred pruning, transitive evidence chains."""
import copy

import pytest

from pipeline.defects import SEVERAL, DefectDetector


def present(rule, clause):
    return {"rule_id": rule, "clause_id": clause, "status": "present", "probability": .9,
            "evidence": [{"start": 0, "end": 1}], "evidence_kind": "clause", "reason_code": rule, "reason": "x"}


def rule(rid, *families):
    return {"id": rid, "families": list(families), "title": f"Rule {rid}", "applicability": f"applies to {rid}"}


def detector(rules, answers=None, ask=None):
    """A DefectDetector without a registry on disk: select_rules only needs .rules and .ask()."""
    d = object.__new__(DefectDetector)
    d.rules = rules
    d.asked = []

    def default_ask(state, questions):
        d.asked.append(questions)
        return {k: answers(k, q) for k, q in questions.items()}

    d.ask = ask or default_ask
    return d


def pick(choice):
    def answer(_key, question):
        labels = question["criteria"]
        return {"choice": choice, "probabilities": {label: float(label == choice) for label in labels}}
    return answer


# ---------------------------------------------------------------- select_rules: multi-family
def test_rules_sharing_any_family_do_not_prune_each_other():
    d = detector([rule("A", "x", "y"), rule("B", "y", "z")], pick(SEVERAL))  # first families differ (x vs y) but both are in y
    findings = [present("A", "c1"), present("B", "c1")]
    raw = []
    d.select_rules({}, findings, raw, {("A", "c1"): .9, ("B", "c1"): .1})
    assert [f["status"] for f in findings] == ["present", "present"]
    assert len(d.asked) == 1 and set(d.asked[0]["select_c1"]["criteria"]) == {"A", "B", SEVERAL}
    assert raw[-1]["stage"] == "rule_selection"


def test_a_disjoint_family_rule_that_is_clearly_stronger_still_prunes():
    d = detector([rule("A", "x", "y"), rule("C", "z")], pick(SEVERAL))
    findings = [present("A", "c1"), present("C", "c1")]
    d.select_rules({}, findings, [], {("A", "c1"): .1, ("C", "c1"): .9})
    assert [f["status"] for f in findings] == ["absent", "present"]
    assert findings[0]["probability"] is None and findings[0]["evidence"] == [] and "reason_code" not in findings[0]
    assert d.asked == []  # one survivor: no comparative question


def test_a_disjoint_rule_within_the_prune_margin_does_not_prune():
    d = detector([rule("A", "x"), rule("C", "z")], pick(SEVERAL))
    findings = [present("A", "c1"), present("C", "c1")]
    d.select_rules({}, findings, [], {("A", "c1"): .50, ("C", "c1"): .52})
    assert [f["status"] for f in findings] == ["present", "present"]


# ---------------------------------------------------------------- select_rules: pruning is deferred until ask() succeeds
def prune_scenario(ask):
    d = detector([rule("A", "x"), rule("C", "z"), rule("D", "z")], ask=ask)
    findings = [present("A", "c1"), present("C", "c1"), present("D", "c1")]
    strength = {("A", "c1"): .1, ("C", "c1"): .9, ("D", "c1"): .8}  # A is pruned; C and D survive and need a comparison
    return d, findings, strength


def test_failing_ask_leaves_findings_untouched():
    def boom(state, questions):
        raise RuntimeError("transient backend failure")

    d, findings, strength = prune_scenario(boom)
    before = copy.deepcopy(findings)
    with pytest.raises(RuntimeError):
        d.select_rules({}, findings, [], strength)
    assert findings == before


def test_wrong_answer_keys_leave_findings_untouched():
    d, findings, strength = prune_scenario(lambda state, questions: {"select_other": {}})
    before = copy.deepcopy(findings)
    with pytest.raises(ValueError, match="rule-selection"):
        d.select_rules({}, findings, [], strength)
    assert findings == before


def test_invalid_selection_answer_leaves_findings_untouched():
    bad = lambda state, questions: {"select_c1": {"choice": "NOT_A_RULE", "probabilities": {"C": .5, "D": .5}}}  # noqa: E731
    d, findings, strength = prune_scenario(bad)
    before = copy.deepcopy(findings)
    with pytest.raises(ValueError):
        d.select_rules({}, findings, [], strength)
    assert findings == before


def test_successful_ask_applies_the_pruning_and_the_pick():
    d, findings, strength = prune_scenario(lambda state, questions: {k: pick("C")(k, q) for k, q in questions.items()})
    d.select_rules({}, findings, [], strength)
    assert [f["status"] for f in findings] == ["absent", "present", "absent"]
    assert "family is clearly stronger" in findings[0]["reason"] and "(C)" in findings[2]["reason"]


# ---------------------------------------------------------------- dedupe: transitive chains
def run_dedupe(clauses, located, rule_id="R"):
    findings, raw = [present(rule_id, c) for c in clauses], []
    DefectDetector.dedupe(findings, raw, {(rule_id, k): v for k, v in located.items()})
    return findings, raw


def test_three_hop_chain_drops_every_copy_before_the_holder():
    findings, raw = run_dedupe(["a", "b", "c"], {"a": "b", "b": "c", "c": "c"})
    assert [f["status"] for f in findings] == ["absent", "absent", "present"]
    assert all("located in c" in f["reason"] for f in findings[:2])
    assert raw[-1]["stage"] == "dedupe" and [f["clause_id"] for f in raw[-1]["dropped"]] == ["a", "b"]
    assert all(f["status"] == "present" for f in raw[-1]["dropped"])  # the record holds the pre-drop findings


def test_long_chain_resolves_to_the_final_holder():
    ids = ["c1", "c2", "c3", "c4", "c5"]
    located = {a: b for a, b in zip(ids, ids[1:])} | {"c5": "c5"}
    findings, raw = run_dedupe(ids, located)
    assert [f["status"] for f in findings] == ["absent"] * 4 + ["present"]
    assert len(raw[-1]["dropped"]) == 4


@pytest.mark.parametrize("located", [
    {"a": "b", "b": "c", "c": "a"},             # three-cycle
    {"a": "b", "b": "c", "c": "d", "d": "b"},   # tail that loops through a three-cycle without reaching a holder
])  # (two-clause cycles now collapse to one holder: see test_defects_dedupe.py)
def test_cycles_terminate_and_drop_nothing(located):
    findings, raw = run_dedupe(["a", "b", "c", "b2"], located)
    assert all(f["status"] == "present" for f in findings) and not raw


def test_chain_through_an_unreported_clause_keeps_everything():
    findings, raw = run_dedupe(["a", "b"], {"a": "b", "b": "gone"})  # b's evidence is in a clause that is not reported
    assert all(f["status"] == "present" for f in findings) and not raw
    findings, raw = run_dedupe(["a", "c"], {"a": "b", "b": "c", "c": "c"})  # the hop b is not a reported finding
    assert [f["status"] for f in findings] == ["present", "present"] and not raw


def test_missing_protection_and_missing_signal_never_chain():
    for located in ({"a": "missing_protection", "b": "b"}, {"b": "b"}, {"a": "a", "b": "b"}):
        findings, raw = run_dedupe(["a", "b"], located)
        assert all(f["status"] == "present" for f in findings) and not raw


def test_chains_are_per_rule():
    findings = [present("R", "a"), present("R", "b"), present("S", "a"), present("S", "b")]
    raw = []
    DefectDetector.dedupe(findings, raw, {("R", "a"): "b", ("R", "b"): "b", ("S", "a"): "b", ("S", "b"): "a"})
    assert [(f["rule_id"], f["status"]) for f in findings] == [("R", "absent"), ("R", "present"), ("S", "absent"), ("S", "present")]  # S's a<->b cycle collapses to the later clause


def test_non_present_findings_are_ignored_by_dedupe():
    findings = [present("R", "a"), {**present("R", "b"), "status": "absent"}]
    DefectDetector.dedupe(findings, [], {("R", "a"): "b", ("R", "b"): "b"})
    assert findings[0]["status"] == "present"
