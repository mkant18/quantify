"""Run trace: recording into the current spend run, the schema-1 record, no clause text or exception text, and run_trace storage."""
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from pipeline import spend, trace
from pipeline.tests.test_core import db  # noqa: F401  (scratch schema with migrations; skips without Postgres)

TOP = {"schema", "run_id", "route", "outcome", "error", "contract", "input", "models", "thresholds", "path", "fallback_reason",
       "ms_total", "cost_complete", "pending_stages", "spend", "run_steps", "clauses"}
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
    assert set(rec) == TOP and rec["schema"] == 1 and rec["run_id"] == r.id and rec["route"] == "/analyze"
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
