# Recursive improvement: running state

Updated 2026-12-04. Branch `claude/ri-phase6-analogy-probe` (worktree `.worktrees/ri-loop`), cut from origin/main 8a9e4e5. Nothing pushed.

## Done
- **A / phase 6**: `pipeline/link/analogy_probe.py` + `pipeline/tests/test_analogy_probe.py`. Run on Postgres, no keys.
  Counts in `baseline-main/analogy-probe.json`: 20 links, 9 in handled types (7 types), 7 matched, 7 type-agree, 13 abstained;
  6 rejected ids, 6 texts found, 1 matched, 5 abstained; 0 null similarities.
- Self-test in the same shell: postgres, 12/12, 4/4, 0 dangling. clause_pattern = 166.
- Full pytest on this branch: 402 passed, 1 failed (tolerated ONNX test), 0 skipped (`baseline-main/pytest-tail-phase6.txt`).
- Review packet: `baseline-main/VERIFY-phase6.md`.

## Blocked
- **B / step 0**: `pipeline/eval/` and `benchmarks/contracts/` are NOT on origin/main (8a9e4e5). Brief for the benchmark owner: `step0-brief.md`. Stop here.
- C, D (phase 2, 2b): wait for step 0. E (phase 3): caps blank, no paid runs. F: needs Michael's yes each.

## Open for Michael
- Rule 13: which direction is "worse" for the rejected-clause counts (plan is silent).
- Run env: owner `.venv` python; HF_HOME, HF_HUB_OFFLINE=1, QUANTIFY_DATA_DIR set; pytest needs `--basetemp`.
