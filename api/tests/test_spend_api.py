"""Real API entry points with scratch accounting and fake physical provider sends."""
import concurrent.futures
import json
from decimal import Decimal
from threading import Event, Lock

import httpx
import pytest
from fastapi.testclient import TestClient

from api import main, repo as routes
from api.repo import MemoryRepo, PgRepo, RemoteEmbedder
from pipeline import spend
from pipeline.tests.test_spend import ledger_db  # noqa: F401


TEXT = "x x x x x x x"
EMPTY_EXTRACTION = {"parties": [], "dates": [], "amounts": [], "outcome": None}


def fake_response(url, body, *, invalid_extraction=False):
    fields = {"usage": {"cost": "0.01"}}
    if "messages" in body:
        content = "invalid" if invalid_extraction else json.dumps(EMPTY_EXTRACTION)
        fields["choices"] = [{"message": {"content": content}}]
    else:
        label = next(iter(body["questions"]["clause_type"]["criteria"]))
        fields["answers"] = {"clause_type": {"choice": label, "probabilities": {label: 1}}}
    return httpx.Response(200, json=fields, request=httpx.Request("POST", url))


@pytest.fixture
def app_repo(ledger_db, monkeypatch):  # noqa: F811
    ledger, observer, _, _ = ledger_db
    repo = PgRepo(observer, embedder=False, spend_ledger=ledger)
    repo._encoder = type("StructuralEncoder", (), {"name": "fixture", "labels": ["fixture"]})()
    repo._estimates = lambda: {"fixture": {}}
    repo._match_typed = lambda *a, **k: None
    for getter in ("_get_roberta_encoder", "_get_laya", "_get_gliner"):
        monkeypatch.setattr(repo, getter, lambda: False)
    monkeypatch.setattr(main, "_repo", repo)
    monkeypatch.setattr(routes, "_paid_call_allowed", lambda: True)
    monkeypatch.setenv("TYPESAFE_API_KEY", "stub-jev")
    monkeypatch.setenv("OPENROUTER_API_KEY", "stub-openrouter")
    return repo, ledger, observer


@pytest.mark.parametrize("phase", ["before_response", "after_response"])
@pytest.mark.parametrize(("route", "expected_stages"), [
    ("/score", ["jev"]), ("/analyze", ["key_terms"]), ("/specialists", ["jev", "scaledown-classify", "scaledown-extract"]),
])
def test_routes_reuse_response_snapshot_and_settle_late_on_independent_connection(
    app_repo, monkeypatch, route, expected_stages, phase,
):
    repo, ledger, observer = app_repo
    ready, release, settled, key_terms_done = Event(), Event(), Event(), Event()
    lock = Lock()
    dispatched, terminal = [], []
    expected = len(expected_stages)
    late = phase == "after_response"

    def post(url, headers, json, timeout):
        # These reads happen from a different autocommit connection before the fake provider answers.
        with lock:
            dispatched.append(url)
            assert observer.execute("SELECT count(*) FROM spend_attempt WHERE state='pending'").fetchone()[0] >= len(dispatched)
            if len(dispatched) == expected:
                ready.set()
        assert release.wait(10)
        return fake_response(url, json, invalid_extraction=late and route == "/analyze")

    original_settle = ledger.settle

    def settle(attempt, receipt):
        result = original_settle(attempt, receipt)
        with lock:
            terminal.append(result)
            if len(terminal) == expected:
                settled.set()
        return result

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(ledger, "settle", settle)
    real_wait = concurrent.futures.wait

    def wait(futures, timeout=None):
        assert ready.wait(5)
        if not late:
            release.set()
        return real_wait(futures, timeout=0 if late else 5)

    if route == "/score":
        def match(text):
            repo._corroborate(text, "fixture")
            return None

        monkeypatch.setattr(repo, "match", match)
        monkeypatch.setattr(concurrent.futures, "wait", wait)
    elif route == "/analyze":
        original_key_terms = repo._key_terms

        def key_terms(text):
            try:
                return original_key_terms(text)
            finally:
                key_terms_done.set()

        def match_typed(*a, **k):
            assert ready.wait(5)
            if not late:
                release.set()
            return None

        monkeypatch.setattr(repo, "_key_terms", key_terms)
        monkeypatch.setattr(repo, "_match_typed", match_typed)
        monkeypatch.setattr(routes, "_KEY_TERMS_WAIT_S", 0.01 if late else 5)
    else:
        monkeypatch.setattr(concurrent.futures, "wait", wait)

    try:
        with TestClient(main.app) as client:
            response = client.post(route, json={"text": TEXT})
        assert response.status_code == 200, response.text
        body = response.json()
        snapshot = body["spend"]
        status = "pending" if late else "complete"
        assert snapshot["accounting_status"] == status
        assert snapshot["attempts"] == expected
        assert snapshot["pending_attempts"] == (expected if late else 0)
        assert snapshot["pending_stages"] == (expected_stages if late else [])
        assert snapshot["calls"] == (0 if late else expected)
        assert snapshot["cost_usd"] == (0 if late else expected / 100)
        assert body["trace"]["spend"] == snapshot
        assert observer.execute("SELECT trace->'spend' FROM run_trace WHERE run_id=%s", (snapshot["run_id"],)).fetchone()[0] == snapshot
    finally:
        release.set()
        assert settled.wait(5)
        if route == "/analyze":
            assert key_terms_done.wait(5)
    assert len(dispatched) == expected and all(receipt.state == "accounted" for receipt in terminal)
    assert observer.execute("SELECT calls, cost_usd FROM spend_run").fetchone() == (expected, Decimal(expected) / 100)
    assert observer.execute("SELECT trace->'spend' FROM run_trace WHERE run_id=%s", (snapshot["run_id"],)).fetchone()[0] == snapshot


def test_specialists_queued_work_cancels_without_dispatch(app_repo, monkeypatch):
    _, ledger, observer = app_repo
    started, release, finished = Event(), Event(), Event()
    sent = []
    monkeypatch.setattr(routes, "ThreadPoolExecutor", lambda max_workers: concurrent.futures.ThreadPoolExecutor(1))

    def post(url, headers, json, timeout):
        sent.append(url)
        started.set()
        assert release.wait(5)
        return fake_response(url, json)

    original_settle = ledger.settle

    def settle(attempt, receipt):
        result = original_settle(attempt, receipt)
        finished.set()
        return result

    real_wait = concurrent.futures.wait

    def wait(futures, timeout=None):
        assert started.wait(5)
        return real_wait(futures, timeout=0)

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(ledger, "settle", settle)
    monkeypatch.setattr(concurrent.futures, "wait", wait)
    try:
        with TestClient(main.app) as client:
            response = client.post("/specialists", json={"text": TEXT})
        assert response.status_code == 200
        body = response.json()
        assert body["spend"]["pending_stages"] == ["jev"]
        assert body["classifications"][1]["error"] == "Cancelled"
        assert body["extractions"][0]["error"] == "Cancelled"
        assert observer.execute("SELECT stage FROM spend_attempt").fetchall() == [("jev",)]
    finally:
        release.set()
        assert finished.wait(5)
    assert len(sent) == 1


def test_analyze_early_outer_failure_closes_nested_work(app_repo, monkeypatch):
    repo, ledger, observer = app_repo
    terms_started, terms_release, terms_done = Event(), Event(), Event()
    other_started, other_release, other_done = Event(), Event(), Event()
    sent = []
    flagged = {"encoder_classification": {"label": "fixture"}, "matching_method": "type_only"}
    monkeypatch.setattr(repo, "_match_typed", lambda *a, **k: dict(flagged))
    monkeypatch.setattr(routes, "split_clauses", lambda text: [
        {"position": i, "text": f"{TEXT} {i}", "start": 0, "end": len(TEXT), "heading": None} for i in range(3)
    ])
    monkeypatch.setattr(routes, "ThreadPoolExecutor", lambda max_workers: concurrent.futures.ThreadPoolExecutor(3))
    canary = "provider-message-canary"

    def broken_crosscheck(text, label):
        if text.endswith("0"):
            assert terms_started.wait(5) and other_started.wait(5)
            raise RuntimeError(canary)
        other_started.set()
        try:
            assert other_release.wait(5)
            return repo._corroborate(text, label)
        finally:
            other_done.set()

    def post(url, headers, json, timeout):
        sent.append(url)
        assert "messages" in json
        terms_started.set()
        assert terms_release.wait(5)
        return fake_response(url, json)

    original_settle = ledger.settle

    def settle(attempt, receipt):
        result = original_settle(attempt, receipt)
        terms_done.set()
        return result

    monkeypatch.setattr(repo, "_crosscheck", broken_crosscheck)
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(ledger, "settle", settle)
    try:
        with TestClient(main.app, raise_server_exceptions=False) as client:
            response = client.post("/analyze", json={"text": TEXT})
        assert response.status_code == 500 and response.text == "Internal Server Error"
        run_id = response.headers["X-Run-Id"]
        payload = observer.execute("SELECT trace->'spend' FROM run_trace WHERE run_id=%s", (run_id,)).fetchone()[0]
        assert payload["accounting_status"] == "pending"
        assert payload["pending_stages"] == ["crosscheck", "key_terms"]
        assert payload["attempts"] == payload["pending_attempts"] == 1
        assert str(payload).find(canary) == -1
    finally:
        other_release.set()
        terms_release.set()
        assert other_done.wait(5) and terms_done.wait(5)
    assert len(sent) == 1
    assert observer.execute("SELECT stage, state FROM spend_attempt").fetchall() == [("key_terms", "accounted")]


def test_metered_embedding_cache_and_missing_batch(app_repo, monkeypatch):
    repo, _, observer = app_repo
    emb = RemoteEmbedder("https://ai-gateway.vercel.sh/v1", token="fake")
    sent = []

    def post(url, headers, json, timeout):
        sent.append(json["input"])
        vec = [1.0] + [0.0] * 1023
        return httpx.Response(200, json={"usage": {"prompt_tokens": 80}, "data": [{"index": 0, "embedding": vec}]},
                              request=httpx.Request("POST", url))

    def match(text):
        assert repo._embed(emb, [text]) is repo._embed(emb, [text])
        repo._embed(emb, ["r"])
        return None

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(repo, "match", match)
    with TestClient(main.app) as client:
        response = client.post("/score", json={"text": TEXT})
    assert response.status_code == 200
    assert sent == [[TEXT], ["r"]]
    assert response.json()["spend"]["attempts"] == 2
    assert observer.execute("SELECT provider, stage, sum(input_tokens) FROM spend_attempt GROUP BY 1, 2").fetchone() == (
        "vercel-ai-gateway", "embedding", 160,
    )


def test_model_unavailable_has_safe_spend_and_retrieval_status(app_repo, monkeypatch):
    repo, _, observer = app_repo
    canary = "provider-message-canary"
    emb = RemoteEmbedder("https://ai-gateway.vercel.sh/v1", token="fake")
    monkeypatch.setattr(repo, "match", lambda text: repo._embed(emb, [text]))

    def post(*a, **k):
        raise httpx.ReadTimeout(canary)

    monkeypatch.setattr(httpx, "post", post)
    with TestClient(main.app) as client:
        response = client.post("/score", json={"text": TEXT})
    assert response.status_code == 503 and canary not in response.text
    body = response.json()
    assert body["retrieval_status"] == {"result": "none", "coverage": "unavailable", "reasons": ["model_unavailable"]}
    assert body["spend"]["accounting_status"] == "unknown" and body["spend"]["attempts"] == 1
    assert body["run_id"] == body["spend"]["run_id"]
    assert observer.execute("SELECT trace->'spend' FROM run_trace").fetchone()[0] == body["spend"]


def test_memory_routes_report_zero_without_ledger_or_provider(monkeypatch):
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    monkeypatch.setattr(spend, "CAP_USD", 0)
    with TestClient(main.app) as client:
        for route in ("/score", "/analyze", "/specialists"):
            body = client.post(route, json={"text": TEXT}).json()
            snapshot = body["spend"]
            assert snapshot["accounting_status"] == "complete" and snapshot["attempts"] == snapshot["cost_usd"] == 0
            assert body["trace"]["spend"] == snapshot
