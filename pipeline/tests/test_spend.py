"""Physical-attempt accounting tests. All sends use in-process fake provider responses."""
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from json import dumps
from pathlib import Path
from threading import Event

import httpx
import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from pipeline import spend
from pipeline.models.systemone import HttpTransport, SystemOne


@pytest.fixture
def ledger_db(monkeypatch):
    dsn = os.getenv("QUANTIFY_TEST_ACCOUNTING_DSN")
    if not dsn:
        pytest.skip("QUANTIFY_TEST_ACCOUNTING_DSN must name an isolated loopback PostgreSQL database")
    assert conninfo_to_dict(dsn).get("host") in {"127.0.0.1", "::1"}
    schema = "scratch_spend_" + uuid.uuid4().hex
    monkeypatch.setattr(spend, "CAP_USD", 10)

    def connect():
        return psycopg.connect(dsn, options=f"-csearch_path={schema}", connect_timeout=3, autocommit=True)

    with psycopg.connect(dsn, connect_timeout=3, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            with connect() as conn, conn.transaction():
                migrations = Path(__file__).resolve().parents[1] / "db" / "migrations"
                for name in ("0008_spend_event.sql", "0009_run_trace.sql", "0011_spend_attempt.sql"):
                    conn.execute((migrations / name).read_text(encoding="utf-8"))
            with connect() as observer:
                yield spend.Ledger(connect), observer, dsn, schema
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


JEV = ("typesafe", "jev-1.14.0")
GATEWAY = ("vercel-ai-gateway", "alibaba/qwen3-embedding-0.6b")
CLASSIFY = ("openrouter", "scaledown/classify-1")


def reply(usage, status=200, **extra):
    return httpx.Response(status, json={"usage": usage, **extra}, headers={"retry-after": "0"})


@pytest.mark.parametrize(("provider", "usage", "state", "basis", "cost"), [
    (JEV, {"input_tokens": 0}, "accounted", "list_price", "0"),
    (JEV, {"input_tokens": 1_000_000}, "accounted", "list_price", "0.042"),
    (JEV, {"input_tokens": 0, "prompt_tokens": 1_000_000}, "accounted", "list_price", "0"),
    (JEV, {"cost": 0}, "accounted", "reported", "0"),
    (JEV, {"cost": "0.0123456712", "input_tokens": "invalid"}, "accounted", "reported", "0.0123456712"),
    (JEV, {"input_tokens": False}, "unknown", "unpriced", None),
    (JEV, {"input_tokens": -1, "cost": "-1"}, "unknown", "unpriced", None),
    (JEV, {"input_tokens": 1.2, "cost": "NaN"}, "unknown", "unpriced", None),
    (JEV, {"cost": "1e-999999999"}, "unknown", "unpriced", None),
    (JEV, {"output_tokens": 10, "cost": "Infinity"}, "unknown", "partial", "0"),
    (JEV, None, "unknown", "unpriced", None),
    (JEV, [], "unknown", "unpriced", None),
    (GATEWAY, {"prompt_tokens": 80}, "accounted", "list_price", "0.0000008"),
    (CLASSIFY, {"input_tokens": 1_000_000}, "unknown", "partial", "0.04"),
    (CLASSIFY, {"input_tokens": 1_000_000, "output_tokens": 7}, "unknown", "partial", "0.04"),
    (CLASSIFY, {"input_tokens": 1_000_000, "output_tokens": 0}, "accounted", "list_price", "0.04"),
    (("new-provider", "new-model"), {"input_tokens": 1, "output_tokens": 0}, "unknown", "unpriced", None),
    # Input-only endpoints (OpenRouter embeddings / rerank): the live body carries a reported cost, and the
    # list-price fallback needs the model in PRICES plus a token count taken from `total_tokens`.
    (("openrouter", "qwen/qwen3-embedding-4b"), {"prompt_tokens": 1_000_000, "total_tokens": 1_000_000},
     "accounted", "list_price", "0.02"),
    (("openrouter", "cohere/rerank-5-fast"), {"total_tokens": 1_000_000}, "accounted", "list_price", "0.02"),
    (("openrouter", "cohere/rerank-5-fast"), {"total_tokens": 5, "cost": 1e-07}, "accounted", "reported", "1E-7"),
    (("openrouter", "qwen/qwen3-embedding-4b"), {"usage": None}, "unknown", "unpriced", None),
    (("openrouter", "qwen/qwen3-embedding-4b"), {"total_tokens": -1}, "unknown", "unpriced", None),
    # An override to an unpriced model stays unpriced rather than borrowing another model's price.
    (("openrouter", "other/rerank-1"), {"total_tokens": 1_000_000}, "unknown", "unpriced", None),
])
def test_receipt_usage_validation(provider, usage, state, basis, cost):
    receipt = spend._receipt(*provider, {"usage": usage}, success=True)
    assert (receipt.state, receipt.cost_basis, receipt.cost_usd) == (state, basis, Decimal(cost) if cost is not None else None)


def test_usage_tokens_reads_an_input_only_total_but_never_overrides_a_split():
    assert spend.usage_tokens({"total_tokens": 5}) == (5, None)  # rerank: no split at all
    assert spend.usage_tokens({"prompt_tokens": 2, "total_tokens": 2}) == (2, None)
    assert spend.usage_tokens({"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5}) == (2, 3)
    assert spend.usage_tokens({"input_tokens": 0, "total_tokens": 9}) == (0, None)  # a split always wins
    assert spend.usage_tokens({"total_tokens": True}) == (None, None)
    assert spend.usage_tokens({"total_tokens": 2**63}) == (None, None)
    assert spend.usage_tokens(None) == (None, None)


def test_paid_openrouter_endpoints_are_priced_for_the_cap_fallback():
    # The live bodies report usage.cost, so these rows only price the fallback. Without them a 200 that omits
    # the cost settles unpriced, spend_usage projects 0, and the monthly cap cannot see the call.
    for model in ("qwen/qwen3-embedding-4b", "cohere/rerank-5-fast"):
        assert spend.PRICES[("openrouter", model)] == (0.02, 0.0)
        receipt = spend._receipt("openrouter", model, {"usage": {"total_tokens": 1_000_000}}, success=True)
        assert (receipt.state, receipt.cost_usd) == ("accounted", Decimal("0.02"))


@pytest.mark.parametrize("retry_status", [429, 503])
def test_physical_retries_commit_before_each_send(ledger_db, monkeypatch, retry_status):
    ledger, observer, _, _ = ledger_db
    monkeypatch.setenv("TYPESAFE_API_KEY", "fake-token")
    calls = []

    def post(*args, **kwargs):
        visible = observer.execute(
            "SELECT attempt_id, state FROM spend_attempt WHERE run_id=%s ORDER BY admitted_at", (r.id,),
        ).fetchall()
        assert [state for _, state in visible] == (["pending"] if not calls else ["unknown", "pending"])
        calls.append(visible[-1][0])
        return reply(None, retry_status) if len(calls) == 1 else reply({"input_tokens": 1_000_000}, answers={})

    monkeypatch.setattr(httpx, "post", post)
    with spend.run("/score", ledger) as r:
        assert HttpTransport("jev").post({})["answers"] == {}
    assert len(set(calls)) == 2
    assert r.summary() == {
        "run_id": r.id, "cost_usd": 0.042, "calls": 1, "attempts": 2, "pending_attempts": 0,
        "unknown_attempts": 1, "pending_stages": [], "unknown_stages": ["jev"],
        "accounting_status": "unknown", "cost_complete": False,
        "by_model": [{"provider": "typesafe", "model": "jev-1.14.0", "calls": 1, "input_tokens": 1_000_000,
                      "output_tokens": 0, "cost_usd": 0.042, "cost_basis": "list_price"}],
    }


def test_exhausted_retry_never_waits_after_final_attempt(ledger_db, monkeypatch):
    ledger, observer, _, _ = ledger_db
    monkeypatch.setenv("TYPESAFE_API_KEY", "fake-token")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: reply(None, 503))
    waits = []
    monkeypatch.setattr(spend, "retry_wait", lambda delay: waits.append(delay) or True)
    with spend.run("/score", ledger):
        with pytest.raises(RuntimeError, match="after 5 tries"):
            HttpTransport("jev").post({})
    assert waits == [0.0] * 4
    assert observer.execute("SELECT count(*), count(DISTINCT attempt_id) FROM spend_attempt").fetchone() == (5, 5)


def test_stopping_stage_interrupts_provider_backoff(ledger_db, monkeypatch):
    ledger, observer, _, _ = ledger_db
    monkeypatch.setenv("TYPESAFE_API_KEY", "fake-token")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(503, headers={"retry-after": "100"}))
    entered = Event()
    wait = spend.retry_wait
    monkeypatch.setattr(spend, "retry_wait", lambda seconds: entered.set() or wait(seconds))
    with ThreadPoolExecutor(1) as pool, spend.run("/score", ledger) as r:
        stage, future = spend.submit(pool, "jev", HttpTransport("jev").post, {})
        try:
            assert entered.wait(5)
        finally:
            stage.stop()
        with pytest.raises(spend.AdmissionClosed, match="work has closed"):
            future.result(timeout=5)
    assert r.summary()["attempts"] == r.summary()["unknown_attempts"] == 1
    assert observer.execute("SELECT state, reason FROM spend_attempt").fetchall() == [("unknown", "provider_status")]


@pytest.mark.parametrize(("observation", "reason"), [
    ("timeout", "transport_timeout"), ("lost_reply", "transport_error"), ("malformed", "malformed_response"),
    ("malformed_usage", "usage_unavailable"), ("bad_status", "provider_status"),
])
def test_unknown_and_unobserved_usage(ledger_db, observation, reason):
    ledger, observer, _, _ = ledger_db

    def send():
        if observation == "timeout":
            raise httpx.ReadTimeout("fake")
        if observation == "lost_reply":
            raise httpx.RemoteProtocolError("fake")
        if observation == "malformed":
            return httpx.Response(200, content=b"{")
        return reply("invalid", 200 if observation == "malformed_usage" else 402)

    with spend.run("/score", ledger) as r:
        if observation in {"timeout", "lost_reply"}:
            with pytest.raises(httpx.TransportError):
                spend.http_attempt(*JEV, send)
        else:
            spend.http_attempt(*JEV, send)
    assert r.summary()["accounting_status"] == "unknown"
    assert observer.execute("SELECT state, reason, input_tokens, output_tokens, cost_usd FROM spend_attempt").fetchone() == (
        "unknown", reason, None, None, None,
    )


def test_usage_survives_bad_output_and_bad_usage_does_not_break_good_output(ledger_db, monkeypatch):
    ledger, observer, _, _ = ledger_db
    monkeypatch.setenv("TYPESAFE_API_KEY", "fake-token")
    responses = iter([reply({"cost": 0}), reply([], answers={"q": {"noul": 0.5}})])
    monkeypatch.setattr(httpx, "post", lambda *a, **k: next(responses))
    with spend.run("/score", ledger) as r:
        client = SystemOne(HttpTransport("jev"))
        with pytest.raises(KeyError):
            client.ask({}, {})
        assert client.noul("", {}) == 0.5
    assert observer.execute("SELECT state, cost_usd, cost_basis FROM spend_attempt ORDER BY admitted_at").fetchall() == [
        ("accounted", Decimal(0), "reported"), ("unknown", None, "unpriced"),
    ]
    assert r.summary()["calls"] == 2 and r.summary()["unknown_attempts"] == 1


def test_structured_output_repair_uses_a_new_physical_attempt(ledger_db, monkeypatch):
    from pipeline.models.extract_local import ScaleDownExtractor

    ledger, observer, _, _ = ledger_db
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-token")
    contents = iter(["invalid", dumps({"parties": [], "dates": [], "amounts": [], "outcome": None})])
    monkeypatch.setattr(httpx, "post", lambda *a, **k: reply(
        {"cost": "0.01"}, choices=[{"message": {"content": next(contents)}}],
    ))
    with spend.run("/analyze", ledger) as r:
        assert ScaleDownExtractor().extract("x")["valid_json"]
    assert r.summary()["attempts"] == 2 and r.summary()["cost_usd"] == 0.02
    assert observer.execute("SELECT count(DISTINCT attempt_id), min(state), max(state) FROM spend_attempt").fetchone() == (
        2, "accounted", "accounted",
    )


@pytest.mark.parametrize("acknowledgement_lost", [False, True])
def test_unconfirmed_admission_prevents_dispatch(ledger_db, monkeypatch, caplog, acknowledgement_lost):
    ledger, observer, _, _ = ledger_db
    real_query = ledger._query

    def fail(query, params=()):
        if acknowledgement_lost:
            real_query(query, params)
        raise psycopg.OperationalError("credential-canary")

    monkeypatch.setattr(ledger, "_query", fail)
    with spend.run("/score", ledger) as r:
        with pytest.raises(spend.AdmissionClosed, match="accounting is unavailable"):
            spend.http_attempt(*JEV, lambda: pytest.fail("unconfirmed admission reached transport"))
    assert r.summary()["accounting_status"] == "unavailable"
    assert r.summary()["attempts"] == 0
    assert observer.execute("SELECT state FROM spend_attempt").fetchall() == ([("pending",)] if acknowledgement_lost else [])
    assert "credential-canary" not in caplog.text and r.id in caplog.text


@pytest.mark.parametrize("fail_first_only", [True, False])
def test_settlement_reuses_same_attempt_after_lost_ack(ledger_db, monkeypatch, fail_first_only):
    ledger, observer, _, _ = ledger_db
    query_original = ledger._query
    commits = []
    sends = []

    def query(statement, params=()):
        row = query_original(statement, params)
        if "UPDATE spend_attempt" in statement:
            commits.append(params[-1])
            if len(commits) == 1 or not fail_first_only:
                raise psycopg.OperationalError("lost acknowledgement")
        return row

    monkeypatch.setattr(ledger, "_query", query)
    with spend.run("/score", ledger) as r:
        spend.http_attempt(*JEV, lambda: sends.append(1) or reply({"cost": "0.12"}))
    assert sends == [1] and len(commits) == 2 and len(set(commits)) == 1
    assert r.summary()["accounting_status"] == ("complete" if fail_first_only else "unavailable")
    assert r.summary()["cost_usd"] == (0.12 if fail_first_only else 0)
    assert observer.execute("SELECT cost_usd, calls FROM spend_run").fetchall() == [(Decimal("0.12"), 1)]


def test_failed_settlement_pending_and_next_attempt_rechecks_database(ledger_db, monkeypatch):
    ledger, observer, _, _ = ledger_db
    original = ledger._query
    queries = []

    def fail(statement, params=()):
        queries.append(statement)
        if len(queries) > 1:
            raise psycopg.OperationalError("fake unavailable ledger")
        return original(statement, params)

    monkeypatch.setattr(ledger, "_query", fail)
    with spend.run("/score", ledger) as r:
        spend.http_attempt(*JEV, lambda: reply({"cost": "0.12"}))
        with pytest.raises(spend.AdmissionClosed):
            spend.http_attempt(*JEV, lambda: pytest.fail("unavailable ledger permitted another send"))
    assert r.summary()["accounting_status"] == "unavailable" and r.summary()["pending_attempts"] == 1
    assert observer.execute("SELECT state, cost_usd FROM spend_attempt").fetchone() == ("pending", None)
    assert len(queries) == 3  # once unavailable, this run cannot enter admission again
    with spend.run("/score", ledger) as blocked:
        with pytest.raises(spend.AdmissionClosed):
            spend.http_attempt(*JEV, lambda: pytest.fail("unconfirmed settlement let a fresh run dispatch"))
    assert blocked.summary()["accounting_status"] == "unavailable"
    monkeypatch.setattr(ledger, "_query", original)
    with spend.run("/score", ledger) as fresh:
        spend.http_attempt(*JEV, lambda: reply({"cost": 0}))
    assert fresh.summary()["accounting_status"] == "complete"
    assert observer.execute("SELECT sum(cost_usd), count(*) FROM spend_attempt").fetchone() == (Decimal("0.12"), 2)


def test_first_and_later_total_failures_fail_closed(ledger_db, monkeypatch, caplog):
    ledger, observer, _, _ = ledger_db
    original = ledger._query

    def fail(*args):
        raise psycopg.OperationalError("credential-canary")

    for expected in (None, Decimal("1.25")):
        monkeypatch.setattr(ledger, "_query", fail)
        with spend.run("/score", ledger) as r:
            assert spend.cap_reached(ledger)
            with pytest.raises(spend.AdmissionClosed):
                spend.http_attempt(*JEV, lambda: pytest.fail("failed total still admitted"))
        assert ledger.last_total == expected and r.summary()["accounting_status"] == "unavailable"
        monkeypatch.setattr(ledger, "_query", original)
        if expected is None:
            observer.execute("""
                INSERT INTO spend_event (run_id, route, provider, model, calls, cost_usd, cost_basis)
                VALUES (%s, '/score', 'typesafe', 'legacy', 1, 1.25, 'reported')
            """, (uuid.uuid4(),))
            assert not spend.cap_reached(ledger)
    assert "credential-canary" not in caplog.text


def test_rollups_include_legacy_and_attribute_late_usage_to_admission_month(ledger_db, monkeypatch):
    ledger, observer, _, _ = ledger_db
    legacy = uuid.uuid4()
    observer.execute("""
        INSERT INTO spend_event (run_id, route, provider, model, calls, input_tokens, cost_usd, cost_basis)
        VALUES (%s, '/score', 'typesafe', 'legacy', 2, 20, 1.25, 'reported')
    """, (legacy,))
    with spend.run("/score", ledger) as r:
        attempt = r.admit(*JEV, None, "jev")
        observer.execute("""
            UPDATE spend_attempt SET admitted_at =
              (date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '1 second'
            WHERE run_id = %s
        """, (r.id,))
        first = r.close()
    receipt = spend.Receipt("accounted", "usage", 1_000_000, None, Decimal("0.042"), "list_price", True)
    assert ledger.settle(attempt, receipt) == receipt
    assert ledger.settle(attempt, receipt) == receipt
    assert first == r.summary() and first["accounting_status"] == "pending"
    assert observer.execute("SELECT count(*) FROM spend_event").fetchone() == (1,)
    assert observer.execute("SELECT calls, cost_usd FROM spend_run ORDER BY at").fetchall() == [
        (1, Decimal("0.042")), (2, Decimal("1.25")),
    ]
    assert observer.execute("SELECT calls, cost_usd FROM spend_daily ORDER BY day").fetchall() == [
        (1, Decimal("0.042")), (2, Decimal("1.25")),
    ]
    assert spend.month_to_date(observer) == Decimal("1.25")
    monkeypatch.setattr(spend, "CAP_USD", 1.2)
    with spend.run("/score", ledger) as capped:
        assert spend.cap_reached(ledger)
        with pytest.raises(spend.AdmissionClosed, match="cap reached"):
            spend.http_attempt(*JEV, lambda: pytest.fail("capped run dispatched"))
    assert capped.summary()["accounting_status"] == "complete" and capped.summary()["cost_usd"] == 0


def test_stale_pending_survives_process_death(ledger_db):
    ledger, observer, dsn, schema = ledger_db
    script = """
import os
import psycopg
from pipeline import spend
ledger = spend.Ledger(lambda: psycopg.connect(os.environ['QUANTIFY_TEST_ACCOUNTING_DSN'],
    options='-csearch_path=' + os.environ['QUANTIFY_TEST_ACCOUNTING_SCHEMA'], autocommit=True))
with spend.run('/score', ledger):
    spend.http_attempt('typesafe', 'jev-1.14.0', lambda: os._exit(17))
"""
    result = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, check=False, timeout=15,
                            env={**os.environ, "QUANTIFY_TEST_ACCOUNTING_DSN": dsn, "QUANTIFY_TEST_ACCOUNTING_SCHEMA": schema,
                                 "SPEND_CAP_USD": "10"})
    assert result.returncode == 17, result.stderr
    assert observer.execute("SELECT state FROM spend_attempt_status").fetchall() == [("pending",)]
    observer.execute("UPDATE spend_attempt SET admitted_at = clock_timestamp() - interval '6 minutes'")
    assert observer.execute("SELECT state, reason FROM spend_attempt_status").fetchall() == [("unknown", "completion_unobserved")]
    assert observer.execute("SELECT attempts, unknown_attempts FROM spend_attempt_activity").fetchall() == [(1, 1)]
    assert observer.execute("SELECT state, finished_at FROM spend_attempt").fetchall() == [("pending", None)]
    with spend.run("/score", ledger) as r:
        assert spend.cap_reached(ledger)
        with pytest.raises(spend.AdmissionClosed):
            spend.http_attempt(*JEV, lambda: pytest.fail("unresolved stale admission permitted dispatch"))
    assert r.summary()["accounting_status"] == "unavailable"


def test_closed_during_admission_settles_as_not_sent(ledger_db, monkeypatch):
    ledger, observer, _, _ = ledger_db
    reserved, release = Event(), Event()
    original = ledger.reserve

    def hold(attempt):
        admitted = original(attempt)
        reserved.set()
        assert release.wait(5)
        return admitted

    monkeypatch.setattr(ledger, "reserve", hold)
    with ThreadPoolExecutor(1) as pool, spend.run("/score", ledger) as r:
        stage, future = spend.submit(pool, "jev", spend.http_attempt, *JEV, lambda: pytest.fail("closed stage dispatched"))
        try:
            assert reserved.wait(5)
            stage.stop()
            snapshot = r.close()
        finally:
            release.set()
        with pytest.raises(spend.AdmissionClosed):
            future.result(timeout=5)
    assert snapshot["pending_stages"] == ["jev"] and snapshot["attempts"] == 0
    assert observer.execute("SELECT state, reason FROM spend_attempt").fetchall() == [("not_sent", "stage_closed")]


def test_carry_isolates_concurrent_runs(ledger_db):
    ledger, observer, _, _ = ledger_db

    def do_run():
        with spend.run("/score", ledger) as r:
            with ThreadPoolExecutor(2) as workers:
                sends = [spend.submit(workers, "jev", spend.http_attempt, *JEV, lambda: reply({"cost": "0.01"}))[1]
                         for _ in range(2)]
                for future in sends:
                    future.result(timeout=5)
        return r.summary()

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: do_run(), range(3)))
    assert len({r["run_id"] for r in results}) == 3
    assert all((r["accounting_status"], r["attempts"], r["cost_usd"]) == ("complete", 2, 0.02) for r in results)
    assert observer.execute("SELECT count(*), count(DISTINCT attempt_id), count(DISTINCT run_id) FROM spend_attempt").fetchone() == (6, 6, 3)


def test_missing_ledger_blocks_only_provider_dispatch():
    with spend.run("/score") as local:
        pass
    assert local.summary()["accounting_status"] == "complete"
    with spend.run("/score") as r:
        with pytest.raises(spend.AdmissionClosed, match="accounting is unavailable"):
            spend.http_attempt(*JEV, lambda: pytest.fail("sent without a ledger"))
    assert r.summary()["accounting_status"] == "unavailable"


def test_zero_cap_blocks_transport_even_outside_a_run(monkeypatch):
    monkeypatch.setattr(spend, "CAP_USD", 0)
    with pytest.raises(spend.AdmissionClosed, match="cap reached"):
        spend.http_attempt(*JEV, lambda: pytest.fail("unmetered zero-cap transport dispatched"))


# ---- OpenRouter prices, SQLite defect budget, unified headroom ------------------------------------------------------------

def _sqlite_ledger(path, rows):
    import sqlite3
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE calls (id INTEGER PRIMARY KEY, request_hash TEXT, bound_tokens INTEGER, reserved_usd REAL, "
                     "status TEXT, used_tokens INTEGER)")
        conn.executemany("INSERT INTO calls(request_hash, bound_tokens, reserved_usd, status, used_tokens) VALUES ('h', 1, ?, ?, ?)", rows)
    return path


@pytest.mark.parametrize(("model", "usage", "cost"), [
    ("qwen/qwen3-embedding-4b", {"prompt_tokens": 1_000_000}, "0.02"),
    ("qwen/qwen3-embedding-4b", {"prompt_tokens": 500_000, "completion_tokens": 0}, "0.01"),
    ("cohere/rerank-5-fast", {"input_tokens": 1_000_000, "output_tokens": 0}, "0.02"),
])
def test_openrouter_hosted_model_list_prices(model, usage, cost):
    assert spend.PRICES[("openrouter", model)] == (0.02, 0.0)
    receipt = spend._receipt("openrouter", model, {"usage": usage}, success=True)
    assert (receipt.state, receipt.cost_basis, receipt.cost_usd) == ("accounted", "list_price", Decimal(cost))


def test_openrouter_reported_cost_beats_the_list_price():
    receipt = spend._receipt("openrouter", "qwen/qwen3-embedding-4b", {"usage": {"prompt_tokens": 1_000_000, "cost": 0.5}}, True)
    assert (receipt.cost_basis, receipt.cost_usd) == ("reported", Decimal("0.5"))


def test_sqlite_budget_status_without_a_file_is_not_started_and_creates_nothing(tmp_path):
    path = tmp_path / "sub" / "budget.sqlite"
    got = spend.sqlite_budget_status(path, 2.0)
    assert got == {"configured": True, "limit_usd": 2.0, "spent_or_reserved_usd": 0.0, "remaining_usd": 2.0, "calls": 0,
                   "uncertain_calls": 0, "status": "not_started"}
    assert not path.parent.exists()
    off = spend.sqlite_budget_status(path, None)
    assert off["configured"] is False and off["limit_usd"] is None and off["remaining_usd"] is None and off["status"] == "unconfigured"
    for bad in (0, -1, float("nan")):
        assert spend.sqlite_budget_status(path, bad)["configured"] is False


def test_sqlite_budget_status_reads_the_env_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("DEFECT_BUDGET_LEDGER", str(_sqlite_ledger(tmp_path / "b.sqlite", [(0.1, "pending", None)])))
    monkeypatch.setenv("DEFECT_BUDGET_USD", "1")
    got = spend.sqlite_budget_status()
    assert got["configured"] and got["limit_usd"] == 1.0 and got["calls"] == 1 and got["status"] == "uncertain"
    monkeypatch.setenv("DEFECT_BUDGET_USD", "junk")
    assert spend.sqlite_budget_status()["configured"] is False


def test_sqlite_budget_status_counts_completed_tokens_and_reservations(tmp_path):
    rows = [(9.0, "completed", 1_000_000), (0.5, "rejected", None), (9.0, "completed", 0)]
    path = _sqlite_ledger(tmp_path / "b.sqlite", rows)
    got = spend.sqlite_budget_status(path, 1.0)
    assert got["calls"] == 3 and got["uncertain_calls"] == 0 and got["status"] == "ok"
    assert got["spent_or_reserved_usd"] == pytest.approx(0.042 + 0.5)  # completed: tokens x price; rejected: its reservation
    assert got["remaining_usd"] == pytest.approx(1.0 - 0.542)
    full = spend.sqlite_budget_status(path, 0.5)
    assert full["status"] == "limit_reached" and full["remaining_usd"] == 0.0


def test_sqlite_budget_status_flags_uncertain_calls_and_never_writes(tmp_path):
    path = _sqlite_ledger(tmp_path / "b.sqlite", [(0.1, "pending", None), (0.1, "unknown", None), (0.1, "completed", 10)])
    before = path.read_bytes()
    got = spend.sqlite_budget_status(path, 5.0)
    assert got["uncertain_calls"] == 2 and got["status"] == "uncertain"
    assert path.read_bytes() == before
    assert not list(tmp_path.glob("*-journal")) and not list(tmp_path.glob("*-wal"))


def test_sqlite_budget_status_tolerates_an_empty_or_corrupt_file(tmp_path):
    import sqlite3
    empty = tmp_path / "empty.sqlite"
    sqlite3.connect(empty).close()
    assert spend.sqlite_budget_status(empty, 1.0)["status"] == "not_started"
    bad = tmp_path / "bad.sqlite"
    bad.write_bytes(b"this is not a database" * 50)
    assert spend.sqlite_budget_status(bad, 1.0)["status"] == "unavailable"


def _headroom_ledger(total, stale=False, unconfirmed=False):
    class L(spend.Ledger):
        def _query(self, query, params=()):
            return Decimal(str(total)), stale
    ledger = L(lambda: None)
    if unconfirmed:
        ledger._unconfirmed[spend.Attempt("r", "a", "/x", "s", "p", "m")] = spend.Receipt("unknown", "x")
    return ledger


def test_budget_headroom_without_a_ledger_is_unavailable_and_carries_the_defect_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(spend, "CAP_USD", 10)
    out = spend.budget_headroom(None, defect_ledger_path=tmp_path / "none.sqlite", defect_limit_usd=3)
    assert out["monthly_status"] == "unavailable" and out["monthly_spent_usd"] is None and out["monthly_remaining_usd"] is None
    assert out["monthly_cap_usd"] == 10 and out["defect"]["status"] == "not_started" and out["defect"]["limit_usd"] == 3.0


def test_budget_headroom_never_raises_when_the_database_is_down(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(spend, "CAP_USD", 10)

    def down():
        raise ConnectionError("postgresql://user:hunter2@host/db")
    out = spend.budget_headroom(spend.Ledger(down), defect_ledger_path=tmp_path / "n.sqlite")
    assert out["monthly_status"] == "unavailable"
    assert "hunter2" not in dumps(out) and "hunter2" not in caplog.text


@pytest.mark.parametrize(("total", "stale", "unconfirmed", "status", "remaining"), [
    ("2.5", False, False, "ok", 7.5),
    ("10", False, False, "cap_reached", 0.0),
    ("12.5", False, False, "cap_reached", 0.0),
    ("2.5", True, False, "reconciliation_needed", 7.5),
    ("2.5", False, True, "reconciliation_needed", 7.5),
])
def test_budget_headroom_monthly_states(tmp_path, monkeypatch, total, stale, unconfirmed, status, remaining):
    monkeypatch.setattr(spend, "CAP_USD", 10)
    out = spend.budget_headroom(_headroom_ledger(total, stale, unconfirmed), defect_ledger_path=tmp_path / "n.sqlite")
    assert (out["monthly_status"], out["monthly_remaining_usd"]) == (status, remaining) and out["monthly_spent_usd"] == float(total)


def test_budget_headroom_zero_cap_reads_as_cap_reached(tmp_path, monkeypatch):
    monkeypatch.setattr(spend, "CAP_USD", 0)
    out = spend.budget_headroom(_headroom_ledger("0"), defect_ledger_path=tmp_path / "n.sqlite")
    assert out["monthly_status"] == "cap_reached" and out["monthly_cap_usd"] == 0.0


def test_budget_headroom_reports_both_ledgers_without_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(spend, "CAP_USD", 10)
    path = _sqlite_ledger(tmp_path / "b.sqlite", [(0.2, "completed", 1_000_000)])
    out = spend.budget_headroom(_headroom_ledger("1"), defect_ledger_path=path, defect_limit_usd=5)
    assert out["monthly_status"] == "ok" and out["defect"]["status"] == "ok" and out["defect"]["calls"] == 1
    assert set(out) == {"monthly_cap_usd", "monthly_spent_usd", "monthly_remaining_usd", "monthly_status", "defect"}
    assert str(tmp_path) not in dumps(out)


def test_budget_headroom_against_a_real_ledger(ledger_db):
    ledger, _, _, _ = ledger_db
    assert spend.budget_headroom(ledger)["monthly_status"] == "ok"
    attempt = spend.Attempt(str(uuid.uuid4()), str(uuid.uuid4()), "/score", "s", "openrouter", "qwen/qwen3-embedding-4b")
    assert ledger.reserve(attempt)
    assert spend.budget_headroom(ledger)["monthly_status"] == "ok"  # a fresh pending attempt is not yet stale
    ledger.settle(attempt, spend.Receipt("accounted", "usage", 1, 0, Decimal("10"), "reported", True))
    got = spend.budget_headroom(ledger)
    assert got["monthly_status"] == "cap_reached" and got["monthly_spent_usd"] == 10.0
