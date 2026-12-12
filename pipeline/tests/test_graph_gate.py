"""Offline tests for the graph gate: pytest-summary parser, step judges, fail-closed run order, before/after table."""
from __future__ import annotations

import json

import pytest

from pipeline.verify import graph_gate as gate


@pytest.mark.parametrize("line, passed", [
    ("== 120 passed, 3 deselected in 4.20s ==", True),
    ("120 passed, 1 skipped in 4.20s", False),
    ("1 failed, 119 passed in 4.20s", False),
    ("2 errors, 118 passed in 4.20s", False),
    ("1 error in 0.50s", False),
    ("== 1 skipped in 0.10s ==", False),
])
def test_judge_pytest_fails_on_failures_errors_and_skips(line, passed):
    ok, _ = gate.judge_pytest(0 if passed else 1, f"collected\n{line}\n")
    assert ok is passed


def test_judge_pytest_skip_fails_even_with_exit_zero():
    ok, detail = gate.judge_pytest(0, "SKIPPED [1] x.py:3: reason\n5 passed, 1 skipped in 1.00s\n")
    assert not ok and "skipped=1" in detail


def test_judge_pytest_fails_closed_without_summary_or_with_nonzero_exit_or_no_passes():
    assert gate.judge_pytest(0, "garbage")[0] is False
    assert gate.judge_pytest(2, "5 passed in 1.00s")[0] is False
    assert gate.judge_pytest(0, "no tests ran in 0.01s")[0] is False


def invariants_report(**overrides):
    ids = ["I1_manifest", "I2_x", "I3_x", "I4_x", "I5_x", "I6_x", "I7_x", "I8_x", "I9_x"]
    invariants = [{"id": i, "pass": overrides.get(i, True)} for i in ids]
    return json.dumps({"pass": all(i["pass"] for i in invariants), "invariants": invariants})


def test_judge_invariants_requires_all_nine_to_pass():
    assert gate.judge_invariants(0, invariants_report())[0] is True
    assert gate.judge_invariants(1, invariants_report(I8_x=False))[0] is False
    missing = json.loads(invariants_report())
    missing["invariants"] = missing["invariants"][:8]
    assert gate.judge_invariants(0, json.dumps(missing))[0] is False
    assert gate.judge_invariants(0, "not json")[0] is False


def test_judge_self_test_requires_postgres_no_fallback_and_11_of_12():
    base = {"actual_backend": "postgres", "synthetic_fallback": False, "classification_top1_correct": 11, "positive_total": 12}
    assert gate.judge_self_test(0, json.dumps(base))[0] is True
    assert gate.judge_self_test(0, json.dumps({**base, "classification_top1_correct": 10}))[0] is False
    assert gate.judge_self_test(0, json.dumps({**base, "synthetic_fallback": True}))[0] is False
    assert gate.judge_self_test(0, json.dumps({**base, "actual_backend": "memory"}))[0] is False


def test_judge_analogy_probe_requires_zero_null_similarity_and_19_of_20():
    base = {"links_total": 20, "links_matched": 19, "null_similarity": 0}
    assert gate.judge_analogy_probe(0, json.dumps(base))[0] is True
    assert gate.judge_analogy_probe(0, json.dumps({**base, "null_similarity": 1}))[0] is False
    assert gate.judge_analogy_probe(0, json.dumps({**base, "links_matched": 18}))[0] is False
    assert gate.judge_analogy_probe(0, json.dumps({**base, "links_total": 3, "links_matched": 3}))[0] is False


def test_run_step_fails_closed_on_nonzero_exit_even_if_judge_accepts(tmp_path):
    result = gate.run_step("x", ["python3", "-c", "import sys; sys.exit(3)"], lambda code, out: (True, "ok"))
    assert result["pass"] is False and result["exit_code"] == 3


def test_run_steps_stops_at_first_failure_and_marks_the_rest_not_run():
    calls = []

    def runner(name, argv, judge):
        calls.append(name)
        return {"name": name, "pass": name != "b", "detail": ""}

    results = gate.run_steps([("a", [], None), ("b", [], None), ("c", [], None)], runner=runner)
    assert calls == ["a", "b"]
    assert [r["pass"] for r in results] == [True, False, False]
    assert results[2]["detail"].startswith("not run")


def test_build_steps_order_and_commands():
    steps = gate.build_steps(True)
    assert [s[0] for s in steps] == ["unit_tier", "graph_invariants", "self_test", "analogy_probe"]
    assert gate.UNIT_MARKER_EXPR in steps[0][1]
    assert "--require-postgres" in steps[1][1]
    assert steps[2][1][-2:] == ["--require-backend", "postgres"]


def test_before_after_table_and_baseline_unwrapping(tmp_path):
    before = {"nodes": {"source": 10}, "graded_links": {"court_finding": 5}}
    after = {"nodes": {"source": 12}, "graded_links": {"court_finding": 5, "model_inferred": 2}}
    rows = {r["metric"]: r for r in gate.before_after_table(before, after)}
    assert rows["nodes.source"] == {"metric": "nodes.source", "before": 10, "after": 12, "delta": 2}
    assert rows["graded_links.model_inferred"]["before"] is None and rows["graded_links.model_inferred"]["delta"] is None
    assert "nodes.source" in gate.render_table(list(rows.values()))
    path = tmp_path / "report.json"
    path.write_text(json.dumps({"counts": before}), encoding="utf-8")
    assert gate.load_baseline(path) == before


def test_collect_counts_shape():
    answers = iter([
        [(7,)], [(1,)], [(2,)], [(3,)], [(4,)], [(5,)],           # node tables
        [(6,)], [(8,)], [(9,)],                                      # edge tables
    ])
    class Conn:
        def execute(self, sql, params=None):
            if "FROM pattern_denominator" in sql:
                rows = [(2, 3, 4, 7, 5, 1, 1)]
            elif "FROM ingest_audit" in sql:
                rows = [("cuad", 10, 9, 1)]
            elif "GROUP BY evidence_grade" in sql:
                rows = [("court_finding", 2)]
            else:
                rows = next(answers)
            return type("C", (), {"fetchone": lambda s: rows[0], "fetchall": lambda s: rows})()

    counts = gate.collect_counts(Conn())
    assert counts["nodes"]["source"] == 7 and counts["edges"]["attribution"] == 9
    assert counts["graded_links"] == {"court_finding": 2}
    assert counts["pattern_denominator"]["total_observed"] == 7
    assert counts["ingest_audit"] == {"cuad": {"raw": 10, "loaded": 9, "rejected": 1}}
