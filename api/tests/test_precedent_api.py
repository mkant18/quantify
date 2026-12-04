import numpy as np
import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import ModelUnavailable, PgRepo
from pipeline.tests.test_core import db  # noqa: F401


class _Encoder:
    def classify(self, text, labels=None):
        return {"label": "Cap On Liability", "score": 0.95, "backend": "test"}


class _Embedder:
    def __init__(self):
        self.calls = []

    def embed(self, texts, kind="doc"):
        self.calls.append(tuple(texts))
        rows = np.zeros((len(texts), 1024), dtype=np.float32)
        rows[:, 0] = 1.0
        return rows


def _published_clause(conn):
    source_id = conn.execute(
        "INSERT INTO source (kind, ref) VALUES ('cuad','precedent-boundary') RETURNING id"
    ).fetchone()[0]
    contract_id = conn.execute(
        "INSERT INTO contract (source_id, external_id) VALUES (%s,'boundary-clause') RETURNING id",
        (source_id,),
    ).fetchone()[0]
    clause_text = "serialization probe"
    clause_id = conn.execute(
        """INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type, embedding)
           VALUES (%s, 1, %s, 'precedent-boundary', 'Cap On Liability', %s::vector) RETURNING id""",
        (contract_id, clause_text, "[1," + ",".join(["0"] * 1023) + "]"),
    ).fetchone()[0]
    dispute_id = conn.execute(
        "INSERT INTO dispute (source_id, forum, docket) VALUES (%s,'TEST','BOUNDARY-1') RETURNING id",
        (source_id,),
    ).fetchone()[0]
    conn.execute(
        """INSERT INTO analogous_litigation_evidence (dispute_id, clause_id, record, verification)
           VALUES (%s, %s, %s::jsonb, '{"disposition":"publish"}'::jsonb)""",
        (dispute_id, clause_id, '{"case_key":"boundary-case","case_name":"Boundary v. Serialization",'
         '"court":"TEST","docket":"BOUNDARY-1","decision_date":"2020-01-01",'
         '"clause_type":"Cap On Liability","similarity_basis":"boundary fixture",'
         '"material_differences":"boundary fixture","holding":"boundary fixture",'
         '"amounts":[],"sources":[],"limitations":"boundary fixture"}'),
    )
    value = conn.execute("SELECT embedding FROM clause_instance WHERE id = %s", (clause_id,)).fetchone()[0]
    assert isinstance(value, str), f"cold connection unexpectedly adapted pgvector: {type(value).__name__}"
    return clause_id, clause_text


def _cold_repo(conn):
    repo = PgRepo(conn, embedder=_Embedder())
    repo._encoder = _Encoder()
    return repo


def test_cold_score_abstention_retrieves_raw_pgvector_before_pattern_registration(db, monkeypatch):
    clause_id, clause_text = _published_clause(db)
    from api.litigation import load_published_analogies
    assert isinstance(load_published_analogies(db)[0]["embedding"], list)
    repo = _cold_repo(db)
    monkeypatch.setattr(main, "_repo", repo)

    response = TestClient(main.app).post("/score", json={"text": "serialization probe"})

    assert response.status_code == 200, response.text
    result = response.json()
    assert not result["matched"]
    (precedent,) = result["precedents"]
    assert precedent["reference_clause"] == {"clause_id": clause_id, "text": clause_text}
    assert precedent["comparison_scope"] == "reviewed_reference_clause"
    assert precedent["draft_analysis"] is False
    assert precedent["relationship"] == "analogous_different_agreement"
    raw_after_request = db.execute("SELECT embedding FROM clause_instance WHERE id = %s", (clause_id,)).fetchone()[0]
    assert isinstance(raw_after_request, str), "API pattern matching registered pgvector before abstention retrieval"
    steps = result["trace"]["clauses"][0]["steps"]
    retrieval = next(s for s in steps if s["step"] == "precedent_retrieval")
    assert isinstance(retrieval["ms"], int) and retrieval["ms"] >= 0
    assert any(s["step"] == "precedents" for s in steps)


def test_analyze_abstention_retrieval_is_timed_in_the_clause_trace(db, monkeypatch):
    clause_id, clause_text = _published_clause(db)
    repo = _cold_repo(db)
    repo._estimates = lambda: {1: {}}
    repo.spend_cap_reached = lambda: False
    repo._key_terms = lambda text: {"ok": False, "backend": "test", "parties": [], "dates": [], "amounts": []}
    monkeypatch.setattr(main, "_repo", repo)
    from pipeline.link import patterns
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)

    response = TestClient(main.app).post(
        "/analyze", json={"text": "1. Boundary. This serialization probe tests a cold API retrieval boundary."}
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["flagged_count"] == 0 and result["abstained_count"] == 1
    assert "precedents" in result["clauses"][0]["flag"], result
    (precedent,) = result["clauses"][0]["flag"]["precedents"]
    assert precedent["reference_clause"] == {"clause_id": clause_id, "text": clause_text}
    steps = result["trace"]["clauses"][0]["steps"]
    retrieval = next(s for s in steps if s["step"] == "precedent_retrieval")
    assert isinstance(retrieval["ms"], int) and retrieval["ms"] >= 0
    assert any(s["step"] == "precedents" for s in steps)


def test_retrieval_does_not_bypass_type_compatibility(db):
    _published_clause(db)
    repo = _cold_repo(db)

    assert repo.retrieve_precedents(
        "serialization probe", vec=_Embedder().embed(["x"])[0], clause_type="Uncapped Liability"
    ) == []
    repo._encoder = False
    assert repo.retrieve_precedents(
        "serialization probe", vec=_Embedder().embed(["x"])[0], clause_type=None
    ) == []


def test_score_keeps_empty_list_and_explains_skipped_lookup(db, monkeypatch):
    repo = _cold_repo(db)
    repo._published_analogies = lambda: []
    monkeypatch.setattr(main, "_repo", repo)

    response = TestClient(main.app).post("/score", json={"text": "serialization probe"})

    assert response.status_code == 200
    result = response.json()
    assert result["precedents"] == []
    steps = result["trace"]["clauses"][0]["steps"]
    assert {s["why"] for s in steps if s["step"] == "precedents"} == {"no_published_references"}
    assert next(s for s in steps if s["step"] == "precedent_retrieval")["result"] == "empty"


def test_precedent_model_failure_keeps_existing_503_behavior(db, monkeypatch):
    _published_clause(db)

    class _BrokenEmbedder:
        def embed(self, texts, kind="doc"):
            raise RuntimeError("private provider detail")

    repo = _cold_repo(db)
    repo._embedder = _BrokenEmbedder()
    monkeypatch.setattr(main, "_repo", repo)

    response = TestClient(main.app).post("/score", json={"text": "serialization probe"})

    assert response.status_code == 503
    assert "no type was guessed" in response.json()["detail"]
    assert "private provider detail" not in response.text


def test_score_reuses_query_embedding_after_pattern_abstention(db, monkeypatch):
    _published_clause(db)
    repo = _cold_repo(db)
    repo._estimates = lambda: {1: {}}
    repo.spend_cap_reached = lambda: False
    from pipeline.link import patterns
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "_repo", repo)

    response = TestClient(main.app).post("/score", json={"text": "serialization probe"})

    assert response.status_code == 200, response.text
    assert len(repo._embedder.calls) == 1
    run_steps = response.json()["trace"]["run_steps"]
    assert [s["step"] for s in run_steps].count("embed_batch") == 1
    assert any(s["step"] == "embed_cache" and s["status"] == "hit" for s in run_steps)


def test_score_does_not_retry_query_embedding_after_402(db, monkeypatch):
    _published_clause(db)

    class _CreditOutEmbedder:
        def __init__(self):
            self.calls = 0

        def embed(self, texts, kind="doc"):
            self.calls += 1
            import httpx
            request = httpx.Request("POST", "https://gateway.invalid/embeddings")
            raise httpx.HTTPStatusError("402", request=request, response=httpx.Response(402, request=request))

    repo = _cold_repo(db)
    embedder = _CreditOutEmbedder()
    repo._embedder = embedder
    repo._estimates = lambda: {1: {}}
    repo.spend_cap_reached = lambda: False
    monkeypatch.setattr(main, "_repo", repo)

    response = TestClient(main.app).post("/score", json={"text": "serialization probe"})

    assert response.status_code == 200, response.text
    assert embedder.calls == 1
    assert response.json()["precedents"] == []
    steps = response.json()["trace"]["clauses"][0]["steps"]
    assert any(s["step"] == "precedents" and s.get("why") == "credit_out_402" for s in steps)


def test_invalid_query_and_reference_vectors_are_model_unavailable(db):
    _published_clause(db)
    repo = _cold_repo(db)
    with pytest.raises(ModelUnavailable, match="embedding service returned an invalid query vector"):
        repo.retrieve_precedents("serialization probe", vec=np.full(1024, np.nan), clause_type="Cap On Liability")
    repo._published_analogies = lambda: [{
        "embedding": "[1,0,0,not-a-number]", "clause_type": "Cap On Liability",
        "case_key": "bad", "text": "reference", "reference_clause": {"clause_id": 1, "text": "reference"},
    }]
    with pytest.raises(ModelUnavailable, match="stored precedent embedding is invalid"):
        repo.retrieve_precedents("serialization probe", vec=_Embedder().embed(["x"])[0], clause_type="Cap On Liability")
