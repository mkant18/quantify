"""Causal provenance bridge + production regression export.

Unit tests stub the DB seams; Postgres tests build a real pattern/dispute graph with the hashing embedder (no network).
INV-10: only a real, approved court/lawyer attribution can yield Grade A/B, and every fallback is Grade D synthetic.
"""
import json
import tempfile
import uuid
from pathlib import Path

import psycopg
import pytest

from api.repo import MemoryRepo, PgRepo
from pipeline import config
from pipeline.improve.export_regressions import DefectFeedbackRow, export_defect_feedback
from pipeline.ingest.migrate import migrate
from pipeline.link import patterns
from pipeline.link.provenance_bridge import (COMMERCIAL, FEDERAL, UNKNOWN, ProvenanceEnricher, domain_compatible,
                                            domain_of, query_domain)
from pipeline.tests.test_core import _try_connect, db, enter_scratch_schema  # noqa: F401
from pipeline.tests.test_patterns import CAP, HashEmbedder


# ------------------------------------------------------------------ unit helpers

class _StubPg:
    name = "postgres"

    def __init__(self):
        self.conn = object()
        self.version = 1


def _stub_enricher(matched, rows=None, fetch=None):
    enricher = ProvenanceEnricher(_StubPg())
    enricher._match_pattern = lambda span, clause_type: dict(matched) if matched else None
    enricher._fetch_precedents = fetch or (lambda pid, ver: [dict(r) for r in (rows or [])])
    return enricher


def _row(judge_type="court", status="approved", is_corpus=False, dispute_id=1, role="primary"):
    return {"dispute_id": dispute_id, "role": role, "judge_type": judge_type, "status": status,
            "evidence_excerpt": "cap", "forum": "S.D.N.Y.", "docket": "1:24-cv-1",
            "outcome_mode": "settled", "severity_band": 2, "is_corpus": is_corpus}


def _match(similarity=0.9):
    return {"pattern_id": 7, "pattern_version": 1, "label": "Cap On Liability", "clause_type": "Cap On Liability",
            "similarity": similarity, "margin": 0.2, "exemplar": CAP[0]}


def _present(text, **extra):
    finding = {"rule_id": "R1", "clause_id": "c1", "clause_type": "Cap On Liability", "status": "present", "probability": 0.92,
               "evidence": [{"start": 0, "end": len(text)}], "authority_ids": ["a1"], "reason": "r",
               "evidence_kind": "clause", "reason_code": "R1"}
    finding.update(extra)
    return finding


def _provenance(enricher, text, finding=None):
    finding = finding or _present(text)
    return enricher.enrich_findings(text, [finding])[0]["provenance"]


# ------------------------------------------------------------------ INV-10 fail-closed

@pytest.mark.parametrize("repo,rationale", [(None, "provenance_unavailable"), (MemoryRepo(), "memory_repo_fallback")])
def test_evidence_grade_honesty_fail_closed(repo, rationale):
    attachment = _provenance(ProvenanceEnricher(repo), CAP[0])
    assert attachment["evidence_grade"] == "D" and attachment["synthetic"] is True
    assert attachment["verified_disputes"] == 0 and attachment["precedents"] == []
    assert attachment["grade_rationale"] == rationale


def test_database_error_is_grade_d_synthetic():
    class Broken(_StubPg):
        def _get_embedder(self):
            raise RuntimeError("database down")

    finding = _present(CAP[0])
    attachment = ProvenanceEnricher(Broken()).enrich_findings(CAP[0], [finding])[0]["provenance"]
    assert attachment["evidence_grade"] == "D" and attachment["synthetic"] is True
    assert attachment["grade_rationale"] == "provenance_unavailable"


def test_unapproved_precedent_never_becomes_a_or_b():
    enricher = _stub_enricher(_match(), [_row("court", "proposed")])
    attachment = _provenance(enricher, CAP[0])
    assert attachment["evidence_grade"] == "D" and attachment["synthetic"] is False
    assert attachment["verified_disputes"] == 0
    assert attachment["grade_rationale"] == "only_proposed_unapproved"


def test_below_threshold_similarity_is_d_and_skips_precedents():
    def forbidden(pid, ver):
        raise AssertionError("precedents must not be fetched below the similarity floor")

    enricher = _stub_enricher(_match(0.2), fetch=forbidden)
    attachment = _provenance(enricher, CAP[0])
    assert attachment["evidence_grade"] == "D" and attachment["grade_rationale"] == "similarity_below_min"
    assert attachment["pattern_id"] == 7 and attachment["similarity"] == pytest.approx(0.2)


def test_no_match_is_grade_d():
    attachment = _provenance(_stub_enricher(None), CAP[0])
    assert attachment == {"evidence_grade": "D", "grade_rationale": "no_pattern_match", "pattern_id": None,
                          "similarity": None, "verified_disputes": 0, "precedents": [], "synthetic": False}


def test_synthetic_corpus_never_yields_a_or_b():
    enricher = _stub_enricher(_match(), [_row("court", "approved", is_corpus=True)])
    attachment = _provenance(enricher, CAP[0])
    assert attachment["evidence_grade"] == "D" and attachment["synthetic"] is True
    assert attachment["grade_rationale"] == "synthetic_corpus"


# ------------------------------------------------------------------ grade hierarchy

def test_grade_assignment_hierarchy():
    a = _provenance(_stub_enricher(_match(), [_row("court"), _row("lawyer", dispute_id=2)]), CAP[0])
    assert a["evidence_grade"] == "A" and a["verified_disputes"] == 1 and a["synthetic"] is False
    assert [p["judge_type"] for p in a["precedents"]] == ["court"]

    b = _provenance(_stub_enricher(_match(), [_row("lawyer"), _row("model", status="proposed", dispute_id=2)]), CAP[0])
    assert b["evidence_grade"] == "B" and b["verified_disputes"] == 1

    c = _provenance(_stub_enricher(_match(), [_row("model", status="proposed")]), CAP[0])
    assert c["evidence_grade"] == "C" and c["synthetic"] is False and c["verified_disputes"] == 0
    assert c["precedents"][0]["judge_type"] == "model"

    d = _provenance(_stub_enricher(_match(), [_row("lawyer", status="edited")]), CAP[0])
    assert d["evidence_grade"] == "D" and d["grade_rationale"] == "no_approved_grounding"


def test_verified_disputes_counts_distinct_disputes():
    rows = [_row("court", dispute_id=1), _row("court", dispute_id=1), _row("court", dispute_id=2)]
    attachment = _provenance(_stub_enricher(_match(), rows), CAP[0])
    assert attachment["verified_disputes"] == 2 and len(attachment["precedents"]) == 3


def test_enrichment_preserves_scores_and_leaves_other_findings_untouched():
    absent = {"rule_id": "R2", "status": "absent", "probability": 0.11}
    insufficient = {"rule_id": "R3", "status": "insufficient_evidence", "probability": 0.4}
    present = _present(CAP[0])
    result = ProvenanceEnricher(_stub_enricher(_match(), [_row()])).enrich_findings(
        CAP[0], [present, absent, insufficient])
    assert "provenance" not in present  # input is not mutated
    assert result[1] is absent and result[2] is insufficient
    for key, value in present.items():
        assert result[0][key] == value
    assert result[0]["probability"] == 0.92 and result[0]["evidence"] == [{"start": 0, "end": len(CAP[0])}]


def test_evidence_span_selects_the_grounded_text():
    text = "Preamble. " + CAP[0]
    start = text.index(CAP[0])
    seen = []
    enricher = _stub_enricher(_match(), [_row()])
    real_match = enricher._match_pattern
    enricher._match_pattern = lambda span, clause_type: seen.append(span) or real_match(span, clause_type)
    _provenance(enricher, text, _present(text, evidence=[{"start": start, "end": len(text)}]))
    assert seen == [CAP[0]]


# ------------------------------------------------------------------ typed match + procurement-domain guard

class _EmbedPg(_StubPg):
    embedder = HashEmbedder()


def _capture_match(monkeypatch, result=None):
    calls = []

    def fake_match(conn, vec, version, min_sim=-1.0, clause_type=None):
        calls.append({"min_sim": min_sim, "clause_type": clause_type})
        return result

    monkeypatch.setattr(patterns, "match", fake_match)
    return calls


def test_bridge_match_is_typed_and_uses_runtime_floor(monkeypatch):
    calls = _capture_match(monkeypatch, _match())
    enricher = ProvenanceEnricher(_EmbedPg())
    enricher._fetch_precedents = lambda pid, ver: []
    _provenance(enricher, CAP[0], _present(CAP[0], clause_type="Cap On Liability"))
    assert calls == [{"min_sim": patterns.FLOOR_SIM, "clause_type": "Cap On Liability"}]


def test_untyped_match_is_impossible_from_the_bridge(monkeypatch):
    calls = _capture_match(monkeypatch, _match())
    enricher = ProvenanceEnricher(_EmbedPg())
    finding = _present(CAP[0])
    del finding["clause_type"]
    for extra in ({}, {"clause_type": ""}, {"clause_type": None}):
        attachment = _provenance(enricher, CAP[0], {**finding, **extra})
        assert attachment["evidence_grade"] == "D" and attachment["grade_rationale"] == "clause_type_unknown"
    assert calls == []  # fail closed: patterns.match never reached without a clause type


def test_clause_type_can_come_from_the_caller_mapping(monkeypatch):
    calls = _capture_match(monkeypatch, None)
    finding = _present(CAP[0])
    del finding["clause_type"]
    ProvenanceEnricher(_EmbedPg()).enrich_findings(CAP[0], [finding], clause_types={"c1": "Uncapped Liability"})
    assert [c["clause_type"] for c in calls] == ["Uncapped Liability"]


@pytest.mark.parametrize("forum,kind,expected", [
    ("ASBCA", None, "federal_procurement"), ("CBCA", "cbca", "federal_procurement"), ("COFC", None, "federal_procurement"),
    ("CL:cofc", None, "federal_procurement"), ("GAO", None, "federal_procurement"), (None, "asbca", "federal_procurement"),
    ("S.D.N.Y.", "cuad", "commercial"), ("CAP:2d Cir.", None, "commercial"), (None, "edgar_ex10", "commercial"),
    (None, None, "unknown"), ("", "  ", "unknown"),
])
def test_domain_of(forum, kind, expected):
    assert domain_of(forum, kind) == expected


def test_query_domain_and_compatibility():
    assert query_domain("The Contractor shall comply with FAR 52.249-2 and DFARS 252.227-7013.") == FEDERAL
    assert query_domain(CAP[0]) == COMMERCIAL
    assert query_domain("") == UNKNOWN and query_domain(None) == UNKNOWN
    assert query_domain(CAP[0], override=FEDERAL) == FEDERAL
    assert domain_compatible(COMMERCIAL, COMMERCIAL) and domain_compatible(FEDERAL, FEDERAL)
    assert not domain_compatible(COMMERCIAL, FEDERAL) and not domain_compatible(FEDERAL, COMMERCIAL)
    assert not domain_compatible(UNKNOWN, UNKNOWN) and not domain_compatible(COMMERCIAL, UNKNOWN)


def _far(**kw):
    return {**_row(), "forum": "ASBCA", "docket": "ASBCA No. 1", **kw}


def test_far_precedent_excluded_for_commercial_query():
    attachment = _provenance(_stub_enricher(_match(), [_far()]), CAP[0])
    assert attachment["evidence_grade"] == "D" and attachment["grade_rationale"] == "domain_mismatch"
    assert attachment["precedents"] == [] and attachment["verified_disputes"] == 0


def test_far_precedent_dropped_commercial_kept_in_mixed_set():
    rows = [_far(dispute_id=1), _row(dispute_id=2)]
    attachment = _provenance(_stub_enricher(_match(), rows), CAP[0])
    assert attachment["evidence_grade"] == "A"
    assert [p["dispute_id"] for p in attachment["precedents"]] == [2]


def test_commercial_precedent_excluded_for_far_query():
    far_text = "Per FAR 52.249-2 the Government may terminate for convenience. " + CAP[0]
    assert _provenance(_stub_enricher(_match(), [_row()]), far_text)["grade_rationale"] == "domain_mismatch"
    ok = _provenance(_stub_enricher(_match(), [_far()]), far_text)
    assert ok["evidence_grade"] == "A" and ok["precedents"][0]["forum"] == "ASBCA"


def test_dispute_source_kind_marks_federal_even_with_opaque_forum():
    row = {**_row(), "forum": "BOARD-7", "dispute_source_kind": "asbca"}
    assert _provenance(_stub_enricher(_match(), [row]), CAP[0])["grade_rationale"] == "domain_mismatch"


def test_unknown_precedent_domain_fails_closed():
    row = {**_row(), "forum": "", "dispute_source_kind": None}
    assert _provenance(_stub_enricher(_match(), [row]), CAP[0])["grade_rationale"] == "domain_mismatch"


def test_unknown_query_domain_fails_closed():
    attachment = _provenance(_stub_enricher(_match(), [_row()]), "   ", _present("   "))
    assert attachment["evidence_grade"] == "D" and attachment["grade_rationale"] == "domain_unknown"


# ------------------------------------------------------------------ export refusal (no DB touched)

def test_export_regressions_refuses_dev_fast_path():
    output = Path("docs/evidence/recursive-improvement/regressions.jsonl")
    # Refusal compares resolved paths, so an unreachable DSN proves nothing connected.
    with pytest.raises(ValueError):
        export_defect_feedback("postgresql://127.0.0.1:1/never", output)
    assert not output.exists()


# ------------------------------------------------------------------ Postgres

@pytest.fixture
def tmp_path():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def committed_schema():
    """A committed schema so export's independent connection can see the rows (the `db` fixture rolls back)."""
    from pgvector.psycopg import register_vector

    conn = _try_connect()
    if isinstance(conn, Exception):
        pytest.skip(f"no Postgres: {type(conn).__name__}")
    register_vector(conn)
    schema = f"prov_{uuid.uuid4().hex[:10]}"
    enter_scratch_schema(conn, schema)  # an unqualified migration DROP INDEX must never reach public (it is committed)
    migrate(conn)
    conn.commit()
    dsn = psycopg.conninfo.make_conninfo(config.DATABASE_URL, options=f"-c search_path={schema}")
    yield dsn
    conn.execute(f'DROP SCHEMA "{schema}" CASCADE')
    conn.commit()
    conn.close()


@pytest.fixture
def bridge(db):  # noqa: F811
    from pgvector.psycopg import register_vector

    register_vector(db)
    source = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','prov') RETURNING id").fetchone()[0]
    vec = HashEmbedder().embed([patterns.normalise(CAP[0])])[0]
    db.execute("INSERT INTO clause_pattern (pattern_id, version, label, clause_type, centroid) "
               "VALUES (1, 1, 'Cap On Liability', 'Cap On Liability', %s)", (vec,))
    return PgRepo(db, embedder=HashEmbedder()), source


def _add_case(conn, source, *, judge_type, status, is_corpus=False):
    cid = conn.execute("INSERT INTO contract (source_id, external_id, is_corpus, contract_origin) VALUES (%s,%s,%s,%s) RETURNING id",
                       (source, f"c-{uuid.uuid4().hex[:8]}", is_corpus, "clause_corpus" if is_corpus else "full_contract")).fetchone()[0]
    clause = conn.execute(
        "INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) "
        "VALUES (%s, 0, %s, %s, 'Cap On Liability') RETURNING id",
        (cid, CAP[0], uuid.uuid4().hex)).fetchone()[0]
    conn.execute("INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity) "
                 "VALUES (%s, 1, 1, 1.0)", (clause,))
    dispute = conn.execute("INSERT INTO dispute (source_id, forum, docket) VALUES (%s,'S.D.N.Y.',%s) RETURNING id",
                           (source, uuid.uuid4().hex)).fetchone()[0]
    conn.execute("INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, evidence_text, "
                 "created_by, status) VALUES (%s, %s, 'primary', %s, %s, 'test', %s)",
                 (dispute, clause, judge_type, "liability shall not exceed fees", status))
    conn.execute("INSERT INTO outcome (dispute_id, mode, amount_status) VALUES (%s,'settled','undisclosed')", (dispute,))
    conn.execute("INSERT INTO dispute_severity (dispute_id, band, score, confidence, model) "
                 "VALUES (%s, 2, 0.5, 0.8, 'test')", (dispute,))


@pytest.mark.parametrize("judge_type,status,corpus,grade,synthetic", [
    ("court", "approved", False, "A", False),
    ("lawyer", "approved", False, "B", False),
    ("model", "proposed", False, "C", False),
    ("court", "proposed", False, "D", False),
    ("court", "approved", True, "D", True),
])
def test_pg_grade_end_to_end(bridge, judge_type, status, corpus, grade, synthetic):
    repo, source = bridge
    conn = repo.conn
    _add_case(conn, source, judge_type=judge_type, status=status, is_corpus=corpus)
    attachment = _provenance(ProvenanceEnricher(repo), CAP[0])
    assert attachment["evidence_grade"] == grade
    assert attachment["synthetic"] is synthetic
    assert attachment["pattern_id"] == 1 and attachment["similarity"] == pytest.approx(1.0, abs=1e-5)
    if grade in ("A", "B"):
        assert attachment["verified_disputes"] == 1
        assert attachment["precedents"][0]["outcome_mode"] == "settled"
        assert attachment["precedents"][0]["severity_band"] == 2


@pytest.mark.postgres
def test_pg_export_roundtrip(committed_schema, tmp_path):
    with psycopg.connect(committed_schema) as conn:
        conn.execute("INSERT INTO defect_feedback (run_id, rule_id, verdict_before, verdict_after, reviewer, notes) "
                     "VALUES ('run-1','R1','present','false_positive','alice','not a cap')")
        conn.execute("INSERT INTO defect_feedback (run_id, rule_id, verdict_before, verdict_after, reviewer, notes) "
                     "VALUES ('run-2','R2','absent','missed_defect','bob','missed it')")
        conn.execute("INSERT INTO defect_feedback (run_id, rule_id, verdict_before, verdict_after, reviewer, notes) "
                     "VALUES ('run-3','R3','present','accepted','carol','ok')")
        conn.commit()

    output = tmp_path / "feedback-regressions.jsonl"
    summary = export_defect_feedback(committed_schema, output)
    assert summary == {"exported": 2, "output": str(output)}
    lines = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert [row["verdict_after"] for row in lines] == ["false_positive", "missed_defect"]
    assert [row["id"] for row in lines] == sorted(row["id"] for row in lines)
    for row in lines:
        DefectFeedbackRow(**row)
    assert lines[0]["created_at"].endswith("+00:00") or lines[0]["created_at"].endswith("Z")
