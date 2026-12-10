"""Subagent B fixes: retrieval/prefilter threading, unconfirmed handling, candidate prioritization,
OpenRouter embedder/reranker wiring, the bounded IndexCache, and reranker lock separation."""
import hashlib
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from api import reference_index as ri
from api.repo import PgRepo, RemoteEmbedder
from pipeline import spend
from pipeline.link import patterns


def unit(score):
    result = np.zeros(1024, dtype=np.float32)
    result[:2] = [score, np.sqrt(1.0 - score ** 2)]
    return result


def item(case, cid):
    return {"case_key": case, "clause_id": cid, "clause_type": "X", "issue": "i", "clause_quote": "q",
            "similarity_basis": "b", "material_differences": "d", "embedding": unit(0.5).tolist(),
            "sources": [{"kind": "opinion", "url": "https://example.invalid/source"}],
            "reviewed_source_url": "https://example.invalid/source", "reviewed_record_sha256": "1" * 64,
            "reference_clause": {"clause_id": cid, "text": "q"}}


class Local:
    name = "qwen3-0.6b"

    def embed(self, texts, kind="doc"):
        return np.stack([unit(1.0) for _ in texts])


# ---- _match_vec threading and _analyze reuse ----

def test_match_vec_reuses_prefilter_family_and_requeries_other_types(monkeypatch):
    repo = PgRepo(None)
    calls = []
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "Cap On Liability", "score": 0.9})
    monkeypatch.setattr(repo, "_estimates", lambda: {})
    monkeypatch.setattr(patterns, "match", lambda *a, **k: calls.append(k) or None)
    family = {"pattern_id": 1, "clause_type": "Cap On Liability", "similarity": 0.8, "margin": None,
              "exemplar": "e", "label": "Cap"}
    enc_out = []
    # The prefilter already ran this same-type query at FLOOR_SIM: no second SQL round-trip.
    assert repo._match_vec("t", None, corroborate=False, family=family, enc_out=enc_out) is None
    assert calls == []
    assert enc_out == [{"label": "Cap On Liability", "score": 0.9}]  # handed back for the precedent search
    # A family of another type is not reusable: re-query restricted to the encoder's type.
    assert repo._match_vec("t", None, corroborate=False, family=dict(family, clause_type="Non-Compete")) is None
    assert len(calls) == 1 and calls[0].get("clause_type") == "Cap On Liability"


def _analysis_repo(monkeypatch):
    repo = PgRepo(None)
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(PgRepo, "_key_terms", staticmethod(
        lambda text: {"ok": True, "backend": "stub", "parties": [], "dates": [], "amounts": []}))
    monkeypatch.setattr(repo, "_paid_embedder", lambda: Local())
    monkeypatch.setattr(repo, "_embed", lambda emb, texts: np.ones((len(texts), 4), dtype=np.float32))
    monkeypatch.setattr(repo, "_published_analogies", lambda: [])
    return repo


def test_analyze_passes_encoder_type_on_and_runs_legal_bert_once(monkeypatch):
    repo = _analysis_repo(monkeypatch)
    typed, searches, matches = [], [], []

    def prefilter(*args, **kwargs):
        matches.append(1)
        return {"pattern_id": 1, "clause_type": "Cap On Liability", "similarity": 0.9,
                "label": "Cap", "margin": None, "exemplar": "e"}

    monkeypatch.setattr(patterns, "match", prefilter)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: typed.append(text)
                        or {"label": "Cap On Liability", "score": 0.9})
    monkeypatch.setattr(repo, "search_precedents",
                        lambda text, vec=None, clause_type=None, **kw: searches.append(clause_type)
                        or {"precedents": [], "retrieval_status": {"result": "none", "coverage": "complete", "reasons": []}})
    out = repo.analyze("1. Clause one says liability shall not exceed the fees paid.")
    assert out["flagged_count"] == 0  # no estimates: the family gate abstains, as before
    assert len(typed) == 1 and len(matches) == 1  # prefilter SQL once; Legal-BERT once inside _match_vec
    assert searches == ["Cap On Liability"]  # the unmatched clause reuses the encoder type; no second run


def test_analyze_jev_rejected_clause_gets_no_precedents(monkeypatch):
    repo = _analysis_repo(monkeypatch)
    searched = []
    monkeypatch.setattr(patterns, "match", lambda *a, **k: {"pattern_id": 1})
    monkeypatch.setattr(repo, "_corroborate", lambda text, label: {"status": "divergent", "agree": 0, "summary": "differ"})
    flag = {"matched": True, "clause_type": "Cap On Liability", "matching_method": "embedding",
            "encoder_classification": {"label": "Cap On Liability", "score": 0.9},
            "unusual_wording": True, "verification": None}
    monkeypatch.setattr(repo, "_match_vec", lambda text, v, corroborate=True, **kw: dict(flag))
    monkeypatch.setattr(repo, "search_precedents", lambda *a, **kw: searched.append(a) or
                        {"precedents": [], "retrieval_status": {"result": "none", "coverage": "complete", "reasons": []}})
    out = repo.analyze("1. Clause one says liability shall not exceed the fees paid.")
    clause = out["clauses"][0]
    assert not clause["matched"] and "Jev rejected" in clause["flag"]["message"]
    assert clause["precedents"] == []
    assert clause["retrieval_status"] == {"result": "none", "coverage": "unavailable", "reasons": ["crosscheck_rejected"]}
    assert searched == []  # reference_types are computed after the nulling: the rejected type never reaches search


# ---- search_precedents lane control ----

def test_search_precedents_skips_legacy_retrievals_under_an_assessor(monkeypatch):
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "grounded")
    repo = PgRepo(None, embedder=Local())
    repo._grounded_assessor = object()
    calls = []
    monkeypatch.setattr(repo, "_retrieve_precedents", lambda *a: calls.append("precedents") or ([], True, []))
    monkeypatch.setattr(repo, "_retrieve_reviewed_mechanisms", lambda *a: calls.append("mechanisms") or ([], True, []))
    monkeypatch.setattr(repo, "_published_analogies", lambda: [item("a", 1)])
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "X", "score": 0.9})
    monkeypatch.setattr(repo, "_retrieve_candidate", lambda *a: ([], True, []))
    result = repo.search_precedents("draft text", clause_type="X")
    assert calls == []  # the assessor discards legacy hits anyway; the retrievals must not run
    assert result["precedents"] == [] and result["retrieval_status"]["coverage"] == "complete"


def test_candidate_hits_lead_legacy_cosine_hits_up_to_limit(monkeypatch):
    from pipeline.models import embed as embed_mod

    monkeypatch.setattr(embed_mod, "Local", Local)  # _retrieve_candidate requires the local qwen3 embedder class
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "bge")
    repo = PgRepo(None, embedder=Local())
    records = [item("a", 1), item("a", 2), item("b", 3), item("c", 4)]
    for record in records:
        record.update({k: "fixture" for k in ("case_name", "court", "docket", "decision_date", "holding", "limitations")})
        record["amounts"] = []

    class CrossEncoder:
        def pair_lengths(self, query, docs):
            return [10] * len(docs)

        def logits(self, query, docs):
            return np.array([1.0 if "Issue:" in doc else 2.0 if doc == "confounder" else 0.0 for doc in docs])

    repo._reference_reranker.model = CrossEncoder()
    legacy = [repo._precedent_output(records[2], 0.75, "clause_embedding")]
    monkeypatch.setattr(repo, "_retrieve_precedents", lambda *a: (legacy, True, []))
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "X", "score": 0.9})
    vectors = np.array([[unit(s) for s in v] for v in
                        ((0.9, 0.8, 0.6, 0.8, 0.8), (0.8, 0.7, 0.8, 0.9, 0.4), (0.7, 0.8, 0.8, 0.8, 0.5),
                         (0.85, 0.75, 0.7, 0.75, 0.55))])
    monkeypatch.setattr(repo._reference_index, "get", lambda *args: ri.LoadedIndex({}, vectors))
    result = repo.search_precedents("draft text", vec=unit(1.0), clause_type="X", limit=3)
    hits = result["precedents"]
    # The reranker-vetted hits lead (a1, then c4: the second "a" clause is a duplicate case); the legacy
    # 0.75-cosine hit only fills the remainder.
    assert [(r["case_key"], r["clause_id"]) for r in hits] == [("a", 1), ("c", 4), ("b", 3)]
    assert [r["retrieval_basis"] for r in hits] == ["reviewed_reference_cross_encoder"] * 2 + ["clause_embedding"]
    assert hits[0]["reranker_evidence_gap"] == 1.0  # support 1.0 minus a difference score of 0.0

    # With limit 2, the legacy hit is dropped entirely rather than displacing a vetted hit.
    result = repo.search_precedents("draft text", vec=unit(1.0), clause_type="X", limit=2)
    assert [(r["case_key"], r["clause_id"]) for r in result["precedents"]] == [("a", 1), ("c", 4)]


# ---- OpenRouterEmbed wiring ----

def test_get_embedder_wires_openrouter_as_a_paid_remote(monkeypatch):
    from pipeline.models import embed as embed_mod

    class OpenRouterEmbed:
        name = "openrouter"

        def __init__(self, name="openrouter", *, model=None, dimensions=1024):
            self.model = model

    monkeypatch.setattr(embed_mod, "OpenRouterEmbed", OpenRouterEmbed, raising=False)
    monkeypatch.delenv("EMBED_API_URL", raising=False)
    monkeypatch.setenv("LOCAL_EMBED_MODEL", "openrouter")
    monkeypatch.setenv("OPENROUTER_EMBED_MODEL", "qwen/qwen3-embedding-4b")
    repo = PgRepo(None)
    emb = repo._get_embedder()
    assert isinstance(emb, OpenRouterEmbed) and emb.model == "qwen/qwen3-embedding-4b"
    assert repo._is_paid_remote(emb)
    repo.spend_cap_reached = lambda: True  # a hosted embedder is removed by the spend cap like RemoteEmbedder
    assert repo._paid_embedder() is None and repo._no_embedder_reason() == "spend_cap"


def test_get_embedder_prefers_gateway_and_tolerates_a_missing_openrouter_class(monkeypatch):
    from pipeline.models import embed as embed_mod

    monkeypatch.setenv("EMBED_API_URL", "https://embed.invalid/v1")
    monkeypatch.setenv("LOCAL_EMBED_MODEL", "openrouter")
    assert isinstance(PgRepo(None)._get_embedder(), RemoteEmbedder)  # EMBED_API_URL still wins
    monkeypatch.delenv("EMBED_API_URL")
    monkeypatch.delenv("OPENROUTER_EMBED_MODEL", raising=False)
    monkeypatch.setattr(embed_mod, "OpenRouterEmbed", None, raising=False)  # not installed: never crash the repo
    repo = PgRepo(None)
    assert repo._get_embedder() is None and repo._no_embedder_reason() == "no_embedder"


# ---- "openrouter" reranker policy ----

def test_openrouter_policy_builds_a_remote_reference_reranker(monkeypatch):
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "openrouter")
    monkeypatch.delenv("OPENROUTER_RERANK_MODEL", raising=False)
    repo = PgRepo(None, embedder=Local())
    ranker = repo._reference_reranker
    assert isinstance(ranker, ri.ReferenceReranker) and ranker.is_remote
    assert ranker.name == "cohere/rerank-5-fast" and ranker.max_tokens is None
    assert (ranker.device, ranker.support_key, ranker.gap_key) == ("hosted", "openrouter_support", "openrouter_gap")
    assert ranker.spend_check.__self__ is repo  # the cap gate consults the repo ledger
    monkeypatch.setenv("OPENROUTER_RERANK_MODEL", "mongodb/rerank-3")
    assert ri.ReferenceReranker("openrouter").name == "mongodb/rerank-3"


def _remote_candidates(entries):
    return [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]


def test_openrouter_reranker_scores_and_records_spend_accounting(monkeypatch):
    ranker = ri.ReferenceReranker("openrouter", spend_check=lambda: False)
    scored = []

    class Model:
        def score(self, query, docs):
            scored.append((query, list(docs)))
            return np.array([0.9 if doc.startswith("Issue") else 0.4 for doc in docs])

    ranker.model = Model()
    entries = [item("a", 1), dict(item("b", 2), issue="i2", material_differences="confounding")]
    candidates = _remote_candidates(entries)
    stages = []
    real_submit = spend.submit

    def spy(pool, name, fn, *args):
        stages.append(name)
        return real_submit(pool, name, fn, *args)

    monkeypatch.setattr(spend, "submit", spy)
    timing = {}
    assert ranker.assess("draft", candidates, None, timing) == []
    assert stages == ["reference_reranker"]  # the paid call ran under spend.submit accounting
    query, docs = scored[0]
    assert query == "draft" and len(docs) == 4  # the composite and the differences of each candidate
    assert docs[0].startswith("Issue: ") and docs[1] == "d"
    outcomes = [r[3] for r in candidates]
    assert outcomes[0]["openrouter_support"] == pytest.approx(0.9)
    assert outcomes[0]["accepted"] is True and outcomes[0]["openrouter_gap"] == pytest.approx(0.5)
    assert outcomes[1]["accepted"] is True  # a hosted relevance gap is not penalized for content
    assert timing == {"pairs": 4, "scored_pairs": 4, "device": "hosted"}


def test_openrouter_reranker_honours_cap_budget_and_failure_modes(monkeypatch):
    entries = [item("a", 1)]
    candidates = _remote_candidates(entries)

    class Model:
        def score(self, query, docs):
            pytest.fail("a gated reranker must not score")

    capped = ri.ReferenceReranker("openrouter", spend_check=lambda: True)
    capped.model = Model()
    assert capped.assess("q", candidates, None) == ["reference_reranker_spend_cap"]

    # Admission is charged by the policy: an exhausted run budget refuses before any model load.
    exhausted = SimpleNamespace(started=time.time(), _reference_clauses=2,
                                trace=SimpleNamespace(contract={"part": 2, "parts": 2}))
    over = ri.ReferenceReranker("openrouter", spend_check=lambda: pytest.fail("budget must gate first"))
    over.model = Model()
    assert over.assess("q", candidates, exhausted) == ["reference_budget_exhausted"]

    broken = ri.ReferenceReranker("openrouter", spend_check=lambda: False)
    monkeypatch.setattr(broken, "_load", lambda: (_ for _ in ()).throw(RuntimeError("OPENROUTER_API_KEY not set")))
    assert broken.assess("q", _remote_candidates(entries), None) == ["reference_reranker_unavailable"]

    class BadShape:
        def score(self, query, docs):
            return np.array([0.9, 0.4, 0.1])  # not one score per unique document (there are two)

    bad = ri.ReferenceReranker("openrouter", spend_check=lambda: False)
    bad.model = BadShape()
    assert bad.assess("q", candidates, None) == ["reference_reranker_invalid"]


# ---- IndexCache: bounded multi-slot cache, heavy I/O outside the lock ----

def test_index_cache_keeps_bounded_slots_and_verifies_bytes_outside_the_lock(tmp_path, monkeypatch):
    from pipeline.models import embed as embed_mod

    class LocalEmbed:
        name = "qwen3-0.6b"

        def embed(self, texts, kind):
            assert kind == "doc"
            return np.stack([unit(0.6) for _ in texts])

    monkeypatch.setattr(embed_mod, "Local", LocalEmbed)
    monkeypatch.setattr(ri, "model_revision", lambda: "snapshot")
    cache = ri.IndexCache()
    digests_outside_lock = []
    real_digest = hashlib.file_digest

    def spy_digest(f, algorithm):
        digests_outside_lock.append(not cache.lock.locked())
        return real_digest(f, algorithm)

    monkeypatch.setattr(hashlib, "file_digest", spy_digest)
    identities = []
    for i in range(ri.INDEX_CACHE_SLOTS + 1):
        record = item(f"case{i}", 1)
        path = tmp_path / f"index{i}.npz"
        metadata = ri.build([record], LocalEmbed(), path)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        rows, source = ri.inventory([record])
        value = cache.get(path, sha, rows, source)
        assert value.metadata == metadata
        cold_reads = len(digests_outside_lock)
        assert cache.get(path, sha, rows, source) is value  # a warm slot never touches disk
        assert len(digests_outside_lock) == cold_reads
        identities.append((path, sha, rows, source, metadata))
    assert all(digests_outside_lock)  # every SHA-256/np.load ran without holding the lock
    assert len(cache.slots) == ri.INDEX_CACHE_SLOTS  # bounded: the oldest identity was evicted
    warm = len(digests_outside_lock)
    path1, sha1, rows1, source1, _ = identities[1]
    assert cache.get(path1, sha1, rows1, source1).metadata is not None  # a surviving slot stays warm
    assert len(digests_outside_lock) == warm
    # The evicted first identity is recomputed on demand (digest again), not an error.
    path, sha, rows, source, metadata = identities[0]
    assert cache.get(path, sha, rows, source).metadata == metadata
    assert len(digests_outside_lock) == warm + 1


# ---- ReferenceReranker lock separation ----

def test_reranker_cold_load_runs_outside_the_scoring_lock(monkeypatch):
    ranker = ri.ReferenceReranker()
    observed = []

    class Model:
        def pair_lengths(self, query, docs):
            return [10] * len(docs)

        def logits(self, query, docs):
            return np.array([1.0] * len(docs))

    def slow_load():
        observed.append(ranker.lock.locked())
        time.sleep(0.05)
        return Model()

    monkeypatch.setattr(ranker, "_load", slow_load)
    timing = {}
    assert ranker.assess("q", _remote_candidates([item("a", 1)]), None, timing) == []
    assert observed == [False]  # weights loaded without holding self.lock
    assert timing["load_ms"] >= 0
    assert ranker.assess("q", _remote_candidates([item("a", 1)]), None) == []  # second call reuses the model


def test_reranker_concurrent_cold_calls_load_the_model_once(monkeypatch):
    ranker = ri.ReferenceReranker()
    loads = []

    def slow_load():
        loads.append(ranker.lock.locked())
        time.sleep(0.05)
        return object()

    monkeypatch.setattr(ranker, "_load", slow_load)
    threads = [threading.Thread(target=ranker._get_model) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert loads == [False]  # loaded once, and never while the scoring lock was held
# ---- credit-out mapping and spend accounting for the OpenRouter embedder ----

def _openrouter_post(monkeypatch, status, payload):
    import httpx

    calls = []

    def post(url, **kw):
        calls.append((url, kw))
        return httpx.Response(status, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    return calls


def test_openrouter_embed_402_falls_back_instead_of_503(monkeypatch):
    from api.repo import EmbeddingCreditOut, ModelUnavailable
    from pipeline.models import embed as embed_mod

    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-or-key")
    _openrouter_post(monkeypatch, 402, {"error": "credits"})
    with pytest.raises(EmbeddingCreditOut):  # credit-out degrades to the type-only path, never a 503
        PgRepo._embed(embed_mod.OpenRouterEmbed(), ["a text"])
    _openrouter_post(monkeypatch, 500, {"error": "boom"})
    with pytest.raises(ModelUnavailable, match="embedding service failed"):
        PgRepo._embed(embed_mod.OpenRouterEmbed(), ["a text"])


def test_openrouter_embed_routes_through_spend_http_attempt(monkeypatch):
    from pipeline.models import embed as embed_mod

    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-or-key")
    seen = []
    real = spend.http_attempt

    def spy(provider, model, send, *, stage="provider"):
        seen.append((provider, model, stage))
        return real(provider, model, send, stage=stage)

    monkeypatch.setattr(spend, "http_attempt", spy)
    _openrouter_post(monkeypatch, 200, {"data": [{"index": 0, "embedding": [1.0, 0.0]}]})
    out = embed_mod.OpenRouterEmbed().embed(["a"])
    assert out.shape == (1, 2)
    assert seen == [("openrouter", embed_mod.OPENROUTER_EMBED_MODEL_DEFAULT, "embedding")]


# ---- hosted embedder reporting (trace header, /models, /health) ----

def test_hosted_openrouter_embedder_is_reported_everywhere(monkeypatch):
    from api import repo as repo_mod

    monkeypatch.delenv("EMBED_API_URL", raising=False)
    monkeypatch.delenv("OPENROUTER_EMBED_MODEL", raising=False)
    monkeypatch.setenv("LOCAL_EMBED_MODEL", "qwen3-0.6b")
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-or-key")
    assert repo_mod.openrouter_embed_model() is None
    row = next(m for m in repo_mod._model_inventory() if m["id"] == "qwen3-embed")
    assert (row["kind"], row["name"]) == ("local", "qwen3-0.6b")

    monkeypatch.setenv("OPENROUTER_EMBED_MODEL", "qwen/qwen3-embedding-4b")
    assert repo_mod.openrouter_embed_model() == "qwen/qwen3-embedding-4b"
    row = next(m for m in repo_mod._model_inventory() if m["id"] == "qwen3-embed")
    # /models must not claim a local embedder (and a keyword fallback) for a live paid hosted one.
    assert (row["kind"], row["name"], row["status"]) == ("hosted (OpenRouter)", "qwen/qwen3-embedding-4b", "active")
    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert next(m for m in repo_mod._model_inventory() if m["id"] == "qwen3-embed")["status"] == "missing key"

    from pipeline.models import embed as embed_mod

    class OpenRouterEmbed:
        name = "openrouter"

        def __init__(self, name="openrouter", *, model=None, dimensions=1024):
            self.model = model

    monkeypatch.setattr(embed_mod, "OpenRouterEmbed", OpenRouterEmbed, raising=False)
    repo = PgRepo(None)
    repo._embedder = OpenRouterEmbed(model="qwen/qwen3-embedding-4b")
    # The trace header records the model that produced the vectors, not the backend selector.
    assert repo.trace_context()["models"]["embed"] == "qwen/qwen3-embedding-4b"
    monkeypatch.setenv("EMBED_API_URL", "https://embed.invalid/v1")
    assert repo_mod.openrouter_embed_model() is None  # the gateway client still wins


def test_health_reports_a_hosted_openrouter_embedder(monkeypatch):
    from fastapi.testclient import TestClient

    from api import main

    monkeypatch.delenv("EMBED_API_URL", raising=False)
    monkeypatch.delenv("LOCAL_EMBED_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_EMBED_MODEL", raising=False)
    assert TestClient(main.app).get("/health").json()["embeddings"] == "local or keyword fallback"
    monkeypatch.setenv("OPENROUTER_EMBED_MODEL", "qwen/qwen3-embedding-4b")
    assert TestClient(main.app).get("/health").json()["embeddings"] == "hosted (qwen/qwen3-embedding-4b)"


# ---- the same-type lane's stored vectors are reported when the legacy backfill no longer runs ----

def _assessor_repo(monkeypatch, records):
    from pipeline.models import embed as embed_mod

    monkeypatch.setattr(embed_mod, "Local", Local)
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "grounded")
    repo = PgRepo(None, embedder=Local())
    repo._grounded_assessor = SimpleNamespace(assess=lambda *a, **k: [])
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "X", "score": 0.9})
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    return repo


def _vectors(records):
    return np.array([[unit(0.9 - i * 0.02) for _ in range(5)] for i in range(len(records))])


def test_missing_reference_vectors_are_reported_under_an_assessor(monkeypatch):
    records = [item("a", 1), dict(item("b", 2), embedding=None)]
    repo = _assessor_repo(monkeypatch, records)
    monkeypatch.setattr(repo._reference_index, "get", lambda *a: ri.LoadedIndex({}, _vectors(records)))
    result = repo.search_precedents("draft text", vec=unit(1.0), clause_type="X")
    # Legacy clause-text retrieval used to backfill these (a paid embed batch) and report the shortfall.
    # An assessor policy skips it, so the candidate lane must report the limit itself instead of "complete".
    assert result["retrieval_status"]["reasons"] == ["reference_embeddings_missing"]
    assert result["retrieval_status"]["coverage"] == "partial"
    # Without a stored clause vector the row also drops out of ri.rank's same-type lane (the assessor stub
    # here accepts nothing), so no precedent can be reported for it.
    assert result["precedents"] == []

    records = [item("a", 1), item("b", 2)]
    repo = _assessor_repo(monkeypatch, records)
    monkeypatch.setattr(repo._reference_index, "get", lambda *a: ri.LoadedIndex({}, _vectors(records)))
    assert repo.search_precedents("draft text", vec=unit(1.0), clause_type="X")["retrieval_status"]["reasons"] == []
