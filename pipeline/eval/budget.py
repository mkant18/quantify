"""Persistent pre-dispatch reservations. Failed/unknown requests are never retried."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .common import canonical, digest, write_json

PRICE_PER_MILLION = .042
PRICE_SOURCE = "https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost"
PRICE_VERIFIED_ON = "2026-12-03"
CONTEXT_SOURCE = "https://docs.typesafe.ai/models"
# (backend, model) -> (USD per million input tokens, price source, verified on, context source). Output is unbilled for all.
# kev-local runs on hardware the user owns: no per-token charge, but the call limit still applies.
QUALIFIED = {
    ("jev", "jev-1.14.0"): (PRICE_PER_MILLION, PRICE_SOURCE, PRICE_VERIFIED_ON, CONTEXT_SOURCE),
    ("jev", "jev-1.13.0"): (PRICE_PER_MILLION, PRICE_SOURCE, PRICE_VERIFIED_ON, CONTEXT_SOURCE),
    ("kev", "jaredpalmer/kev-4b"): (.042, "https://openrouter.ai/jaredpalmer/kev-4b", "2026-12-06",
                                    "https://openrouter.ai/jaredpalmer/kev-4b"),
}
LOCAL_BACKENDS = {"kev-local"}
# Backends where a refused request (RequestRejected) fails only that case instead of halting the run. Kev-4B has an 8K
# context, so the odd oversized defect request is expected; Jev keeps the original halt-on-anything behaviour.
REJECT_TOLERANT = {"kev", "kev-local"}


class BudgetExceeded(RuntimeError):
    pass


class BudgetTransport:
    def __init__(self, transport, ledger: Path, limit_usd: float, max_calls=60):
        if not 0 < limit_usd <= 5 or type(max_calls) is not int or max_calls < 1:
            raise ValueError("budget must be >0 and <=$5; max_calls must be a positive integer")
        if transport.name in LOCAL_BACKENDS:
            self.price, self.price_source, self.price_verified_on, self.context_source = 0.0, "self-hosted", None, None
        elif (transport.name, transport.model) in QUALIFIED:
            self.price, self.price_source, self.price_verified_on, self.context_source = QUALIFIED[(transport.name, transport.model)]
        elif transport.name == "jev":
            raise ValueError("budget requires a price-qualified pinned Jev model, not a moving alias")
        else:
            raise ValueError(f"this price bound is not qualified for {transport.name}:{transport.model}")
        self.inner, self.name, self.model = transport, transport.name, transport.model
        self.limit, self.max_calls, self.path = limit_usd, max_calls, ledger
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, request_hash TEXT, bound_tokens INTEGER, reserved_usd REAL, status TEXT, used_tokens INTEGER)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def post(self, body):
        raw_bytes = len(canonical(body))
        q_count = max(1, len(body.get("questions", {})))
        # UTF-8 bytes >= tokens on English prose; 2x safety factor + 512 tok/question + 8192 protocol floor.
        # No artificial upper clamp so 60KB x 64-question payloads never fail used <= bound.
        bound = max(8192, (raw_bytes + 4096) * 2 + q_count * 512)
        reserved = bound * self.price / 1_000_000
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            count, total = conn.execute(
                "SELECT count(*), coalesce(sum(CASE WHEN status='completed' THEN used_tokens * ? ELSE reserved_usd END),0) FROM calls",
                (self.price / 1_000_000,)).fetchone()
            uncertain = conn.execute("SELECT count(*) FROM calls WHERE status NOT IN ('completed','rejected')").fetchone()[0]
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
            usage = response.get("usage") or {}
            used = usage.get("input_tokens", usage.get("prompt_tokens"))  # OpenRouter may report OpenAI-style names
            if type(used) is not int or not 0 <= used <= bound:
                raise RuntimeError("provider usage unavailable or exceeds reservation; stop")
            raw_dir = self.path.parent / (self.path.stem + "-responses")
            raw_dir.mkdir(exist_ok=True)
            write_json(raw_dir / f"{rid:06d}.json", {"request_hash": digest(body), "response": response})
            with self.connect() as conn:
                conn.execute("UPDATE calls SET status='completed', used_tokens=? WHERE id=?", (used, rid))
            return response
        except Exception as exc:
            from pipeline.models.systemone import RequestRejected
            # a rejected request still counts its reservation toward the limit (conservative), but does not halt dispatch
            status = "rejected" if isinstance(exc, RequestRejected) and self.name in REJECT_TOLERANT else "unknown"
            with self.connect() as conn:
                conn.execute("UPDATE calls SET status=? WHERE id=?", (status, rid))
            raise

    def summary(self):
        with self.connect() as conn:
            n, reserved, used = conn.execute("SELECT count(*),coalesce(sum(reserved_usd),0),coalesce(sum(used_tokens),0) FROM calls").fetchone()
            states = dict(conn.execute("SELECT status,count(*) FROM calls GROUP BY status"))
            exposure = conn.execute(
                "SELECT coalesce(sum(CASE WHEN status='completed' THEN used_tokens * ? ELSE reserved_usd END),0) FROM calls",
                (self.price / 1_000_000,)).fetchone()[0]
        return {"backend": f"{self.name}:{self.model}", "calls": n, "reserved_upper_usd": reserved, "reported_input_tokens": used,
                "estimated_usd": used * self.price / 1_000_000, "states": states,
                "charged_or_reserved_usd": exposure,
                "price_source": self.price_source, "price_verified_on": self.price_verified_on,
                "context_bound_source": self.context_source}


def make_escalation_client(limit_usd: float, ledger: Path, max_calls=60, model: str = "jev-1.13.0"):
    """Second System One client for selective escalation (Phase 4). Every call is reserved and recorded by its own
    BudgetTransport ledger, so escalated spend is bounded exactly like first-pass spend. Only price-qualified Jev models are
    accepted; use a ledger path different from the first-pass client's. Raises BackendUnavailable without a key."""
    from pipeline.models.systemone import HttpTransport, SystemOne
    if ("jev", model) not in QUALIFIED:
        raise ValueError(f"escalation model must be price-qualified, one of {sorted(m for b, m in QUALIFIED if b == 'jev')}")
    transport = HttpTransport("jev")
    transport.model = model
    return SystemOne(BudgetTransport(transport, ledger, limit_usd, max_calls))


def make_client(limit_usd: float, ledger: Path, max_calls=60, backend: str = "jev"):
    from pipeline.models.systemone import DEFECT_BACKENDS, HttpTransport, SystemOne
    if backend not in DEFECT_BACKENDS:
        raise ValueError(f"backend must be one of {DEFECT_BACKENDS}")
    return SystemOne(BudgetTransport(HttpTransport(backend), ledger, limit_usd, max_calls))
