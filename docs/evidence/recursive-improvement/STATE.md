# Recursive improvement: running state

Updated 2026-12-04. Branch `claude/ri-phase6-analogy-probe` (worktree `.worktrees/ri-loop`), cut from origin/main 8a9e4e5. Pushed to origin.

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

## Michael's answers, 2026-12-04 (second message)
- Branch pushed to origin on his go-ahead (no PR asked for).
- Phase 3 cap: $10 total, no call cap. Ledger name: he expects it "in the supabase"; the plan's ledger is a file
  (`pipeline/eval/budget.py`, one per campaign cache directory, hard $5 ceiling each, `--max-calls` default 60), so a name is still needed.
- Phases 4 and 5: approved. Still need step 0, phase 3 thresholds, and the detector session's hand-off of `pipeline/defects.py`.

## Waiting on Michael (checked against origin/main 8a9e4e5, 2026-12-04)
1. Step 0 is still not on main and there are no open PRs. Either the benchmark owner's session does `step0-brief.md`, or Michael reverses decision 2 and tells this session to do it.
2. Campaign ledger name (a directory name), and whether $10 means two $5 ledgers.
3. Rule 13 direction for the rejected-clause counts.
4. Rest of phase 6 (retrieval evaluator): needs `eval/` from `origin/codex/improve-wording-retrieval` merged to main.

## Next action after step 0 lands
Cut a new branch from the new origin/main; run `python -m pipeline.eval validate`; write `splits.json` and `dev-fast-gold.jsonl`;
add `pipeline/eval/gate.py` and `pipeline/tests/test_eval_gate.py`; re-record the pytest baseline on that main.
