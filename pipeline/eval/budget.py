"""Persistent pre-dispatch reservations. Failed/unknown requests are never retried."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .common import canonical, digest, write_json

PRICE_PER_MILLION = .042
PRICE_SOURCE = "https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost"
PRICE_VERIFIED_ON = "2026-12-03"
CONTEXT_SOURCE = "https://docs.typesafe.ai/models"


class BudgetExceeded(RuntimeError):
    pass


class BudgetTransport:
    def __init__(self, transport, ledger: Path, limit_usd: float, max_calls=60):
        if not 0 < limit_usd <= 5 or type(max_calls) is not int or max_calls < 1:
            raise ValueError("budget must be >0 and <=$5; max_calls must be a positive integer")
        if transport.name != "jev":
            raise ValueError("this price bound is only qualified for direct Jev")
        if transport.model not in {"jev-1.14.0", "jev-1.13.0"}:
            raise ValueError("budget requires a price-qualified pinned Jev model, not a moving alias")
        self.inner, self.name, self.model = transport, transport.name, transport.model
        self.limit, self.max_calls, self.path = limit_usd, max_calls, ledger
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, request_hash TEXT, bound_tokens INTEGER, reserved_usd REAL, status TEXT, used_tokens INTEGER)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def post(self, body):
        # Bound each question as if it repeated the entire UTF-8 request, plus a
        # generous protocol allowance, then a 4x margin. Also reserve at least
        # the documented maximum long-context request (262k). Output is unbilled.
        bound = max(262144, (len(canonical(body)) + 4096) * max(1, len(body.get("questions", {}))) * 4)
        reserved = bound * PRICE_PER_MILLION / 1_000_000
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            count, total = conn.execute(
                "SELECT count(*), coalesce(sum(CASE WHEN status='completed' THEN used_tokens * ? ELSE reserved_usd END),0) FROM calls",
                (PRICE_PER_MILLION / 1_000_000,)).fetchone()
            uncertain = conn.execute("SELECT count(*) FROM calls WHERE status != 'completed'").fetchone()[0]
            if uncertain:
                raise BudgetExceeded("ledger contains an unknown/failed request; automatic dispatch halted")
            if count >= self.max_calls or total + reserved > self.limit:
                raise BudgetExceeded("pre-dispatch cost/call limit reached")
            rid = conn.execute("INSERT INTO calls(request_hash,bound_tokens,reserved_usd,status) VALUES(?,?,?,'pending')",
                               (digest(body), bound, reserved)).lastrowid
        try:
            response = self.inner.post(body, tries=1)
            if response.get("model") != self.model:
                raise RuntimeError("provider served an unexpected model; stop")
            used = response.get("usage", {}).get("input_tokens")
            if type(used) is not int or not 0 <= used <= bound:
                raise RuntimeError("provider usage unavailable or exceeds reservation; stop")
            raw_dir = self.path.parent / (self.path.stem + "-responses")
            raw_dir.mkdir(exist_ok=True)
            write_json(raw_dir / f"{rid:06d}.json", {"request_hash": digest(body), "response": response})
            with self.connect() as conn:
                conn.execute("UPDATE calls SET status='completed', used_tokens=? WHERE id=?", (used, rid))
            return response
        except Exception:
            with self.connect() as conn:
                conn.execute("UPDATE calls SET status='unknown' WHERE id=?", (rid,))
            raise

    def summary(self):
        with self.connect() as conn:
            n, reserved, used = conn.execute("SELECT count(*),coalesce(sum(reserved_usd),0),coalesce(sum(used_tokens),0) FROM calls").fetchone()
            states = dict(conn.execute("SELECT status,count(*) FROM calls GROUP BY status"))
            exposure = conn.execute(
                "SELECT coalesce(sum(CASE WHEN status='completed' THEN used_tokens * ? ELSE reserved_usd END),0) FROM calls",
                (PRICE_PER_MILLION / 1_000_000,)).fetchone()[0]
        return {"calls": n, "reserved_upper_usd": reserved, "reported_input_tokens": used,
                "estimated_usd": used * PRICE_PER_MILLION / 1_000_000, "states": states,
                "charged_or_reserved_usd": exposure,
                "price_source": PRICE_SOURCE, "price_verified_on": PRICE_VERIFIED_ON,
                "context_bound_source": CONTEXT_SOURCE}


def make_client(limit_usd: float, ledger: Path, max_calls=60):
    from pipeline.models.systemone import HttpTransport, SystemOne
    return SystemOne(BudgetTransport(HttpTransport("jev"), ledger, limit_usd, max_calls))
