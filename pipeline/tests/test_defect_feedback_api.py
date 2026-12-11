"""Phase 5 Track B: `POST /api/defect-feedback` and post-detection provenance enrichment on `/review`.

Zero network: the FastAPI app runs on `MemoryRepo` (the in-memory SYNTHETIC seed) and every provider key is stripped by the
root conftest. INV-10 is the point of the enrichment tests: without real Postgres provenance a finding is Grade `D` with
`synthetic=True`, never a fabricated Grade `A`/`B`, and `/review` never fails because provenance is unavailable.
"""
from __future__ import annotations

import sys
import types

import psycopg
import pytest
from fastapi.testclient import TestClient

from api import main, review_orchestrator
from api.repo import MemoryRepo

TEXT = ("\n  1. Services. Supplier shall use best efforts to deliver the services on time.\r\n"
        "2. Definitions. \"Services\" means the work described in each order.\n"
        "3. Governing law. This agreement is governed by the laws of the State of New York.\n")
VERDICTS = ("accepted", "false_positive", "missed_defect", "wrong_span")
PROVENANCE_KEYS = {"evidence_grade", "grade_rationale", "pattern_id", "similarity", "verified_disputes", "precedents",
                   "synthetic"}


class FakeDetector:
    """One present finding grounded in clause 1, one absent finding (which must never receive provenance)."""

    def __init__(self, text, status="completed", calls=None):
        start = text.index("Supplier shall use best efforts")
        self.span = {"start": start, "end": start + len("Supplier shall use best efforts")}
        self.status, self.payloads, self.calls = status, [], calls if calls is not None else []

    def analyze(self, payload):
        self.calls.append("analyze")
        self.payloads.append(payload)
        return {"status": self.status, "backend": "fake", "rule_version": "v-test", "scope": "synthetic rules",
                "raw": [],
                "findings": [
                    {"rule_id": "R-effort", "clause_id": "c1", "status": "present", "probability": 0.91,
                     "evidence": [self.span], "evidence_kind": "clause", "reason_code": "R-effort",
                     "reason": "Efforts standard is undefined.", "authority_ids": ["a1"]},
                    {"rule_id": "R-law", "clause_id": "c3", "status": "absent", "probability": None, "evidence": [],
                     "reason": "n/a", "authority_ids": []},
                ]}


@pytest.fixture
def client(monkeypatch):
    main._repo = MemoryRepo()
    main.FEEDBACK_MEMORY.clear()
    monkeypatch.delenv("DEFECT_BUDGET_USD", raising=False)
    monkeypatch.setattr(main, "_defect_detector", None)
    return TestClient(main.app)


def _payload(**extra):
    body = {"run_id": "run-1", "clause_instance_id": 7, "rule_id": "R-effort", "verdict_before": "present",
            "verdict_after": "accepted", "reviewer": "alex", "notes": "confirmed against the order form"}
    body.update(extra)
    return body


def _install_enricher(monkeypatch, behaviour):
    """Swap `pipeline.link.provenance_bridge.ProvenanceEnricher` for a double, whether or not Track 5A's module exists yet."""
    module = types.ModuleType("pipeline.link.provenance_bridge")

    class FakeEnricher:
        def __init__(self, repo=None, *, min_sim=0.55):
            self.repo, self.min_sim = repo, min_sim

        def enrich_findings(self, text, findings):
            return behaviour(text, findings)

    module.ProvenanceEnricher = FakeEnricher
    monkeypatch.setitem(sys.modules, "pipeline.link.provenance_bridge", module)


class _Cursor:
    def __init__(self, owner):
        self.owner = owner

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def execute(self, sql, params=None):
        if self.owner.error is not None:
            raise self.owner.error
        self.owner.rows.append((sql, params))

    def fetchone(self):
        return (len(self.owner.rows),)


class FakeConn:
    """Minimal psycopg-shaped connection: records the INSERT, or raises the injected error."""

    def __init__(self, error=None):
        self.rows, self.error = [], error

    def cursor(self):
        return _Cursor(self)


# ------------------------------------------------------------------ POST /api/defect-feedback


@pytest.mark.parametrize("verdict", VERDICTS)
def test_defect_feedback_accepts_each_valid_verdict(client, verdict):
    r = client.post("/api/defect-feedback", json=_payload(verdict_after=verdict))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["verdict_after"] == verdict and body["rule_id"] == "R-effort"
    assert body["persisted"] == "memory" and isinstance(body["id"], int)
    assert main.FEEDBACK_MEMORY[-1]["verdict_after"] == verdict


def test_defect_feedback_minimal_payload_is_accepted(client):
    r = client.post("/api/defect-feedback",
                    json={"rule_id": "R-effort", "verdict_before": "present", "verdict_after": "missed_defect",
                          "reviewer": "alex"})
    assert r.status_code == 201, r.text
    assert set(r.json()) == {"id", "rule_id", "verdict_after", "persisted"}
    assert r.json()["persisted"] == "memory"


def test_defect_feedback_memory_ids_are_distinct(client):
    first = client.post("/api/defect-feedback", json=_payload()).json()["id"]
    second = client.post("/api/defect-feedback", json=_payload()).json()["id"]
    assert first != second and len(main.FEEDBACK_MEMORY) == 2


@pytest.mark.parametrize("bad", [
    {"verdict_after": "maybe"},
    {"verdict_after": ""},
    {"verdict_after": "ACCEPTED"},
    {"rule_id": ""},
    {"rule_id": "   "},
    {"reviewer": ""},
    {"reviewer": "  "},
    {"verdict_before": ""},
])
def test_defect_feedback_rejects_invalid_payloads(client, bad):
    r = client.post("/api/defect-feedback", json=_payload(**bad))
    assert r.status_code == 422, r.text
    assert main.FEEDBACK_MEMORY == []


@pytest.mark.parametrize("missing", ["rule_id", "verdict_before", "verdict_after", "reviewer"])
def test_defect_feedback_requires_every_mandatory_field(client, missing):
    body = _payload()
    del body[missing]
    assert client.post("/api/defect-feedback", json=body).status_code == 422


def test_defect_feedback_writes_to_postgres_when_a_connection_exists(client, monkeypatch):
    conn = FakeConn()
    monkeypatch.setattr(main, "_repo", types.SimpleNamespace(name="postgres", conn=conn))
    r = client.post("/api/defect-feedback", json=_payload())
    assert r.status_code == 201, r.text
    assert r.json()["persisted"] == "postgres" and r.json()["id"] == 1
    (sql, params), = conn.rows
    assert "INSERT INTO defect_feedback" in sql
    assert params == ("run-1", 7, "R-effort", "present", "accepted", "alex", "confirmed against the order form")
    assert main.FEEDBACK_MEMORY == []


def test_defect_feedback_degrades_to_memory_when_postgres_fails(client, monkeypatch):
    conn = FakeConn(error=psycopg.OperationalError("connection refused"))
    monkeypatch.setattr(main, "_repo", types.SimpleNamespace(name="postgres", conn=conn))
    r = client.post("/api/defect-feedback", json=_payload(verdict_after="false_positive"))
    assert r.status_code == 201, r.text  # a review write never 500s because the database is offline
    assert r.json()["persisted"] == "memory" and conn.rows == []
    assert main.FEEDBACK_MEMORY[-1]["verdict_after"] == "false_positive"


def test_defect_feedback_unknown_clause_instance_is_rejected(client, monkeypatch):
    conn = FakeConn(error=psycopg.errors.ForeignKeyViolation("no such clause_instance"))
    monkeypatch.setattr(main, "_repo", types.SimpleNamespace(name="postgres", conn=conn))
    r = client.post("/api/defect-feedback", json=_payload())
    assert r.status_code == 422, r.text
    assert main.FEEDBACK_MEMORY == []


# ------------------------------------------------------------------ /review provenance (INV-10)


def _review(client, monkeypatch, detector=None):
    monkeypatch.setattr(main, "defect_detector", lambda: detector or FakeDetector(TEXT))
    r = client.post("/review", json={"text": TEXT})
    assert r.status_code == 200, r.text
    return r.json()


def test_review_attaches_fail_closed_grade_d_without_postgres(client, monkeypatch):
    """MemoryRepo has no attribution rows, so every present finding is Grade D, synthetic, and explicitly unverified."""
    result = _review(client, monkeypatch)
    (defect,) = result["defects"]
    provenance = defect["provenance"]
    assert set(provenance) == PROVENANCE_KEYS
    assert provenance["synthetic"] is True
    assert provenance["evidence_grade"] == "D"
    assert provenance["evidence_grade"] not in ("A", "B")
    assert provenance["precedents"] == [] and provenance["verified_disputes"] == 0
    assert result["clauses"][0]["defects"][0]["provenance"] == provenance  # same finding, both views
    assert result["defects"] == [defect] and result["defect_status"]["status"] == "completed"


def test_review_survives_an_enricher_database_failure(client, monkeypatch):
    """A Postgres error inside provenance enrichment degrades to Grade D; it never fails or empties the review."""
    def boom(text, findings):
        raise psycopg.OperationalError("server closed the connection")

    _install_enricher(monkeypatch, boom)
    result = _review(client, monkeypatch)
    (defect,) = result["defects"]
    assert defect["rule_id"] == "R-effort" and defect["evidence"][0]["text"] == "Supplier shall use best efforts"
    assert defect["provenance"] == {**review_orchestrator.PROVENANCE_UNAVAILABLE, "precedents": []}
    assert defect["provenance"]["grade_rationale"] == "provenance_unavailable"
    assert defect["provenance"]["synthetic"] is True


def test_review_survives_a_missing_provenance_bridge(client, monkeypatch):
    """Track 5A's module absent (or unimportable) is just another way provenance is unavailable."""
    monkeypatch.setitem(sys.modules, "pipeline.link.provenance_bridge", None)
    result = _review(client, monkeypatch)
    assert result["defects"][0]["provenance"]["evidence_grade"] == "D"
    assert result["defects"][0]["provenance"]["synthetic"] is True


def test_review_never_reports_grade_a_or_b_from_an_in_memory_repo(client, monkeypatch):
    """INV-10: a bridge that overclaims A from a MemoryRepo is downgraded, not trusted."""
    def overclaim(text, findings):
        for finding in findings:
            finding["provenance"] = {"evidence_grade": "A", "grade_rationale": "court_approved", "pattern_id": 1,
                                     "similarity": 0.9, "verified_disputes": 3, "precedents": [], "synthetic": False}
        return findings

    _install_enricher(monkeypatch, overclaim)
    result = _review(client, monkeypatch)
    (defect,) = result["defects"]
    assert defect["provenance"]["evidence_grade"] == "D"
    assert defect["provenance"]["synthetic"] is True
    assert "A" not in [d["provenance"]["evidence_grade"] for d in result["defects"]]
    assert "B" not in [d["provenance"]["evidence_grade"] for d in result["defects"]]


def test_review_keeps_a_legitimate_grade_d_from_the_bridge(client, monkeypatch):
    def honest(text, findings):
        for finding in findings:
            finding["provenance"] = {"evidence_grade": "D", "grade_rationale": "no_matched_pattern",
                                     "pattern_id": None, "similarity": None, "verified_disputes": 0,
                                     "precedents": [], "synthetic": True}
        return findings

    _install_enricher(monkeypatch, honest)
    (defect,) = _review(client, monkeypatch)["defects"]
    assert defect["provenance"]["grade_rationale"] == "no_matched_pattern"
    assert defect["provenance"]["synthetic"] is True


def test_provenance_is_added_after_detection_only(client, monkeypatch):
    """INV-1: the enricher runs strictly after `DefectDetector.analyze()` and never inside it."""
    calls = []

    def behaviour(text, findings):
        calls.append("enrich")
        assert "provenance" not in str(findings)
        return findings

    detector = FakeDetector(TEXT, calls=calls)
    _install_enricher(monkeypatch, behaviour)
    result = _review(client, monkeypatch, detector=detector)
    assert calls == ["analyze", "enrich"]
    (payload,) = detector.payloads
    assert not hasattr(payload, "provenance") and "provenance" not in payload.model_dump()
    assert result["defects"][0]["provenance"]["evidence_grade"] == "D"


def test_review_without_defects_is_unchanged(client, monkeypatch):
    result = _review(client, monkeypatch, detector=FakeDetector(TEXT, status="error"))
    assert result["defects"] and result["defect_status"]["status"] == "error"
    assert result["defects"][0]["provenance"]["synthetic"] is True
    monkeypatch.setattr(main, "defect_detector", lambda: (_ for _ in ()).throw(RuntimeError("no backend")))
    result = client.post("/review", json={"text": TEXT}).json()
    assert result["defects"] == [] and result["defect_status"]["status"] == "unavailable"


def test_enrich_provenance_is_a_no_op_without_findings():
    assert review_orchestrator.enrich_provenance(MemoryRepo(), TEXT, []) == []


def test_enrich_provenance_rejects_malformed_blocks():
    repo = MemoryRepo()
    findings = [{"rule_id": "R", "clause_id": "clause-0", "reason_code": "R", "provenance": {"evidence_grade": "Z"}}]
    (out,) = review_orchestrator.enrich_provenance(repo, TEXT, findings)
    assert out["provenance"] == {**review_orchestrator.PROVENANCE_UNAVAILABLE, "precedents": []}
