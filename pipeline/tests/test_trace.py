"""Run trace: recording into the current spend run, the schema-2 record (additive over schema 1), no clause text or exception text, and run_trace storage."""
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from pipeline import spend, trace
from pipeline.tests.test_core import db  # noqa: F401  (scratch schema with migrations; skips without Postgres)

TOP = {"schema", "run_id", "route", "outcome", "error", "contract", "input", "models", "thresholds", "path", "fallback_reason",
       "ms_total", "cost_complete", "pending_stages", "spend", "run_steps", "clauses", "diagnostics", "defect_summary"}
SCHEMA1_TOP = TOP - {"diagnostics", "defect_summary"}
CLAUSE = {"position", "start", "end", "chars", "words", "sha256", "steps", "outcome"}
TEXT = "The vendor shall indemnify the buyer against every claim."


def test_everything_is_a_noop_outside_a_run():
    with trace.clause(3):
        trace.meta(3, TEXT)
        trace.step("x", a=1)
        with trace.timed("t") as d:
            d["k"] = 1
        trace.run_step("r")
        with trace.run_timed("rt"):
            pass
        trace.set_run(path="embedding")
        trace.fail("embedding", RuntimeError("boom"))
        trace.outcome(3, None)


def test_workers_record_under_their_own_clause_of_the_callers_run():
    def work(i):
        with trace.clause(i):
            trace.step("s", i=i)

    with spend.run("/analyze") as r:
        with ThreadPoolExecutor(4) as p:
            list(p.map(spend.carry(work), range(6)))
        trace.step("no_clause_set")  # default clause 0
    rec = r.trace.finish(r)
    by = {c["position"]: c["steps"] for c in rec["clauses"]}
    assert [c["position"] for c in rec["clauses"]] == list(range(6))
    assert by[3] == [{"step": "s", "i": 3}]
    assert {"step": "no_clause_set"} in by[0] and {"step": "s", "i": 0} in by[0]


def test_meta_keeps_a_fingerprint_never_the_text():
    with spend.run("/score") as r:
        trace.meta(0, TEXT, 10)
    rec = r.trace.finish(r)
    (c,) = rec["clauses"]
    import hashlib
    assert c["sha256"] == hashlib.sha256(TEXT.encode()).hexdigest()
    assert (c["start"], c["end"], c["chars"], c["words"]) == (10, len(TEXT), len(TEXT), 9)
    assert "indemnify" not in json.dumps(rec) and TEXT not in json.dumps(rec)


def test_timed_records_int_ms_and_still_records_when_the_body_raises():
    with spend.run("/score") as r:
        with trace.timed("a", x=1) as d:
            d["y"] = 2
        with pytest.raises(ValueError):
            with trace.timed("b") as d:
                d["seen"] = True
                raise ValueError("no")
        with trace.run_timed("rt", n=1):
            pass
    rec = r.trace.finish(r)
    a, b = rec["clauses"][0]["steps"]
    assert a["step"] == "a" and a["x"] == 1 and a["y"] == 2 and isinstance(a["ms"], int)
    assert b["step"] == "b" and b["seen"] is True and isinstance(b["ms"], int)
    assert rec["run_steps"][0]["step"] == "rt" and isinstance(rec["run_steps"][0]["ms"], int)


def test_set_run_first_write_wins_for_path_and_fallback():
    with spend.run("/analyze") as r:
        trace.set_run(path="embedding", fallback_reason=None, contract={"id": "c"}, models={"type": "m"})
        trace.set_run(path="keyword", fallback_reason="no_estimates")
        trace.set_run(path="memory_keyword", fallback_reason="spend_cap")
        trace.set_run(input={"chars": 5}, thresholds={"floor_sim": 0.4})
    rec = r.trace.finish(r)
    assert rec["path"] == "embedding" and rec["fallback_reason"] == "no_estimates"
    assert rec["contract"] == {"id": "c"} and rec["models"] == {"type": "m"}
    assert rec["input"] == {"chars": 5} and rec["thresholds"] == {"floor_sim": 0.4}


def test_fail_stores_classes_and_status_never_the_message():
    secret = "postgresql://user:pw@host/db"

    class ModelUnavailable(Exception):
        pass

    class Resp:
        status_code = 500

    cause = RuntimeError(secret)
    cause.response = Resp()
    e = ModelUnavailable(secret)
    e.__cause__ = cause
    with spend.run("/analyze") as r:
        trace.fail("embedding", e)
    rec = r.trace.finish(r)
    assert rec["error"] == {"class": "ModelUnavailable", "stage": "embedding", "cause_class": "RuntimeError", "status": 500}
    assert rec["outcome"] == "model_unavailable"
    assert secret not in json.dumps(rec) and "pw@host" not in json.dumps(rec)


def test_fail_without_cause_or_status_and_other_errors_give_outcome_error():
    with spend.run("/analyze") as r:
        trace.fail("type_model", KeyError("k"))
    rec = r.trace.finish(r)
    assert rec["error"] == {"class": "KeyError", "stage": "type_model", "cause_class": None, "status": None}
    assert rec["outcome"] == "error"
    with spend.run("/analyze") as r2:
        pass
    assert r2.trace.finish(r2, outcome="error")["outcome"] == "error"


def test_outcome_flagged_abstain_and_synthetic():
    with spend.run("/analyze") as r:
        trace.outcome(0, {"matching_method": "embedding", "clause_type": "Cap On Liability", "pattern_id": 12,
                          "unusual_wording": True, "model_run": "SYNTHETIC-outcomes:2026-12-03"})
        trace.outcome(1, {"clause_type": "Non-Compete", "model_run": "real"})
        with trace.clause(2):
            trace.step("gate_a", result="abstain", why="too_short")
            trace.step("gate_b", result="abstain", why="no_estimate")
            trace.step("gate_c", result="pass")
        trace.outcome(2, None)
        trace.outcome(3, None)
        trace.outcome(2, None, abstain_reason="forced")
    rec = r.trace.finish(r)
    o = {c["position"]: c["outcome"] for c in rec["clauses"]}
    assert o[0] == {"flagged": True, "method": "embedding", "clause_type": "Cap On Liability", "pattern_id": 12,
                    "unusual_wording": True, "synthetic_outcomes": True, "abstain_reason": None}
    assert o[1]["method"] == "keyword" and o[1]["synthetic_outcomes"] is False and o[1]["unusual_wording"] is False
    assert o[3]["flagged"] is False and o[3]["method"] is None and o[3]["abstain_reason"] is None
    assert o[3]["synthetic_outcomes"] is False  # nothing flagged, so no figures are shown
    assert o[2]["abstain_reason"] == "forced"


def test_abstain_reason_is_the_last_abstaining_step():
    with spend.run("/analyze") as r:
        with trace.clause(2):
            trace.step("gate_a", result="abstain", why="too_short")
            trace.step("gate_b", result="abstain", why="no_estimate")
            trace.step("gate_c", result="pass")
        trace.outcome(2, None)
    assert r.trace.finish(r)["clauses"][0]["outcome"]["abstain_reason"] == "no_estimate"


def test_finish_shape_is_exact_and_json_safe():
    class ModelUnavailable(Exception):
        pass

    with spend.run("/analyze") as r:
        trace.set_run(path="embedding", contract={"id": "u", "part": 1, "parts": 2})
        trace.run_step("segment", clauses=2)
        trace.meta(1, TEXT)
        trace.outcome(1, None)
        with trace.clause(0):
            trace.step("only_steps")  # steps but no meta or outcome
        trace.fail("embedding", ModelUnavailable("x"))
    rec = r.trace.finish(r)
    json.dumps(rec)
    assert set(rec) == TOP and rec["schema"] == 2 and rec["run_id"] == r.id and rec["route"] == "/analyze"
    assert rec["outcome"] == "model_unavailable" and isinstance(rec["ms_total"], int)
    assert [c["position"] for c in rec["clauses"]] == [0, 1]
    assert all(set(c) == CLAUSE for c in rec["clauses"])
    bare = rec["clauses"][0]
    assert bare["chars"] == 0 and bare["sha256"] is None and bare["outcome"]["flagged"] is False
    ok = trace.Trace().finish(r)
    assert ok["outcome"] == "ok" and ok["error"] is None and ok["clauses"] == [] and ok["path"] is None


def test_run_has_a_trace():
    with spend.run("/score") as r:
        assert isinstance(r.trace, trace.Trace) and r.summary()["by_model"] == []


def _record(r, n=2):
    trace.set_run(contract={"id": "00000000-0000-0000-0000-000000000001", "part": 2, "parts": 5}, models={"deployment": "local"})
    for i in range(n):
        trace.meta(i, TEXT)
        trace.outcome(i, {"matching_method": "embedding", "clause_type": "X"} if i == 0 else None)
    return r.trace.finish(r)


def test_write_inserts_one_row_and_prunes_old_ones_hourly(db, monkeypatch):
    monkeypatch.setattr(trace, "_PRUNED", 0.0)
    with spend.run("/analyze") as r:
        rec = _record(r)
    old = "11111111-1111-1111-1111-111111111111"
    db.execute("INSERT INTO run_trace (run_id, at, route, outcome, clauses, flagged, ms_total, trace) "
               "VALUES (%s, now() - interval '31 days', '/score', 'ok', 0, 0, 1, '{}')", (old,))
    trace.write(db, rec)
    row = db.execute("SELECT route, contract_id::text, part, parts, outcome, clauses, flagged, ms_total, deployment, trace "
                     "FROM run_trace WHERE run_id = %s", (r.id,)).fetchone()
    assert row[:6] == ("/analyze", "00000000-0000-0000-0000-000000000001", 2, 5, "ok", 2) and row[6] == 1
    assert row[8] == "local" and row[9]["run_id"] == r.id and len(row[9]["clauses"]) == 2
    assert db.execute("SELECT count(*) FROM run_trace WHERE run_id = %s", (old,)).fetchone()[0] == 0  # pruned
    # once an hour: an old row added now survives the next write
    db.execute("INSERT INTO run_trace (run_id, at, route, outcome, clauses, flagged, ms_total, trace) "
               "VALUES (%s, now() - interval '31 days', '/score', 'ok', 0, 0, 1, '{}')", (old,))
    with spend.run("/score") as r2:
        rec2 = r2.trace.finish(r2)
    trace.write(db, rec2)
    assert db.execute("SELECT count(*) FROM run_trace WHERE run_id = %s", (old,)).fetchone()[0] == 1


def test_write_failure_is_swallowed_and_logs_only_run_and_class(db, caplog):
    with spend.run("/analyze") as r:
        rec = _record(r)
    db.execute("SAVEPOINT s")
    db.execute("DROP TABLE run_trace CASCADE")
    db.execute("SET search_path = scratch")  # a dev database may hold its own public.run_trace; the savepoint restores the path
    with caplog.at_level(logging.WARNING):
        trace.write(db, rec)  # logged, not raised
    db.execute("ROLLBACK TO SAVEPOINT s")
    msgs = " ".join(x.getMessage() for x in caplog.records)
    assert r.id in msgs and "UndefinedTable" in msgs
    assert "run_trace" not in msgs and "indemnify" not in msgs and "sha256" not in msgs


def test_data_keys_may_collide_with_parameter_names_and_never_mask_the_body_error():
    with spend.run("/score") as r:
        trace.step("s", name="v")
        trace.run_step("r", name="v", ms=1)
        with trace.timed("t", ms=1, n=2, name="x"):
            pass
        with pytest.raises(ValueError):
            with trace.timed("u", n=1):
                raise ValueError("body")
    rec = r.trace.finish(r)
    assert rec["clauses"][0]["steps"][0] == {"step": "s", "name": "v"}
    assert rec["run_steps"][0]["name"] == "v" and [s["step"] for s in rec["clauses"][0]["steps"]] == ["s", "t", "u"]


def test_finish_never_stringifies_objects_and_keeps_non_builtin_numbers():
    import decimal
    import fractions
    secret = "postgresql://u:pw@h/db"
    with spend.run("/score") as r:
        trace.step("s", err=RuntimeError(secret), d=decimal.Decimal("0.894"), f=fractions.Fraction(1, 2),
                   i=decimal.Decimal(3) // 1)
    out = json.dumps(r.trace.finish(r))
    assert secret not in out and "pw@h" not in out
    s = json.loads(out)["clauses"][0]["steps"][0]
    assert s["err"] == "RuntimeError" and s["d"] == 0.894 and s["f"] == 0.5 and isinstance(s["d"], float)


def test_write_leaves_the_callers_transaction_usable_after_a_failure(db):
    with spend.run("/analyze") as r:
        rec = _record(r)
    trace.write(db, {**rec, "run_id": "not-a-uuid"})  # fails inside the INSERT
    assert db.execute("SELECT 1").fetchone()[0] == 1  # no manual rollback needed
    trace.write(db, rec)
    trace.write(db, rec)  # duplicate run_id
    assert db.execute("SELECT count(*) FROM run_trace WHERE run_id = %s", (r.id,)).fetchone()[0] == 1


def test_meta_none_and_write_never_raise():
    with spend.run("/score") as r:
        trace.meta(0, None)
    assert r.trace.finish(r)["clauses"][0]["chars"] == 0
    for bad in (None, 5, "x", [], {}):
        trace.write(None, bad)


@pytest.mark.postgres
def test_write_from_many_threads_on_one_autocommit_connection_keeps_every_row(caplog):
    """The API shares one autocommit connection across request threads."""
    import uuid
    from concurrent.futures import ThreadPoolExecutor

    import psycopg

    from pipeline import config
    from pipeline.ingest.migrate import MIGRATIONS
    try:
        conn = psycopg.connect(config.DATABASE_URL, connect_timeout=3, autocommit=True)
    except Exception as e:
        pytest.skip(f"no Postgres: {type(e).__name__}")
    schema = f"trace_threads_{uuid.uuid4().hex[:8]}"
    try:
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET search_path = {schema}, public")
        conn.execute((MIGRATIONS / "0009_run_trace.sql").read_text(encoding="utf-8"))
        recs = [{"run_id": str(uuid.uuid4()), "route": "/analyze", "outcome": "ok", "ms_total": 1, "clauses": []} for _ in range(24)]

        class Slow:  # widen the window between statements so overlapping writers really overlap
            autocommit = True

            def execute(self, *a):
                time.sleep(0.005)
                return conn.execute(*a)

            def transaction(self):
                return conn.transaction()
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda r: trace.write(Slow(), r), recs))
        assert not [x.getMessage() for x in caplog.records if "trace write failed" in x.getMessage()]
        assert conn.execute("SELECT count(*) FROM run_trace").fetchone()[0] == 24
    finally:
        conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        conn.close()


# ---- schema 2 ----------------------------------------------------------------------------------------------------------------

CANARY = "CANARY_CONFIDENTIAL_CLAUSE_TEXT_9981"
PROSE = ("The Supplier shall indemnify and hold harmless the Customer against every claim, loss and expense arising out of "
         f"{CANARY} including reasonable attorneys fees, whether or not the claim is ultimately successful.")


def test_schema_2_is_strictly_additive_over_schema_1():
    assert trace.SCHEMA_VERSION == 2 and SCHEMA1_TOP <= TOP and TOP - SCHEMA1_TOP == {"diagnostics", "defect_summary"}
    with spend.run("/score") as r:
        pass
    rec = r.trace.finish(r)
    assert set(rec) == TOP and rec["diagnostics"] == [] and rec["defect_summary"] is None


def test_diagnostic_and_helpers_are_noops_outside_a_run():
    trace.diagnostic("embedding", "timeout", detail_class="ReadTimeout")
    trace.defect_step("rule_routed", rule_id="r1")
    trace.rerank_step(model="m", candidates=3, accepted=1)


def test_reason_codes_are_the_canonical_set():
    assert trace.REASON_CODES == frozenset({
        "missing_key", "spend_cap", "credit_out_402", "timeout", "db_offline", "hosted_only_no_local_fallback", "rate_limit_429",
        "model_unavailable_404", "malformed_response", "budget_exceeded", "backend_error", "missing_budget_or_key"})


def test_diagnostic_records_a_typed_run_level_record():
    with spend.run("/analyze") as r:
        trace.diagnostic("embedding", "rate_limit_429", detail_class="HTTPStatusError", status_code=429, recoverable=False)
    rec = r.trace.finish(r)
    (d,) = rec["diagnostics"]
    assert set(d) == {"stage", "reason", "detail_class", "status_code", "recoverable", "at_ms"}
    assert (d["stage"], d["reason"], d["detail_class"], d["status_code"], d["recoverable"]) == (
        "embedding", "rate_limit_429", "HTTPStatusError", 429, False)
    assert isinstance(d["at_ms"], int) and d["at_ms"] >= 0
    assert rec["run_steps"] == [{"step": "diagnostic", "stage": "embedding", "reason": "rate_limit_429", "recoverable": False}]


def test_diagnostic_inside_a_clause_or_with_clause_pos_lands_on_that_clause():
    with spend.run("/analyze") as r:
        with trace.clause(4):
            trace.diagnostic("crosscheck", "timeout")
        trace.diagnostic("rerank", "model_unavailable_404", clause_pos=2)
        trace.diagnostic("embedding", "db_offline")
    rec = r.trace.finish(r)
    by = {c["position"]: c["steps"] for c in rec["clauses"]}
    assert by[4][0]["reason"] == "timeout" and by[2][0]["reason"] == "model_unavailable_404"
    assert [x["reason"] for x in rec["run_steps"]] == ["db_offline"]
    assert [(d["reason"], d.get("clause")) for d in rec["diagnostics"]] == [("timeout", 4), ("model_unavailable_404", 2), ("db_offline", None)]


def test_diagnostic_never_stores_exception_args_or_keys():
    secret = "sk-or-v1-SECRETKEY postgresql://u:pw@h/db"
    with spend.run("/analyze") as r:
        trace.diagnostic("embedding", "missing_key", detail_class=RuntimeError(secret), status_code="401")
        trace.diagnostic("embedding", "backend_error", detail_class=secret)  # a message passed as the class: dropped
        trace.diagnostic("embedding", "not-a-code", detail_class="ValueError")
    rec = r.trace.finish(r)
    out = json.dumps(rec)
    assert "SECRETKEY" not in out and "pw@h" not in out
    a, b, c = rec["diagnostics"]
    assert a["detail_class"] == "RuntimeError" and a["status_code"] is None
    assert b["detail_class"] is None
    assert c["reason"] == "backend_error"  # unknown codes never leak free text into the reason field


def test_defect_step_records_run_steps_and_summary():
    with spend.run("/analyze") as r:
        trace.defect_step("rule_routed", rule_id="r1", clause_id="c1")
        trace.defect_step("rule_routed", rule_id="r2", clause_id="c1")
        trace.defect_step("applicability_vote", rule_id="r1", clause_id="c1", votes={"a": "yes", "b": "yes"}, model="kev-4b")
        trace.defect_step("defect_scored", rule_id="r1", clause_id="c1", status="present", probability=0.91, margin=0.3,
                          threshold=0.5, ms=12, extra_label="x")
        trace.defect_step("defect_scored", rule_id="r2", clause_id="c1", status="abstain", probability=float("nan"))
        trace.defect_step("rule_selected", rule_id="r1", clause_id="c1", status="deduct")
        trace.defect_step("deduped", clause_id="c1")
    rec = r.trace.finish(r)
    json.dumps(rec, allow_nan=False)  # NaN probability was dropped, not emitted
    scored = next(s for s in rec["run_steps"] if s["step"] == "defect_scored")
    assert scored == {"step": "defect_scored", "rule_id": "r1", "clause_id": "c1", "status": "present", "probability": 0.91,
                      "margin": 0.3, "threshold": 0.5, "ms": 12, "extra_label": "x"}
    assert "probability" not in rec["run_steps"][4]
    ds = rec["defect_summary"]
    assert ds["rules_routed"] == 2 and ds["present"] == 0 and ds["deduct"] == 1 and ds["abstain"] == 1  # last status wins per rule
    assert ds["stage_counts"]["defect_scored"] == 2 and ds["budget_status"] == "ok"


def test_defect_summary_reports_budget_status_from_diagnostics():
    with spend.run("/analyze") as r:
        trace.defect_step("rule_routed", rule_id="r1", clause_id="c1")
        trace.defect_step("defect_scored", rule_id="r1", clause_id="c1", status="present")
        trace.diagnostic("defect", "budget_exceeded")
    ds = r.trace.finish(r)["defect_summary"]
    assert ds["present"] == 1 and ds["budget_status"] == "exceeded"
    with spend.run("/analyze") as r2:
        trace.defect_step("rule_routed", rule_id="r1")
        trace.diagnostic("defect", "missing_budget_or_key")
    assert r2.trace.finish(r2)["defect_summary"]["budget_status"] == "unavailable"


def test_rerank_step_records_counts_and_scores():
    with spend.run("/analyze") as r:
        trace.rerank_step(model="cohere/rerank-5-fast", candidates=8, accepted=3, top_score=0.77, margin=0.1, threshold=0.5, ms=40,
                          reason="below_threshold")
        trace.rerank_step(model="m", candidates=0, accepted=0)
    a, b = r.trace.finish(r)["run_steps"]
    assert a == {"step": "precedent_reranked", "model": "cohere/rerank-5-fast", "candidates": 8, "accepted": 3, "top_score": 0.77,
                 "margin": 0.1, "threshold": 0.5, "ms": 40, "reason": "below_threshold"}
    assert b == {"step": "precedent_reranked", "model": "m", "candidates": 0, "accepted": 0}


def test_zero_text_guard_drops_forbidden_keys_and_redacts_prose():
    out = trace._sanitize_fields({"text": TEXT, "Clause_Text": TEXT, "document": 1, "raw_text": 1, "content": 1, "prompt": 1, "body": 1,
                                  "quote": 1, "excerpt": 1, "clause_quote": 1, "evidence_text": 1, "label": "Cap On Liability",
                                  "sha": "a" * 64, "long": PROSE, "nested": {"quote": TEXT, "ok": [PROSE, "fine"]}, "n": 3})
    assert out == {"label": "Cap On Liability", "sha": "a" * 64, "long": "[redacted]", "nested": {"ok": ["[redacted]", "fine"]}, "n": 3}
    sha_long = {"x": "0123456789abcdef" * 4}
    assert trace._sanitize_fields(sha_long) == sha_long
    assert trace._sanitize_fields({"s": "word " * 40}, strict=False) == {"s": "[redacted]"}
    assert trace._sanitize_fields({"s": "one two three four five six seven"}, strict=True) == {"s": "[redacted]"}
    assert trace._sanitize_fields({"s": "one two three four five six seven"}) == {"s": "one two three four five six seven"}


def test_pii_canary_never_reaches_the_serialized_trace():
    with spend.run("/analyze") as r:
        trace.set_run(contract={"id": "c", "text": CANARY}, input={"note": PROSE}, models={"prompt": CANARY})
        with trace.clause(1):
            trace.step("s", text=CANARY, clause_text=CANARY, note=PROSE, label="ok")
            with trace.timed("t", content=CANARY, evidence_text=CANARY, why=PROSE):
                pass
        trace.run_step("rs", document=CANARY, body=CANARY, quote=CANARY, raw_text=CANARY, excerpt=PROSE)
        with trace.run_timed("rt", prompt=CANARY, clause_quote=CANARY):
            pass
        trace.diagnostic("embedding", "timeout", text=CANARY, note=PROSE, content=CANARY, clause_pos=1)
        trace.defect_step("defect_scored", rule_id="r1", clause_id="c1", status="present", text=CANARY, excerpt=PROSE,
                          votes={"a": PROSE, "quote": CANARY})
        trace.rerank_step(model=PROSE, candidates=1, accepted=1, reason=PROSE)
        trace.meta(1, f"{CANARY} {PROSE}")
    out = json.dumps(r.trace.finish(r))
    assert CANARY not in out and "indemnify" not in out and "attorneys" not in out
    assert "[redacted]" in out


def test_existing_step_kwargs_still_pass_through():
    with spend.run("/score") as r:
        trace.step("type_model", label="Cap On Liability", score=0.93, why="no_estimate", votes={"jev": "Non-Compete"})
    assert r.trace.finish(r)["clauses"][0]["steps"][0] == {
        "step": "type_model", "label": "Cap On Liability", "score": 0.93, "why": "no_estimate", "votes": {"jev": "Non-Compete"}}


def _rec(run_id, route="/analyze", flagged=1, present=2):
    return {"schema": 2, "run_id": run_id, "route": route, "outcome": "ok", "path": "embedding", "ms_total": 7,
            "clauses": [{"outcome": {"flagged": i < flagged}} for i in range(3)],
            "spend": {"cost_usd": 0.0125, "accounting_status": "complete"},
            "defect_summary": {"present": present, "deduct": 0, "abstain": 0}}


def test_summarize_trace_row_shape():
    row = trace.summarize_trace(_rec("rid"), "2026-12-10T00:00:00Z")
    assert row == {"run_id": "rid", "route": "/analyze", "timestamp": "2026-12-10T00:00:00Z", "outcome": "ok", "path": "embedding",
                   "clause_count": 3, "defects_count": 2, "flagged_count": 1, "ms_total": 7, "cost_usd": 0.0125,
                   "accounting_status": "complete"}
    legacy = trace.summarize_trace({"schema": 1, "run_id": "x", "clauses": None})  # schema 1 and junk are fine
    assert legacy["defects_count"] == 0 and legacy["clause_count"] == 0 and legacy["cost_usd"] is None
    assert trace.summarize_trace(None)["run_id"] is None


def test_ring_buffer_is_bounded_newest_first_and_replaces_by_run_id():
    ring = trace.RunRingBuffer(maxlen=3)
    for i in range(5):
        ring.record(_rec(f"r{i}"))
    ring.record(_rec("r4", flagged=0))  # same run again: replaced, not duplicated
    ring.record({"no": "run_id"})
    ring.record("junk")
    rows = ring.list_recent()
    assert [x["run_id"] for x in rows] == ["r4", "r3", "r2"] and rows[0]["flagged_count"] == 0
    assert [x["run_id"] for x in ring.list_recent(limit=2)] == ["r4", "r3"]
    assert all(x["timestamp"].endswith("Z") for x in rows)
    assert ring.get("r1") is None and ring.get("r3")["run_id"] == "r3" and ring.get("nope") is None
    got = ring.get("r3")
    got["route"] = "mutated"
    assert ring.get("r3")["route"] == "/analyze"  # callers get copies
    ring.clear()
    assert ring.list_recent() == []
    assert trace.RunRingBuffer(maxlen=0).list_recent() == []


def test_ring_buffer_survives_concurrent_writers():
    ring = trace.RunRingBuffer(maxlen=10)
    with ThreadPoolExecutor(8) as p:
        list(p.map(lambda i: ring.record(_rec(f"r{i}")), range(200)))
    assert len(ring.list_recent()) == 10


def test_write_feeds_the_recent_runs_buffer_even_with_no_database(monkeypatch):
    monkeypatch.setattr(trace, "RECENT_RUNS", trace.RunRingBuffer())
    with spend.run("/score") as r:
        trace.defect_step("defect_scored", rule_id="r", clause_id="c", status="present")
        rec = r.trace.finish(r)
    trace.write(None, rec)  # no connection: the DB insert fails and is logged, the buffer still has it
    (row,) = trace.RECENT_RUNS.list_recent()
    assert row["run_id"] == r.id and row["defects_count"] == 1
    assert trace.RECENT_RUNS.get(r.id)["schema"] == 2


def test_read_helpers_without_a_connection():
    assert trace.read_recent(None) == [] and trace.read_run(None, "x") is None


def test_read_run_rejects_a_non_uuid_without_touching_the_database():
    class Boom:
        def execute(self, *a):
            raise AssertionError("must not query")
    assert trace.read_run(Boom(), "not-a-uuid") is None


def test_read_recent_lets_database_errors_propagate_for_the_caller_to_fall_back():
    class Down:
        autocommit = True

        def execute(self, *a):
            raise ConnectionError("db down")
    with pytest.raises(ConnectionError):
        trace.read_recent(Down())
    with pytest.raises(ConnectionError):
        trace.read_run(Down(), "00000000-0000-0000-0000-000000000001")


@pytest.mark.postgres
def test_write_read_recent_and_read_run_round_trip_schema_2(db):
    with spend.run("/analyze") as r:
        trace.set_run(path="embedding", contract={"id": "00000000-0000-0000-0000-000000000001", "part": 1, "parts": 1})
        trace.defect_step("rule_routed", rule_id="r1", clause_id="c1")
        trace.defect_step("defect_scored", rule_id="r1", clause_id="c1", status="present", probability=0.9)
        trace.diagnostic("embedding", "rate_limit_429", status_code=429)
        trace.meta(0, TEXT)
        trace.outcome(0, {"matching_method": "embedding", "clause_type": "X"})
        rec = r.trace.finish(r)
    with spend.run("/score") as r2:
        rec2 = r2.trace.finish(r2)
    trace.write(db, rec)
    trace.write(db, rec2)
    rows = trace.read_recent(db, limit=10)
    assert {x["run_id"] for x in rows} == {r.id, r2.id}
    mine = next(x for x in rows if x["run_id"] == r.id)
    assert mine["route"] == "/analyze" and mine["defects_count"] == 1 and mine["clause_count"] == 1 and mine["flagged_count"] == 1
    assert mine["outcome"] == "ok" and mine["path"] == "embedding" and isinstance(mine["ms_total"], int)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+Z", mine["timestamp"])
    assert len(trace.read_recent(db, limit=1)) == 1
    full = trace.read_run(db, r.id)
    assert full["schema"] == 2 and full["diagnostics"][0]["reason"] == "rate_limit_429" and full["defect_summary"]["present"] == 1
    assert trace.read_run(db, "22222222-2222-2222-2222-222222222222") is None
    assert trace.read_run(db, "garbage") is None


@pytest.mark.postgres
def test_read_helpers_leave_a_non_autocommit_transaction_usable(db):
    assert trace.read_recent(db) == []
    assert db.execute("SELECT 1").fetchone()[0] == 1
