"""Mutation harness for the reliability spine (Track B Phase 1.3).

Each mutant is a single exact-string rewrite of a real source line. The harness applies it to a private scratch copy
of the tree (the real checkout is never touched, so an interrupted run cannot leave a mutated file behind), runs the
focused regression suite in a fresh interpreter, and reports CAUGHT / MISSED / APPLY_ERROR. `--strict` exits non-zero
when anything is missed, fails to apply, or the unmutated baseline is not green, so CI can gate on detector quality
instead of coverage.

Runtime design (the gate used to run the whole ~35s suite per mutant, serially, which exceeded the CI budget):
  * Verdict is unchanged: a mutant is CAUGHT iff the full TESTS suite fails (or hangs) under it. The suite is run in
    two stages that together cover exactly TESTS: a ~2s FAST stage first, then, only for mutants the fast stage did
    not catch, the SLOW_TESTS stage (the six exhaustive property tests that dominate the ~35s runtime).
  * Mutants run concurrently, each worker owning an isolated scratch copy (`--jobs`).
  * Each stage has a wall-clock timeout; a mutant that hangs the suite (e.g. an infinite loop) counts as CAUGHT.
  * A green baseline (unmutated tree, both stages) is required, otherwise "everything fails" would read as CAUGHT.

Targets come from the PR #29 replay mutants (docs/evidence/2026-12-11-phase3-val/replay/mutate.py) plus the
calibration, dedupe, router, symbolic-verifier and budget invariants added in this phase.
"""
from __future__ import annotations

import argparse
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TESTS = (
    "pipeline/tests/test_reliability_redesign.py",
    "pipeline/tests/test_reliability_failbefore.py",
    "pipeline/tests/test_defect_applicability_vote.py",
    "pipeline/tests/test_grounded_location_vote.py",
    "pipeline/tests/test_dedupe_and_cuts.py",
    "pipeline/tests/test_symbolic_verifiers.py",
    "pipeline/tests/test_budget_calibration.py",
    "pipeline/tests/test_no_rule_id_overfitting.py",
    "pipeline/tests/test_stage_adaptive_kernel.py",
    "pipeline/tests/test_generalizable_error_clusters.py",
)

# The exhaustive / 10k-world property tests (~30s of the ~35s suite). They run in the second stage, only for mutants
# the fast stage failed to catch, so the union of both stages is still exactly TESTS. Prefix node ids (parametrized
# variants are included).
SLOW_TESTS = (
    "pipeline/tests/test_stage_adaptive_kernel.py::test_state_chart_10000_worlds_with_stage_config_and_proof_conflicts",
    "pipeline/tests/test_reliability_redesign.py::test_pool_is_a_function_of_the_sample_multiset",
    "pipeline/tests/test_reliability_redesign.py::test_state_chart_exhaustively",
    "pipeline/tests/test_reliability_redesign.py::test_noul_pool_is_order_invariant",
)
FAST_TIMEOUT = 30    # fast stage normally takes ~2s; anything near this is a hang
SLOW_TIMEOUT = 300   # slow stage normally takes ~30s (more on a loaded 2-vCPU runner)
MAX_JOBS = 8

# Top-level entries the tests need to *write* nothing into except via these copies; everything else is symlinked.
COPIED = ("pipeline", "api", "eval", "prompts", "tools", "scripts", "conftest.py", "pyproject.toml")
SKIPPED = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}

# name -> (relative path, exact original snippet, replacement)
MUTANTS: dict[str, tuple[str, str, str]] = {
    # --- resampling / voting / soundness (defects.py) ---
    "radius_shrunk": ("pipeline/defects.py",
                      '"applicability":       {"radius": 0.10, "max_samples": 3, "cut": 0.50},',
                      '"applicability":       {"radius": 0.05, "max_samples": 3, "cut": 0.50},'),
    "stage_config_radius_bypassed": ("pipeline/defects.py",
                                     '"defects":             {"radius": 0.15, "max_samples": 5, "cut": 0.50},',
                                     '"defects":             {"radius": 0.00, "max_samples": 5, "cut": 0.50},'),
    "gate_absent_lenient": ("pipeline/defects.py",
                            'return "absent" if gate == "not_applicable" and p >= CUTS["not_applicable"] '
                            'else "insufficient_context"',
                            'return "absent" if gate != "assessable" else "insufficient_context"'),
    "no_soundness_check": ("pipeline/defects.py",
                           "            assert_sound(findings, {", "            0 and assert_sound(findings, {"),
    "tie_not_conservative": ("pipeline/defects.py", "            decision = conservative\n", "            pass\n"),
    "state_extra_key": ("pipeline/defects.py",
                        '"authorities": authorities}', '"authorities": authorities, "symbolic_checks": {}}'),
    "argmax_unchecked": ("pipeline/defects.py",
                         "    if probs[value] < max(probs.values()):", "    if False:"),
    "radius_ignores_margin": ("pipeline/defects.py",
                              "    if len(ordered) > 1:\n        distances.append((p_top - ordered[1][1]) / 2.0)",
                              "    if len(ordered) > 1:\n        pass"),
    "radius_ignores_ungrounded_gap": (
        "pipeline/defects.py",
        "    if reject_label is not None and reject_margin > 0 and top_label != reject_label and reject_label in validated:\n"
        "        distances.append(abs((p_top - validated[reject_label]) - reject_margin) / 2.0)",
        "    if False:\n"
        "        distances.append(abs((p_top - validated[reject_label]) - reject_margin) / 2.0)",
    ),
    "cut_moved": ("pipeline/defects.py", '"location": 0.5', '"location": 0.4'),
    "resample_separate_calls": ("pipeline/defects.py",
                                "            extra = self.client.ask(state, batch)\n",
                                "            extra = self.client.ask(state, batch); "
                                "self.client.ask(state, {k: questions[k] for k in targets})\n"),
    "mean_not_order_invariant": ("pipeline/defects.py",
                                 '    return {"choice": max(labels, key=lambda l: (probs[l], l)), '
                                 '"probabilities": probs}',
                                 '    return {"choice": samples[0]["choice"], "probabilities": probs}'),
    "defect_cut_lowered": ("pipeline/defects.py", '"defect": 0.5', '"defect": 0.4'),
    "threshold_lowered": ("pipeline/defects.py", "THRESHOLD = 0.5", "THRESHOLD = 0.4"),
    "router_emits_absent": ("pipeline/defects.py",
                            'status = "insufficient_context" if missing else "unsupported"',
                            'status = "absent" if missing else "unsupported"'),
    "dedupe_cycle_drops": ("pipeline/defects.py",
                           "                if b in seen or (r, b) not in present:",
                           "                if (r, b) not in present:"),
    "dedupe_disabled": ("pipeline/defects.py", "DEDUPE = True", "DEDUPE = False"),
    "prune_margin_changed": ("pipeline/defects.py", "PRUNE_MARGIN = 0.05", "PRUNE_MARGIN = 0.0"),
    "max_samples_changed": ("pipeline/defects.py",
                            '"applicability":       {"radius": 0.10, "max_samples": 3, "cut": 0.50},',
                            '"applicability":       {"radius": 0.10, "max_samples": 1, "cut": 0.50},'),
    "selected_key_check_removed": ("pipeline/defects.py", "    if set(probs) != allowed:", "    if False:"),
    "selected_sum_check_removed": ("pipeline/defects.py",
                                   "    if abs(sum(probs.values()) - 1) > .05:", "    if False:"),
    # --- symbolic verifiers ---
    "offset_verify_bypassed": ("pipeline/symbolic_verifiers.py",
                               "    return bool(spans) and all(valid_evidence_span(s, text) for s in spans)",
                               "    return True"),
    "valid_span_blank_allowed": ("pipeline/symbolic_verifiers.py",
                                 "    return 0 <= start < end <= len(text) and bool(text[start:end].strip())",
                                 "    return 0 <= start < end <= len(text)"),
    "sanitize_marks_removed": ("pipeline/symbolic_verifiers.py",
                               '_MARK = "[untrusted_instruction_like_text] "', '_MARK = ""'),
    "pseudo_tags_kept": ("pipeline/symbolic_verifiers.py", "    out = _TAG.sub(tag, text)", "    out = text"),
    "month_days_wrong": ("pipeline/symbolic_verifiers.py", '"month": 30', '"month": 1'),
    "dollar_million_wrong": ("pipeline/symbolic_verifiers.py", '"million": 1e6', '"million": 1e3'),
    "business_days_ignored": ("pipeline/symbolic_verifiers.py",
                              '        business = any(w in unit for w in ("business", "working", "banking"))',
                              "        business = False"),
    "immediate_ignored": ("pipeline/symbolic_verifiers.py",
                          '"immediate": bool(_IMMEDIATE.search(text))}', '"immediate": False}'),
    # --- budget calibration (INV-8) ---
    "budget_bound_under_reserves": ("pipeline/eval/budget.py",
                                    "        bound = max(8192, (raw_bytes + 4096) * 2 + q_count * 512)",
                                    "        bound = 8192"),
    "budget_uncertain_ignored": ("pipeline/eval/budget.py", "            if uncertain:", "            if False:"),
    "budget_usage_bound_unchecked": ("pipeline/eval/budget.py",
                                     "            if type(used) is not int or not 0 <= used <= bound:",
                                     "            if type(used) is not int:"),
    "budget_limit_ignored": ("pipeline/eval/budget.py",
                             "            if count >= self.max_calls or total + reserved > self.limit:",
                             "            if count >= self.max_calls:"),
}


def _make_workspace(base: Path, index: int) -> Path:
    """An isolated scratch tree: real copies of the (small) code dirs a mutant may touch, symlinks to the rest."""
    work = base / f"w{index}"
    work.mkdir()
    for entry in ROOT.iterdir():
        if entry.name in SKIPPED:
            continue
        target = work / entry.name
        if entry.name in COPIED:
            if entry.is_dir():
                shutil.copytree(entry, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(entry, target)
        else:
            target.symlink_to(entry, target_is_directory=entry.is_dir())
    return work


def _pytest(work: Path, targets: tuple[str, ...], deselect: tuple[str, ...], timeout: int) -> str:
    """'pass' | 'fail' | 'hang' for one pytest invocation in `work`."""
    cmd = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *targets]
    for node in deselect:
        cmd += ["--deselect", node]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}  # same-size same-second rewrites must not hit a stale .pyc
    try:
        proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "hang"
    return "pass" if proc.returncode == 0 else "fail"


def _suite(work: Path) -> str:
    """Run TESTS in two stages. 'pass' only if both stages pass; a hang or failure in either is reported as-is."""
    fast = _pytest(work, TESTS, SLOW_TESTS, FAST_TIMEOUT)
    if fast != "pass":
        return fast
    return _pytest(work, SLOW_TESTS, (), SLOW_TIMEOUT)


def _run(work: Path, mutant: str, relative: str, before: str, after: str) -> str:
    path = work / relative
    original = path.read_text(encoding="utf-8")
    if original.count(before) != 1:
        return "APPLY_ERROR"
    path.write_text(original.replace(before, after, 1), encoding="utf-8")
    try:
        verdict = _suite(work)
    finally:
        path.write_text(original, encoding="utf-8")
    return "MISSED" if verdict == "pass" else "CAUGHT"  # a mutant that hangs the suite is still a detectable defect


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strict", action="store_true", help="exit 1 unless every mutant is caught and applies cleanly")
    ap.add_argument("--only", nargs="*", help="run just these mutants")
    ap.add_argument("--jobs", type=int, default=min(os.cpu_count() or 1, MAX_JOBS),
                    help="mutants to run concurrently, each in its own scratch tree (default: CPU count, max %d)" % MAX_JOBS)
    args = ap.parse_args(argv)
    selected = {name: spec for name, spec in MUTANTS.items() if not args.only or name in args.only}
    jobs = max(1, min(args.jobs, len(selected) + 1))
    started = time.monotonic()
    results: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="mutate-") as tmp:
        free: queue.Queue[Path] = queue.Queue()
        for index in range(jobs):
            free.put(_make_workspace(Path(tmp), index))

        def one(name: str, spec: tuple[str, str, str]) -> tuple[str, str, float]:
            work = free.get()
            began = time.monotonic()
            try:
                return name, _run(work, name, *spec), time.monotonic() - began
            finally:
                free.put(work)

        def baseline() -> tuple[str, str, float]:
            work = free.get()
            began = time.monotonic()
            try:
                return "<baseline>", _suite(work), time.monotonic() - began
            finally:
                free.put(work)

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = [pool.submit(baseline)] + [pool.submit(one, name, spec) for name, spec in selected.items()]
            outcomes = [future.result() for future in futures]
    baseline_verdict = outcomes[0][1]
    for name, result, seconds in outcomes[1:]:
        results[name] = result
        print(f"{result:12} {name} ({seconds:.1f}s)", flush=True)
    caught = sum(result == "CAUGHT" for result in results.values())
    missed = [name for name, result in results.items() if result == "MISSED"]
    broken = [name for name, result in results.items() if result == "APPLY_ERROR"]
    print(f"\n{caught}/{len(results)} CAUGHT, {len(missed)} MISSED, {len(broken)} APPLY_ERROR "
          f"({time.monotonic() - started:.0f}s, {jobs} jobs)")
    if baseline_verdict != "pass":
        print(f"BASELINE {baseline_verdict.upper()}: the unmutated suite is not green, so CAUGHT results are meaningless")
        return 1
    if args.strict and (missed or broken):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
