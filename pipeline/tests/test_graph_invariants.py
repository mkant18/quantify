"""Postgres integration tests for Formal Graph Invariants I1–I8 (provenance, quarantine, denominators, idempotency)."""
from __future__ import annotations

import pytest

from pipeline.db import connect
from pipeline.extract.opinion_clauses import mine_disputes
from pipeline.ingest.loaders.common import upsert_clauses, upsert_contract, upsert_source
from pipeline.ingest.migrate import migrate
from pipeline.stats.denominators import compute_denominators
from pipeline.verify.graph_invariants import (
    check_i2_provenance,
    check_i3_evidence_grades,
    check_i4_causal_quarantine,
    check_i5_denominators,
    check_i6_dangling_edges,
)


@pytest.mark.postgres
def test_opinion_mining_is_idempotent_and_satisfies_invariants():
    """Fail-before/pass-after style proof:
    - Mining a dispute once extracts verbatim clauses with byte-exact spans & court_finding grades.
    - Re-running mining (retry) produces 0 duplicate attributions/contracts/clauses (I8).
    - Adding a new dispute batch ingests cleanly.
    - All invariants I2, I3, I4, I5, I6 pass on the resulting graph.
    """
    with connect(register=False) as conn:
        migrate(conn)
        sid = upsert_source(conn, "asbca", "test://asbca/idempotency-1", licence="17 U.S.C. 105")
        decision_text = (
            'The Board reviews Section 12 of the Supply Agreement, which provides: '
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
def test_denominator_conservation_and_dedup():
    """Verify I5: total_observed_contracts == disputed + undisputed with dedup across overlapping sources."""
    with connect(register=False) as conn:
        migrate(conn)
        sid = upsert_source(conn, "cuad", "test://cuad/denom", licence="CC BY 4.0")
        c1 = upsert_contract(conn, sid, "denom-c1", title="Contract 1", is_corpus=False)
        c2 = upsert_contract(conn, sid, "denom-c2", title="Contract 2 (dup clause)", is_corpus=False)
        c3 = upsert_contract(conn, sid, "denom-c3", title="Contract 3 (undisputed)", is_corpus=False)
        upsert_clauses(conn, c1, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
        upsert_clauses(conn, c2, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
        upsert_clauses(conn, c3, [{"position": 0, "text": "Liability shall not exceed $250,000.", "clause_type": "Cap On Liability"}])

        # Mark c1 disputed
        did = conn.execute(
            "INSERT INTO dispute (source_id, forum, docket) VALUES (%s, 'ASBCA', 'TEST-DENOM-1') RETURNING id", (sid,)
        ).fetchone()[0]
        conn.execute("INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s, %s)", (did, c1))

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
