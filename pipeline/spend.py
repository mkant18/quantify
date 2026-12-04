"""Per-run spend meter. Every paid call records its tokens and cost here; the API writes one row per provider and model per
run to `spend_event` (migration 0008), and the `spend_run` and `spend_daily` views give cost per run and per day
(docs/setup/spend-tracking.md). Outside an API run (CLI, bake-offs) `record` does nothing."""
from __future__ import annotations

import contextvars
import logging
import math
import os
import threading
import time
import uuid
from contextlib import contextmanager

from pipeline import trace

# USD per million tokens: (input, output). None = price not stated anywhere we can cite; such tokens are counted, not priced.
PRICES = {
    ("vercel-ai-gateway", "alibaba/qwen3-embedding-0.6b"): (0.01, 0.0),  # vercel.com/ai-gateway/models/qwen3-embedding-0.6b
    ("typesafe", "jev-1.14.0"): (0.042, 0.0),  # output free: docs/setup/decisions.md row 20
    ("openrouter", "scaledown/classify-1"): (0.04, None),  # input price from the 2026-12-02 bake-off; output price not stated
    ("openrouter", "scaledown/extract"): (0.04, 0.0),  # output free: docs/setup/decisions.md row 33
}
CAP_USD = float(os.getenv("SPEND_CAP_USD", "10"))  # per calendar month (UTC), all providers together

_RUN: contextvars.ContextVar = contextvars.ContextVar("spend_run", default=None)


class Run:
    def __init__(self, route: str):
        self.id, self.route, self.started = str(uuid.uuid4()), route, time.time()
        self.lines: dict[tuple[str, str], dict] = {}
        self.trace = trace.Trace()
        self._lock = threading.Lock()
        self._pending = {}
        self._spend_snapshot_closed = False
        self._late_spend = False
        self._unaccounted_stages = set()

    def add(self, provider: str, model: str, tin: int, tout: int, cost: float, basis: str):
        with self._lock:
            if self._spend_snapshot_closed:
                self._late_spend = True
            l = self.lines.setdefault((provider, model), {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "basis": set()})
            l["calls"] += 1
            l["input_tokens"] += tin
            l["output_tokens"] += tout
            l["cost_usd"] += cost
            l["basis"].add(basis)

    def rows(self) -> list[dict]:
        # one basis per row: the weakest one seen, so a row is never labelled more exact than its least exact call
        order = ["unpriced", "partial", "list_price", "reported"]
        with self._lock:
            return self._rows_locked(order)

    def _rows_locked(self, order):
        return [{"provider": p, "model": m, **{k: v for k, v in l.items() if k != "basis"},
                 "cost_basis": min(l["basis"], key=order.index)} for (p, m), l in sorted(self.lines.items())]

    def track_pending(self, future, stage: str) -> None:
        with self._lock:
            if self._spend_snapshot_closed:
                self._late_spend = True
                self._unaccounted_stages.add(stage)
            self._pending[future] = stage

        def completed(done):
            with self._lock:
                self._pending.pop(done, None)

        future.add_done_callback(completed)

    def mark_spend_snapshot(self) -> None:
        with self._lock:
            self._spend_snapshot_closed = True
            self._unaccounted_stages.update(
                stage for future, stage in self._pending.items() if not future.cancelled() and not future.done()
            )

    def summary(self) -> dict:
        order = ["unpriced", "partial", "list_price", "reported"]
        with self._lock:
            rows = self._rows_locked(order)
            pending = {stage for future, stage in self._pending.items() if not future.cancelled() and not future.done()}
            pending.update(self._unaccounted_stages)
            pending_stages = sorted(pending)
            incomplete_basis = any(row["cost_basis"] in ("unpriced", "partial") for row in rows)
            cost_complete = not pending_stages and not incomplete_basis and not self._late_spend
            return {"run_id": self.id, "cost_usd": round(sum(r["cost_usd"] for r in rows), 8),
                    "calls": sum(r["calls"] for r in rows), "by_model": [{**r, "cost_usd": round(r["cost_usd"], 8)} for r in rows],
                    "cost_complete": cost_complete, "pending_stages": pending_stages}


@contextmanager
def run(route: str):
    r = Run(route)
    token = _RUN.set(r)
    try:
        yield r
    finally:
        _RUN.reset(token)


def record(provider: str, model: str, usage: dict | None) -> None:
    r = _RUN.get()
    if r is None:
        return
    u = usage if isinstance(usage, dict) else {}  # runs after a billed call: bad usage must never raise or poison the month's sum

    def num(x, kind):
        try:
            v = kind(x or 0)
            return v if math.isfinite(v) and v >= 0 else None
        except (TypeError, ValueError, OverflowError):
            return None
    tin = num(u.get("input_tokens") or u.get("prompt_tokens"), int) or 0
    tout = num(u.get("output_tokens") or u.get("completion_tokens"), int) or 0
    reported = num(u["cost"], float) if u.get("cost") is not None else None
    if reported is not None:  # the provider's own figure beats our arithmetic
        cost, basis = reported, "reported"
    elif (provider, model) in PRICES and (tin or tout):
        pin, pout = PRICES[(provider, model)]
        cost = (tin * pin + tout * (pout or 0)) / 1e6
        basis = "partial" if pout is None and tout else "list_price"
    else:
        cost, basis = 0.0, "unpriced"
    r.add(provider, model, tin, tout, cost, basis)


def carry(fn):
    """Wrap fn so a worker thread records into the caller's run (thread pools do not copy context variables)."""
    ctx = contextvars.copy_context()
    return lambda *a, **k: ctx.copy().run(fn, *a, **k)


def track_pending(future, stage: str) -> None:
    """Mark asynchronous work whose cost may still arrive after the HTTP request returns."""
    run = _RUN.get()
    if run is not None:
        run.track_pending(future, stage)


def write(conn, r: Run) -> None:
    """One row per provider and model; a failed write is logged, never fails the request."""
    r.mark_spend_snapshot()
    rows = r.rows()
    if not rows:
        return
    dep = os.getenv("VERCEL_DEPLOYMENT_ID") or os.getenv("VERCEL_URL") or "local"
    try:
        for x in rows:
            conn.execute("""INSERT INTO spend_event (run_id, route, provider, model, calls, input_tokens, output_tokens, cost_usd,
                            cost_basis, deployment) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                         (r.id, r.route, x["provider"], x["model"], x["calls"], x["input_tokens"], x["output_tokens"], x["cost_usd"],
                          x["cost_basis"], dep))
        _MONTH["at"] = 0.0  # the next cap check re-reads the total
    except Exception as e:
        logging.getLogger(__name__).warning("spend write failed (run %s): %s", r.id, type(e).__name__)


_MONTH = {"at": 0.0, "usd": 0.0}


def month_to_date(conn, max_age: float = 60.0) -> float:
    """Spend so far this calendar month (UTC), re-read at most once a minute and after every write on this instance."""
    if time.time() - _MONTH["at"] > max_age:
        try:
            _MONTH["usd"] = float(conn.execute(
                "SELECT coalesce(sum(cost_usd), 0) FROM spend_event WHERE at >= date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
            ).fetchone()[0])
        except Exception as e:  # keep the last total: a blip must not reopen the cap; never read (no table before 0008) stays 0 = no cap
            logging.getLogger(__name__).warning("spend total unavailable: %s (run %s)", type(e).__name__, getattr(_RUN.get(), "id", None))
        _MONTH["at"] = time.time()
    return _MONTH["usd"]
