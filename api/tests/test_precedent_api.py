import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import ModelUnavailable, PgRepo
from pipeline.tests.test_core import db  # noqa: F401


SCORE_DRAFT = "This serialization probe exercises the retrieval boundary."


class _Encoder:
    def __init__(self, label="Cap On Liability"):
        self.label = label

    def classify(self, text, labels=None):
        return {"label": self.label, "score": 0.95, "backend": "test"}


class _Embedder:
    def __init__(self):
        self.calls = []

    def embed(self, texts, kind="doc"):
        self.calls.append(tuple(texts))
        rows = np.zeros((len(texts), 1024), dtype=np.float32)
        rows[:, 0] = 1.0
        return rows


class _LocalMechanismEmbedder(_Embedder):
    def __init__(self, scores):
        super().__init__()
        self.name = "qwen3-0.6b"
        self.scores = scores
        self.query_texts = {"serialization probe"}

    def embed(self, texts, kind="doc"):
        self.calls.append(tuple(texts))
        rows = np.zeros((len(texts), 1024), dtype=np.float32)
        for index, text in enumerate(texts):
            if text.strip().lower() in self.query_texts:
                rows[index, 1] = 1.0
                continue
            issue = next(key for key in self.scores if key in text.lower())
            score = self.scores[issue]
            rows[index, 0] = np.sqrt(1 - score * score)
            rows[index, 1] = score
        return rows


def _published_clause(conn, *, case_key="boundary-case", clause_type="Cap On Liability", issue="boundary issue", basis="boundary fixture"):
    source_id = conn.execute(
        "INSERT INTO source (kind, ref) VALUES ('cuad',%s) RETURNING id",
        (f"precedent-boundary:{case_key}",),
    ).fetchone()[0]
    contract_id = conn.execute(
        "INSERT INTO contract (source_id, external_id) VALUES (%s,%s) RETURNING id",
        (source_id, f"boundary-clause:{case_key}"),
    ).fetchone()[0]
    clause_text = "serialization probe"
    clause_id = conn.execute(
        """INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type, embedding)
           VALUES (%s, 1, %s, 'precedent-boundary', %s, %s::vector) RETURNING id""",
        (contract_id, clause_text, clause_type, "[1," + ",".join(["0"] * 1023) + "]"),
    ).fetchone()[0]
    dispute_id = conn.execute(
        "INSERT INTO dispute (source_id, forum, docket) VALUES (%s,'TEST',%s) RETURNING id",
        (source_id, f"BOUNDARY-{case_key}"),
    ).fetchone()[0]
    record = {
        "case_key": case_key,
        "case_name": f"{case_key} v. Serialization",
        "court": "TEST",
        "docket": f"BOUNDARY-{case_key}",
        "decision_date": "2020-01-01",
        "clause_type": clause_type,
        "issue": issue,
        "clause_quote": clause_text,
        "similarity_basis": basis,
        "material_differences": "boundary fixture",
        "holding": "boundary fixture",
        "amounts": [],
        "sources": [],
        "limitations": "boundary fixture",
    }
    conn.execute(
        """INSERT INTO analogous_litigation_evidence (dispute_id, clause_id, record, verification)
           VALUES (%s, %s, %s::jsonb, '{"disposition":"publish"}'::jsonb)""",
        (dispute_id, clause_id, json.dumps(record)),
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

    response = TestClient(main.app).post("/score", json={"text": SCORE_DRAFT})

    assert response.status_code == 200, response.text
    result = response.json()
    assert not result["matched"]
    (precedent,) = result["precedents"]
    assert precedent["reference_clause"] == {"clause_id": clause_id, "text": clause_text}
    assert precedent["retrieval_basis"] == "clause_embedding"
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

    response = TestClient(main.app).post("/score", json={"text": SCORE_DRAFT})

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

    response = TestClient(main.app).post("/score", json={"text": SCORE_DRAFT})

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

    response = TestClient(main.app).post("/score", json={"text": SCORE_DRAFT})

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

    response = TestClient(main.app).post("/score", json={"text": SCORE_DRAFT})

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


def _local_mechanism_repo(db, monkeypatch, scores):
    import pipeline.models.embed as embed_models
    monkeypatch.setattr(embed_models, "Local", _LocalMechanismEmbedder)
    embedder = _LocalMechanismEmbedder(scores)
    repo = PgRepo(db, embedder=embedder)
    repo._encoder = _Encoder()
    return repo, embedder


def _published_license_fixture(db, case_key="target-case"):
    root = Path(__file__).resolve().parents[2]
    cases = json.loads((root / 'docs/research/litigation-2026-12-03/analogous/curated-cases.json').read_text(encoding='utf-8'))
    reviewed = next(case for case in cases if case['case_key'] == 'ppg-guardian-patent-license-statutory-merger')
    queries = json.loads((root / 'eval/new_queries.json').read_text(encoding='utf-8'))['queries']
    query = next(row['text'] for row in queries if row['id'] == 'nw_004')
    link = next(link for link in reviewed['links'] if link['clause_id'] == 59913)
    clause = _published_clause(db, case_key=case_key, issue=reviewed['issue'],
                               clause_type='Anti-Assignment', basis=link['similarity_basis'])
    return query, clause


def test_reviewed_mechanism_fallback_returns_one_scoped_case_with_global_margin(db, monkeypatch):
    query, (clause_id, clause_text) = _published_license_fixture(db)
    _published_clause(
        db, case_key="runner-case", issue="runner issue", clause_type="Uncapped Liability"
    )
    repo, embedder = _local_mechanism_repo(db, monkeypatch, {"surviving corporation": 0.65, "runner issue": 0.60})
    repo._encoder = _Encoder('Anti-Assignment')
    repo._estimates = lambda: {1: {}}
    repo.spend_cap_reached = lambda: False
    from pipeline.link import patterns
    embedder.query_texts.add(patterns.normalise(query).lower())
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "_repo", repo)

    response = TestClient(main.app).post("/score", json={"text": query})

    assert response.status_code == 200, response.text
    result = response.json()
    (precedent,) = result["precedents"]

    assert precedent["case_key"] == "target-case"
    assert precedent["clause_id"] == clause_id
    assert precedent["similarity"] == 0.65
    assert precedent["retrieval_basis"] == "reviewed_mechanism_embedding"
    assert precedent["retrieval_margin"] == 0.05
    assert precedent["clause_similarity"] == 0.0
    assert precedent["relationship"] == "analogous_different_agreement"
    assert precedent["reference_clause"] == {"clause_id": clause_id, "text": clause_text}
    assert precedent["comparison_scope"] == "reviewed_reference_clause"
    assert precedent["draft_analysis"] is False
    retrieval = next(s for s in result["trace"]["clauses"][0]["steps"]
                     if s["step"] == "reviewed_mechanism_retrieval")
    assert retrieval["minimum_score"] == 0.60
    assert retrieval["minimum_margin"] == 0.03


def test_reviewed_mechanism_fallback_abstains_for_wrong_type_or_small_margin(db, monkeypatch):
    _published_clause(db, case_key="wrong-type", issue="wrong issue", clause_type="Uncapped Liability")
    query, _ = _published_license_fixture(db, case_key="right-type")
    repo, _ = _local_mechanism_repo(db, monkeypatch, {"wrong issue": 0.70, "surviving corporation": 0.65})
    query_vec = np.zeros(1024, dtype=np.float32)
    query_vec[1] = 1.0

    assert repo.retrieve_precedents(
        query, vec=query_vec, clause_type="Anti-Assignment"
    ) == []

    repo._analogies = None
    repo, _ = _local_mechanism_repo(db, monkeypatch, {"wrong issue": 0.59, "surviving corporation": 0.61})
    assert repo.retrieve_precedents(
        query, vec=query_vec, clause_type="Anti-Assignment"
    ) == []


def test_reviewed_mechanism_fallback_respects_zero_limit_and_remote_embedder_gate(db, monkeypatch):
    query, _ = _published_license_fixture(db)
    _published_clause(db, case_key="runner-case", issue="runner issue", clause_type="Uncapped Liability")
    repo = _cold_repo(db)
    query_vec = np.zeros(1024, dtype=np.float32)
    query_vec[1] = 1.0

    assert repo.retrieve_precedents(
        query, vec=query_vec, clause_type="Anti-Assignment", limit=0
    ) == []
    assert repo._embedder.calls == []

    repo, embedder = _local_mechanism_repo(db, monkeypatch, {"surviving corporation": 0.65, "runner issue": 0.60})
    embedder.name = "remote"
    assert repo.retrieve_precedents(
        query, vec=query_vec, clause_type="Anti-Assignment"
    ) == []
    assert embedder.calls == []


@pytest.mark.parametrize(('query_type', 'reference_type'), [
    ('Non-Transferable License', 'Anti-Assignment'),
    ('Anti-Assignment', 'Non-Transferable License'),
])
def test_license_transfer_compatibility_requires_query_and_review_context(db, monkeypatch, query_type, reference_type):
    root = Path(__file__).resolve().parents[2]
    cases = json.loads((root / 'docs/research/litigation-2026-12-03/analogous/curated-cases.json').read_text(encoding='utf-8'))
    reviewed = next(case for case in cases if case['case_key'] == 'ppg-guardian-patent-license-statutory-merger')
    queries = json.loads((root / 'eval/wording_dev.json').read_text(encoding='utf-8'))['queries']
    query = next(row['text'] for row in queries if row['id'] == 'wd_009')
    _published_clause(db, case_key='target-case', issue=reviewed['issue'], clause_type=reference_type)
    _published_clause(db, case_key='runner-case', issue='runner issue', clause_type='Uncapped Liability')
    repo, _ = _local_mechanism_repo(db, monkeypatch, {'surviving corporation': .65, 'runner issue': .60})
    target = next(item for item in repo._published_analogies() if item['case_key'] == 'target-case')
    target['similarity_basis'] = next(link['similarity_basis'] for link in reviewed['links'] if link['clause_id'] == 59913)
    vector = np.zeros(1024, dtype=np.float32)
    vector[1] = 1

    result = repo.retrieve_precedents(query, vec=vector, clause_type=query_type)

    assert [item['case_key'] for item in result] == ['target-case']
    assert result[0]['clause_type'] == reference_type
    assert result[0]['draft_analysis'] is False
    assert repo.retrieve_precedents('serialization probe', vec=vector, clause_type=query_type) == []
    assert repo.retrieve_precedents(query, vec=vector, clause_type='Cap On Liability') == []
    target['similarity_basis'] = 'boundary fixture'
    assert repo.retrieve_precedents(query, vec=vector, clause_type=query_type) == []
