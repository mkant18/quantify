"""Wording-family patterns: clustering, centroid match with abstain, DB build, estimate rows. Uses a hashing embedder (no weights)."""
import hashlib
import re

import numpy as np
import pytest

from pipeline.link import patterns
from pipeline.tests.test_core import db  # noqa: F401  (scratch-schema fixture; skips without Postgres)


class HashEmbedder:
    name = "hash"

    def embed(self, texts, kind="doc"):
        out = np.zeros((len(texts), 1024), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z]+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 1024] += 1
        return out / np.clip(np.linalg.norm(out, axis=1, keepdims=True), 1e-12, None)


CAP = ["In no event shall liability exceed the fees paid in the prior twelve months.",
       "In no event shall total liability exceed the fees paid in the twelve months prior.",
       "Liability shall in no event exceed fees paid during the prior twelve months."]
UNCAPPED = ["Nothing limits liability for gross negligence, fraud or wilful misconduct.",
            "Nothing herein limits liability for fraud, gross negligence or wilful misconduct."]


def test_cluster_splits_two_wording_families_and_is_deterministic():
    v = HashEmbedder().embed(CAP + UNCAPPED)
    a, b = patterns.cluster(v, threshold=0.5), patterns.cluster(v, threshold=0.5)
    assert list(a) == list(b)
    assert len(set(a[:3])) == 1 and len(set(a[3:])) == 1 and a[0] != a[3]


def test_cluster_single_item():
    assert list(patterns.cluster(HashEmbedder().embed(CAP[:1]), threshold=0.5)) == [0]


def test_nearest_abstains_below_min_similarity():
    c = HashEmbedder().embed([CAP[0], UNCAPPED[0]])
    i, sim = patterns.nearest(HashEmbedder().embed([CAP[1]])[0], c)
    assert i == 0 and sim > 0.5
    assert patterns.nearest(HashEmbedder().embed(["Governing law is Ontario."])[0], c, min_sim=0.5) is None


def test_build_writes_patterns_members_and_match_finds_them(db):  # noqa: F811
    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','t') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id, external_id) VALUES (%s,'c1') RETURNING id", (sid,)).fetchone()[0]
    for i, t in enumerate(CAP + UNCAPPED):
        db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                   (cid, i, t, str(i), "Cap On Liability" if i < 3 else "Uncapped Liability"))
    s = patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    assert s == {"Cap On Liability": {"clauses": 3, "patterns": 1, "unassigned": 0},
                 "Uncapped Liability": {"clauses": 2, "patterns": 1, "unassigned": 0}}
    assert db.execute("SELECT count(*) FROM clause_pattern_member").fetchone()[0] == 5
    assert db.execute("SELECT count(*) FROM clause_instance WHERE embedding IS NOT NULL").fetchone()[0] == 5
    m = patterns.match(db, HashEmbedder().embed([CAP[2]])[0], version=1)
    assert m["clause_type"] == "Cap On Liability" and m["similarity"] > 0.5 and m["exemplar"] in CAP
    # A rebuild replaces the whole version and reproduces the same ids.
    before = dict(db.execute("SELECT clause_type, pattern_id FROM clause_pattern").fetchall())
    patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    assert dict(db.execute("SELECT clause_type, pattern_id FROM clause_pattern").fetchall()) == before == {"Cap On Liability": 1, "Uncapped Liability": 2}
    assert db.execute("SELECT count(*) FROM clause_pattern_member").fetchone()[0] == 5


def test_match_registers_vector_type_once_per_connection(db, monkeypatch):
    """pgvector's type lookup opens a transaction; doing it on every match broke concurrent API requests that share one
    connection (OutOfOrderTransactionNesting on a long contract sent in 4 parallel parts)."""
    from concurrent.futures import ThreadPoolExecutor
    calls = []
    real = patterns.register_vector
    monkeypatch.setattr(patterns, "register_vector", lambda c: calls.append(1) or real(c))
    vec = np.ones(1024, dtype=np.float32) / 32
    with ThreadPoolExecutor(8) as p:
        list(p.map(lambda _: patterns.match(db, vec, 1), range(40)))
    assert len(calls) == 1  # the fixture connection starts unregistered


def test_ensure_vector_waits_for_registration_to_finish(monkeypatch):
    """register_vector exposes the type before it adds the ndarray dumper; a second thread must not slip through that gap."""
    import threading
    import time
    from types import SimpleNamespace
    registered, started, state = {}, threading.Event(), {"done": False}
    conn = SimpleNamespace(adapters=SimpleNamespace(types=SimpleNamespace(get=registered.get)))

    def slow_register(c):
        registered["vector"] = object()
        started.set()
        time.sleep(0.2)
        state["done"] = True

    monkeypatch.setattr(patterns, "register_vector", slow_register)
    t = threading.Thread(target=patterns._ensure_vector, args=(conn,))
    t.start()
    assert started.wait(5)
    patterns._ensure_vector(conn)
    finished = state["done"]
    t.join()
    assert finished


def test_corpus_model_guard_only_rejects_another_qwen3_size(monkeypatch):
    monkeypatch.delenv("PATTERN_EMBED_MODEL", raising=False)
    assert patterns.corpus_compatible_model("qwen3-0.6b")
    assert patterns.corpus_compatible_model("Qwen/Qwen3-Embedding-0.6B")
    assert patterns.corpus_compatible_model("alibaba/qwen3-embedding-0.6b")
    assert not patterns.corpus_compatible_model("qwen/qwen3-embedding-4b")
    assert not patterns.corpus_compatible_model("qwen/qwen3-embedding-8b")
    assert patterns.corpus_compatible_model("hash")  # other families and undeclared names are not judged
    monkeypatch.setenv("PATTERN_EMBED_MODEL", "qwen3-4b")  # the switch after a deliberate 4B rebuild
    assert patterns.corpus_compatible_model("qwen/qwen3-embedding-4b")
    assert not patterns.corpus_compatible_model("qwen3-0.6b")


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0]


class RecordingConn:
    """Answers build()'s queries from a list of (id, text) clauses, records every write and applies the version-wide DELETEs."""

    def __init__(self, clauses):
        self.clauses, self.vectors, self.queries, self.updates, self.patterns, self.members = clauses, {}, [], [], [], []
        outer = self

        class Cur:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def executemany(self, sql, rows):
                if sql.startswith("UPDATE clause_instance"):
                    outer.updates += rows
                    outer.vectors.update({cid: v for v, _, cid in rows})
                else:
                    outer.members += rows

        self.cursor = Cur

    def execute(self, sql, params=()):
        self.queries.append((sql, params))
        if sql.startswith("DELETE FROM clause_pattern_member"):
            self.members.clear()
        if sql.startswith("DELETE FROM clause_pattern WHERE"):
            self.patterns.clear()
        if "embed_model IS DISTINCT FROM" in sql:
            return Result([(i, t) for i, t in self.clauses])
        if "AND embed_model = %s ORDER BY id" in sql:
            return Result([(i, self.vectors[i]) for i, _ in self.clauses])
        if sql.startswith("INSERT INTO clause_pattern"):
            self.patterns.append(params)
        return Result([])


def test_build_records_embed_model_on_every_clause_and_pattern(monkeypatch):
    monkeypatch.setattr(patterns, "register_vector", lambda conn: None)
    conn = RecordingConn(list(enumerate(CAP, start=1)))
    summary = patterns.build(conn, HashEmbedder(), ["Cap On Liability"], threshold=0.5, version=1, min_size=2)
    assert summary == {"Cap On Liability": {"clauses": 3, "patterns": 1, "unassigned": 0}}
    assert {m for _, m, _ in conn.updates} == {"hash"} and len(conn.updates) == 3
    assert [p[-1] for p in conn.patterns] == ["hash"]
    todo = next(p for s, p in conn.queries if "embed_model IS DISTINCT FROM" in s)
    assert todo == ("Cap On Liability", "hash")  # a vector from any other model is re-embedded, never mixed in


def test_two_consecutive_builds_give_identical_pattern_ids_members_and_centroids(monkeypatch):
    monkeypatch.setattr(patterns, "register_vector", lambda conn: None)
    clauses = [(i, t) for i, t in enumerate(UNCAPPED + CAP, start=1)]
    types = ["Uncapped Liability", "Cap On Liability"]
    by_id = {i: ("Uncapped Liability" if i <= 2 else "Cap On Liability") for i, _ in clauses}

    class TypedConn(RecordingConn):
        def execute(self, sql, params=()):
            if "embed_model IS DISTINCT FROM" in sql or "AND embed_model = %s ORDER BY id" in sql:
                self.clauses = [(i, t) for i, t in clauses if by_id[i] == params[0]]
            return super().execute(sql, params)

    conn = TypedConn(clauses)

    def snapshot():
        return ([(p[0], p[3], p[2], p[4].tolist()) for p in conn.patterns], sorted((m[1], m[0]) for m in conn.members))

    first_summary = patterns.build(conn, HashEmbedder(), types, threshold=0.5, version=1, min_size=2)
    first = snapshot()
    second_summary = patterns.build(conn, HashEmbedder(), types, threshold=0.5, version=1, min_size=2)
    assert first_summary == second_summary and first == snapshot()
    assert [(pid, ctype) for pid, ctype, _, _ in first[0]] == [(1, "Cap On Liability"), (2, "Uncapped Liability")]
    assert len(first[1]) == 5
    deletes = [s for s, _ in conn.queries if s.startswith("DELETE FROM")]
    assert {s.split()[2] for s in deletes} == {"estimate", "pattern_denominator", "clause_pattern_member", "clause_pattern"}


def test_build_refuses_the_hashed_ngram_test_embedder_before_touching_the_database():
    from pipeline.link.build_patterns_offline import HashedNgramEmbedder
    conn = RecordingConn([])
    with pytest.raises(ValueError, match="offline test tool"):
        patterns.build(conn, HashedNgramEmbedder(), ["Cap On Liability"], threshold=0.5, version=1)
    assert conn.queries == []


def test_build_refuses_an_embedder_without_a_name():
    class Nameless:
        def embed(self, texts, kind="doc"):
            raise AssertionError("must not embed")

    with pytest.raises(ValueError, match="no name"):
        patterns.build(RecordingConn([]), Nameless(), ["Cap On Liability"], threshold=0.5, version=1)


def test_hashed_ngram_embedder_still_clusters_without_a_database():
    from pipeline.link.build_patterns_offline import HashedNgramEmbedder
    labels = patterns.cluster(HashedNgramEmbedder().embed(CAP + UNCAPPED), threshold=0.6)
    assert len(set(labels[:3])) == 1 and labels[0] != labels[3]


def test_select_types_allowlists_us_kinds_and_leaves_unknown_kinds_out():
    from pipeline.ingest.load_all import QUARANTINED_SOURCES, US_SOURCES
    kinds = patterns.us_source_kinds()
    assert set(kinds) == {*US_SOURCES, "opinion_excerpt_extractor", "contract_litigation_research"}
    assert not {*QUARANTINED_SOURCES, "analogous_litigation_research", "mystery_kind"} & set(kinds)


def test_select_types_passes_both_minimums_and_the_exclusions_to_one_ranked_query():
    seen = []

    class Conn:
        def execute(self, sql, params):
            seen.append((sql, params))
            return Result([("Cap On Liability",), ("Governing Law",)])

    assert patterns.select_types(Conn(), min_disputes=3, min_contracts=5) == ["Cap On Liability", "Governing Law"]
    sql, params = seen[0]
    assert params["min_disputes"] == 3 and params["min_contracts"] == 5
    assert "Document Name" in params["metadata"]
    assert set(params["us_kinds"]) == set(patterns.us_source_kinds()) and "uk_tna" not in params["us_kinds"]
    flat = " ".join(sql.split())
    assert "ORDER BY LEAST(d.n, c.n) DESC, d.clause_type" in flat
    assert "c.contract_origin = 'full_contract' AND NOT c.is_corpus" in flat and "a.status <> 'rejected'" in flat
