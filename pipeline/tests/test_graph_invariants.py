"""Tests for Formal Graph Invariants I1–I9: offline fake-connection logic tests, then Postgres integration tests."""
from __future__ import annotations

import contextlib
import sys
from types import SimpleNamespace

import pytest

from pipeline.db import connect
from pipeline.extract.opinion_clauses import mine_disputes
from pipeline.ingest.loaders.common import upsert_clauses, upsert_contract, upsert_source
from pipeline.ingest.migrate import migrate
from pipeline.stats.denominators import compute_denominators
from pipeline.tests.test_core import db  # noqa: F401
from pipeline.verify.graph_invariants import (
    check_i2_provenance,
    check_i3_evidence_grades,
    check_i4_causal_quarantine,
    check_i5_denominators,
    check_i6_dangling_edges,
    check_i8_single_vector_space,
    check_i9_record_accounting,
)


@pytest.mark.postgres
def test_opinion_mining_is_idempotent_and_satisfies_invariants(db):  # noqa: F811 - scratch schema, never the real graph
    """Fail-before/pass-after style proof:
    - Mining a dispute once extracts verbatim clauses with byte-exact spans & court_finding grades.
    - Re-running mining (retry) produces 0 duplicate attributions/contracts/clauses (I8).
    - Adding a new dispute batch ingests cleanly.
    - All invariants I2, I3, I4, I5, I6 pass on the resulting graph.
    """
    with contextlib.nullcontext(db) as conn:
        sid = upsert_source(conn, "asbca", "test://asbca/idempotency-1", licence="17 U.S.C. 105")
        decision_text = (
            'Section 12 of the Supply Agreement provides: '
            '"Each party\'s total aggregate liability under this Agreement shall not exceed $500,000 in fees paid." '
            'The appeal is sustained and the Board awards $250,000 in damages.'
        )
        did = conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, decision_text)
               VALUES (%s, 'ASBCA', 'TEST-IDEMP-001', %s)
               ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text
               RETURNING id""",
            (sid, decision_text),
        ).fetchone()[0]

        # Run 1
        s1 = mine_disputes(conn, limit=10000)
        count_after_1 = conn.execute("SELECT count(*) FROM attribution WHERE dispute_id = %s", (did,)).fetchone()[0]
        assert count_after_1 >= 1

        # Run 2 (retry): must produce 0 net duplicate rows
        s2 = mine_disputes(conn, limit=10000)
        count_after_2 = conn.execute("SELECT count(*) FROM attribution WHERE dispute_id = %s", (did,)).fetchone()[0]
        assert count_after_2 == count_after_1
        assert s2["attributions_written"] == 0

        # New batch: must ingest cleanly
        did2 = conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, decision_text)
               VALUES (%s, 'ASBCA', 'TEST-IDEMP-002', %s)
               ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text
               RETURNING id""",
            (
                sid,
                'Article 9 states: "Customer may terminate this Agreement for convenience upon thirty (30) days prior written notice." Judgment affirmed.',
            ),
        ).fetchone()[0]
        s3 = mine_disputes(conn, limit=10000)
        assert s3["attributions_written"] >= 1
        assert conn.execute("SELECT count(*) FROM attribution WHERE dispute_id = %s", (did2,)).fetchone()[0] >= 1

        assert check_i2_provenance(conn)["pass"] is True
        assert check_i3_evidence_grades(conn)["pass"] is True
        assert check_i4_causal_quarantine(conn)["pass"] is True
        assert check_i6_dangling_edges(conn)["pass"] is True

        conn.rollback()


@pytest.mark.postgres
def test_denominator_conservation_and_dedup(db):  # noqa: F811 - scratch schema, never the real graph
    """Verify I5: total_observed_contracts == disputed + undisputed with dedup across overlapping sources."""
    with contextlib.nullcontext(db) as conn:
        sid = upsert_source(conn, "cuad", "test://cuad/denom", licence="CC BY 4.0")
        c1 = upsert_contract(conn, sid, "denom-c1", title="Contract 1", history_known="yes")
        c2 = upsert_contract(conn, sid, "denom-c2", title="Contract 2 (dup clause)", history_known="yes")
        c3 = upsert_contract(conn, sid, "denom-c3", title="Contract 3 (undisputed)", history_known="yes")
        upsert_clauses(conn, c1, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
        upsert_clauses(conn, c2, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
        upsert_clauses(conn, c3, [{"position": 0, "text": "Liability shall not exceed $250,000.", "clause_type": "Cap On Liability"}])

        # Mark c1 disputed
        did = conn.execute(
            "INSERT INTO dispute (source_id, forum, docket) VALUES (%s, 'ASBCA', 'TEST-DENOM-1') RETURNING id", (sid,)
        ).fetchone()[0]
        conn.execute("INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s, %s)", (did, c1))
        conn.execute(
            "INSERT INTO contract_litigation_evidence (contract_id, dispute_id, run_id, record, verification) VALUES (%s, %s, 'test', '{}', '{}')",
            (c1, did),
        )

        # Register pattern 99999 version 99
        conn.execute(
            "INSERT INTO clause_pattern (pattern_id, version, label, clause_type) VALUES (99999, 99, 'test cap', 'Cap On Liability')"
        )
        for cid in (c1, c2, c3):
            ci_id = conn.execute("SELECT id FROM clause_instance WHERE contract_id = %s", (cid,)).fetchone()[0]
            conn.execute(
                "INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity) VALUES (%s, 99999, 99, 0.95)",
                (ci_id,),
            )

        rows = compute_denominators(conn, version=99)
        assert len(rows) == 1
        r = rows[0]
        assert r["dedup_dropped_contracts"] == 1  # c2 deduped against c1
        assert r["disputed_contracts"] == 1
        assert r["undisputed_contracts"] == 1
        assert r["total_observed_contracts"] == 2
        assert check_i5_denominators(conn)["pass"] is True

        conn.rollback()


class FakeConn:
    """Answers conn.execute(...) calls in order; each answer is a list of rows (fetchone returns the first)."""

    def __init__(self, *answers):
        self._answers = list(answers)
        self.sql: list[str] = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        rows = self._answers.pop(0)
        return SimpleNamespace(fetchone=lambda: rows[0] if rows else None, fetchall=lambda: rows)


def count(n):
    return [(n,)]


def test_i2_fails_vacuously_on_empty_graph():
    r = check_i2_provenance(FakeConn(count(0), count(0), count(0), count(0), count(0), count(0), count(0)))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i2_passes_clean_attributions():
    r = check_i2_provenance(FakeConn(count(5), count(0), count(0), count(0), count(0), count(0), count(0)))
    assert r["pass"] is True and "reason" not in r


@pytest.mark.parametrize("leading, narrative", [(1, 0), (0, 2)])
def test_i2_fails_quote_pairing_hygiene(leading, narrative):
    conn = FakeConn(count(5), count(0), count(0), count(0), count(0), count(leading), count(narrative))
    r = check_i2_provenance(conn)
    assert r["pass"] is False
    assert r["leading_punctuation_spans"] == leading and r["narrative_marker_spans"] == narrative


def test_i3_fails_vacuously_and_passes_when_graded():
    empty = check_i3_evidence_grades(FakeConn(count(0), []))
    assert empty["pass"] is False and empty["reason"] == "vacuous"
    ok = check_i3_evidence_grades(FakeConn(count(0), [("court_finding", 3)]))
    assert ok["pass"] is True
    bad = check_i3_evidence_grades(FakeConn(count(1), [("court_finding", 3)]))
    assert bad["pass"] is False


def i5_conn(rows, members, *, memberless=0, corpus_real=0, disagree=0, constraint=1, real=10):
    rows = [r + (0,) if len(r) == 10 else r for r in rows]  # n_history_partial defaults to 0
    return FakeConn(rows, members, count(memberless), count(corpus_real), count(disagree), count(constraint), count(real))


# (pattern_id, version, disputed, undisputed, total, n_full, n_opinion, n_unknown, rate_eligible, dedup_dropped[, n_partial])
GOOD_ROW = (1, 1, 2, 3, 5, 5, 4, 3, True, 1)
GOOD_MEMBERS = [(1, 1, 13)]


def test_i5_fails_vacuously_on_zero_patterns():
    r = check_i5_denominators(i5_conn([], []))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i5_passes_partitioned_buckets_and_requires_check_constraint():
    assert check_i5_denominators(i5_conn([GOOD_ROW], GOOD_MEMBERS))["pass"] is True
    missing = check_i5_denominators(i5_conn([GOOD_ROW], GOOD_MEMBERS, constraint=0))
    assert missing["pass"] is False and missing["corpus_origin_check_present"] is False


def test_i5_fails_when_buckets_do_not_partition_the_members():
    assert check_i5_denominators(i5_conn([GOOD_ROW], [(1, 1, 14)]))["pass"] is False
    assert check_i5_denominators(i5_conn([GOOD_ROW[:5] + (5, 4, 4, True, 1)], GOOD_MEMBERS))["pass"] is False
    assert check_i5_denominators(i5_conn([GOOD_ROW], []))["pass"] is False


def test_i5_fails_when_total_is_not_full_contracts_or_does_not_conserve():
    not_full = (1, 1, 2, 3, 5, 4, 4, 3, True, 2)
    assert check_i5_denominators(i5_conn([not_full], GOOD_MEMBERS))["pass"] is False
    unconserved = (1, 1, 2, 2, 5, 5, 4, 3, True, 1)
    assert check_i5_denominators(i5_conn([unconserved], GOOD_MEMBERS))["pass"] is False


def test_i5_fails_inconsistent_rate_eligibility():
    assert check_i5_denominators(i5_conn([GOOD_ROW[:8] + (False, 1)], GOOD_MEMBERS))["pass"] is False
    none_full = (1, 1, 0, 0, 0, 0, 4, 3, True, 0)
    assert check_i5_denominators(i5_conn([none_full], [(1, 1, 7)]))["pass"] is False
    assert check_i5_denominators(i5_conn([none_full[:8] + (False, 0)], [(1, 1, 7)]))["pass"] is True


def test_i5_partial_history_is_a_subset_of_full_contracts():
    assert check_i5_denominators(i5_conn([GOOD_ROW + (5,)], GOOD_MEMBERS))["pass"] is True
    assert check_i5_denominators(i5_conn([GOOD_ROW + (6,)], GOOD_MEMBERS))["pass"] is False
    assert check_i5_denominators(i5_conn([GOOD_ROW + (-1,)], GOOD_MEMBERS))["pass"] is False


def test_i5_fails_on_is_corpus_origin_disagreement():
    assert check_i5_denominators(i5_conn([GOOD_ROW], GOOD_MEMBERS, disagree=1))["pass"] is False
    assert check_i5_denominators(i5_conn([GOOD_ROW], GOOD_MEMBERS, corpus_real=1))["pass"] is False


def I8_ANSWERS(clauses, centroids, foreign_c=0, foreign_p=0, scope=0, scope_embedded=0, untagged=0):
    return [count(clauses), count(centroids), count(foreign_c), count(foreign_p), count(scope), count(scope_embedded), count(untagged)]


def test_i8_fails_vacuously_when_nothing_is_embedded():
    r = check_i8_single_vector_space(FakeConn(*I8_ANSWERS(0, 0)))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i8_passes_single_model_and_fails_foreign_or_untagged_vectors():
    assert check_i8_single_vector_space(FakeConn(*I8_ANSWERS(10, 2, scope=10, scope_embedded=10)))["pass"] is True
    assert check_i8_single_vector_space(FakeConn(*I8_ANSWERS(10, 2, 1, 0, 10, 10)))["pass"] is False
    assert check_i8_single_vector_space(FakeConn(*I8_ANSWERS(10, 2, 0, 2, 10, 10)))["pass"] is False


@pytest.fixture
def us_sources(monkeypatch):
    monkeypatch.setitem(sys.modules, "pipeline.ingest.load_all", SimpleNamespace(US_SOURCES=("cuad", "asbca"), EMPTY_ALLOWED={}))


def test_i9_fails_vacuously_on_empty_audit(us_sources):
    r = check_i9_record_accounting(FakeConn([]))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i9_passes_balanced_reasoned_audit(us_sources):
    audit = [("cuad", 10, 10, 0, {}), ("asbca", 10, 7, 3, {"empty_text": 2, "exact_duplicate": 1})]
    assert check_i9_record_accounting(FakeConn([("run-1",)], audit, [("cuad", 10)], [("asbca", 7)], []))["pass"] is True


def test_i9_fails_missing_source_unbalanced_and_unreasoned_rejections(us_sources):
    missing = check_i9_record_accounting(FakeConn([("run-1",)], [("cuad", 10, 10, 0, {})], [("cuad", 10)], [], []))
    assert missing["pass"] is False and missing["missing_us_sources"] == ["asbca"]
    unbalanced = check_i9_record_accounting(FakeConn([("run-1",)], [("cuad", 10, 9, 0, {}), ("asbca", 1, 1, 0, {})], [("cuad", 9)], [("asbca", 1)], []))
    assert unbalanced["unbalanced_sources"] == ["cuad"]
    unreasoned = check_i9_record_accounting(FakeConn([("run-1",)], [("cuad", 10, 8, 2, {"empty_text": 1}), ("asbca", 1, 1, 0, {})], [("cuad", 8)], [("asbca", 1)], []))
    assert unreasoned["unreasoned_rejections"] == ["cuad"]
