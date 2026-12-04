"""Precedent presentation remains retrieval context, separate from clause findings."""

from api.plain import render


def _trace(flagged, precedent_step):
    return {"schema": 1, "outcome": "ok", "clauses": [{
        "position": 0,
        "steps": ([{"step": "type_model", "label": "Cap On Liability"}, precedent_step]
                  if not flagged else [precedent_step]),
        "outcome": ({"flagged": flagged, "abstain_reason": None, "clause_type": "Cap On Liability",
                     "method": "keyword", "synthetic_outcomes": False} if flagged else
                    {"flagged": False, "abstain_reason": "no_family_of_type", "clause_type": "Cap On Liability"}),
    }]}


def test_precedent_on_abstention_is_retrieval_only_and_does_not_change_result():
    out = render(_trace(False, {"step": "precedents", "count": 1, "case_names": ["Example"]}))

    assert out["clauses"][0]["headline"] == "Nothing flagged"
    assert out["clauses"][0]["text"].startswith("Nothing flagged here.")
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
