"""Wording-family patterns: clustering, centroid match with abstain, DB build, estimate rows. Uses a hashing embedder (no weights)."""
import hashlib
import re

import numpy as np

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
    # Rebuilding one type leaves the other type's pattern in place and gives the rebuilt one a fresh id.
    before = dict(db.execute("SELECT clause_type, pattern_id FROM clause_pattern").fetchall())
    patterns.build(db, HashEmbedder(), ["Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    after = dict(db.execute("SELECT clause_type, pattern_id FROM clause_pattern").fetchall())
    assert after["Cap On Liability"] == before["Cap On Liability"] and len(after) == 2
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
