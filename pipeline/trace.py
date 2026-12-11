"""Per-run decision trace (schema 2, additive over schema 1: docs/superpowers/specs/2026-12-03-plain-layer-run-trace-design.md). One
`Trace` hangs on each spend `Run`; the functions below record into the current run and do nothing outside one. It holds fingerprints,
counts, labels and exception classes, never contract text or exception messages: `_sanitize_fields` drops text-bearing keys and
redacts prose-like strings from everything recorded. `write` stores the record in `run_trace` (migration 0009) and in the in-memory
`RECENT_RUNS` ring buffer, which `/runs` serves when the database is offline."""
from __future__ import annotations

import collections
import contextvars
import hashlib
import json
import logging
import math
import numbers
import os
import threading
import time
import uuid
import datetime
import re
from contextlib import contextmanager

_CLAUSE: contextvars.ContextVar = contextvars.ContextVar("trace_clause", default=0)
_RUN_FIELDS = ("path", "fallback_reason", "contract", "input", "models", "thresholds")
SCHEMA_VERSION = 2
REASON_CODES = frozenset({"missing_key", "spend_cap", "credit_out_402", "timeout", "db_offline", "hosted_only_no_local_fallback",
                          "rate_limit_429", "model_unavailable_404", "malformed_response", "budget_exceeded", "backend_error",
                          "missing_budget_or_key"})
DEFECT_STAGES = frozenset({"rule_routed", "applicability_vote", "defect_scored", "reason_confirmed", "evidence_grounded",
                           "rule_selected", "deduped", "finding_absent"})
_FORBIDDEN_KEYS = frozenset({"text", "clause_text", "document", "raw_text", "content", "prompt", "body", "quote", "excerpt",
                             "clause_quote", "evidence_text"})
_REDACTED = "[redacted]"
_MAX_DIAGNOSTICS = 200
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_CLASS_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,79}$")


def _plain(o):
    """json default: scalars only; anything else (an exception, a model) becomes its class name, never its text."""
    if isinstance(o, (uuid.UUID, datetime.date)):  # datetime is a date
        return str(o)
    if isinstance(o, numbers.Number):
        return int(o) if isinstance(o, numbers.Integral) else float(o)
    return type(o).__name__


def _prose(v: str, strict: bool) -> bool:
    """True when a string reads like contract text. General: over 160 chars with whitespace. Strict (typed helpers): also
    anything of seven or more words, since labels, ids and reason codes never are."""
    if _SHA256.match(v):
        return False
    return (len(v) > 160 and any(c.isspace() for c in v)) or (strict and len(v.split()) >= 7)


def _clean(v, strict: bool = False):
    if isinstance(v, str):
        return _REDACTED if _prose(v, strict) else v
    if isinstance(v, dict):
        return _sanitize_fields(v, strict)
    if isinstance(v, (list, tuple)):
        return [_clean(x, strict) for x in v]
    return v


def _sanitize_fields(data: dict, strict: bool = False) -> dict:
    """Zero-text guard: drop text-bearing keys and redact prose-like strings, recursively. Never mutates `data`."""
    return {k: _clean(v, strict) for k, v in data.items() if not (isinstance(k, str) and k.lower() in _FORBIDDEN_KEYS)}


def _num(x):
    """A finite number or None, so a NaN can never reach the jsonb column."""
    if isinstance(x, bool) or not isinstance(x, numbers.Real):
        return None
    return float(x) if math.isfinite(x) else None


class Trace:
    def __init__(self):
        self._lock = threading.Lock()
        self.path = self.fallback_reason = self.error = self.contract = self.input = self.models = self.thresholds = None
        self.run_steps: list[dict] = []
        self.diagnostics: list[dict] = []
        self.clauses: dict[int, dict] = {}

    def entry(self, i: int) -> dict:  # caller holds the lock
        return self.clauses.setdefault(i, {"position": i, "start": 0, "end": 0, "chars": 0, "words": 0, "sha256": None, "steps": [],
                                           "outcome": {"flagged": False, "method": None, "clause_type": None, "pattern_id": None,
                                                       "unusual_wording": False, "synthetic_outcomes": False, "abstain_reason": None}})

    def defect_summary(self) -> dict | None:  # caller holds the lock
        steps = [x for x in self.run_steps if x.get("step") in DEFECT_STAGES]
        if not steps:
            return None
        counts: dict[str, int] = {}
        final: dict[tuple, str] = {}  # last status per (rule, clause)
        for x in steps:
            counts[x["step"]] = counts.get(x["step"], 0) + 1
            if isinstance(x.get("status"), str):
                final[(x.get("rule_id"), x.get("clause_id"))] = x["status"]
        reasons = {d["reason"] for d in self.diagnostics}
        budget = ("exceeded" if reasons & {"budget_exceeded", "spend_cap"} else
                  "unavailable" if reasons & {"missing_budget_or_key", "missing_key"} else "ok")
        by = list(final.values())
        return {"rules_routed": counts.get("rule_routed", 0), "present": by.count("present"), "deduct": by.count("deduct"),
                "abstain": by.count("abstain"), "stage_counts": counts, "budget_status": budget}

    def finish(self, run, outcome: str = "ok", completion: dict | None = None) -> dict:
        completion = completion or run.summary()
        with self._lock:
            err = self.error
            state = "model_unavailable" if err and err["class"] == "ModelUnavailable" else "error" if err or outcome == "error" else "ok"
            return json.loads(json.dumps({
                "schema": SCHEMA_VERSION, "run_id": run.id, "route": run.route, "outcome": state, "error": err, "contract": self.contract,
                "input": self.input, "models": self.models, "thresholds": self.thresholds, "path": self.path,
                "fallback_reason": self.fallback_reason, "ms_total": int((time.time() - run.started) * 1000),
                "cost_complete": completion["cost_complete"], "pending_stages": completion["pending_stages"],
                "spend": completion,
                "run_steps": self.run_steps, "clauses": [self.clauses[k] for k in sorted(self.clauses)],
                "diagnostics": self.diagnostics, "defect_summary": self.defect_summary()}, default=_plain))


def _cur() -> Trace | None:
    from pipeline import spend  # lazy: spend imports this module
    r = spend._RUN.get()
    return r.trace if r is not None else None


@contextmanager
def clause(i: int):
    token = _CLAUSE.set(i)
    try:
        yield
    finally:
        _CLAUSE.reset(token)


def meta(i: int, text: str | None, start: int | None = None, end: int | None = None) -> None:
    t = _cur()
    if t is None:
        return
    text = str(text or "")
    with t._lock:
        t.entry(i).update(start=0 if start is None else start, end=len(text) if end is None else end, chars=len(text),
                          words=len(text.split()), sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())


def step(name: str, /, **data) -> None:
    t = _cur()
    if t is not None:
        with t._lock:
            t.entry(_CLAUSE.get())["steps"].append({"step": name, **_sanitize_fields(data)})


def run_step(name: str, /, **data) -> None:
    t = _cur()
    if t is not None:
        with t._lock:
            t.run_steps.append({"step": name, **_sanitize_fields(data)})


@contextmanager
def _time(add, name: str, data: dict):
    t0 = time.perf_counter()
    try:
        yield data
    finally:  # recorded even when the body raises
        add(name, {**data, "ms": int((time.perf_counter() - t0) * 1000)})


@contextmanager
def timed(name: str, /, **data):
    i = _CLAUSE.get()
    with _time(lambda n, d: _add_clause_step(i, n, d), name, data) as d:
        yield d


def _add_clause_step(i: int, name: str, data: dict) -> None:
    t = _cur()
    if t is not None:
        with t._lock:
            t.entry(i)["steps"].append({"step": name, **_sanitize_fields(data)})


def _add_run_step(name: str, data: dict) -> None:
    t = _cur()
    if t is not None:
        with t._lock:
            t.run_steps.append({"step": name, **_sanitize_fields(data)})


@contextmanager
def run_timed(name: str, /, **data):
    with _time(_add_run_step, name, data) as d:
        yield d


def set_run(**fields) -> None:
    t = _cur()
    if t is None:
        return
    with t._lock:
        for k, v in fields.items():
            if k in _RUN_FIELDS and not (k in ("path", "fallback_reason") and getattr(t, k) is not None):
                setattr(t, k, _clean(v) if not isinstance(v, dict) else _sanitize_fields(v))


def fail(stage: str, exc: BaseException) -> None:
    t = _cur()
    if t is None:
        return
    cause = exc.__cause__
    status = getattr(getattr(cause or exc, "response", None), "status_code", None)
    with t._lock:  # class names and a status only: str(exc) can carry URLs and keys
        t.error = {"class": type(exc).__name__, "stage": stage, "cause_class": type(cause).__name__ if cause else None,
                   "status": status if isinstance(status, int) else None}


_UNSET = object()


def outcome(i: int, match: dict | None, abstain_reason=_UNSET) -> None:
    t = _cur()
    if t is None:
        return
    m = match or {}
    run = str(m.get("model_run") or "")
    with t._lock:
        e = t.entry(i)
        if abstain_reason is not _UNSET:
            why = abstain_reason
        elif match:
            why = None
        else:
            why = next((s.get("why") for s in reversed(e["steps"]) if s.get("result") == "abstain"), None)
        e["outcome"] = {"flagged": bool(match), "method": m.get("matching_method") or ("keyword" if match else None),
                        "clause_type": m.get("clause_type"), "pattern_id": m.get("pattern_id"),
                        "unusual_wording": bool(m.get("unusual_wording")),
                        # fail closed: a flag's figures count as simulated unless its model run is named and is not a SYNTHETIC one
                        "synthetic_outcomes": bool(match) and not (run and not run.startswith("SYNTHETIC")),
                        "abstain_reason": why}


def _cur_run():
    from pipeline import spend
    return spend._RUN.get()


def _label(v, limit: int = 80):
    """A short label or None: strings (or ints, as text) only, never prose."""
    if isinstance(v, int) and not isinstance(v, bool):
        v = str(v)
    return v[:limit] if isinstance(v, str) and len(v.split()) < 7 else None


def diagnostic(stage: str, reason: str, *, detail_class=None, status_code: int | None = None, recoverable: bool = True,
               clause_pos: int | None = None, **extra) -> None:
    """Record a typed reason code. `detail_class` is an exception class name (or an exception, reduced to its class name) and
    `status_code` a number: an exception's args or message are never stored. An unknown reason is recorded as backend_error."""
    r = _cur_run()
    if r is None:
        return
    t = r.trace
    if isinstance(detail_class, BaseException):
        detail_class = type(detail_class).__name__
    detail_class = detail_class if isinstance(detail_class, str) and _CLASS_NAME.match(detail_class) else None
    status_code = status_code if isinstance(status_code, int) and not isinstance(status_code, bool) else None
    reason = reason if reason in REASON_CODES else "backend_error"
    pos = clause_pos if clause_pos is not None else (_CLAUSE.get() or None)
    rec = {"stage": _label(stage) or "unknown", "reason": reason, "detail_class": detail_class, "status_code": status_code,
           "recoverable": bool(recoverable), "at_ms": int((time.time() - r.started) * 1000)}
    if pos is not None:
        rec["clause"] = pos
    extra = _sanitize_fields(extra, strict=True)
    if extra:
        rec["extra"] = extra
    brief = {"step": "diagnostic", "stage": rec["stage"], "reason": reason, "recoverable": rec["recoverable"]}
    with t._lock:
        if len(t.diagnostics) < _MAX_DIAGNOSTICS:
            t.diagnostics.append(rec)
        (t.entry(pos)["steps"] if pos is not None else t.run_steps).append(brief)


def defect_step(stage: str, *, rule_id: str | None = None, clause_id: str | None = None, status: str | None = None,
                probability: float | None = None, margin: float | None = None, votes: dict | None = None, model: str | None = None,
                threshold: float | None = None, ms: int | None = None, **extra) -> None:
    """Record one defect-engine step (a DEFECT_STAGES name) on the run; the finished record summarises them as `defect_summary`."""
    t = _cur()
    if t is None:
        return
    fields = {"rule_id": _label(rule_id), "clause_id": _label(clause_id), "status": _label(status, 40), "probability": _num(probability),
              "margin": _num(margin), "votes": votes if isinstance(votes, dict) else None, "model": _label(model, 120),
              "threshold": _num(threshold), "ms": ms if isinstance(ms, int) and not isinstance(ms, bool) else None, **extra}
    data = _sanitize_fields({k: v for k, v in fields.items() if v is not None}, strict=True)
    with t._lock:
        t.run_steps.append({"step": stage if isinstance(stage, str) else "unknown", **data})


def rerank_step(*, model: str, candidates: int, accepted: int, top_score: float | None = None, margin: float | None = None,
                threshold: float | None = None, ms: int | None = None, reason: str | None = None) -> None:
    """Record the precedent rerank: counts and scores only, never the candidate text."""
    t = _cur()
    if t is None:
        return
    data = {"model": _label(model, 120), "candidates": candidates, "accepted": accepted, "top_score": _num(top_score),
            "margin": _num(margin), "threshold": _num(threshold), "ms": ms, "reason": _label(reason, 80)}
    data = _sanitize_fields({k: v for k, v in data.items() if v is not None}, strict=True)
    with t._lock:
        t.run_steps.append({"step": "precedent_reranked", **data})


def summarize_trace(record: dict, timestamp: str | None = None) -> dict:
    """The compact `/runs` row for a finished trace record (schema 1 or 2)."""
    rec = record if isinstance(record, dict) else {}
    cl = [c for c in (rec.get("clauses") or []) if isinstance(c, dict)]
    spend_ = rec.get("spend") if isinstance(rec.get("spend"), dict) else {}
    ds = rec.get("defect_summary") if isinstance(rec.get("defect_summary"), dict) else {}
    return {"run_id": rec.get("run_id"), "route": rec.get("route"), "timestamp": timestamp, "outcome": rec.get("outcome"),
            "path": rec.get("path"), "clause_count": len(cl),
            "defects_count": ds.get("present", 0) if isinstance(ds.get("present"), int) else 0,
            "flagged_count": sum(1 for c in cl if (c.get("outcome") or {}).get("flagged")),
            "ms_total": rec.get("ms_total"), "cost_usd": spend_.get("cost_usd"),
            "accounting_status": spend_.get("accounting_status")}


def _iso(at) -> str | None:
    if isinstance(at, datetime.datetime):
        if at.tzinfo is None:
            at = at.replace(tzinfo=datetime.timezone.utc)
        return at.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    return str(at) if at is not None else None


class RunRingBuffer:
    """Thread-safe bounded store of the most recent finished records, for `/runs` when the database is offline."""

    def __init__(self, maxlen: int = 50):
        self._lock = threading.Lock()
        self._items: collections.deque = collections.deque(maxlen=max(1, int(maxlen)))

    def record(self, trace_record: dict) -> None:
        if not isinstance(trace_record, dict) or not trace_record.get("run_id"):
            return
        item = (_iso(datetime.datetime.now(datetime.timezone.utc)), json.loads(json.dumps(trace_record, default=_plain)))
        with self._lock:
            for old in [x for x in self._items if x[1].get("run_id") == trace_record["run_id"]]:
                self._items.remove(old)
            self._items.append(item)

    def list_recent(self, limit: int = 50) -> list[dict]:
        """Summary rows, newest first."""
        with self._lock:
            items = list(self._items)[::-1][:max(0, int(limit))]
        return [summarize_trace(rec, at) for at, rec in items]

    def get(self, run_id: str) -> dict | None:
        with self._lock:
            return next((json.loads(json.dumps(rec)) for _, rec in self._items if rec.get("run_id") == run_id), None)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


RECENT_RUNS = RunRingBuffer()


def _read(conn, fn):
    # same rule as `write`: a shared autocommit connection takes no transaction block; otherwise a savepoint keeps a failed read
    # from aborting the caller's open transaction
    if getattr(conn, "autocommit", False):
        return fn()
    with conn.transaction():
        return fn()


def read_recent(conn, limit: int = 50) -> list[dict]:
    """Newest-first `/runs` summary rows from `run_trace`. [] without a connection; database errors propagate so the caller can
    fall back to `RECENT_RUNS`."""
    if conn is None:
        return []
    limit = max(1, min(int(limit), 500))
    rows = _read(conn, lambda: conn.execute(
        "SELECT run_id::text, at, route, outcome, clauses, flagged, ms_total, trace FROM run_trace ORDER BY at DESC LIMIT %s",
        (limit,)).fetchall())
    out = []
    for run_id, at, route, outcome_, clauses, flagged, ms_total, tr in rows:
        row = summarize_trace(tr if isinstance(tr, dict) else {}, _iso(at))
        row.update(run_id=run_id, route=route, outcome=outcome_, ms_total=ms_total)
        if not row["clause_count"]:
            row["clause_count"] = clauses
        if not row["flagged_count"]:
            row["flagged_count"] = flagged
        out.append(row)
    return out


def read_run(conn, run_id: str) -> dict | None:
    """The full stored trace record, or None when there is no connection, the id is not a UUID, or no such run."""
    if conn is None:
        return None
    try:
        rid = str(uuid.UUID(str(run_id)))
    except ValueError:
        return None
    row = _read(conn, lambda: conn.execute("SELECT trace FROM run_trace WHERE run_id = %s", (rid,)).fetchone())
    return row[0] if row and isinstance(row[0], dict) else None


_PRUNED = 0.0


def write(conn, record: dict) -> None:
    """One row per run, then drop rows older than 30 days (at most hourly). A failed write is logged by class, never raised. The
    record also goes into the in-memory `RECENT_RUNS`, so `/runs` still has it when the database is offline."""
    try:
        RECENT_RUNS.record(record)
    except Exception:
        pass
    try:
        c, rid = record.get("contract") or {}, record["run_id"]
        dep = (record.get("models") or {}).get("deployment") or os.getenv("VERCEL_DEPLOYMENT_ID") or os.getenv("VERCEL_URL") or "local"
        cl = record.get("clauses") or []
        def insert():
            global _PRUNED
            conn.execute("""INSERT INTO run_trace (run_id, route, contract_id, part, parts, outcome, clauses, flagged, ms_total, deployment, trace)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)""",
                         (rid, record["route"], c.get("id"), c.get("part"), c.get("parts"), record["outcome"], len(cl),
                          sum(1 for x in cl if x["outcome"]["flagged"]), record["ms_total"], dep, json.dumps(record)))
            if time.time() - _PRUNED > 3600:
                conn.execute("DELETE FROM run_trace WHERE at < now() - interval '30 days'")
                _PRUNED = time.time()
        # The API shares one autocommit connection across request threads: each statement is its own transaction there, and
        # a transaction block would interleave between threads (OutOfOrderTransactionNesting lost rows in the first browser run).
        if getattr(conn, "autocommit", False):
            insert()
        else:
            with conn.transaction():  # savepoint, so a failed insert cannot abort the caller's open transaction
                insert()
    except Exception as e:
        logging.getLogger(__name__).warning("trace write failed (run %s): %s", record.get("run_id") if isinstance(record, dict) else None, type(e).__name__)
