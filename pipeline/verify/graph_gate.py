"""One-command gate for the unified graph: unit tier, invariants I1–I9, link self-test, analogy probe, before/after table.

Every step is a subprocess and the gate fails closed: a non-zero exit, an unparseable report, a skipped test or a
step that was never reached all fail the run.

Run:
    uv run python -m pipeline.verify.graph_gate --require-postgres --report docs/evidence/2026-12-11-unified-graph/gate_report.json
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

from pipeline import config

UNIT_MARKER_EXPR = "not postgres and not accounting and not legacy_local and not live and not local_data"
REQUIRED_INVARIANTS = tuple(f"I{n}_" for n in range(1, 10))
MIN_SELF_TEST_CORRECT = 11
MIN_SELF_TEST_TOTAL = 12
MIN_PROBE_MATCHES = 19
MIN_PROBE_LINKS = 20

_PYTEST_COUNT = re.compile(r"(\d+) (passed|failed|skipped|errors?|xfailed|xpassed|deselected|warnings?)")
_PYTEST_SUMMARY_LINE = re.compile(r" in [\d.]+s")

Judge = Callable[[int, str], tuple[bool, str]]


def parse_pytest_summary(output: str) -> dict[str, int] | None:
    """Counts from pytest's final summary line (e.g. '1 failed, 3 passed, 1 skipped in 2.1s'); None if there is none."""
    for line in reversed(output.splitlines()):
        if _PYTEST_SUMMARY_LINE.search(line):
            counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0, "xfailed": 0, "xpassed": 0, "deselected": 0}
            for n, word in _PYTEST_COUNT.findall(line):
                key = "errors" if word.startswith("error") else word
                if key in counts:
                    counts[key] += int(n)
            return counts
    return None


def judge_pytest(exit_code: int, output: str) -> tuple[bool, str]:
    summary = parse_pytest_summary(output)
    if summary is None:
        return False, "no pytest summary line found"
    detail = ", ".join(f"{k}={v}" for k, v in summary.items() if v)
    if summary["failed"] or summary["errors"] or summary["skipped"]:
        return False, f"failures, errors or skips present: {detail}"
    if summary["passed"] == 0:
        return False, "no tests passed (vacuous unit tier)"
    if exit_code != 0:
        return False, f"pytest exited {exit_code}: {detail}"
    return True, detail


def _json_report(output: str) -> dict[str, Any] | None:
    try:
        report = json.loads(output)
    except json.JSONDecodeError:
        return None
    return report if isinstance(report, dict) else None


def judge_invariants(exit_code: int, output: str) -> tuple[bool, str]:
    report = _json_report(output)
    if report is None:
        return False, "invariants output is not a JSON object"
    by_id = {i.get("id", ""): i for i in report.get("invariants", [])}
    missing = [p for p in REQUIRED_INVARIANTS if not any(k.startswith(p) for k in by_id)]
    failed = sorted(k for k, i in by_id.items() if not i.get("pass"))
    if missing:
        return False, f"invariants not reported: {missing}"
    if failed or not report.get("pass"):
        return False, f"failed invariants: {failed or 'overall pass is false'}"
    if exit_code != 0:
        return False, f"graph_invariants exited {exit_code}"
    return True, f"{len(by_id)} invariants pass"


def judge_self_test(exit_code: int, output: str) -> tuple[bool, str]:
    report = _json_report(output)
    if report is None:
        return False, "self_test output is not a JSON object"
    correct, total = report.get("classification_top1_correct"), report.get("positive_total")
    detail = f"backend={report.get('actual_backend')}, correct={correct}/{total}, synthetic_fallback={report.get('synthetic_fallback')}"
    if report.get("synthetic_fallback") is not False or report.get("actual_backend") != "postgres":
        return False, detail
    if not isinstance(correct, int) or not isinstance(total, int) or total < MIN_SELF_TEST_TOTAL or correct < MIN_SELF_TEST_CORRECT:
        return False, detail
    return exit_code == 0, detail


def judge_analogy_probe(exit_code: int, output: str) -> tuple[bool, str]:
    report = _json_report(output)
    if report is None:
        return False, "analogy_probe output is not a JSON object"
    matched, links, null_sim = report.get("links_matched"), report.get("links_total"), report.get("null_similarity")
    detail = f"matched={matched}/{links}, null_similarity={null_sim}"
    if null_sim != 0 or not isinstance(matched, int) or not isinstance(links, int):
        return False, detail
    if links < MIN_PROBE_LINKS or matched < MIN_PROBE_MATCHES:
        return False, detail
    return exit_code == 0, detail


def build_steps(require_postgres: bool) -> list[tuple[str, list[str], Judge]]:
    invariants = ["uv", "run", "python", "-m", "pipeline.verify.graph_invariants"]
    if require_postgres:
        invariants.append("--require-postgres")
    return [
        ("unit_tier", ["uv", "run", "pytest", "-m", UNIT_MARKER_EXPR, "-q", "-rs"], judge_pytest),
        ("graph_invariants", invariants, judge_invariants),
        ("self_test", ["uv", "run", "python", "-m", "pipeline.link.self_test", "--require-backend", "postgres"], judge_self_test),
        ("analogy_probe", ["uv", "run", "python", "-m", "pipeline.link.analogy_probe"], judge_analogy_probe),
    ]


def run_step(name: str, argv: list[str], judge: Judge, *, timeout: int = 7200) -> dict[str, Any]:
    try:
        proc = subprocess.run(argv, cwd=config.REPO_ROOT, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return {"name": name, "argv": argv, "exit_code": None, "pass": False, "detail": f"timed out after {timeout}s", "stdout": "", "stderr": ""}
    ok, detail = judge(proc.returncode, proc.stdout)
    return {
        "name": name,
        "argv": argv,
        "exit_code": proc.returncode,
        "pass": ok and proc.returncode == 0,
        "detail": detail,
        "stdout": proc.stdout,
        "stderr": proc.stderr[-4000:],
    }


def run_steps(steps, runner=run_step) -> list[dict[str, Any]]:
    """Run in order; the first failing step stops the run and every later step is reported as not run (a failure)."""
    results: list[dict[str, Any]] = []
    for name, argv, judge in steps:
        if results and not results[-1]["pass"]:
            results.append({"name": name, "argv": argv, "exit_code": None, "pass": False, "detail": "not run: an earlier step failed", "stdout": "", "stderr": ""})
            continue
        results.append(runner(name, argv, judge))
    return results


NODE_TABLES = ("source", "contract", "clause_instance", "clause_pattern", "dispute", "outcome")
EDGE_TABLES = ("dispute_contract", "clause_pattern_member", "attribution")


def collect_counts(conn) -> dict[str, Any]:
    """Current DB shape: nodes per table, edges, graded links, denominator totals, latest-run ingest_audit per source."""
    count = lambda t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    denom = conn.execute(
        """SELECT count(*), coalesce(sum(disputed_contracts), 0), coalesce(sum(undisputed_contracts), 0),
                  coalesce(sum(total_observed_contracts), 0), coalesce(sum(n_full_contract), 0),
                  coalesce(sum(n_opinion_excerpt), 0), coalesce(sum(n_history_unknown), 0),
                  coalesce(sum(n_history_partial), 0), count(*) FILTER (WHERE rate_eligible)
           FROM pattern_denominator"""
    ).fetchone()
    audit = conn.execute(
        """SELECT source_kind, raw_count, loaded_count, rejected_count FROM ingest_audit
           WHERE run_id = (SELECT run_id FROM ingest_audit ORDER BY recorded_at DESC, id DESC LIMIT 1)
           ORDER BY source_kind"""
    ).fetchall()
    return {
        "nodes": {t: count(t) for t in NODE_TABLES},
        "edges": {t: count(t) for t in EDGE_TABLES},
        "graded_links": dict(conn.execute("SELECT evidence_grade, count(*) FROM attribution GROUP BY evidence_grade ORDER BY 1").fetchall()),
        "pattern_denominator": dict(zip(
            ("patterns", "disputed", "undisputed", "total_observed", "n_full_contract", "n_opinion_excerpt", "n_history_unknown",
             "n_history_partial", "rate_eligible_patterns"),
            (int(v) for v in denom),
        )),
        "ingest_audit": {k: {"raw": r, "loaded": l, "rejected": x} for k, r, l, x in audit},
    }


def flatten_counts(counts: dict[str, Any]) -> dict[str, int]:
    flat: dict[str, int] = {}
    for section, body in counts.items():
        for key, value in body.items():
            if isinstance(value, dict):
                for sub, n in value.items():
                    flat[f"{section}.{key}.{sub}"] = n
            else:
                flat[f"{section}.{key}"] = value
    return flat


def before_after_table(before: dict[str, Any] | None, after: dict[str, Any]) -> list[dict[str, Any]]:
    old = flatten_counts(before) if before else {}
    new = flatten_counts(after)
    rows = []
    for metric in sorted(set(old) | set(new)):
        b, a = old.get(metric), new.get(metric)
        rows.append({"metric": metric, "before": b, "after": a, "delta": None if b is None or a is None else a - b})
    return rows


def render_table(rows: list[dict[str, Any]]) -> str:
    cell = lambda v: "-" if v is None else str(v)
    width = max((len(r["metric"]) for r in rows), default=6)
    lines = [f"{'metric'.ljust(width)}  {'before':>10}  {'after':>10}  {'delta':>10}"]
    lines += [f"{r['metric'].ljust(width)}  {cell(r['before']):>10}  {cell(r['after']):>10}  {cell(r['delta']):>10}" for r in rows]
    return "\n".join(lines)


def load_baseline(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("counts", data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--require-postgres", action="store_true", required=True, help="the gate only runs against Postgres")
    ap.add_argument("--report", type=Path, required=True, help="JSON report output path")
    ap.add_argument("--baseline", type=Path, help="counts JSON (or a previous gate report) to show as 'before'")
    args = ap.parse_args(argv)

    results = run_steps(build_steps(args.require_postgres))
    before = load_baseline(args.baseline) if args.baseline else None
    counts_error = None
    after: dict[str, Any] | None = None
    try:
        from pipeline.db import connect

        with connect(register=False) as conn:
            after = collect_counts(conn)
    except Exception as exc:
        counts_error = f"{type(exc).__name__}: {exc}"
    table = before_after_table(before, after) if after is not None else []

    passed = all(r["pass"] for r in results) and after is not None
    report = {
        "pass": passed,
        "steps": results,
        "counts": after,
        "counts_error": counts_error,
        "baseline": str(args.baseline) if args.baseline else None,
        "before_after": table,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for r in results:
        print(f"[{'PASS' if r['pass'] else 'FAIL'}] {r['name']}: {r['detail']}")
    if counts_error:
        print(f"[FAIL] before_after: {counts_error}")
    else:
        print(render_table(table))
    print("GATE PASS" if passed else "GATE FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
