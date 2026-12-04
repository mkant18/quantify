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
    seen = 0
    for part in range(1, 10):
        run = SimpleNamespace(trace=SimpleNamespace(contract={"part": part, "parts": 9}))
        seen += sum(ri.admit_clause(run) for _ in range(40))
    assert seen == ri.MAX_CLAUSES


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


@pytest.mark.parametrize("policy", ["simple", "bge"])
def test_real_routes_return_multiple_reviewed_candidates_even_after_family_abstains(monkeypatch, policy):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    from pipeline.models import embed
    from pipeline.link import patterns

    class Local:
        name = "qwen3-0.6b"
        def embed(self, texts, kind="doc"):
            return np.stack([unit(1.0) for _ in texts])

    monkeypatch.setattr(embed, "Local", Local)
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", policy)
    repo = PgRepo(None, embedder=Local())
    records = [item("a", 1), item("a", 2), item("b", 3)]
    records[0]["material_differences"] = "confounder"
    if policy == "bge":
        class CrossEncoder:
            def pair_lengths(self, query, docs):
                return [10] * len(docs)

            def logits(self, query, docs):
                return np.array([1.0 if "Issue:" in doc else 2.0 if doc == "confounder" else 0.0 for doc in docs])
        repo._reference_reranker.model = CrossEncoder()
    for record in records:
        record.update({k: "fixture" for k in ("case_name", "court", "docket", "decision_date", "holding", "limitations")})
        record["amounts"] = []
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "Y", "score": 0.9})
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: True)
    monkeypatch.setattr(repo, "trace_context", lambda: {})
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    vectors = np.array([[unit(s) for s in v] for v in
                        ((0.9, 0.8, 0.6, 0.8, 0.8), (0.8, 0.7, 0.8, 0.9, 0.4), (0.7, 0.8, 0.8, 0.8, 0.5))])
    monkeypatch.setattr(repo._reference_index, "get", lambda *args: ri.LoadedIndex({}, vectors))
    monkeypatch.setattr(main, "_repo", repo)
    with TestClient(main.app) as client:
        for route in ("/score", "/analyze"):
            response = client.post(route, json={"text": "0 1 2 3 4 5 6"})
            assert response.status_code == 200
            body = response.json()
            result = body if route == "/score" else body["clauses"][0]
            assert not result["matched"]
            assert {(r["case_key"], r["clause_id"]) for r in result["precedents"]} == {("a", 2), ("b", 3)}
            assert result["retrieval_status"] == {"result": "found", "coverage": "complete", "reasons": []}
            steps = body["trace"]["clauses"][0]["steps"]
            assert sum(s["step"] == "retrieval_status" for s in steps) == 1
