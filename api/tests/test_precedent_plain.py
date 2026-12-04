"""Precedent presentation remains retrieval context, separate from clause findings."""

import pytest

from api.plain import render


def _trace(flagged, *precedent_steps):
    return {"schema": 1, "outcome": "ok", "clauses": [{
        "position": 0,
        "steps": ([{"step": "type_model", "label": "Cap On Liability"}] if not flagged else [])
                 + list(precedent_steps),
        "outcome": ({"flagged": flagged, "abstain_reason": None, "clause_type": "Cap On Liability",
                     "method": "keyword", "synthetic_outcomes": False} if flagged else
                    {"flagged": False, "abstain_reason": "no_family_of_type", "clause_type": "Cap On Liability"}),
    }]}


def test_precedent_on_abstention_is_retrieval_only_and_does_not_change_result():
    out = render(_trace(False, {"step": "precedents", "result": "skipped"},
                        {"step": "precedents", "count": 0},
                        {"step": "precedents", "count": 1, "case_names": ["Example"]}))

    assert out["clauses"][0]["headline"] == "No wording-family match"
    assert "did not select a family" in out["clauses"][0]["text"]
    assert "retrieval only" in out["clauses"][0]["precedent_note"]
    assert "does not add a flag" in out["clauses"][0]["precedent_note"]
    assert "litigation risk for this draft" in out["clauses"][0]["precedent_note"]


def test_precedent_does_not_strengthen_supported_flag():
    out = render(_trace(True, {"step": "precedents", "count": 1, "case_names": ["Example"]}))

    assert out["clauses"][0]["headline"] == "Cap on liability"
    assert "retrieval only" in out["clauses"][0]["precedent_note"]
    assert "does not add or strengthen the clause flag" in out["clauses"][0]["precedent_note"]


def test_no_precedent_has_no_retrieval_note():
    out = render(_trace(False, {"step": "precedents", "count": 0, "case_names": []}))

    assert "precedent_note" not in out["clauses"][0]
    assert "retrieval_status" not in out["clauses"][0]


@pytest.mark.parametrize("result,coverage,reasons", [
    ("found", "partial", ["reference_embeddings_missing"]),
    ("none", "complete", []),
    ("none", "not_checked", ["too_short"]),
    ("none", "unavailable", ["reference_store_unavailable"]),
])
def test_plain_retains_final_retrieval_status_independently_of_family_flag(result, coverage, reasons):
    status = {"result": result, "coverage": coverage, "reasons": reasons}
    trace = _trace(False, {"step": "precedents", "count": 0}, {"step": "retrieval_status", **status})
    clause = render(trace)["clauses"][0]
    assert clause["retrieval_status"] == status
    assert ("precedent_note" in clause) == (result == "found")
    assert clause["headline"] == "No wording-family match"
