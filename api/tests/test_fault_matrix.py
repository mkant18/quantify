"""Fault matrix for the public API: Postgres offline, provider 402/timeout/malformed JSON, spend caps, missing keys.

Everything here is deterministic and offline: no network, no Postgres, no paid keys. Provider traffic is faked at
`httpx.post`, the single place the real provider code (`HttpTransport`, `RemoteEmbedder`) sends from, so the real
`spend.http_attempt` accounting and the real `BudgetTransport` ledger run unmodified.

Contract asserted for every fault: the response is explicit (a structured 4xx/5xx, or a 200 that says it failed),
never a guessed or fabricated result, never a traceback, and never leaks the exception text, DSN or API key.
Unhandled exceptions are turned into a bare plain-text 500 by `_QuietServerErrors`; those tests assert exactly that.
"""
import json

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from api import main
from api import repo as repo_module
from api.repo import MemoryRepo, ModelUnavailable, RemoteEmbedder
from pipeline import spend

# Built from variables, never written inline at a `raise`: the middleware logs traceback source lines.
SECRET_KEY = "sk-live-FAULTMATRIX-5ecret"
SECRET_DSN = "postgresql://quantify:hunter2-FAULTMATRIX@db.internal:5432/quantify"
SECRETS = (SECRET_KEY, "hunter2-FAULTMATRIX", "db.internal", "insufficient credits")
DB_DOWN = f'connection to server at "db.internal" failed: password authentication failed for {SECRET_DSN}'
SCORE_TEXT = "Supplier shall use best efforts to deliver the goods to the buyer on time."
DEFECT_BODY = {"text": "1. Termination. Either party may terminate on notice.\n\n2. Fees. Customer pays all fees."}
EMBED_URL = "https://ai-gateway.vercel.sh/v1"


def assert_clean(response, caplog=None):
    """No secret and no traceback in the body, headers or the server log."""
    haystack = response.text + json.dumps(dict(response.headers))
    if caplog is not None:
        haystack += caplog.text
    for secret in SECRETS:
        assert secret not in haystack, f"leaked {secret!r}"
    for marker in ("Traceback", 'File "', "JSONDecodeError", "OperationalError: "):
        assert marker not in response.text, f"leaked {marker!r}"


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    """Fresh module state per test; no inherited budget or review-token config."""
    monkeypatch.setattr(main, "_repo", None)
    monkeypatch.setattr(main, "_defect_detector", None)
    for name in ("DEFECT_BUDGET_USD", "DEFECT_BUDGET_LEDGER", "REVIEW_WRITE_TOKEN", "VERCEL", "EMBED_API_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(main, "_type_model_check", lambda: {"bundled": False})  # /health would load a ~110 MB ONNX model
    # "No Postgres" must hold even when a local database is running: point the API at a port nothing listens on.
    monkeypatch.setattr("pipeline.config.DATABASE_URL", "postgresql://quantify:x@127.0.0.1:9/quantify")


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)


# ---------------------------------------------------------------- doubles


class FakeLedger(spend.Ledger):
    """In-memory ledger with the real Ledger's interface; `admit` False models a reached monthly cap."""

    def __init__(self, admit=True):
        super().__init__(connect=lambda: pytest.fail("the fake ledger must never open a database"))
        self.admit, self.reserved, self.settled = admit, [], []

    def over_limit(self):
        return not self.admit

    def reserve(self, attempt):
        if self.admit:
            self.reserved.append(attempt)
        return self.admit

    def settle(self, attempt, receipt):
        self.settled.append(receipt)
        return receipt


class ProviderRepo(MemoryRepo):
    """Memory repo whose match goes through the real hosted-embedding client, as PgRepo's does.

    Like `PgRepo._embed`, any provider failure becomes `ModelUnavailable` so no clause type is guessed.
    """

    name = "provider-fault double"

    def __init__(self, ledger):
        super().__init__()
        self.spend_ledger = ledger

    def match(self, text):
        try:
            RemoteEmbedder(EMBED_URL, token=SECRET_KEY).embed([text])
        except Exception as exc:
            err = ModelUnavailable(f"embedding service failed: {exc}")
            err.__cause__ = exc
            raise err from exc
        raise AssertionError("every provider fault test must fail the embedding call")


class DbDownRepo(MemoryRepo):
    """Every query fails the way a lost Postgres connection does; the message carries a DSN."""

    name = "db-down double"

    def _boom(self, *args, **kwargs):
        raise psycopg.OperationalError(DB_DOWN)

    overview = graph = flags = patterns = pattern_detail = match = analyze = _boom
    contract_litigation_summary = review = review_summary = _boom


def provider_posts(monkeypatch, handler):
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return handler(url)

    monkeypatch.setattr(httpx, "post", post)
    return calls


def respond(status, **kw):
    return lambda url: httpx.Response(status, request=httpx.Request("POST", url), **kw)


def raise_timeout(url):
    raise httpx.ReadTimeout(f"read timed out talking to {url} with {SECRET_KEY}")


PROVIDER_FAULTS = {
    "402-credit-out": (respond(402, json={"error": "insufficient credits"}), "provider_status"),
    "timeout": (raise_timeout, "transport_timeout"),
    "malformed-json": (respond(200, content=b'{"data": [not json'), "malformed_response"),
}


# ---------------------------------------------------------------- Postgres offline


def test_postgres_offline_at_connect_falls_back_to_labelled_memory_repo(client, monkeypatch, caplog):
    monkeypatch.setattr(repo_module.config, "DATABASE_URL", SECRET_DSN)

    def refuse(*args, **kwargs):
        raise psycopg.OperationalError(DB_DOWN)

    monkeypatch.setattr(psycopg, "connect", refuse)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["repo"] == "memory (SYNTHETIC seed)"  # visible to the caller, never silently real data
    assert_clean(r, caplog)
    assert "OperationalError" in caplog.text  # the class is logged, the message is not
    assert client.get("/graph").status_code == 200 and client.get("/patterns").status_code == 200


@pytest.mark.parametrize(("method", "path", "body"), [
    ("get", "/graph", None), ("get", "/patterns", None), ("get", "/overview", None), ("get", "/flags", None),
    ("post", "/score", {"text": SCORE_TEXT}), ("post", "/analyze", {"text": SCORE_TEXT}),
])
def test_postgres_offline_mid_request_fails_closed_without_leaks(client, monkeypatch, caplog, method, path, body):
    monkeypatch.setattr(main, "_repo", DbDownRepo())
    r = getattr(client, method)(path, **({"json": body} if body else {}))
    payload = r.json()
    assert r.status_code == 503  # a structured fail-closed 503, not an opaque plain-text 500
    assert payload["detail"] == "The database is temporarily unavailable."
    assert payload["reason"] == "db_offline" and payload["plain"]["reason"] == "db_offline"
    assert payload["plain"]["recoverable"] is True
    assert_clean(r, caplog)
    assert "database unavailable (OperationalError)" in caplog.text  # the class is logged, the message is not
    if body:  # metered routes still tell the caller which run failed, and keep its spend and trace findable
        assert r.headers["x-run-id"] == payload["run_id"]
        assert payload["trace"]["schema"] == 2 and payload["trace"]["run_id"] == payload["run_id"]
        assert payload["spend"]["run_id"] == payload["run_id"]
        assert client.get(f"/runs/{payload['run_id']}").status_code == 200
    else:  # unmetered reads invent no run id and set no header
        assert payload["run_id"] is None and "x-run-id" not in r.headers
        assert not {"spend", "trace"} & payload.keys()


def test_health_survives_postgres_offline_and_names_the_repo(client, monkeypatch):
    monkeypatch.setattr(main, "_repo", DbDownRepo())
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["repo"] == "db-down double"


def test_postgres_offline_ledger_blocks_paid_calls_and_reports_unavailable(client, monkeypatch, caplog):
    def refuse():
        raise psycopg.OperationalError(DB_DOWN)

    monkeypatch.setattr(main, "_repo", ProviderRepo(spend.Ledger(refuse)))
    posts = provider_posts(monkeypatch, respond(200, json={}))
    r = client.post("/score", json={"text": SCORE_TEXT})
    assert r.status_code == 503 and posts == []  # no paid request without a confirmed reservation
    assert r.json()["spend"]["accounting_status"] == "unavailable"
    assert r.json()["retrieval_status"]["coverage"] == "unavailable"
    assert_clean(r, caplog)


# ---------------------------------------------------------------- provider faults through /score and /analyze


@pytest.mark.parametrize("fault", PROVIDER_FAULTS)
@pytest.mark.parametrize(("path", "body"), [("/score", {"text": SCORE_TEXT}), ("/analyze", {"text": SCORE_TEXT})])
def test_provider_fault_is_a_503_with_settled_unknown_spend(client, monkeypatch, caplog, fault, path, body):
    handler, reason = PROVIDER_FAULTS[fault]
    ledger = FakeLedger()
    monkeypatch.setattr(main, "_repo", ProviderRepo(ledger))
    posts = provider_posts(monkeypatch, handler)
    r = client.post(path, json=body)
    payload = r.json()
    assert r.status_code == 503 and len(posts) == 1  # one physical attempt, no hidden retry
    assert payload["detail"].startswith("A clause-type model is unavailable, so no type was guessed")
    assert payload["retrieval_status"] == {"result": "none", "coverage": "unavailable", "reasons": ["model_unavailable"]}
    assert not {"matched", "clause_type", "clauses", "flag"} & payload.keys()  # nothing fabricated
    assert payload["run_id"] == payload["spend"]["run_id"]
    spend_summary = payload["spend"]
    # the attempt is reconciled as unknown, not free and not complete
    assert (spend_summary["accounting_status"], spend_summary["cost_complete"]) == ("unknown", False)
    assert (spend_summary["attempts"], spend_summary["unknown_attempts"], spend_summary["calls"]) == (1, 1, 0)
    assert [(s.state, s.reason) for s in ledger.settled] == [("unknown", reason)]
    assert len(ledger.reserved) == 1
    assert_clean(r, caplog)


def test_provider_402_keeps_the_status_so_repo_can_tell_credit_out_apart(monkeypatch):
    """PgRepo checks `e.response.status_code == 402` to drop to its labelled type-only path instead of a 503."""
    provider_posts(monkeypatch, respond(402, json={"error": "insufficient credits"}))
    with spend.run("/test", ledger=FakeLedger()):
        with pytest.raises(httpx.HTTPStatusError) as caught:
            RemoteEmbedder(EMBED_URL, token=SECRET_KEY).embed(["x"])
    assert caught.value.response.status_code == 402


# ---------------------------------------------------------------- monthly spend cap


@pytest.mark.parametrize("cap", ["ledger-refuses", "cap-disabled"])
@pytest.mark.parametrize("path", ["/score", "/analyze"])
def test_monthly_spend_cap_reached_refuses_before_any_provider_call(client, monkeypatch, caplog, cap, path):
    ledger = FakeLedger(admit=cap != "ledger-refuses")
    if cap == "cap-disabled":
        monkeypatch.setattr(spend, "CAP_USD", 0.0)
    monkeypatch.setattr(main, "_repo", ProviderRepo(ledger))
    posts = provider_posts(monkeypatch, respond(200, json={}))
    r = client.post(path, json={"text": SCORE_TEXT})
    payload = r.json()
    assert r.status_code == 503 and posts == [] and ledger.settled == []
    assert payload["retrieval_status"]["coverage"] == "unavailable"
    assert not {"matched", "clause_type", "clauses"} & payload.keys()
    # reconciled: nothing was dispatched, so nothing is owed and the run is complete at zero
    assert (payload["spend"]["cost_usd"], payload["spend"]["attempts"], payload["spend"]["accounting_status"]) == (0.0, 0, "complete")
    assert_clean(r, caplog)


def test_spend_cap_reached_helper_fails_closed_on_ledger_errors(monkeypatch):
    class Broken(FakeLedger):
        def over_limit(self):
            raise psycopg.OperationalError(DB_DOWN)

    assert spend.cap_reached(None) is False  # no ledger configured: admission itself refuses later
    assert spend.cap_reached(Broken()) is True  # an unreadable total counts as reached
    monkeypatch.setattr(spend, "CAP_USD", 0.0)
    assert spend.cap_reached(FakeLedger()) is True


def test_memory_repo_without_providers_reports_zero_spend(client, monkeypatch):
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    posts = provider_posts(monkeypatch, respond(200, json={}))
    for path in ("/score", "/analyze", "/specialists"):
        r = client.post(path, json={"text": SCORE_TEXT})
        assert r.status_code == 200 and r.json()["spend"]["calls"] == 0 and r.json()["spend"]["cost_complete"] is True
    assert posts == []


# ---------------------------------------------------------------- /defects: keys, budget, provider faults


@pytest.fixture
def defect_env(monkeypatch, tmp_path):
    monkeypatch.setenv("TYPESAFE_API_KEY", SECRET_KEY)
    monkeypatch.setenv("DEFECT_BUDGET_USD", "1")
    monkeypatch.setenv("DEFECT_BUDGET_LEDGER", str(tmp_path / "budget.sqlite"))
    return tmp_path / "budget.sqlite"


def ledger_summary():
    return main.defect_detector().client.t.summary()


@pytest.mark.parametrize(("budget", "needle"), [
    (None, "requires DEFECT_BUDGET_USD"), ("0", "requires DEFECT_BUDGET_USD"), ("-1", "requires DEFECT_BUDGET_USD"),
    ("5.01", "at most 5"), ("nan", "requires DEFECT_BUDGET_USD"), ("lots", "Invalid DEFECT_BUDGET_USD"),
])
def test_defects_without_a_valid_budget_is_503_and_not_cached(client, monkeypatch, caplog, budget, needle):
    monkeypatch.setenv("TYPESAFE_API_KEY", SECRET_KEY)
    if budget is not None:
        monkeypatch.setenv("DEFECT_BUDGET_USD", budget)
    posts = provider_posts(monkeypatch, respond(200, json={}))
    r = client.post("/defects", json=DEFECT_BODY)
    assert r.status_code == 503 and needle in r.json()["detail"] and posts == []
    assert r.json()["reason"] == "missing_budget_or_key" and r.json()["plain"]["reason"] == "missing_budget_or_key"
    assert main._defect_detector is None
    assert_clean(r, caplog)


def test_defects_without_provider_key_is_503_without_naming_secrets(client, monkeypatch, defect_env, caplog):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    r = client.post("/defects", json=DEFECT_BODY)
    payload = r.json()
    assert r.status_code == 503
    # the exception class only, never the doppler hint or the key it names
    assert payload["detail"] == "Defect backend unavailable: BackendUnavailable"
    assert payload["reason"] == payload["plain"]["reason"] == "missing_key"
    assert r.headers["x-run-id"] == payload["run_id"]
    assert payload["plain"] and payload["spend"] and payload["trace"]["schema"] == 2
    assert main._defect_detector is None
    assert_clean(r, caplog)


def test_defects_input_limits_are_422_before_any_spend(client, monkeypatch, defect_env):
    posts = provider_posts(monkeypatch, respond(200, json={}))
    assert client.post("/defects", json={"text": "   "}).status_code == 422
    assert client.post("/defects", json={**DEFECT_BODY, "surprise": 1}).status_code == 422
    too_many = "\n\n".join(f"Clause {i} text here." for i in range(51))
    r = client.post("/defects", json={"text": too_many})
    assert r.status_code == 422 and "at most 50 clause paragraphs" in r.json()["detail"]
    assert posts == [] and ledger_summary()["calls"] == 0


@pytest.mark.parametrize("fault", PROVIDER_FAULTS)
def test_defects_provider_fault_reports_error_never_a_finding(client, monkeypatch, defect_env, caplog, fault):
    handler, _ = PROVIDER_FAULTS[fault]
    posts = provider_posts(monkeypatch, handler)
    r = client.post("/defects", json=DEFECT_BODY)
    payload = r.json()
    assert r.status_code == 200 and payload["status"] == "error" and "raw" not in payload
    assert payload["run_id"] and payload["spend"]["accounting_status"] == "unknown"
    statuses = {f["status"] for f in payload["findings"]}
    assert "error" in statuses and not statuses & {"present", "absent"}  # an unanswered question is never a verdict
    assert all(f["reason"].startswith("Assessment failed: ") for f in payload["findings"] if f["status"] == "error")
    assert_clean(r, caplog)
    # one dispatch, reserved conservatively and left unresolved rather than refunded
    summary = ledger_summary()
    assert len(posts) == 1 and summary["calls"] == 1 and summary["states"] == {"unknown": 1}
    assert summary["charged_or_reserved_usd"] == summary["reserved_upper_usd"] > 0
    # an unknown request halts further paid dispatch until a human reconciles it
    again = client.post("/defects", json=DEFECT_BODY).json()
    assert len(posts) == 1 and ledger_summary()["calls"] == 1
    assert {f["reason"] for f in again["findings"] if f["status"] == "error"} == {"Assessment failed: BudgetExceeded"}


def test_defect_budget_cap_reached_blocks_dispatch_and_says_so(client, monkeypatch, defect_env, caplog):
    monkeypatch.setenv("DEFECT_BUDGET_USD", "0.001")  # below the cheapest possible reservation (~$0.011)
    posts = provider_posts(monkeypatch, respond(200, json={}))
    r = client.post("/defects", json=DEFECT_BODY)
    payload = r.json()
    assert r.status_code == 200 and payload["status"] == "error" and posts == []
    assert {f["reason"] for f in payload["findings"] if f["status"] == "error"} == {"Assessment failed: BudgetExceeded"}
    assert not any(f["status"] == "present" for f in payload["findings"])
    summary = ledger_summary()
    assert (summary["calls"], summary["charged_or_reserved_usd"], summary["states"]) == (0, 0, {})
    assert_clean(r, caplog)


def test_defect_budget_exceeded_raised_by_the_client_is_reported_not_raised(client, monkeypatch, defect_env):
    from pipeline.eval.budget import BudgetExceeded

    def refuse(self, *args, **kwargs):
        raise BudgetExceeded("pre-dispatch cost/call limit reached")

    monkeypatch.setattr(main.defect_detector().client.__class__, "ask", refuse)
    r = client.post("/defects", json=DEFECT_BODY)
    assert r.status_code == 200 and r.json()["status"] == "error"
    assert {f["reason"] for f in r.json()["findings"] if f["status"] == "error"} == {"Assessment failed: BudgetExceeded"}


# ---------------------------------------------------------------- /analyze admission, /patterns, /graph under no keys


def test_analyze_admission_413_is_structured_and_spends_nothing(client, monkeypatch):
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    posts = provider_posts(monkeypatch, respond(200, json={}))
    text = "\n\n".join(f"{i}. The supplier shall deliver conforming goods to the buyer within thirty days." for i in range(1, 34))
    r = client.post("/analyze", json={"text": text})
    payload = r.json()
    assert r.status_code == 413 and posts == []
    assert payload["reason"] == "too_many_meaningful_clauses" and payload["clauses_checked"] == 0
    assert payload["retrieval_status"]["coverage"] == "not_checked"
    assert (payload["spend"]["calls"], payload["spend"]["cost_usd"]) == (0, 0.0)


def test_request_validation_faults_are_422(client, monkeypatch):
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    assert client.post("/score", json={"text": ""}).status_code == 422
    assert client.post("/analyze", json={"text": "x" * 100_001}).status_code == 422
    assert client.post("/score", content=b"{not json", headers={"content-type": "application/json"}).status_code == 422


def test_read_routes_work_without_any_provider_key_or_database(client):
    health = client.get("/health").json()
    assert health["status"] == "ok" and health["embeddings"] == "local or keyword fallback"
    assert client.get("/graph").json()["nodes"]
    patterns = client.get("/patterns").json()
    assert isinstance(patterns, list) and patterns
    assert client.get("/patterns/does-not-exist").status_code == 404
    specialists = client.post("/specialists", json={"text": SCORE_TEXT}).json()
    assert specialists["classifications"] == [] and "requires Postgres" in specialists["note"]  # explicit degraded notice


def test_write_routes_fail_closed_when_unconfigured_on_vercel(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    r = client.post("/review/1/approve")
    assert r.status_code == 503 and "REVIEW_WRITE_TOKEN" in r.json()["detail"]
    monkeypatch.setenv("REVIEW_WRITE_TOKEN", "t0ken")
    assert client.post("/review/1/approve").status_code == 401
