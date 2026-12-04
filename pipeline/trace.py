"""Per-run decision trace (schema 1, docs/superpowers/specs/2026-12-03-plain-layer-run-trace-design.md). One `Trace` hangs on each
spend `Run`; the functions below record into the current run and do nothing outside one. It holds fingerprints, counts, labels and
exception classes, never contract text or exception messages. `write` stores the record in `run_trace` (migration 0009)."""
from __future__ import annotations

import contextvars
import hashlib
import json
import logging
import numbers
import os
import threading
import time
import uuid
import datetime
from contextlib import contextmanager

_CLAUSE: contextvars.ContextVar = contextvars.ContextVar("trace_clause", default=0)
_RUN_FIELDS = ("path", "fallback_reason", "contract", "input", "models", "thresholds")


def _plain(o):
    """json default: scalars only; anything else (an exception, a model) becomes its class name, never its text."""
    if isinstance(o, (uuid.UUID, datetime.date)):  # datetime is a date
        return str(o)
    if isinstance(o, numbers.Number):
        return int(o) if isinstance(o, numbers.Integral) else float(o)
    return type(o).__name__


class Trace:
    def __init__(self):
        self._lock = threading.Lock()
        self.path = self.fallback_reason = self.error = self.contract = self.input = self.models = self.thresholds = None
        self.run_steps: list[dict] = []
        self.clauses: dict[int, dict] = {}

    def entry(self, i: int) -> dict:  # caller holds the lock
        return self.clauses.setdefault(i, {"position": i, "start": 0, "end": 0, "chars": 0, "words": 0, "sha256": None, "steps": [],
                                           "outcome": {"flagged": False, "method": None, "clause_type": None, "pattern_id": None,
                                                       "unusual_wording": False, "synthetic_outcomes": False, "abstain_reason": None}})

    def finish(self, run, outcome: str = "ok", completion: dict | None = None) -> dict:
        completion = completion or run.summary()
        with self._lock:
            err = self.error
            state = "model_unavailable" if err and err["class"] == "ModelUnavailable" else "error" if err or outcome == "error" else "ok"
            return json.loads(json.dumps({
                "schema": 1, "run_id": run.id, "route": run.route, "outcome": state, "error": err, "contract": self.contract,
                "input": self.input, "models": self.models, "thresholds": self.thresholds, "path": self.path,
                "fallback_reason": self.fallback_reason, "ms_total": int((time.time() - run.started) * 1000),
                "cost_complete": completion["cost_complete"], "pending_stages": completion["pending_stages"],
                "spend": completion,
                "run_steps": self.run_steps, "clauses": [self.clauses[k] for k in sorted(self.clauses)]}, default=_plain))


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
            t.entry(_CLAUSE.get())["steps"].append({"step": name, **data})


def run_step(name: str, /, **data) -> None:
    t = _cur()
    if t is not None:
        with t._lock:
            t.run_steps.append({"step": name, **data})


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
            t.entry(i)["steps"].append({"step": name, **data})


def _add_run_step(name: str, data: dict) -> None:
    t = _cur()
    if t is not None:
        with t._lock:
            t.run_steps.append({"step": name, **data})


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
                setattr(t, k, v)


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


_PRUNED = 0.0


def write(conn, record: dict) -> None:
    """One row per run, then drop rows older than 30 days (at most hourly). A failed write is logged by class, never raised."""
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
