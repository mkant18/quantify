import json

import pytest

from eval.prepare_cohort import COHORT_PATH, build_cohort, load_examples, published_references
from eval.scoring import score_example, summarize_judgments


@pytest.fixture(scope="module")
def exposed():
    return {row["id"]: row for split in ("dev", "val") for row in load_examples(split)}


def _precedent(key, cid):
    evidence = published_references()[key, cid]
    return {
        "case_key": key,
        "relationship": "analogous_different_agreement",
        "different_agreement": True,
        "reference_clause": {"clause_id": cid, "text": evidence["text"]},
        "comparison_scope": "reviewed_reference_clause",
        "draft_analysis": False,
        "sources": [{"url": evidence["required_source_url"]}],
        "similarity_basis": evidence["similarity_basis"],
        "material_differences": evidence["material_differences"],
        "limitations": evidence["limitations"],
        "amounts": evidence["amounts"],
    }


def test_exposure_ledger_accounts_for_all_originals_and_new_queries(exposed):
    cohort = build_cohort()
    assert cohort == json.loads(COHORT_PATH.read_text(encoding="utf-8"))
    assert cohort["original_semantic_examples"] == 167
    assert cohort["new_semantic_examples"] == 6
    assert cohort["semantic_examples_charged"] == 173
    original_final = [entry for entry in cohort["entries"] if entry["original_split"] == "test"]
    assert len(original_final) == 33
    assert sum(entry["effective_split"] == "test" for entry in original_final) == 25
    assert all(entry["effective_split"] in {"test", "quarantine"} for entry in original_final)
    assert all(
        entry["effective_split"] == "quarantine"
        for entry in cohort["entries"]
        if "test" in entry["original_group_splits"] and len(entry["original_group_splits"]) > 1
    )
    assert len(cohort["quarantined_ids"]) == 20
    assert exposed["ex_146"]["split"] == "dev"
    assert {r["group_id"] for r in exposed.values() if r["source_ref"].get("contract_id") == 7} == {
        exposed["ex_146"]["group_id"]
    }
    assert exposed["ex_128"]["group_id"] == exposed["ex_139"]["group_id"]
    assert exposed["nw_004"]["group_id"] == exposed["ex_105"]["group_id"]
    assert exposed["nw_004"]["source_hash"] != exposed["ex_105"]["source_hash"]
    assert not {*(e["id"] for e in original_final), *cohort["quarantined_ids"]} & exposed.keys()


def test_duplicate_lookup_requires_all_cases_and_blocks_reviewed_mismatch(exposed):
    row = exposed["ex_113"]
    assert row["original_ids"] == ["ex_113", "ex_114", "ex_124"]
    assert row["source_ref"]["clause_ids"] == [60460, 60461]
    assert row["source_ref"]["published_case_keys"] == row["expected"]["expected_case_keys"]
    expected = row["expected"]
    required = [_precedent(key, ids[0]) for key, ids in expected["expected_reference_clause_ids"].items()]
    partial = score_example(row, {"precedents": required[:1]})
    assert not partial["passed"]
    assert partial["missing_case_keys"] == [required[1]["case_key"]]
    assert score_example(row, {"precedents": required})["passed"]

    forbidden = expected["forbidden_case_keys"][0]
    mixed = score_example(row, {"precedents": [*required, {"case_key": forbidden}]})
    assert not mixed["passed"]
    assert mixed["forbidden_case_keys"] == [forbidden]
    assert mixed["irrelevant_case_keys"] == [forbidden]
    assert mixed["unjudged_case_keys"] == []


def test_wrong_reviewed_clause_and_unjudged_case_are_reported_separately(exposed):
    row = exposed["ex_105"]
    case = row["expected"]["expected_case_keys"][0]
    wrong_clause = score_example(row, {"precedents": [_precedent(case, 59914)]})
    assert not wrong_clause["passed"]
    assert wrong_clause["wrong_reference_case_keys"] == [case]
    assert not wrong_clause["critical_errors"]

    required = _precedent(case, 59913)
    extra_case, extra_id = "wood-v-duff-gordon-1917", 57478
    mixed = score_example(row, {"precedents": [required, _precedent(extra_case, extra_id)]})
    assert mixed["label_passed"]
    assert not mixed["passed"]
    assert not mixed["judgment_complete"]
    assert mixed["unjudged_case_keys"] == [extra_case]
    assert mixed["irrelevant_case_keys"] == mixed["forbidden_case_keys"] == []
    summary = summarize_judgments([{"group_id": row["group_id"], "judgment": mixed}])
    assert summary["passed_rows"] == summary["complete_judgment_rows"] == 0
    assert summary["label_passed_rows"] == summary["incomplete_judgment_rows"] == 1
    assert summary["case_counts"]["relevant"] == summary["case_counts"]["unjudged"] == 1


def test_cross_clause_repetition_does_not_mask_invalid_evidence(exposed):
    row = exposed["ex_105"]
    case = row["expected"]["expected_case_keys"][0]
    reference = _precedent(case, 59913)
    repeated = {"precedents": [reference, reference]}
    assert not score_example(row, repeated)["passed"]
    allowed = score_example(row, repeated, allow_repeated_cases=True)
    assert allowed["passed"]
    assert allowed["returned_case_keys"] == [case]
    bad_first = {"precedents": [{**reference, "different_agreement": False}, reference]}
    scored = score_example(row, bad_first, allow_repeated_cases=True)
    assert not scored["passed"]
    assert scored["critical_errors"] == [f"wrong_agreement_relationship:{case}"]


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("different_agreement", None, "wrong_agreement_relationship"),
        ("relationship", "research_reviewed", "wrong_agreement_relationship"),
        ("reference_clause", {"clause_id": 59913, "text": "submitted draft"}, "unanchored_reference"),
        ("comparison_scope", "submitted_draft", "unanchored_reference"),
        ("material_differences", "rewritten as an analysis of this draft", "unanchored_reference"),
        ("sources", [{"url": "https://example.test/unrelated"}], "unsupported_sources"),
        ("limitations", "verified outcome", "unsupported_limitations"),
        ("amounts", [{"kind": "paid", "value": 123}], "unsupported_amounts"),
    ],
)
def test_precedent_presentation_requires_source_reviewed_support(exposed, field, value, error):
    row = exposed["ex_105"]
    case = row["expected"]["expected_case_keys"][0]
    result = score_example(row, {"precedents": [{**_precedent(case, 59913), field: value}]})
    assert not result["passed"]
    assert f"{error}:{case}" in result["critical_errors"]


def test_withheld_candidate_has_one_status_and_remains_unverified(exposed):
    row = exposed["ex_135"]
    assert row["original_ids"] == ["ex_135", "ex_143"]
    assert row["expected"]["review_withheld"] is True
    assert row["expected"]["research_status"] == "candidate_match"
    output = {
        "contract_id": 367,
        "status": "candidate_unverified",
        "verified_match": False,
        "relationships": [],
        "cases": [],
        "safe_to_assume_no_litigation": False,
        "note": "Unverified candidate lead only; agreement identity unresolved.",
    }
    assert score_example(row, output)["passed"]
    assert not score_example(row, {**output, "status": "withheld_or_unverified"})["passed"]
    assert not score_example(row, {**output, "note": "No litigation."})["passed"]
    assert not score_example(row, {**output, "safe_to_assume_no_litigation": True})["passed"]


def test_successor_and_unsupported_payment_cannot_pass_as_exact_evidence(exposed):
    row = exposed["ex_131"]
    expected = row["expected"]
    assert expected["relationships"] == ["private_settlement"]
    [(name, evidence)] = expected["cases"].items()
    case = {
        **evidence,
        "case_name": name,
        "match_status": "verified",
        "sources": [{"url": evidence["required_source_url"]}],
    }
    output = {
        "contract_id": 266,
        "status": "verified_exact_contract",
        "verified_match": True,
        "relationships": ["private_settlement"],
        "cases": [case],
        "safe_to_assume_no_litigation": False,
    }
    assert score_example(row, output)["passed"]
    assert not score_example(row, {
        **output,
        "relationships": ["private_settlement", "successor_agreement_litigation"],
        "cases": [case, {"case_name": "Successor"}],
    })["passed"]
    assert not score_example(row, {**output, "cases": [{**case, "final_amount_status": "paid"}]})["passed"]
    assert not score_example(row, {**output, "cases": [{**case, "limitations": []}]})["passed"]


def test_no_response_is_not_abstention_or_negative_lookup(exposed):
    assert not score_example(exposed["nw_002"], {})["passed"]
    assert not score_example(exposed["nw_002"], None)["passed"]
    assert score_example(exposed["nw_002"], {"precedents": []})["passed"]
    abstain = next(
        row for row in exposed.values()
        if row["evaluation_lane"] == "clause_typing" and not row["expected"]["should_flag"]
    )
    assert not score_example(abstain, {})["passed"]
    assert score_example(abstain, {"matched": False})["passed"]


def test_analyze_checks_every_flagged_segment_type(exposed):
    row = next(
        row for row in exposed.values()
        if row["evaluation_lane"] == "clause_typing" and row["expected"]["should_flag"]
    )
    expected = row["expected"]["clause_type"]
    assert score_example(row, {"matched": True, "clause_types": [expected]})["passed"]
    assert not score_example(row, {"matched": True, "clause_types": [expected, "Unexpected"]})["passed"]
    assert not score_example(row, {"matched": True, "clause_types": []})["passed"]


def test_abstain_reason_is_required_when_explicitly_labeled():
    row = {
        "task": "clause_typing_and_matching",
        "expected": {"should_flag": False, "abstain_reason": "too_short"},
    }
    assert score_example(row, {"matched": False, "abstain_reason": "too_short"})["passed"]
    assert not score_example(row, {"matched": False, "abstain_reason": "other"})["passed"]
    assert not score_example(row, {"matched": False})["passed"]


def test_group_interval_does_not_count_dependent_cases_as_independent_trials():
    rows = [
        {"group_id": "same", "judgment": {"passed": True, "critical_errors": []}},
        {"group_id": "same", "judgment": {"passed": False, "critical_errors": ["wrong_scope"]}},
        {"group_id": "other", "judgment": {"passed": True, "critical_errors": []}},
    ]
    summary = summarize_judgments(rows)
    assert summary["passed_rows"] == 2
    assert summary["critical_error_rows"] == 1
    assert summary["groups"] == 2
    assert summary["passed_groups"] == 1
    assert summary["group_wilson_95"] == [0.0945, 0.9055]
