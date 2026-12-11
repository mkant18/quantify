"""Smoke test for the Postgres integration harness (scripts/test-postgres.sh).

Proves the isolated pgvector database is wired correctly before the heavier DB tests run: extension present,
migrations applied exactly as shipped, and a miniature 3-contract / 12-clause seed flows through wording-family
clustering, HNSW cosine search and the analogous-precedent table end to end.
"""
import hashlib
import json
import re

import numpy as np
import pytest
from pgvector.psycopg import register_vector

from pipeline.ingest.migrate import MIGRATIONS
from pipeline.link import patterns
from pipeline.tests.test_core import db  # noqa: F401  (scratch-schema fixture: migrations applied, rolled back after)

pytestmark = pytest.mark.postgres

CAP = [
    "In no event shall liability exceed the fees paid in the prior twelve months.",
    "In no event shall total liability exceed the fees paid in the twelve months prior.",
    "Liability shall in no event exceed fees paid during the prior twelve months.",
    "Total liability shall not exceed the fees paid in the prior twelve months.",
    "In no event will liability exceed the fees paid during the twelve months prior.",
    "Liability in no event exceeds the fees paid in the prior twelve months.",
]
UNCAPPED = [
    "Nothing limits liability for gross negligence, fraud or wilful misconduct.",
    "Nothing herein limits liability for fraud, gross negligence or wilful misconduct.",
    "Nothing in this agreement limits liability for wilful misconduct, fraud or gross negligence.",
    "Liability for fraud, gross negligence or wilful misconduct is not limited by this agreement.",
    "This agreement does not limit liability for gross negligence, wilful misconduct or fraud.",
    "No limit applies to liability for fraud, wilful misconduct or gross negligence.",
]
CAP_TYPE, UNCAPPED_TYPE = "Cap On Liability", "Uncapped Liability"


class HashEmbedder:
    """Deterministic bag-of-words embedder (1024-d, unit norm) so no model weights are needed."""
    name = "hash"

    def embed(self, texts, kind="doc"):
        out = np.zeros((len(texts), 1024), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z]+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 1024] += 1
        return out / np.clip(np.linalg.norm(out, axis=1, keepdims=True), 1e-12, None)


@pytest.fixture
def seeded(db):  # noqa: F811
    """3 contracts x 4 clauses (2 cap + 2 uncapped each) = 12 clauses, one dispute citing a cap clause."""
    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad', 'setup') RETURNING id").fetchone()[0]
    cids = [db.execute("INSERT INTO contract (source_id, external_id) VALUES (%s, %s) RETURNING id", (sid, f"c{i}")).fetchone()[0]
            for i in range(3)]
    for ci, cid in enumerate(cids):
        for pos, (text, ctype) in enumerate([(CAP[ci * 2], CAP_TYPE), (CAP[ci * 2 + 1], CAP_TYPE),
                                             (UNCAPPED[ci * 2], UNCAPPED_TYPE), (UNCAPPED[ci * 2 + 1], UNCAPPED_TYPE)]):
            db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                       (cid, pos, text, hashlib.sha1(text.encode()).hexdigest(), ctype))
    summary = patterns.build(db, HashEmbedder(), [CAP_TYPE, UNCAPPED_TYPE], threshold=0.5, version=1, min_size=3)
    return db, cids, summary


def test_pgvector_extension_is_enabled(db):  # noqa: F811
    version = db.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    assert version is not None, "pgvector must be installed in the test database"
    assert db.execute("SELECT '[1,2,3]'::vector <=> '[1,2,3]'::vector").fetchone()[0] == pytest.approx(0.0)
    assert db.execute("SELECT '[1,0]'::vector <=> '[0,1]'::vector").fetchone()[0] == pytest.approx(1.0)


def test_schema_migrations_match_the_shipped_files(db):  # noqa: F811
    shipped = sorted(p.name for p in MIGRATIONS.glob("*.sql"))
    assert shipped, "no migration files found"
    applied = [r[0] for r in db.execute("SELECT name FROM schema_migrations ORDER BY name")]
    assert applied == shipped
    # Re-running is a no-op: each migration is recorded exactly once.
    from pipeline.ingest.migrate import migrate
    assert migrate(db) == []


def test_migrations_created_the_core_tables_and_hnsw_index(db):  # noqa: F811
    tables = {r[0] for r in db.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()")}
    assert {"source", "contract", "clause_instance", "clause_pattern", "clause_pattern_member", "dispute",
            "analogous_litigation_evidence", "spend_event", "run_trace"} <= tables
    idx = db.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() AND indexname = 'clause_instance_embedding_idx'").fetchone()
    assert idx and "hnsw" in idx[0] and "vector_cosine_ops" in idx[0]


def test_seed_builds_one_wording_family_per_clause_type(seeded):
    db, cids, summary = seeded
    assert db.execute("SELECT count(*) FROM contract").fetchone()[0] == len(cids) == 3
    assert db.execute("SELECT count(*) FROM clause_instance").fetchone()[0] == 12
    assert db.execute("SELECT count(*) FROM clause_instance WHERE embedding IS NOT NULL").fetchone()[0] == 12
    assert summary == {CAP_TYPE: {"clauses": 6, "patterns": 1, "unassigned": 0},
                       UNCAPPED_TYPE: {"clauses": 6, "patterns": 1, "unassigned": 0}}
    rows = db.execute("""SELECT p.clause_type, count(*) FROM clause_pattern_member m
                         JOIN clause_pattern p USING (pattern_id) WHERE p.version = 1 GROUP BY 1 ORDER BY 1""").fetchall()
    assert rows == [(CAP_TYPE, 6), (UNCAPPED_TYPE, 6)]


def test_hnsw_cosine_nearest_neighbour_stays_in_the_wording_family(seeded):
    db, _, _ = seeded
    register_vector(db)
    query = HashEmbedder().embed(["Liability shall in no event exceed the fees paid in the twelve months prior."])[0]
    db.execute("SET LOCAL enable_seqscan = off")  # 12 rows would otherwise never pick the index
    plan = "\n".join(r[0] for r in db.execute("EXPLAIN SELECT id FROM clause_instance ORDER BY embedding <=> %s LIMIT 4", (query,)))
    assert "clause_instance_embedding_idx" in plan, plan
    rows = db.execute("SELECT clause_type, embedding <=> %s AS dist FROM clause_instance ORDER BY embedding <=> %s LIMIT 6",
                      (query, query)).fetchall()
    assert [r[0] for r in rows] == [CAP_TYPE] * 6
    assert [r[1] for r in rows] == sorted(r[1] for r in rows)
    # The family centroid matcher agrees with raw cosine search.
    hit = patterns.match(db, query, version=1)
    assert hit is not None and hit["clause_type"] == CAP_TYPE


def test_analogous_precedent_joins_back_through_the_wording_family(seeded):
    db, _, _ = seeded
    did = db.execute("INSERT INTO source (kind, ref) VALUES ('cbca', 'dispute-src') RETURNING id").fetchone()[0]
    dispute = db.execute("INSERT INTO dispute (source_id, forum, docket) VALUES (%s, 'CBCA', 'CBCA-1') RETURNING id", (did,)).fetchone()[0]
    clause = db.execute("SELECT id FROM clause_instance WHERE clause_type = %s ORDER BY id LIMIT 1", (CAP_TYPE,)).fetchone()[0]
    record = {"holding": "liability cap enforced", "analogy": "same twelve-month fee cap"}
    db.execute("INSERT INTO analogous_litigation_evidence (dispute_id, clause_id, record, verification) VALUES (%s,%s,%s,%s)",
               (dispute, clause, json.dumps(record), json.dumps({"verified": True})))
    # Every clause in the cap family reaches the precedent through clause_pattern_member -> analogous evidence.
    got = db.execute("""SELECT a.record->>'holding', a.verification->>'verified', d.docket
                        FROM clause_pattern_member m
                        JOIN clause_pattern p ON p.pattern_id = m.pattern_id AND p.version = m.pattern_version
                        JOIN analogous_litigation_evidence a ON a.clause_id = m.clause_instance_id
                        JOIN dispute d ON d.id = a.dispute_id
                        WHERE p.clause_type = %s""", (CAP_TYPE,)).fetchall()
    assert got == [("liability cap enforced", "true", "CBCA-1")]
    # The analogy is a research judgment: it must not leak into attribution/outcome/dispute_contract.
    for table in ("attribution", "outcome", "dispute_contract"):
        assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
