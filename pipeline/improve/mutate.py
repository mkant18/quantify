"""Mutation harness for the reliability spine (Track B Phase 1.3).

Each mutant is a single exact-string rewrite of a real source line. The harness applies it, runs the focused
regression suite in a fresh interpreter, restores the file, and reports CAUGHT / MISSED / APPLY_ERROR. `--strict`
exits non-zero when anything is missed or fails to apply, so CI can gate on detector quality instead of coverage.

Targets come from the PR #29 replay mutants (docs/evidence/2026-12-11-phase3-val/replay/mutate.py) plus the
calibration, dedupe, router, symbolic-verifier and budget invariants added in this phase.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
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


def _run(mutant: str, relative: str, before: str, after: str) -> str:
    path = ROOT / relative
    original = path.read_text(encoding="utf-8")
    if original.count(before) != 1:
        return "APPLY_ERROR"
    path.write_text(original.replace(before, after, 1), encoding="utf-8")
    try:
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *TESTS],
                              cwd=ROOT, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return "CAUGHT"  # a mutant that hangs the suite is still a detectable defect
    finally:
        path.write_text(original, encoding="utf-8")
    return "CAUGHT" if proc.returncode != 0 else "MISSED"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strict", action="store_true", help="exit 1 unless every mutant is caught and applies cleanly")
    ap.add_argument("--only", nargs="*", help="run just these mutants")
    args = ap.parse_args(argv)
    selected = {name: spec for name, spec in MUTANTS.items() if not args.only or name in args.only}
    results = {name: _run(name, *spec) for name, spec in selected.items()}
    for name, result in results.items():
        print(f"{result:12} {name}")
    caught = sum(result == "CAUGHT" for result in results.values())
    missed = [name for name, result in results.items() if result == "MISSED"]
    broken = [name for name, result in results.items() if result == "APPLY_ERROR"]
    print(f"\n{caught}/{len(results)} CAUGHT, {len(missed)} MISSED, {len(broken)} APPLY_ERROR")
    if args.strict and (missed or broken):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
