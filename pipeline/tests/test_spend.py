"""Spend meter: per-call arithmetic, thread carry-over, the two metering points, the spend views and the monthly cap."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from decimal import Decimal
from threading import Event

import httpx
import pytest

from pipeline import spend
from pipeline.tests.test_core import db  # noqa: F401  (scratch schema with migrations; skips without Postgres)


def test_record_outside_a_run_does_nothing():
    spend.record("typesafe", "jev-1.14.0", {"input_tokens": 10})  # CLI and bake-offs: no run, no error


def test_list_price_reported_partial_and_unpriced():
    with spend.run("/analyze") as r:
        spend.record("vercel-ai-gateway", "alibaba/qwen3-embedding-0.6b", {"prompt_tokens": 2_000_000})  # $0.01/M
        spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1_000_000})  # $0.042/M
        spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1_000_000, "output_tokens": 50})  # output tokens are free
        spend.record("openrouter", "scaledown/classify-1", {"input_tokens": 1_000_000, "output_tokens": 7})  # output price unknown
        spend.record("openrouter", "scaledown/extract", {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.0123})
        spend.record("somewhere", "new-model", {"input_tokens": 99})
    rows = {(x["provider"], x["model"]): x for x in r.rows()}
    assert rows[("vercel-ai-gateway", "alibaba/qwen3-embedding-0.6b")]["cost_usd"] == pytest.approx(0.02)
    jev = rows[("typesafe", "jev-1.14.0")]
    assert jev["calls"] == 2 and jev["input_tokens"] == 2_000_000 and jev["output_tokens"] == 50
    assert jev["cost_usd"] == pytest.approx(0.084) and jev["cost_basis"] == "list_price"
    sdc = rows[("openrouter", "scaledown/classify-1")]
    assert sdc["cost_usd"] == pytest.approx(0.04) and sdc["cost_basis"] == "partial"  # priced input, unpriced output
    assert rows[("openrouter", "scaledown/extract")]["cost_usd"] == 0.0123 and rows[("openrouter", "scaledown/extract")]["cost_basis"] == "reported"
    assert rows[("somewhere", "new-model")]["cost_basis"] == "unpriced" and rows[("somewhere", "new-model")]["cost_usd"] == 0
    s = r.summary()
    assert s["calls"] == 6 and s["cost_usd"] == pytest.approx(0.02 + 0.084 + 0.04 + 0.0123) and s["run_id"] == r.id
    assert s["cost_complete"] is False and s["pending_stages"] == []


def test_month_to_date_keeps_the_last_total_when_a_read_fails(monkeypatch):
    class Row:
        def fetchone(self):
            return (9.9,)

    class Good:
        def execute(self, *a):
            return Row()

    class Bad:
        def execute(self, *a):
            raise RuntimeError("transient")

    monkeypatch.setattr(spend, "_MONTH", {"at": 0.0, "usd": 0.0})
    assert spend.month_to_date(Good()) == 9.9
    spend._MONTH["at"] = 0.0  # max_age elapsed
    assert spend.month_to_date(Bad()) == 9.9  # a blip must not open the cap
    monkeypatch.setattr(spend, "_MONTH", {"at": 0.0, "usd": 0.0})
    assert spend.month_to_date(Bad()) == 0.0  # never read (table missing): no cap, as documented


@pytest.mark.parametrize("usage", ["oops", {"cost": "abc"}, {"cost": float("nan")}, {"cost": float("inf")}, {"cost": -1},
                                   {"prompt_tokens": "x"}])
def test_record_never_raises_and_never_stores_a_bad_cost(usage):
    with spend.run("/score") as r:
        spend.record("typesafe", "jev-1.14.0", usage)
    s = r.summary()
    assert s["calls"] == 1 and 0 <= s["cost_usd"] < float("inf")


def test_priced_model_without_tokens_or_cost_is_unpriced():
    with spend.run("/score") as r:
        spend.record("typesafe", "jev-1.14.0", None)
    (row,) = r.rows()
    assert row["cost_basis"] == "unpriced" and row["cost_usd"] == 0 and row["calls"] == 1
    assert r.summary()["cost_complete"] is False


def test_pending_timeout_marks_spend_and_trace_incomplete_until_request_snapshot():
    started, release = Event(), Event()
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        with spend.run("/analyze") as r:
            future = pool.submit(lambda: (started.set(), release.wait(5)))
            assert started.wait(1)
            spend.track_pending(future, "key_terms")
            with pytest.raises(FutureTimeout):
                future.result(timeout=0.01)
            spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1, "cost": 0.01})
            r.mark_spend_snapshot()
            summary = r.summary()
            record = r.trace.finish(r, completion=summary)
            assert summary["cost_complete"] is False and summary["pending_stages"] == ["key_terms"]
            assert record["cost_complete"] is False and record["pending_stages"] == ["key_terms"]
            release.set()
            future.result(timeout=1)
            later = r.summary()
            assert later["cost_complete"] is False and later["pending_stages"] == ["key_terms"]
    finally:
        release.set()
        pool.shutdown(wait=True)


def test_carry_records_from_worker_threads():
    with spend.run("/analyze") as r:
        with ThreadPoolExecutor(4) as p:
            list(p.map(spend.carry(lambda _: spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1})), range(20)))
            p.submit(lambda: spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1})).result()  # not carried: lost
    assert r.rows()[0]["calls"] == 20


def test_http_transport_meters_successful_calls(monkeypatch):
    from pipeline import config
    from pipeline.models.systemone import HttpTransport
    monkeypatch.setattr(config, "key", lambda name: "k")
    monkeypatch.setattr(httpx, "post", lambda url, headers, json, timeout: httpx.Response(
        200, json={"answers": {}, "usage": {"input_tokens": 500, "output_tokens": 0}}, request=httpx.Request("POST", url)))
    with spend.run("/score") as r:
        HttpTransport("jev").post({"state": {}, "questions": {}})
    (row,) = r.rows()
    assert (row["provider"], row["calls"], row["input_tokens"]) == ("typesafe", 1, 500) and row["cost_usd"] == pytest.approx(500 * 0.042 / 1e6)


def test_remote_embedder_meters_gateway_tokens(monkeypatch):
    from api.repo import RemoteEmbedder
    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: httpx.Response(
        200, json={"data": [{"index": 0, "embedding": [1.0] + [0.0] * 1023}], "usage": {"prompt_tokens": 80}},
        request=httpx.Request("POST", url)))
    with spend.run("/score") as r:
        RemoteEmbedder("https://ai-gateway.vercel.sh/v1", token="t", model="alibaba/qwen3-embedding-0.6b").embed(["clause"])
    (row,) = r.rows()
    assert row["provider"] == "vercel-ai-gateway" and row["input_tokens"] == 80 and row["cost_basis"] == "list_price"


def test_write_views_and_monthly_cap(db, monkeypatch):
    for n in range(3):
        with spend.run("/analyze") as r:
            spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1_000_000})
            spend.record("vercel-ai-gateway", "alibaba/qwen3-embedding-0.6b", {"prompt_tokens": 1_000_000})
        spend.write(db, r)
    runs = db.execute("SELECT calls, cost_usd FROM spend_run").fetchall()
    assert len(runs) == 3 and all(c == 2 and v == Decimal("0.052") for c, v in runs)
    daily = dict(db.execute("SELECT provider, cost_usd FROM spend_daily WHERE day = (now() AT TIME ZONE 'UTC')::date").fetchall())
    assert daily == {"typesafe": Decimal("0.126"), "vercel-ai-gateway": Decimal("0.03")}
    spend._MONTH["at"] = 0.0
    assert spend.month_to_date(db) == pytest.approx(0.156)

    from api.repo import PgRepo, RemoteEmbedder
    repo = PgRepo.__new__(PgRepo)
    repo.conn = db
    monkeypatch.setattr(spend, "CAP_USD", 0.15)  # just under this month's 0.156
    spend._MONTH["at"] = 0.0
    assert repo.spend_cap_reached()
    repo._embedder = RemoteEmbedder("https://ai-gateway.vercel.sh/v1")
    assert repo._paid_embedder() is None  # past the cap: no hosted embeddings, the labelled type-only path instead
    v = repo._corroborate("The vendor shall not compete.", "Non-Compete")  # no Jev call: no client is even built
    assert v["status"] == "single_model" and "monthly spend cap reached" in v["summary"]
    monkeypatch.setattr(spend, "CAP_USD", 5.0)
    spend._MONTH["at"] = 0.0
    assert not repo.spend_cap_reached()


def test_write_failure_never_raises(db):
    with spend.run("/score") as r:
        spend.record("typesafe", "jev-1.14.0", {"input_tokens": 1})
    db.execute("SAVEPOINT s")
    db.execute("DROP TABLE spend_event CASCADE")
    spend.write(db, r)  # logged, not raised
    db.execute("ROLLBACK TO SAVEPOINT s")


def test_api_responses_carry_the_run_cost():
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import MemoryRepo
    main._repo = MemoryRepo()
    c = TestClient(main.app)
    for route in ("/score", "/analyze", "/specialists"):
        s = c.post(route, json={"text": "Supplier shall use best efforts to deliver."}).json()["spend"]
        assert s["cost_usd"] == 0 and s["calls"] == 0 and len(s["run_id"]) == 36


def test_spend_failure_logs_name_the_exception_type_and_run_never_its_text(monkeypatch, caplog):
    canary = "postgresql://u:CANARY-pw@h/db"

    class Bad:
        def execute(self, *a):
            raise RuntimeError(canary)

    monkeypatch.setattr(spend, "_MONTH", {"at": 0.0, "usd": 0.0})
    with caplog.at_level("WARNING", logger="pipeline.spend"):
        with spend.run("/analyze") as r:
            spend.record("typesafe", "jev-1.14.0", {"input_tokens": 10})
            spend.write(Bad(), r)
            spend.month_to_date(Bad())
    msgs = [m.getMessage() for m in caplog.records]
    write = next(m for m in msgs if m.startswith("spend write failed"))
    total = next(m for m in msgs if m.startswith("spend total unavailable"))
    assert "RuntimeError" in write and r.id in write and "RuntimeError" in total and r.id in total
    assert "CANARY" not in caplog.text
