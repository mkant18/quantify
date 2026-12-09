"""Reproduce a late /score settlement using a temporary schema and one fake provider response."""
import concurrent.futures
import json
import os
import sys
import uuid
from decimal import Decimal
from pathlib import Path
from threading import Event
from unittest.mock import patch

import httpx
import psycopg
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from api import main, repo as routes
from api.repo import PgRepo
from pipeline import spend

dsn = os.environ["QUANTIFY_TEST_ACCOUNTING_DSN"]
assert conninfo_to_dict(dsn).get("host") in {"127.0.0.1", "::1"}
output = Path(sys.argv[1])
if output.exists():
    raise FileExistsError(output)
schema = "scratch_evidence_" + uuid.uuid4().hex


def connect():
    return psycopg.connect(dsn, options=f"-csearch_path={schema}", autocommit=True, connect_timeout=3)


def replay(conn):
    ready, release, settled = Event(), Event(), Event()
    observed_during_send = []
    ledger = spend.Ledger(connect)
    repo = PgRepo(conn, embedder=False, spend_ledger=ledger)
    repo._encoder = type("StructuralEncoder", (), {"name": "fixture", "labels": ["fixture"]})()

    def match(text):
        repo._corroborate(text, "fixture")
        return None

    repo.match = match
    real_settle = ledger.settle
    real_wait = concurrent.futures.wait

    def wait(futures, timeout=None):
        assert ready.wait(5)
        return real_wait(futures, timeout=0)

    def provider(url, headers, json, timeout):
        with connect() as observer:
            observed_during_send.extend(observer.execute("""
                SELECT run_id, attempt_id, stage, state, cost_usd, admitted_at
                FROM spend_attempt
            """).fetchall())
        ready.set()
        assert release.wait(5)
        return httpx.Response(200, json={
            "usage": {"input_tokens": 1_000_000},
            "answers": {"clause_type": {"choice": "fixture", "probabilities": {"fixture": 1}}},
        }, request=httpx.Request("POST", url))

    def settle(attempt, receipt):
        result = real_settle(attempt, receipt)
        assert result is not None
        assert real_settle(attempt, receipt) == result
        settled.set()
        return result

    with patch.dict(os.environ, {"TYPESAFE_API_KEY": "fake-token"}), patch.object(spend, "CAP_USD", 10), \
         patch.object(main, "_repo", repo), patch.object(routes, "_paid_call_allowed", lambda: True), \
         patch.object(concurrent.futures, "wait", wait), patch.object(httpx, "post", provider), \
         patch.object(ledger, "settle", settle):
        try:
            with TestClient(main.app) as client:
                response = client.post("/score", json={"text": "x x x x x x x"})
            assert response.status_code == 200, response.text
            snapshot = response.json()["spend"]
            assert snapshot["accounting_status"] == "pending" and snapshot["cost_usd"] == 0
            assert snapshot == response.json()["trace"]["spend"]
        finally:
            release.set()
            assert settled.wait(5)
    attempt = conn.execute("""
        SELECT run_id, attempt_id, stage, provider, model, state, reason, input_tokens, output_tokens,
               cost_usd, cost_basis, admitted_at, finished_at FROM spend_attempt
    """).fetchone()
    rollup = conn.execute("SELECT run_id, calls, input_tokens, cost_usd FROM spend_run").fetchone()
    trace_snapshot = conn.execute("SELECT trace->'spend' FROM run_trace").fetchone()[0]
    assert observed_during_send[0][3] == "pending"
    assert attempt[5] == "accounted" and rollup[1:] == (1, 1_000_000, Decimal("0.042"))
    assert trace_snapshot == snapshot
    security = conn.execute("""
        SELECT relname, relrowsecurity, reloptions FROM pg_class
        WHERE relnamespace = current_schema()::regnamespace
          AND relname IN ('spend_attempt', 'spend_event', 'spend_usage', 'spend_attempt_activity',
                          'spend_attempt_status', 'spend_run', 'spend_daily')
        ORDER BY relname
    """).fetchall()
    return {
        "provider_sends": len(observed_during_send),
        "real_provider_sends": 0,
        "before_reply_columns": ["run_id", "attempt_id", "stage", "state", "cost_usd", "admitted_at"],
        "committed_attempt_visible_before_fake_provider_reply": observed_during_send,
        "http_status": response.status_code,
        "response_snapshot": snapshot,
        "persisted_trace_snapshot_after_late_settlement": trace_snapshot,
        "terminal_attempt_columns": ["run_id", "attempt_id", "stage", "provider", "model", "state", "reason",
                                     "input_tokens", "output_tokens", "cost_usd", "cost_basis", "admitted_at", "finished_at"],
        "terminal_attempt": attempt,
        "rollup_columns": ["run_id", "calls", "input_tokens", "cost_usd"],
        "rollup_after_settlement_replay": rollup,
        "security_columns": ["relation", "rls", "view_options"],
        "security": security,
    }


with psycopg.connect(dsn, autocommit=True, connect_timeout=3) as admin:
    admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        with connect() as conn:
            migrations = Path("pipeline/db/migrations")
            with conn.transaction():
                for name in ("0008_spend_event.sql", "0009_run_trace.sql", "0011_spend_attempt.sql"):
                    conn.execute((migrations / name).read_text(encoding="utf-8"))
            report = replay(conn)
    finally:
        admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

with output.open("x", encoding="utf-8") as report_file:
    json.dump(report, report_file, default=str, indent=2)
    report_file.write("\n")
