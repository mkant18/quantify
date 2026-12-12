"""GET /runs, GET /runs/{run_id} and the enriched GET /health: memory and Postgres sources, validation, and secret safety."""
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo
from api.tests.test_trace_paths import pg  # noqa: F401  (Postgres fixture; auto-marked postgres)
from pipeline import spend, trace
from pipeline.tests.test_core import db  # noqa: F401

TEXT = ("1. Services. Supplier shall use best efforts to deliver the services on time.\n"
        "2. Governing law. This agreement is governed by the laws of the State of New York.\n")
SHORT = "Supplier shall use best efforts to deliver the services on time."
ROW_KEYS = {"run_id", "route", "timestamp", "outcome", "path", "clause_count", "defects_count",
            "flagged_count", "ms_total", "cost_usd", "accounting_status"}


class OkDetector:
    """A minimal, offline defect backend so /defects finishes and is metered like the other routes."""

    def analyze(self, payload):
        return {"status": "completed", "backend": "fake", "rule_version": "v-test",
                "findings": [], "raw": [], "scope": "synthetic"}


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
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


def populate(client, monkeypatch):
    monkeypatch.setattr(main, "_defect_detector", OkDetector())
    assert client.post("/score", json={"text": SHORT}).status_code == 200
    assert client.post("/analyze", json={"text": TEXT}).status_code == 200
    assert client.post("/review", json={"text": TEXT}).status_code == 200
    assert client.post("/defects", json={"text": SHORT}).status_code == 200


def test_runs_empty_memory_source(client):
    r = client.get("/runs")
    assert r.status_code == 200
    assert r.json() == {"runs": [], "source": "memory", "count": 0}


def test_runs_lists_recent_runs_newest_first(client, monkeypatch):
    populate(client, monkeypatch)
    body = client.get("/runs").json()
    assert body["source"] == "memory" and body["count"] == 4
    assert {row["route"] for row in body["runs"]} == {"/score", "/analyze", "/review", "/defects"}
    assert body["runs"][0]["route"] == "/defects"
    timestamps = [row["timestamp"] for row in body["runs"]]
    assert timestamps == sorted(timestamps, reverse=True)
    for row in body["runs"]:
        assert ROW_KEYS <= set(row)


@pytest.mark.parametrize(("limit", "status"), [(0, 422), (51, 422)])
def test_runs_limit_validation(client, limit, status):
    assert client.get(f"/runs?limit={limit}").status_code == status


def test_runs_limit_caps_rows(client, monkeypatch):
    populate(client, monkeypatch)
    body = client.get("/runs?limit=2").json()
    assert body["count"] == 2 and len(body["runs"]) == 2


def test_run_detail_returns_full_trace_and_404s(client):
    run_id = client.post("/review", json={"text": TEXT}).json()["run_id"]
    r = client.get(f"/runs/{run_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["run_id"] == run_id and body["trace"]["schema"] == 2
    assert {"plain", "spend", "diagnostics"} <= set(body)

    for bad in (str(uuid.uuid4()), "not-a-uuid"):
        r = client.get(f"/runs/{bad}")
        assert r.status_code == 404 and r.json() == {"detail": "run not found"}


@pytest.mark.postgres
def test_runs_persist_and_read_back_from_postgres(client, monkeypatch, pg):  # noqa: F811
    monkeypatch.setattr(main, "_repo", pg)
    response = client.post("/analyze", json={"text": TEXT})
    assert response.status_code == 200, response.text
    run_id = response.json()["trace"]["run_id"]

    trace.RECENT_RUNS.clear()  # the database must be the only source now
    listing = client.get("/runs").json()
    assert listing["source"] == "postgres"
    assert run_id in {row["run_id"] for row in listing["runs"]}

    detail = client.get(f"/runs/{run_id}")
    assert detail.status_code == 200 and detail.json()["trace"]["schema"] == 2


def test_health_keeps_backward_compatible_keys(client):
    h = client.get("/health").json()
    assert h["status"] == "ok"
    assert {"repo", "write_gated", "type_model", "embeddings"} <= set(h)
    assert isinstance(h["repo"], str) and isinstance(h["embeddings"], str)


def test_health_reports_runtime_roadmap_providers_db_and_spend(client):
    h = client.get("/health").json()
    assert h["runtime_mode"] == "hosted_api"
    assert h["roadmap"] == {"local_only_edition": "planned", "word_addin": "planned"}
    providers = h["providers"]
    assert providers["openrouter"]["configured"] is False and providers["openrouter"]["embed_model"] is None  # Decision 51: nothing selects it
    assert providers["typesafe"]["configured"] is False and providers["typesafe"]["model"]
    assert h["db"]["connected"] is False  # the in-memory repo has no connection
    assert set(h["spend"]) == set(spend.budget_headroom(None))


def test_health_never_leaks_provider_secrets(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret-999")
    monkeypatch.setenv("TYPESAFE_API_KEY", "ts-secret-999")
    r = client.get("/health")
    assert r.status_code == 200
    providers = r.json()["providers"]
    assert providers["openrouter"]["configured"] is True
    assert providers["typesafe"]["configured"] is True
    assert "sk-or-secret-999" not in r.text and "ts-secret-999" not in r.text


class _BoomConn:
    def execute(self, *args, **kwargs):
        raise psycopg.OperationalError("postgresql://secret-user:pass@db.internal/q")


class _HealthDbDownRepo(MemoryRepo):
    name = "db-down double"
    conn = _BoomConn()


def test_health_survives_db_down_without_leaking_the_dsn(client, monkeypatch):
    monkeypatch.setattr(main, "_repo", _HealthDbDownRepo())
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["db"]["connected"] is False
    assert r.json()["db"]["error"] == "db_offline"
    assert "secret-user" not in r.text and "db.internal" not in r.text and "postgresql://" not in r.text
