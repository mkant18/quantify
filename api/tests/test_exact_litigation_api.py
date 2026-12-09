from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import PgRepo


SOURCE = "https://court.example/opinion"
CASE = {
    "case_name": "Alpha v. Beta",
    "court": "Trial Court",
    "match_status": "verified",
    "relationship": "court_litigation",
    "agreement_scope": "exact_agreement",
    "contract_match_evidence": "Opinion expressly names the dated agreement.",
    "sources": [{"url": SOURCE, "kind": "opinion"}],
}
LEGACY_REVIEW = {
    "contract_id": 34,
    "checked_at": "2026-12-03",
    "identity_evidence": "Read the dated agreement and the opinion citation.",
    "source_url": SOURCE,
}


def _get_summary(monkeypatch, case, review):
    # Feed stored rows directly through the real route. An empty verification
    # document cannot be produced by the normal importer.
    def execute(query, params=None):
        if "to_regclass" in query:
            return SimpleNamespace(fetchone=lambda: ("contract_litigation_evidence",))
        assert params == (34,)
        if "e.record" in query:
            return SimpleNamespace(fetchall=lambda: [(12, case, review)])
        return SimpleNamespace(fetchone=lambda: ("verified_match", {}))

    conn = SimpleNamespace(execute=execute)
    monkeypatch.setattr(main, "_repo", PgRepo(conn))
    response = TestClient(main.app).get("/contracts/34/litigation")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("review", [LEGACY_REVIEW, {**LEGACY_REVIEW, "disposition": "publish"}])
def test_checked_exact_legacy_or_explicit_review_is_published(monkeypatch, review):
    result = _get_summary(monkeypatch, CASE, review)
    assert result["status"] == "verified_exact_contract"
    assert result["relationships"] == ["court_litigation"]
    assert result["cases"][0]["checked_at"] == LEGACY_REVIEW["checked_at"]


@pytest.mark.parametrize(
    ("case", "review"),
    [
        (CASE, {}),
        (CASE, {**LEGACY_REVIEW, "disposition": None}),
        (CASE, {**LEGACY_REVIEW, "disposition": "withhold"}),
        (CASE, {**LEGACY_REVIEW, "checked_at": " "}),
        (CASE, {**LEGACY_REVIEW, "identity_evidence": ""}),
        (CASE, {**LEGACY_REVIEW, "contract_id": 35}),
        (CASE, {**LEGACY_REVIEW, "source_url": "https://["}),
        (CASE, {**LEGACY_REVIEW, "source_url": "https://court.example/another-opinion"}),
        ({**CASE, "sources": [{"url": SOURCE, "kind": "secondary"}]}, LEGACY_REVIEW),
        ({**CASE, "match_status": "candidate"}, LEGACY_REVIEW),
        ({**CASE, "agreement_scope": "successor_settlement_agreement"},
         {**LEGACY_REVIEW, "agreement_scope": "exact_agreement"}),
        ({**CASE, "agreement_scope": "successor_settlement_agreement"},
         {**LEGACY_REVIEW, "agreement_scope": "successor_settlement_agreement"}),
    ],
)
def test_unqualified_evidence_is_not_promoted_on_exact_lookup(monkeypatch, case, review):
    result = _get_summary(monkeypatch, case, review)
    assert result["status"] == "withheld_or_unverified"
    assert result["verified_match"] is False
    assert result["safe_to_assume_no_litigation"] is False
    assert result["relationships"] == result["cases"] == []
