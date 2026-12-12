from types import SimpleNamespace

import numpy as np
import pytest

from api import reference_index as ri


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


def test_reference_rank_keeps_alternatives_and_unknown_differences():
    a, b, c = item("a", 1), item("a", 2), item("b", 3)
    rows, identity = ri.inventory([c, b, a, dict(c, reviewed_source_url=None)])
    assert len(rows) == 3
    assert identity == ri.inventory([a, b, c])[1]
    assert identity != ri.inventory([a, dict(b, material_differences="d2"), c])[1]
    vectors = np.array([[unit(s) for s in values] for values in
                        ((0.9, 0.8, 0.6, 0.8, 0.8), (0.8, 0.7, 0.8, 0.9, 0.4), (0.7, 0.8, 0.8, 0.8, 0.5))])
    ranked, _ = ri.rank(rows, ri.LoadedIndex({}, vectors), unit(1.0), "X")
    assert [key for _, key, _, evidence in ranked if evidence["accepted"]] == [("a", 2), ("b", 3)]
    assert [e["typed_rank"] for _, _, _, e in ranked] == [1, 2, 3]
    with pytest.raises(ValueError, match="reference_vectors_invalid"):
        ri.rank(rows, ri.LoadedIndex({}, vectors), np.zeros(1024))


@pytest.mark.legacy_local
def test_reranker_uses_independent_evidence_and_abstains_on_truncation(monkeypatch):
    class Model:
        def pair_lengths(self, query, docs):
            return [513 if doc == "long" else 10 for doc in docs]

        def logits(self, query, docs):
            return np.array([0.6 if "Reviewed similarity basis" in doc else
                             (0.7 if doc == "confounder" else -1.0) for doc in docs])

    ranker = ri.ReferenceReranker()
    ranker.model = Model()
    entries = [item("a", 1), item("b", 2), item("c", 3)]
    entries[1]["material_differences"] = "confounder"
    entries[2]["material_differences"] = "long"
    candidates = [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]
    assert ranker.assess("0", candidates, None) == ["reference_reranker_truncated"]
    outcomes = [r[3] for r in candidates]
    assert [r["accepted"] for r in outcomes] == [True, False, False]
    assert outcomes[-1]["bge_gap"] is None and outcomes[-1]["difference_tokens_capped"] == 513
    assert outcomes[0]["bge_support"] == outcomes[1]["bge_support"]


def test_browser_parts_share_bounded_work():
    for limit in (ri.MAX_CLAUSES, ri.RERANKER_MAX_CLAUSES):
        seen = 0
        for part in range(1, 10):
            run = SimpleNamespace(trace=SimpleNamespace(contract={"part": part, "parts": 9}))
            seen += sum(ri.admit_clause(run, limit) for _ in range(40))
        assert seen == limit


@pytest.mark.legacy_local
def test_qwen_pair_keeps_comparisons_thresholds_and_actual_token_guard():
    class Model:
        device, dtype = "cpu", "float32"

        def pair_inputs(self, query, docs):
            for doc in docs:
                prefix = [2] if "Reviewed similarity basis" in doc else [3] if doc == "equal" else [4]
                yield prefix * (1025 if doc == "long" else 1024)

        def pair_logits(self, pairs):
            assert len(pairs) <= 2 and all(len(seq) == 1024 for seq in pairs)
            return np.array([0.0 if seq[0] in (2, 3) else -0.1 for seq in pairs])

    ranker = ri.ReferenceReranker("qwen_pair")
    ranker.model = Model()
    entries = [dict(item("a", 1), material_differences="short"),
               dict(item("b", 2), material_differences="equal"),
               dict(item("c", 3), material_differences="long")]
    candidates = [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]
    timing = {}
    assert ranker.assess("0", candidates, None, timing) == ["reference_reranker_truncated"]
    outcomes = [r[3] for r in candidates]
    assert [r["accepted"] for r in outcomes] == [True, False, False]
    assert outcomes[0]["qwen_support"] == 0 and outcomes[0]["qwen_gap"] == pytest.approx(0.1)
    assert outcomes[1]["qwen_gap"] == 0
    assert outcomes[2]["qwen_gap"] is None and outcomes[2]["difference_tokens"] == 1025
    assert timing == {"pairs": 4, "scored_pairs": 3, "longest_pair_tokens": 1025, "oversize_pairs": 1,
                      "device": "cpu", "dtype": "float32"}



@pytest.mark.legacy_local
def test_qwen_joint_uses_one_exact_card_prompt_per_document_and_raw_margin():
    from pipeline.models import qwen_reranker_config as qc
    from pipeline.models.rerank import QwenReranker

    class Tokenizer:
        def __init__(self):
            self.bodies = []

        def __call__(self, bodies, *, add_special_tokens, padding, truncation, return_attention_mask):
            assert len(bodies) <= 2
            assert not any((add_special_tokens, padding, truncation, return_attention_mask))
            start = len(self.bodies)
            self.bodies.extend(bodies)
            return {"input_ids": [[index] * (1020 if index < 3 else 1021)
                                  for index in range(start, start + len(bodies))]}

    tokenizer = Tokenizer()
    model = QwenReranker.__new__(QwenReranker)
    model.tok, model.pre, model.suf, model.batch = tokenizer, [8, 9], [10, 11], 2
    model.device, model.dtype = "cpu", "float32"
    margins, seen = [1e-9, 0.0, -1e-9], []

    def logits(pairs):
        assert len(pairs) <= 2
        assert all(len(ids) == 1024 and ids[:2] == [8, 9] and ids[-2:] == [10, 11] for ids in pairs)
        seen.extend(ids[2] for ids in pairs)
        return np.array([margins[ids[2]] for ids in pairs])

    model.pair_logits = logits
    ranker = ri.ReferenceReranker("qwen_joint")
    ranker.model = model
    original = dict(item("a", 1), issue=" Scope?  ", clause_quote="Exact text\nwith {braces}",
                    reference_clause={"clause_id": 1, "text": "Exact text\nwith {braces}"},
                    similarity_basis=" Similarity. ", material_differences=" Difference. ")
    entries = [original,
               dict(original, case_key="a2"),
               dict(original, case_key="b", material_differences="zero"),
               dict(original, case_key="c", material_differences="negative"),
               dict(original, case_key="d", material_differences="oversized")]
    candidates = [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]
    timing = {}
    assert ranker.assess("Only the draft\nwith a line break.", candidates, None, timing) == [
        "reference_reranker_truncated",
    ]

    assert qc.PREFIX + tokenizer.bodies[0] + qc.SUFFIX == (
        '<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. '
        'Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n'
        '<Instruct>: Decide whether the draft provides affirmative evidence that the reviewed case issue applies by analogy. '
        'Compare the object, actor, trigger, operative effect and exceptions where stated. '
        'Treat unstated draft facts as unknown. '
        'The similarity and differences describe the stored reference clause compared with the case. '
        'Answer yes only when the draft itself supports the material connection. '
        'Answer no for topic overlap alone, a material conflict, or insufficient evidence.\n\n'
        '<Query>: Only the draft\nwith a line break.\n\n'
        '<Document>: Reviewed case issue:  Scope?  \n'
        'Stored reference clause: Exact text\nwith {braces}\n'
        'Reviewed similarity of stored reference clause to case:  Similarity. \n'
        'Reviewed material differences between stored reference clause and case:  Difference. '
        '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
    )
    assert len(set(tokenizer.bodies)) == len(tokenizer.bodies) == 4
    assert seen == [0, 1, 2]
    outcomes = [r[3] for r in candidates]
    assert [r["accepted"] for r in outcomes] == [True, True, False, False, False]
    assert [r["qwen_joint_margin"] for r in outcomes] == [1e-9, 1e-9, 0.0, -1e-9, None]
    assert [r["joint_prompt_tokens"] for r in outcomes] == [1024, 1024, 1024, 1024, 1025]
    assert all(set(r) == {"accepted", "qwen_joint_margin", "joint_prompt_tokens"} for r in outcomes)
    assert timing == {"pairs": 4, "scored_pairs": 3, "longest_pair_tokens": 1025, "oversize_pairs": 1,
                      "device": "cpu", "dtype": "float32"}


def test_index_round_trip_checks_bytes_source_and_order(tmp_path, monkeypatch):
    from pipeline.models import embed
    class Local:
        name = "qwen3-0.6b"
        def embed(self, texts, kind):
            assert kind == "doc"
            return np.stack([unit(0.6) for _ in texts])
    monkeypatch.setattr(embed, "Local", Local)
    monkeypatch.setattr(ri, "model_revision", lambda: "snapshot")
    path = tmp_path / "index.npz"
    a, b = item("a", 1), item("b", 1)
    metadata = ri.build([b, a], Local(), path)
    import hashlib
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    rows, source = ri.inventory([a, b])
    cache = ri.IndexCache()
    assert cache.get(path, sha, rows, source).metadata == metadata
    with pytest.raises(ValueError, match="digest_mismatch"):
        cache.get(path, "0" * 64, rows, source)
    with pytest.raises(ValueError, match="identity_mismatch"):
        cache.get(path, sha, rows, "stale")
    with pytest.raises(FileExistsError):
        ri.build([a, b], Local(), path)


def test_score_short_segments_skip_match_and_search_up_to_six_word_boundary(monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import MemoryRepo

    repo = MemoryRepo()
    calls = []
    monkeypatch.setattr(repo, "match", lambda text: calls.append(("match", text)))
    monkeypatch.setattr(repo, "search_precedents", lambda text, **kw: calls.append(("search", text)) or {
        "precedents": [], "retrieval_status": {"result": "none", "coverage": "complete", "reasons": []},
    })
    monkeypatch.setattr(main, "_repo", repo)
    with TestClient(main.app) as client:
        for text in ("1.", "0 1 2 3 4"):
            response = client.post("/score", json={"text": text})
            assert response.status_code == 200
            result = response.json()
            assert result["retrieval_status"] == {"result": "none", "coverage": "not_checked", "reasons": ["too_short"]}
            assert result["trace"]["clauses"][0]["outcome"]["abstain_reason"] == "too_short"
            assert result["spend"]["attempts"] == 0
            assert not calls
        text = "0 1 2 3 4 5"
        result = client.post("/score", json={"text": text}).json()
        assert result["retrieval_status"]["coverage"] == "complete"
        assert calls == [("match", text), ("search", text)]


# ---- hosted-API-only runtime (Decision 48): policy, hosted precedent reranking, lock-free index cache ----
def _fixture_records(n=3, cases=("a", "a", "b"), embed_score=0.9):
    records = [item(cases[i % len(cases)] if n <= len(cases) else f"case{i}", i) for i in range(n)]
    for i, record in enumerate(records):
        record.update({k: "fixture" for k in ("case_name", "court", "docket", "decision_date", "holding", "limitations")})
        record.update(amounts=[], text=f"reference clause {i}", embedding=unit(embed_score).tolist())
    return records


class FakeReranker:
    model = "fake/rerank"

    def __init__(self, scores=None, error=None):
        self.scores, self.error, self.calls = scores, error, []

    def score_with_meta(self, query, docs):
        self.calls.append((query, list(docs)))
        if self.error:
            raise self.error
        values = np.array(self.scores[:len(docs)] if self.scores else [0.1 * (i + 1) for i in range(len(docs))], dtype=np.float32)
        top = np.sort(values)[::-1]
        return {"scores": values, "margin": float(top[0] - top[1]) if len(top) > 1 else None}


class FakeEmbedder:
    def embed(self, texts, kind="doc"):
        return np.stack([unit(1.0) for _ in texts])


def test_default_policy_follows_key_and_retired_policies_fail_closed(monkeypatch):
    from api.repo import PgRepo

    monkeypatch.delenv("QUANTIFY_RETRIEVAL_POLICY", raising=False)
    assert PgRepo(None)._reference_policy == "disabled"  # no key, no reranker: nothing hosted to call
    assert PgRepo(None, reranker=FakeReranker())._reference_policy == "openrouter"
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    assert PgRepo(None)._reference_policy == "openrouter"
    for value, expected in (("frozen", "disabled"), ("disabled", "disabled"), ("openrouter", "openrouter")):
        monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", value)
        assert PgRepo(None)._reference_policy == expected  # explicit env wins over the key-derived default
    for retired in ("simple", "bge", "qwen_pair", "qwen_joint", "grounded", "span_relation", "grounded_constrained"):
        monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", retired)
        with pytest.raises(ValueError, match="Hosted-API-only runtime .*Decision 48.*Local-Only Edition"):
            PgRepo(None)
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "nonsense")
    with pytest.raises(ValueError, match="Unknown reference retrieval policy"):
        PgRepo(None)


def test_disabled_policy_keeps_deterministic_cosine_retrieval_one_hit_per_case(monkeypatch):
    from api.repo import PgRepo

    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "disabled")
    reranker = FakeReranker()
    repo = PgRepo(None, embedder=FakeEmbedder(), reranker=reranker)
    monkeypatch.setattr(repo, "_published_analogies", lambda: _fixture_records())
    out = repo.search_precedents("0 1 2 3 4 5 6", vec=unit(1.0), clause_type="X")
    assert {r["case_key"] for r in out["precedents"]} == {"a", "b"}
    assert all(r["retrieval_basis"] == "clause_embedding" for r in out["precedents"])
    assert out["retrieval_status"] == {"result": "found", "coverage": "complete", "reasons": []}
    assert reranker.calls == []  # disabled never calls the hosted reranker


def test_openrouter_policy_reranks_instead_of_running_legacy_retrieval(monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    from pipeline.link import patterns

    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "openrouter")
    reranker = FakeReranker(scores=[0.2, 0.9, 0.5])
    repo = PgRepo(None, embedder=FakeEmbedder(), reranker=reranker)
    monkeypatch.setattr(repo, "_published_analogies", lambda: _fixture_records())

    def forbidden(*args, **kwargs):
        raise AssertionError("legacy duplicate retrieval ran next to hosted reranking")

    monkeypatch.setattr(repo, "_retrieve_precedents", forbidden)
    monkeypatch.setattr(repo, "_retrieve_reviewed_mechanisms", forbidden)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "X", "score": 0.9, "backend": "stub"})
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(repo, "_key_terms", lambda text: {"ok": False, "backend": "stub", "parties": [], "dates": [], "amounts": []})
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: False)
    monkeypatch.setattr(repo, "trace_context", lambda: {})
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "_repo", repo)
    text = "0 1 2 3 4 5 6"
    with TestClient(main.app) as client:
        for route in ("/score", "/analyze"):
            response = client.post(route, json={"text": text})
            assert response.status_code == 200
            result = response.json()
            result = result if route == "/score" else result["clauses"][0]
            hits = result["precedents"]
            assert [(h["case_key"], h["clause_id"]) for h in hits] == [("a", 1), ("b", 2)]  # best per case, score descending
            assert [h["reranker_score"] for h in hits] == [0.9, 0.5]
            assert hits[0]["reranker_margin"] == pytest.approx(0.4) and hits[0]["retrieval_basis"] == "openrouter_rerank"
            assert result["retrieval_status"] == {"result": "found", "coverage": "complete", "reasons": []}
    assert all(query == text and len(docs) == 3 for query, docs in reranker.calls)


@pytest.mark.parametrize(("setup", "reason"), [
    ("missing_key", "missing_key"),
    ("spend_cap", "spend_cap"),
    ("credit_out", "credit_out_402"),
    ("provider_404", "model_unavailable_404"),
    ("crash", "rerank_failed"),
])
def test_openrouter_rerank_unavailable_falls_back_with_explicit_reason(monkeypatch, setup, reason):
    from api.repo import PgRepo
    from pipeline.models.embed import ProviderRequestError

    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "openrouter")
    error = {"credit_out": ProviderRequestError("credit_out_402", 402, "no credit"),
             "provider_404": ProviderRequestError("model_unavailable_404", 404, "gone"),
             "crash": RuntimeError("sk-or-secret exploded")}.get(setup)
    reranker = None if setup == "missing_key" else FakeReranker(error=error)
    repo = PgRepo(None, embedder=FakeEmbedder(), reranker=reranker)
    monkeypatch.setattr(repo, "_published_analogies", lambda: _fixture_records())
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: setup == "spend_cap")
    out = repo.search_precedents("0 1 2 3 4 5 6", vec=unit(1.0), clause_type="X")
    status = out["retrieval_status"]
    assert reason in status["reasons"] and status["coverage"] == "partial"  # cosine fallback still searched
    assert {r["case_key"] for r in out["precedents"]} == {"a", "b"}
    assert all(r["retrieval_basis"] == "clause_embedding" and "reranker_score" not in r for r in out["precedents"])
    assert "sk-or-secret" not in str(out)


def test_openrouter_rerank_prefilters_large_candidate_sets_by_cosine(monkeypatch):
    from api.repo import PgRepo, _RERANK_MAX_CANDIDATES

    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "openrouter")
    reranker = FakeReranker()
    repo = PgRepo(None, embedder=FakeEmbedder(), reranker=reranker)
    records = _fixture_records(_RERANK_MAX_CANDIDATES + 5)
    for i, record in enumerate(records):  # the last five are the nearest to the query
        record["embedding"] = unit(0.5 + i * 0.01).tolist()
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: False)
    out = repo.search_precedents("0 1 2 3 4 5 6", vec=unit(1.0), clause_type="X")
    (_, docs), = reranker.calls
    assert len(docs) == _RERANK_MAX_CANDIDATES
    assert "reference clause 24" in docs and "reference clause 0" not in docs
    assert out["retrieval_status"]["coverage"] == "complete" and len(out["precedents"]) == 3
    # no vectors and too many candidates: never an arbitrary slice
    reranker.calls.clear()
    out = repo.search_precedents("0 1 2 3 4 5 6", vec=None, clause_type="X")
    assert "candidate_prefilter_unavailable" in out["retrieval_status"]["reasons"] or reranker.calls


def test_embed_maps_openrouter_provider_errors_without_leaking_keys():
    from api import repo as R
    from pipeline.models.embed import ProviderRequestError

    class Emb:
        def __init__(self, error):
            self.error = error

        def embed(self, texts):
            raise self.error

    with pytest.raises(R.EmbeddingCreditOut):
        R.PgRepo._embed(Emb(ProviderRequestError("credit_out_402", 402, "out of credit")), ["a"])
    with pytest.raises(R.ModelUnavailable, match="embedding service failed: rate_limit_429") as exc:
        R.PgRepo._embed(Emb(ProviderRequestError("rate_limit_429", 429, "sk-or-secret too fast")), ["a"])
    assert "sk-or-secret" not in str(exc.value)
    assert not issubclass(R.EmbeddingCreditOut, R.ModelUnavailable)


def test_get_embedder_never_falls_back_to_local_weights(monkeypatch):
    from api import repo as R
    from pipeline.models import embed

    monkeypatch.setattr(embed, "get_embedder", lambda *a, **k: (_ for _ in ()).throw(AssertionError("local weights loaded")))
    assert R.PgRepo(None)._get_embedder() is None
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    # Decision 51: the key alone selects no embedder (OpenRouter has no 0.6B and its default 4B is a different
    # vector space than the stored 0.6B vectors), so a keyed repo takes the labelled type-only path.
    assert R.PgRepo(None)._get_embedder() is None
    # OpenRouter embeddings are an explicit opt-in. Until the corpus is rebuilt with that model, the guard refuses it.
    monkeypatch.setenv("OPENROUTER_EMBED_MODEL", "qwen/qwen3-embedding-4b")
    refused = R.PgRepo(None)
    assert refused._get_embedder() is None and refused._embedder_reason == "embed_model_mismatch"
    monkeypatch.setenv("PATTERN_EMBED_MODEL", "qwen3-4b")
    assert isinstance(R.PgRepo(None)._get_embedder(), embed.OpenRouterEmbed)
    assert R._is_hosted_embedder(R.PgRepo(None)._get_embedder())  # the monthly spend cap applies to it
    monkeypatch.delenv("PATTERN_EMBED_MODEL")  # back to the 0.6B corpus: the hosted 0.6B worker is compatible
    monkeypatch.delenv("OPENROUTER_EMBED_MODEL")
    monkeypatch.setenv("EMBED_API_URL", "https://example.invalid/v1")
    assert isinstance(R.PgRepo(None)._get_embedder(), R.RemoteEmbedder)  # an explicit hosted service still wins
    assert R.PgRepo(None, embedder=False)._get_embedder() is None  # `False` pins "no embedder" (spend tests)


def test_repo_module_imports_no_local_ml_stacks():
    import subprocess
    import sys

    code = ("import sys, api.repo, api.main; bad = [m for m in ('torch', 'transformers', 'sentence_transformers') if m in sys.modules];"
            "print(bad); sys.exit(1 if bad else 0)")
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=str(__import__("pathlib").Path(__file__).parents[2]))
    assert done.returncode == 0, done.stdout + done.stderr


def test_index_cache_hits_and_loads_do_not_block_each_other(tmp_path, monkeypatch):
    """The lock guards only the hit check and the final swap: a slow cold load must not stall concurrent cached reads."""
    import threading

    cache = ri.IndexCache()
    cached = ri.LoadedIndex({"id": "cached"}, np.zeros((1, 1, 1024), dtype=np.float32))
    cache.slots[("cached.npz", "a" * 64, "source")] = cached
    slow = tmp_path / "slow.npz"
    slow.write_bytes(b"not read: digest is intercepted")
    started, release, outcome = threading.Event(), threading.Event(), {}

    def slow_digest(handle, algorithm):
        started.set()
        assert release.wait(10), "test never released the slow load"
        return SimpleNamespace(hexdigest=lambda: "f" * 64)

    monkeypatch.setattr(ri.hashlib, "file_digest", slow_digest)

    def slow_load():
        try:
            cache.get(str(slow), "b" * 64, [], "other-source")
        except ValueError as exc:
            outcome["error"] = str(exc)

    loader = threading.Thread(target=slow_load, daemon=True)
    loader.start()
    assert started.wait(10), "slow load never started"
    try:
        assert cache.lock.acquire(timeout=1), "IndexCache.get is holding its lock during file I/O"
        cache.lock.release()
        hit = {}
        reader = threading.Thread(target=lambda: hit.update(value=cache.get("cached.npz", "a" * 64, [], "source")), daemon=True)
        reader.start()
        reader.join(5)
        assert not reader.is_alive() and hit["value"] is cached  # served while the other identity is still loading
    finally:
        release.set()
        loader.join(10)
    assert outcome["error"] == "reference_index_digest_mismatch"
    assert list(cache.slots) == [("cached.npz", "a" * 64, "source")]  # a failed load never evicts or replaces the resident index
