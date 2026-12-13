"""Committed admission and observed usage for each physical API provider request."""
from __future__ import annotations

import contextvars
import copy
import logging
import math
import os
import threading
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

from pipeline import trace

# USD per million tokens. None means the output price is unknown.
PRICES = {
    ("vercel-ai-gateway", "alibaba/qwen3-embedding-0.6b"): (0.01, 0.0),  # vercel.com/ai-gateway/models/qwen3-embedding-0.6b
    ("vercel-ai-gateway", "anthropic/claude-opus-5.5"): (4.0, 20.0),  # gateway /v1/models pricing, read 2026-12-12
    ("vercel-ai-gateway", "anthropic/claude-sonnet-5.5"): (2.0, 10.0),  # gateway /v1/models pricing, read 2026-12-12
    ("typesafe", "jev-1.14.0"): (0.042, 0.0),  # output free: docs/setup/decisions.md row 20
    ("openrouter", "scaledown/classify-1"): (0.04, None),  # input price from the 2026-12-02 bake-off; output price not stated
    ("openrouter", "scaledown/extract"): (0.04, 0.0),  # output free: docs/setup/decisions.md row 33
    ("openrouter", "jaredpalmer/kev-4b"): (0.042, 0.0),  # openrouter.ai/jaredpalmer/kev-4b, read 2026-12-06
    # Input-only endpoints: the price is the per-token "prompt" figure, and the output price is 0 because
    # these models return only vectors or scores. Read from openrouter.ai/api/v1/{embeddings,rerank}/models
    # on 2026-12-10: both $0.00000002 per token ($0.02/M). The live response carries usage.cost, so a
    # receipt normally uses the reported figure; these rows price the fallback when it does not.
    ("openrouter", "qwen/qwen3-embedding-4b"): (0.02, 0.0),
    ("openrouter", "cohere/rerank-5-fast"): (0.02, 0.0),
}
CAP_USD = float(os.getenv("SPEND_CAP_USD", "10"))

_RUN: contextvars.ContextVar[Run | None] = contextvars.ContextVar("spend_run", default=None)
_STAGE: contextvars.ContextVar[Stage | None] = contextvars.ContextVar("spend_stage", default=None)
_BASIS = ("unpriced", "partial", "list_price", "reported")
_LOG = logging.getLogger(__name__)


class AdmissionClosed(RuntimeError):
    """A paid operation was prevented locally."""


class Receipt(NamedTuple):
    state: str
    reason: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: Decimal | None = None
    cost_basis: str | None = None
    has_receipt: bool = False


class Attempt(NamedTuple):
    run_id: str
    id: str
    route: str
    stage: str
    provider: str
    model: str


_MONTH_TOTAL = """SELECT coalesce(sum(cost_usd), 0) FROM spend_usage
    WHERE at >= date_trunc('month', statement_timestamp() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
      AND at < (date_trunc('month', statement_timestamp() AT TIME ZONE 'UTC') + interval '1 month') AT TIME ZONE 'UTC'"""
_CAP_STATE = f"""SELECT ({_MONTH_TOTAL}), EXISTS (
    SELECT 1 FROM spend_attempt_status WHERE reason = 'completion_unobserved')"""


def month_to_date(conn) -> Decimal:
    return conn.execute(_MONTH_TOTAL).fetchone()[0]


class Ledger:
    """Use short independent PostgreSQL transactions; each successful query returns after commit."""

    def __init__(self, connect):
        self.connect = connect
        self.last_total: Decimal | None = None
        self._lock = threading.Lock()
        self._unconfirmed: dict[Attempt, Receipt] = {}

    @classmethod
    def postgres(cls, dsn):
        import psycopg

        return cls(lambda: psycopg.connect(dsn, connect_timeout=3, autocommit=True, prepare_threshold=None))

    def _query(self, query, params=()):
        with self.connect() as conn, conn.transaction():
            conn.execute("SET LOCAL statement_timeout = '3s'")
            return conn.execute(query, params).fetchone()

    def over_limit(self) -> bool:
        self._recheck_settlements()
        self.last_total, stale_pending = self._query(_CAP_STATE)
        if stale_pending:
            raise AdmissionClosed("A previous provider attempt needs reconciliation.")
        return self.last_total >= Decimal(str(CAP_USD))

    def reserve(self, a: Attempt) -> bool:
        self._recheck_settlements()
        # Refresh known spend on every admission. The comparison is not a cross-request dollar reservation.
        dep = os.getenv("VERCEL_DEPLOYMENT_ID") or os.getenv("VERCEL_URL") or "local"
        total, stale_pending, admitted = self._query(f"""
            WITH total(usd, stale_pending) AS ({_CAP_STATE}), reserved AS (
                INSERT INTO spend_attempt (run_id, attempt_id, route, stage, provider, model, deployment)
                SELECT %s::uuid, %s::uuid, %s, %s, %s, %s, %s FROM total WHERE usd < %s AND NOT stale_pending
                RETURNING attempt_id
            )
            SELECT usd, stale_pending, EXISTS (SELECT 1 FROM reserved) FROM total
        """, (*a, dep, Decimal(str(CAP_USD))))
        self.last_total = total
        if stale_pending:
            raise AdmissionClosed("A previous provider attempt needs reconciliation.")
        return admitted

    def has_unconfirmed(self) -> bool:
        with self._lock:
            return bool(self._unconfirmed)

    def _recheck_settlements(self):
        with self._lock:
            pending = tuple(self._unconfirmed.items())
        for attempt, receipt in pending:
            self.settle(attempt, receipt)
        if self.has_unconfirmed():
            raise AdmissionClosed("A provider settlement could not be confirmed.")

    def settle(self, a: Attempt, receipt: Receipt) -> Receipt | None:
        settled = self._settle(a, receipt)
        with self._lock:
            if settled is None:
                self._unconfirmed[a] = receipt
            else:
                self._unconfirmed.pop(a, None)
        return settled

    def _settle(self, a: Attempt, receipt: Receipt) -> Receipt | None:
        columns = "state, reason, input_tokens, output_tokens, cost_usd, cost_basis, has_receipt"
        query = f"""
            WITH settled AS (
                UPDATE spend_attempt
                SET finished_at = clock_timestamp(), state = %s, reason = %s, input_tokens = %s,
                    output_tokens = %s, cost_usd = %s, cost_basis = %s, has_receipt = %s
                WHERE run_id = %s AND attempt_id = %s AND state = 'pending'
                RETURNING {columns}
            )
            SELECT {columns} FROM settled
            UNION ALL
            SELECT {columns} FROM spend_attempt
            WHERE run_id = %s AND attempt_id = %s AND state <> 'pending'
              AND NOT EXISTS (SELECT 1 FROM settled)
        """
        key = (a.run_id, a.id)
        for _ in range(2):
            try:
                row = self._query(query, (*receipt, *key, *key))
                if row is not None:
                    return Receipt(*row)
            except Exception as exc:
                _LOG.warning("spend settlement unconfirmed (%s, %s): %s", *key, type(exc).__name__)
        return None


class Run:
    def __init__(self, route: str, ledger: Ledger | None):
        self.id, self.route, self.started = str(uuid.uuid4()), route, time.time()
        self.ledger = ledger
        self.trace = trace.Trace()
        self._condition = threading.Condition()
        self._attempts: dict[Attempt, Receipt | None] = {}
        self._stages: set[Stage] = set()
        self._snapshot = None
        self._unavailable = False

    def unavailable(self):
        with self._condition:
            self._unavailable = True

    def admit(self, provider: str, model: str, stage: Stage | None, default_stage: str) -> Attempt:
        with self._condition:
            if self._snapshot is not None or (stage and stage.stopped()):
                raise AdmissionClosed("Paid work has closed.")
            if self._unavailable:
                raise AdmissionClosed("Paid accounting is unavailable.")
        attempt = Attempt(self.id, str(uuid.uuid4()), self.route, stage.name if stage else default_stage, provider, model)
        if not _cap_enabled():
            raise AdmissionClosed("Monthly spend cap reached.")
        if self.ledger is None:
            self.unavailable()
            raise AdmissionClosed("Paid accounting is unavailable.")
        try:
            admitted = self.ledger.reserve(attempt)
        except Exception as exc:
            self.unavailable()
            _LOG.warning("spend admission unconfirmed (%s, %s): %s", self.id, attempt.id, type(exc).__name__)
            raise AdmissionClosed("Paid accounting is unavailable.") from None
        if not admitted:
            raise AdmissionClosed("Monthly spend cap reached.")
        with self._condition:
            unavailable = self._unavailable or self.ledger.has_unconfirmed()
            if unavailable:
                self._unavailable = True
            elif self._snapshot is None and not (stage and stage.stopped()):
                # The physical call is in flight from this point. Do not block run closure on provider I/O.
                self._attempts[attempt] = None
                return attempt
        self.settle(attempt, Receipt("not_sent", "accounting_unavailable" if unavailable else "stage_closed"))
        if unavailable:
            raise AdmissionClosed("Paid accounting is unavailable.")
        raise AdmissionClosed("Paid work has closed.")

    def settle(self, attempt: Attempt, receipt: Receipt):
        settled = self.ledger.settle(attempt, receipt)
        with self._condition:
            if settled is None:
                self._unavailable = True
            elif attempt in self._attempts:
                self._attempts[attempt] = settled

    def _summary(self) -> dict:
        pending_stages = {stage.name for stage in self._stages if stage.future is None or not stage.future.done()}
        unknown_stages = set()
        pending = unknown = 0
        rows = {}
        for attempt, receipt in self._attempts.items():
            if receipt is None:
                pending += 1
                pending_stages.add(attempt.stage)
                continue
            if receipt.state == "unknown":
                unknown += 1
                unknown_stages.add(attempt.stage)
            if not receipt.has_receipt:
                continue
            key = (attempt.provider, attempt.model)
            row = rows.setdefault(key, {"provider": key[0], "model": key[1], "calls": 0, "input_tokens": 0,
                                        "output_tokens": 0, "cost_usd": Decimal(0), "cost_basis": "reported"})
            row["calls"] += 1
            row["input_tokens"] += receipt.input_tokens or 0
            row["output_tokens"] += receipt.output_tokens or 0
            row["cost_usd"] += receipt.cost_usd or 0
            row["cost_basis"] = min(row["cost_basis"], receipt.cost_basis, key=_BASIS.index)
        cost = sum(row["cost_usd"] for row in rows.values())
        status = "complete"
        if pending_stages:
            status = "pending"
        if unknown:
            status = "unknown"
        if self._unavailable:
            status = "unavailable"
        return {
            "run_id": self.id, "cost_usd": float(cost), "calls": sum(row["calls"] for row in rows.values()),
            "by_model": [{**rows[key], "cost_usd": float(rows[key]["cost_usd"])} for key in sorted(rows)],
            "cost_complete": status == "complete", "accounting_status": status, "attempts": len(self._attempts),
            "pending_stages": sorted(pending_stages), "pending_attempts": pending,
            "unknown_stages": sorted(unknown_stages), "unknown_attempts": unknown,
        }

    def close(self) -> dict:
        with self._condition:
            if self._snapshot is None:
                self._snapshot = self._summary()
                self._condition.notify_all()
            return copy.deepcopy(self._snapshot)

    def summary(self) -> dict:
        with self._condition:
            return copy.deepcopy(self._snapshot) if self._snapshot is not None else self._summary()


class Stage:
    def __init__(self, name: str, run: Run | None):
        self.name, self.run, self.parent = name, run, _STAGE.get()
        self.future = None
        self._stopped = False
        self._condition = run._condition if run else self.parent._condition if self.parent else threading.Condition()

    def stopped(self) -> bool:
        return (self._stopped or (self.parent is not None and self.parent.stopped())
                or (self.run is not None and self.run._snapshot is not None))

    def stop(self):
        with self._condition:
            self._stopped = True
            self._condition.notify_all()


@contextmanager
def run(route: str, ledger: Ledger | None = None):
    r = Run(route, ledger)
    token = _RUN.set(r)
    try:
        yield r
    finally:
        r.close()
        _RUN.reset(token)


def carry(fn):
    """Copy run and stage context into a worker thread."""
    ctx = contextvars.copy_context()
    return lambda *a, **k: ctx.copy().run(fn, *a, **k)


@contextmanager
def stage_scope(name: str):
    """Stop children of a synchronous stage when it leaves its scope."""
    stage = Stage(name, _RUN.get())
    token = _STAGE.set(stage)
    try:
        yield
    finally:
        stage.stop()
        _STAGE.reset(token)


def submit(pool, name: str, fn, *args):
    """Register work before it can admit a provider request."""
    r = _RUN.get()
    stage = Stage(name, r)

    def work():
        token = _STAGE.set(stage)
        try:
            if stage.stopped():
                raise AdmissionClosed("Paid work has closed.")
            return fn(*args)
        finally:
            _STAGE.reset(token)

    def completed(_):
        if r is not None:
            with r._condition:
                r._stages.discard(stage)

    if r is not None:
        with r._condition:
            r._stages.add(stage)
    try:
        stage.future = pool.submit(carry(work))
    except BaseException:
        completed(None)
        raise
    stage.future.add_done_callback(completed)
    return stage, stage.future


def retry_wait(seconds: float) -> bool:
    """Return false when the current work has closed, including during backoff."""
    stage, r = _STAGE.get(), _RUN.get()
    if stage:
        with stage._condition:
            return not stage._condition.wait_for(stage.stopped, timeout=seconds)
    if r:
        with r._condition:
            return not r._condition.wait_for(lambda: r._snapshot is not None, timeout=seconds)
    time.sleep(seconds)
    return True


def _cap_enabled() -> bool:
    return math.isfinite(CAP_USD) and CAP_USD > 0


def cap_reached(ledger: Ledger | None) -> bool:
    if not _cap_enabled():
        return True
    if ledger is None:  # a metered dispatch still requires a ledger at admission
        return False
    r = _RUN.get()
    try:
        return ledger.over_limit()
    except Exception as exc:
        _LOG.warning("spend total unavailable (run %s): %s", r.id if r else None, type(exc).__name__)
    if r is not None:
        r.unavailable()
    return True


def _tokens(usage, primary, alternate):
    value = usage.get(primary, usage.get(alternate))
    if type(value) is int and 0 <= value <= 2**63 - 1:
        return value
    return None


def usage_tokens(usage) -> tuple[int | None, int | None]:
    usage = usage if isinstance(usage, dict) else {}
    tin, tout = _tokens(usage, "input_tokens", "prompt_tokens"), _tokens(usage, "output_tokens", "completion_tokens")
    if tin is None and tout is None:
        # Input-only endpoints (embeddings, rerank) report one total and never split it, so the whole count is
        # input. A body that also splits its tokens always takes the branches above, so this cannot double-count.
        total = usage.get("total_tokens")
        tin = total if type(total) is int and 0 <= total <= 2**63 - 1 else None
    return tin, tout


def _receipt(provider, model, body, success: bool) -> Receipt:
    usage = body.get("usage") if isinstance(body, dict) else None
    tin, tout = usage_tokens(usage)
    raw_cost = usage.get("cost") if isinstance(usage, dict) else None
    reported = None
    if type(raw_cost) in (int, float, str):
        try:
            value = Decimal(str(raw_cost))
            if value.is_finite() and 0 <= value < 1_000_000 and (not value or value.adjusted() >= -18):
                reported = value
        except (InvalidOperation, ValueError):
            reported = None
    if reported is not None:
        return Receipt("accounted", "usage", tin, tout, reported, "reported", True)
    price_in, price_out = PRICES.get((provider, model), (None, None))
    parts = [Decimal(tokens) * Decimal(str(price)) / 1_000_000
             for tokens, price in ((tin, price_in), (tout, price_out)) if tokens is not None and price is not None]
    complete = parts and (tin == 0 or (tin is not None and price_in is not None)) and (
        price_out == 0 or tout == 0 or (tout is not None and price_out is not None))
    if complete:
        return Receipt("accounted", "usage", tin, tout, sum(parts), "list_price", True)
    reason = "provider_status" if not success else "malformed_response" if body is None else "usage_unavailable"
    has_receipt = (success and body is not None) or tin is not None or tout is not None
    return Receipt("unknown", reason, tin, tout, sum(parts) if parts else None,
                   "partial" if parts else "unpriced", has_receipt)


def http_attempt(provider: str, model: str, send, *, stage: str = "provider"):
    """Perform one physical request and settle its receipt before product-level output validation."""
    import httpx

    r, current_stage = _RUN.get(), _STAGE.get()
    if not _cap_enabled():
        raise AdmissionClosed("Monthly spend cap reached.")
    if current_stage and current_stage.stopped():
        raise AdmissionClosed("Paid work has closed.")
    attempt = r.admit(provider, model, current_stage, stage) if r else None
    try:
        response = send()
    except Exception as exc:
        if attempt:
            reason = "transport_timeout" if isinstance(exc, httpx.TimeoutException) else "transport_error"
            r.settle(attempt, Receipt("unknown", reason, cost_basis="unpriced"))
        raise
    try:
        body = response.json()
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        body = None
    if attempt:
        r.settle(attempt, _receipt(provider, model, body, response.is_success))
    return response, body


DEFECT_LEDGER = ".cache/contract-eval/budget.sqlite"


def _env_float(name: str) -> float | None:
    try:
        return float(os.getenv(name, ""))
    except ValueError:
        return None


def sqlite_budget_status(ledger_path: Path | None = None, limit_usd: float | None = None) -> dict:
    """Read-only view of the defect-engine budget ledger (pipeline/eval/budget.py). Never creates, locks for writing or mutates the
    file, and never raises: a missing file is 'not_started', an unreadable one 'unavailable'. Defaults come from DEFECT_BUDGET_LEDGER
    and DEFECT_BUDGET_USD. Completed calls count at their reported tokens, every other call at its reservation."""
    path = Path(ledger_path if ledger_path is not None else os.getenv("DEFECT_BUDGET_LEDGER", DEFECT_LEDGER))
    limit = limit_usd if limit_usd is not None else _env_float("DEFECT_BUDGET_USD")
    configured = bool(limit and math.isfinite(limit) and limit > 0)
    out = {"configured": configured, "limit_usd": float(limit) if configured else None, "spent_or_reserved_usd": 0.0,
           "remaining_usd": float(limit) if configured else None, "calls": 0, "uncertain_calls": 0,
           "status": "ok" if configured else "unconfigured"}
    if not path.exists():
        out["status"] = "not_started" if configured else "unconfigured"
        return out
    try:
        from pipeline.eval.budget import PRICE_PER_MILLION
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as conn:
            calls, spent = conn.execute(
                "SELECT count(*), coalesce(sum(CASE WHEN status='completed' THEN coalesce(used_tokens, 0) * ? ELSE reserved_usd END), 0) "
                "FROM calls", (PRICE_PER_MILLION / 1_000_000,)).fetchone()
            uncertain = conn.execute("SELECT count(*) FROM calls WHERE status NOT IN ('completed', 'rejected')").fetchone()[0]
    except sqlite3.OperationalError as exc:
        # a ledger file whose table is not created yet is an empty ledger; anything else is unreadable
        empty = "no such table" in str(exc)
        out["status"] = ("not_started" if configured else "unconfigured") if empty else "unavailable"
        return out
    except Exception as exc:
        _LOG.warning("defect budget ledger unreadable: %s", type(exc).__name__)
        out["status"] = "unavailable"
        return out
    out.update(calls=calls, uncertain_calls=uncertain, spent_or_reserved_usd=float(spent))
    if configured:
        out["remaining_usd"] = max(0.0, float(limit) - float(spent))
    out["status"] = ("unconfigured" if not configured else "uncertain" if uncertain
                     else "limit_reached" if spent >= limit else "ok")
    return out


def budget_headroom(ledger: Ledger | None = None, *, defect_ledger_path: Path | None = None,
                    defect_limit_usd: float | None = None) -> dict:
    """Monthly paid-API headroom (PostgreSQL ledger) beside the defect-engine budget (SQLite ledger), for /health. Never raises
    and carries no DSN, key or exception text. monthly_status is one of ok, cap_reached, reconciliation_needed, unavailable."""
    cap = CAP_USD if _cap_enabled() else 0.0
    spent, status = None, "unavailable"
    if not _cap_enabled():
        status = "cap_reached"
    elif ledger is not None:
        try:
            total, stale_pending = ledger._query(_CAP_STATE)
            spent = float(total)
            status = ("reconciliation_needed" if stale_pending or ledger.has_unconfirmed()
                      else "cap_reached" if Decimal(str(total)) >= Decimal(str(CAP_USD)) else "ok")
        except Exception as exc:
            _LOG.warning("monthly headroom unavailable: %s", type(exc).__name__)
    return {"monthly_cap_usd": cap, "monthly_spent_usd": spent,
            "monthly_remaining_usd": max(0.0, cap - spent) if spent is not None else None, "monthly_status": status,
            "defect": sqlite_budget_status(defect_ledger_path, defect_limit_usd)}
