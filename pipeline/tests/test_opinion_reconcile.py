"""Re-mining must remove what an earlier, looser extractor pass wrote and the current one no longer emits."""
from __future__ import annotations

import pytest

from pipeline.extract.opinion_clauses import mine_disputes
from pipeline.ingest.loaders.common import upsert_source
from pipeline.tests.test_core import db  # noqa: F401

GOOD = 'Section 12 provides: "Each party\'s total aggregate liability under this Agreement shall not exceed $500,000 in fees paid." The appeal is sustained and the Board awards $250,000 in damages.'
NO_QUOTE = "The Board considered the briefs of both parties at length and reached its conclusion on the record before it, without quoting any contract provision. " * 2


def _dispute(conn, sid, docket, text):
    return conn.execute(
        """INSERT INTO dispute (source_id, forum, docket, decision_text) VALUES (%s,'ASBCA',%s,%s)
           ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text RETURNING id""",
        (sid, docket, text),
    ).fetchone()[0]


def _plant_stale(conn, did, contract_id, position):
    """What an older extractor pass would have left behind: a clause and a v2 attribution the current pass does not emit."""
    ci = conn.execute(
        """INSERT INTO clause_instance (contract_id, position, text, text_hash) VALUES (%s,%s,'stale span 3 See also','h-stale-%s')
           ON CONFLICT (contract_id, position) DO UPDATE SET text = EXCLUDED.text RETURNING id""",
        (contract_id, position, position),
    ).fetchone()[0]
    conn.execute(
        """INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, evidence_grade, evidence_text,
                                    evidence_start, evidence_end, created_by, status)
           VALUES (%s,%s,'primary','court','court_finding','stale span',1,11,'opinion_clauses:v2','approved')""",
        (did, ci),
    )
    return ci


@pytest.mark.postgres
def test_remining_removes_stale_spans_clauses_and_contracts_but_keeps_current_ones(db):  # noqa: F811
    conn = db
    sid = upsert_source(conn, "asbca", "test://asbca/reconcile", licence="17 U.S.C. 105")
    did = _dispute(conn, sid, "TEST-RECON-1", GOOD)
    mine_disputes(conn, limit=10000)
    keep = conn.execute("SELECT id, clause_instance_id FROM attribution WHERE dispute_id = %s", (did,)).fetchall()
    assert keep, "the clean quote should be extracted"
    cid = conn.execute("SELECT contract_id FROM clause_instance WHERE id = %s", (keep[0][1],)).fetchone()[0]
    stale_ci = _plant_stale(conn, did, cid, position=len(keep) + 3)

    did2 = _dispute(conn, sid, "TEST-RECON-2", NO_QUOTE)
    ext_sid = upsert_source(conn, "opinion_excerpt_extractor", "pipeline:extract.opinion_clauses:v2",
                            licence="Derived from public-domain / open-licence court & board decisions")
    cid2 = conn.execute(
        "INSERT INTO contract (source_id, external_id, title, is_corpus, contract_origin) "
        "VALUES (%s,'opinion-excerpt:ASBCA:TEST-RECON-2','x',false,'opinion_excerpt') RETURNING id", (ext_sid,)
    ).fetchone()[0]
    conn.execute("INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s,%s)", (did2, cid2))
    _plant_stale(conn, did2, cid2, position=0)

    stats = mine_disputes(conn, limit=10000)

    assert stats["stale_attributions_removed"] == 2
    assert stats["stale_clauses_removed"] == 2
    assert stats["stale_contracts_removed"] == 1
    assert conn.execute("SELECT count(*) FROM clause_instance WHERE id = %s", (stale_ci,)).fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM contract WHERE id = %s", (cid2,)).fetchone()[0] == 0
    after = conn.execute("SELECT id, clause_instance_id FROM attribution WHERE dispute_id = %s", (did,)).fetchall()
    assert after == keep, "current attributions keep their ids"

    again = mine_disputes(conn, limit=10000)
    assert again["attributions_written"] == 0
    assert again["stale_attributions_removed"] == again["stale_clauses_removed"] == again["stale_contracts_removed"] == 0


@pytest.mark.postgres
def test_remining_keeps_a_stale_clause_that_analysts_gave_feedback_on(db):  # noqa: F811
    conn = db
    sid = upsert_source(conn, "asbca", "test://asbca/reconcile-fb", licence="17 U.S.C. 105")
    did = _dispute(conn, sid, "TEST-RECON-3", GOOD)
    mine_disputes(conn, limit=10000)
    cid = conn.execute(
        "SELECT ci.contract_id FROM attribution a JOIN clause_instance ci ON ci.id = a.clause_instance_id WHERE a.dispute_id = %s", (did,)
    ).fetchone()[0]
    stale_ci = _plant_stale(conn, did, cid, position=9)
    conn.execute(
        "INSERT INTO defect_feedback (clause_instance_id, rule_id, verdict_before, verdict_after, reviewer) "
        "VALUES (%s,'r','accepted','wrong_span','t')", (stale_ci,))
    stats = mine_disputes(conn, limit=10000)
    assert stats["stale_attributions_removed"] == 1
    assert stats["stale_clauses_removed"] == 0
    assert conn.execute("SELECT count(*) FROM clause_instance WHERE id = %s", (stale_ci,)).fetchone()[0] == 1
