import hashlib
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from api import main, repo
from pipeline import spend, trace
from pipeline.extract.parse import split_clauses


def dense_contract(count, layout):
    meaningful = "Neutral words about a controlled contract test."
    if layout == "paragraphs":
        return "\n\n".join(["Short note.", *([meaningful] * count)])
    separator = " " if layout == "inline" else "\n"
    return separator.join(["1. Note.", *(f"{n}. {meaningful}" for n in range(2, count + 2))])


def many_sections():
    return "".join(f"{i}. " + "neutral " * 100 + "\n" for i in range(1, 121))


@pytest.mark.parametrize("backend", ["memory", "postgres"])
@pytest.mark.parametrize("layout", ["numbered", "inline", "paragraphs", "original"])
def test_analyze_rejects_the_whole_dense_request_before_dispatch(monkeypatch, backend, layout):
    records = []

    def unexpected(*args, **kwargs):
        pytest.fail("rejected request dispatched analysis work")

    text, count = (many_sections(), 120) if layout == "original" else (dense_contract(33, layout), 33)
    if layout == "original":
        assert len(text) == 96612
        assert hashlib.sha256(text.encode()).hexdigest() == "1cf48608582b000b59c3316ad50e6e2661198d91d73c7955a66fef54d034774f"
    assert sum(repo.meaningful_segment(c["text"]) for c in split_clauses(text)) == count

    r = repo.MemoryRepo() if backend == "memory" else repo.PgRepo(None)
    monkeypatch.setattr(main, "_repo", r)
    monkeypatch.setattr(r, "log_trace", records.append)
    for target, names in (
        (r, ("match", "search_precedents", "spend_cap_reached")),
        (repo, ("ThreadPoolExecutor", "_paid_call_allowed")),
        (spend, ("submit", "http_attempt")),
        (trace, ("meta",)),
    ):
        for name in names:
            monkeypatch.setattr(target, name, unexpected)
    if backend == "postgres":
        for name in ("_estimates", "_get_encoder", "_get_embedder", "_paid_embedder", "_key_terms",
                     "_embed", "_match_typed", "_match_vec", "_crosscheck", "_published_analogies"):
            monkeypatch.setattr(r, name, unexpected)

    contract = {} if layout == "original" else {"contract_id": str(uuid4()), "part": 2, "parts": 4}
    response = TestClient(main.app).post("/analyze", json={"text": text, **contract})
    assert response.status_code == 413
    body = response.json()
    reason = "too_many_meaningful_clauses"
    coverage = {"result": "none", "coverage": "not_checked", "reasons": [reason]}
    assert (body["reason"], body["meaningful_clauses"], body["limit"], body["clauses_checked"]) == (reason, count, 32, 0)
    assert body["retrieval_status"] == coverage
    assert "clauses" not in body
    assert body["run_id"] == body["spend"]["run_id"] == body["trace"]["run_id"]
    assert body["trace"]["spend"] == body["spend"]
    assert body["spend"]["attempts"] == body["spend"]["calls"] == body["spend"]["cost_usd"] == 0
    assert body["spend"]["cost_complete"] and not body["spend"]["pending_stages"]
    assert body["trace"]["clauses"] == []
    assert body["trace"]["outcome"] == "error" and body["trace"]["error"] is None
    assert body["trace"]["contract"] == {
        "id": contract.get("contract_id"), "part": contract.get("part"), "parts": contract.get("parts"),
    }
    assert [step["step"] for step in body["trace"]["run_steps"]] == ["segment", "analyze_admission", "retrieval_status"]
    assert body["trace"]["run_steps"][-1] == {"step": "retrieval_status", **coverage}
    assert records == [body["trace"]]
    assert f"{count} clauses" in body["plain"]["text"] and "32" in body["plain"]["text"]
    assert "We checked none of this section." in body["plain"]["text"]
    assert "Split this section at complete clause boundaries" in body["plain"]["next"]
    assert "Neutral words" not in response.text and "neutral neutral" not in response.text


@pytest.mark.parametrize("backend", ["memory", "postgres", "postgres_no_estimates"])
@pytest.mark.parametrize("layout", ["numbered", "inline", "paragraphs", "all_short", "max_chars"])
def test_analyze_admits_boundary_with_one_split_and_preserves_results(monkeypatch, backend, layout):
    if layout == "all_short":
        text, count = "\n".join(f"{i}. Note." for i in range(1, 41)), 0
    elif layout == "max_chars":
        text, count = "neutral " * 12_500, 1
    else:
        text, count = dense_contract(32, layout), 32
    expected = split_clauses(text)
    assert sum(repo.meaningful_segment(c["text"]) for c in expected) == count

    splits, searches = [], []
    source = {"case_name": "Fixture case", "case_key": "fixture", "reference_clause": {"clause_id": 1, "text": "Fixture"}}

    def split(value):
        splits.append(value)
        return split_clauses(value)

    def search(value, **kwargs):
        searches.append(value)
        return repo._reference_result([source], "complete")

    r = repo.MemoryRepo() if backend == "memory" else repo.PgRepo(None)
    if backend != "memory":
        monkeypatch.setattr(r, "_estimates", lambda: {1: {}} if backend == "postgres" else {})
    if backend == "postgres":
        from pipeline.link import patterns

        monkeypatch.setattr(r, "_paid_embedder", object)
        monkeypatch.setattr(r, "_embed", lambda emb, texts: [[1.0] for _ in texts])
        monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
        monkeypatch.setattr(r, "spend_cap_reached", lambda: True)
    monkeypatch.setattr(repo, "split_clauses", split)
    monkeypatch.setattr(r, "search_precedents", search)
    monkeypatch.setattr(main, "_repo", r)

    contract = {"contract_id": str(uuid4()), "part": 2, "parts": 4}
    response = TestClient(main.app).post("/analyze", json={"text": text, **contract})
    assert response.status_code == 200
    body = response.json()
    assert splits == [text]
    assert body["total_clauses"] == len(expected) == len(body["clauses"])
    assert [c["position"] for c in body["clauses"]] == [c["position"] for c in expected]
    assert [c["heading"] for c in body["clauses"]] == [c["heading"] for c in expected]
    assert [c["text"] for c in body["clauses"]] == [c["text"] for c in expected]
    assert searches == [c["text"] for c in expected if repo.meaningful_segment(c["text"])]
    for clause in body["clauses"]:
        checked = repo.meaningful_segment(clause["text"])
        assert clause["precedents"] == ([source] if checked else [])
        assert clause["retrieval_status"]["coverage"] == ("complete" if checked else "not_checked")
    assert body["trace"]["contract"] == {"id": contract["contract_id"], "part": 2, "parts": 4}
    assert body["trace"]["spend"] == body["spend"]
    assert body["spend"]["cost_complete"] and body["spend"]["cost_usd"] == 0
    assert body["trace"]["outcome"] == "ok"
    assert [s["step"] for s in body["trace"]["run_steps"]].count("segment") == 1
