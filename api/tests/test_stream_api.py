"""POST /review/stream: SSE framing, ordered stage lifecycle, complete/error parity with POST /review, privacy and graceful degradation."""
import json

import psycopg
import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo
from pipeline import trace

TEXT = ("\n  1. Services. Supplier shall use best efforts to deliver the services on time.\r\n"
        "2. Definitions. \"Services\" means the work described in each order.\n"
        "3. Governing law. This agreement is governed by the laws of the State of New York.\n")
CANARY = "CANARY_CONFIDENTIAL_CLAUSE_TEXT_9981"
STAGE_KEYS = {"stage", "status", "elapsed_ms", "clauses_done", "clauses_total", "active_model",
              "cost_usd_so_far", "warnings"}


def parse_sse(text):
    """Split an SSE body into `{"event", "data"}` frames, skipping comments/keepalives and blank padding."""
    events = []
    for block in text.split("\n\n"):
        block = block.strip("\n")
        if not block or block.lstrip().startswith(":"):
            continue
        name, data_lines = None, []
        for line in block.split("\n"):
            if line.startswith(":"):
                continue
            if line.startswith("event:"):
                name = line[len("event:"):].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:"):].lstrip())
        if name is None and not data_lines:
            continue
        events.append({"event": name, "data": json.loads("\n".join(data_lines)) if data_lines else None})
    return events


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    """Fresh module state and an empty run ring per test: no test can see another's repo, detector or runs."""
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    monkeypatch.setattr(main, "_defect_detector", None)
    monkeypatch.setattr(main, "_type_model_check", lambda: {"bundled": False})
    monkeypatch.delenv("DEFECT_BUDGET_USD", raising=False)
    trace.RECENT_RUNS.clear()
    yield
    trace.RECENT_RUNS.clear()


@pytest.fixture
def client():
    return TestClient(main.app)


def stream(client, **body):
    r = client.post("/review/stream", json={"text": TEXT, **body})
    return r, parse_sse(r.text)


def stages(events):
    return [e for e in events if e["event"] == "stage"]


def test_sse_headers_and_framing(client):
    r, events = stream(client)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["cache-control"] == "no-cache"
    assert r.headers["x-accel-buffering"] == "no"
    assert events and all(e["event"] in {"stage", "warning", "complete", "error"} for e in events)


def test_ordered_stage_lifecycle(client):
    _, events = stream(client)
    st = stages(events)
    assert st and st[0]["data"]["stage"] == "parse" and st[0]["data"]["status"] == "started"
    parse_states = [e["data"]["status"] for e in st if e["data"]["stage"] == "parse"]
    assert parse_states == ["started", "completed"]
    for name in ("parse", "key_terms", "wording_match", "defects", "precedents"):
        assert any(e["data"]["stage"] == name for e in st), f"missing stage {name}"
    for e in st:
        assert STAGE_KEYS <= set(e["data"]), e["data"]
        assert isinstance(e["data"]["clauses_total"], int)
    assert events[-1]["event"] == "complete"


def test_complete_payload_matches_review_schema_and_is_immediately_listed(client):
    _, events = stream(client)
    result = events[-1]["data"]
    assert result["schema_version"] == 1 and result["runtime_mode"] == "hosted_api"
    assert {"clauses", "summary", "defects", "defect_status", "run_id", "spend", "trace", "plain_run"} <= set(result)
    assert result["trace"]["schema"] == 2 and result["trace"]["run_id"] == result["run_id"]
    assert isinstance(result["clauses"], list) and result["clauses"]
    assert isinstance(result["summary"], dict) and isinstance(result["defect_status"], dict)
    found = client.get(f"/runs/{result['run_id']}")
    assert found.status_code == 200
    assert found.json()["run_id"] == result["run_id"] and found.json()["trace"]["schema"] == 2


@pytest.mark.parametrize("text", ["", "   ", " \n\t "])
def test_blank_text_is_rejected_before_streaming(client, text):
    r = client.post("/review/stream", json={"text": text})
    assert r.status_code == 422
    assert "text/event-stream" not in r.headers.get("content-type", "")


def test_degraded_defect_backend_degrades_but_completes(client):
    _, events = stream(client)
    defects = [e["data"] for e in stages(events) if e["data"]["stage"] == "defects"]
    assert any(e["status"] == "degraded" for e in defects)
    warnings = [e["data"] for e in events if e["event"] == "warning" and e["data"]["stage"] == "defects"]
    assert warnings and all(w["message"] for w in warnings)
    result = events[-1]["data"]
    assert result["defect_status"]["status"] == "unavailable"
    assert any(c["wording_match"] for c in result["clauses"])  # wording diagnostics still present


def test_include_precedents_false_skips_retrieval(client, monkeypatch):
    repo = MemoryRepo()
    monkeypatch.setattr(main, "_repo", repo)
    calls = []
    orig = repo.search_precedents

    def spy(*args, **kwargs):
        calls.append(args)
        return orig(*args, **kwargs)

    monkeypatch.setattr(repo, "search_precedents", spy)

    _, events = stream(client, include_precedents=False)
    assert events[-1]["event"] == "complete"
    assert calls == []
    assert all(c["precedents"] == [] for c in events[-1]["data"]["clauses"])

    _, events = stream(client, include_precedents=True)
    assert events[-1]["event"] == "complete"
    assert len(calls) > 0

    # /review shares the same code path: opting out makes no retrieval call.
    before = len(calls)
    r = client.post("/review", json={"text": TEXT, "include_precedents": False})
    assert r.status_code == 200
    assert len(calls) == before
    r = client.post("/review", json={"text": TEXT, "include_precedents": True})
    assert r.status_code == 200 and len(calls) > before


class _DbDownRepo:
    name = "db-down double"

    def trace_context(self):
        return {}

    def analyze(self, text, *, include_precedents=True):
        raise psycopg.OperationalError("postgresql://u:secretpass@db.internal/q")

    def log_trace(self, record):
        pass


def test_mid_stream_db_error_is_structured_and_leaks_nothing(client, monkeypatch):
    monkeypatch.setattr(main, "_repo", _DbDownRepo())
    r, events = stream(client)
    errors = [e for e in events if e["event"] == "error"]
    assert len(errors) == 1
    err = errors[-1]["data"]
    assert err["reason"] == "db_offline"
    assert err["plain"]["reason"] == "db_offline"
    assert err["run_id"]
    assert "secretpass" not in r.text and "db.internal" not in r.text and "Traceback" not in r.text


def test_contract_text_never_appears_in_the_trace_or_run_views(client):
    text = (f"1. Confidentiality. The parties agree that {CANARY} shall remain secret.\n"
            "2. Governing law. This agreement is governed by the laws of the State of New York.\n")
    r = client.post("/review/stream", json={"text": text})
    assert r.status_code == 200
    events = parse_sse(r.text)
    result = events[-1]["data"]
    run_id = result["run_id"]

    assert CANARY not in json.dumps(result["trace"])
    listing = client.get("/runs")
    assert listing.status_code == 200 and CANARY not in listing.text
    detail = client.get(f"/runs/{run_id}")
    assert detail.status_code == 200 and CANARY not in detail.text
