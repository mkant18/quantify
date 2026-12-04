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

## Update 2026-12-04, after "Can you not figure it out and get through this?"
Read as reversing decision 2: this session did step 0.
- **Step 0**: PR 8, branch `claude/ri-step0-benchmark-subset` (worktree `.worktrees/ri-step0`). validate ok (1,560 records); pytest 443 passed, 1 failed (ONNX), 0 skipped. Five API-dependent tests removed from `test_contract_eval.py`.
- **Phase 2 / 2b**: PR 9, branch `claude/ri-phase2-gate` (worktree `.worktrees/ri-gate`), stacked on PR 8. `gate.py`, `test_eval_gate.py` (10 tests), `splits.json` (150 / 300 / 800), `dev-fast-gold.jsonl`. pytest 453 passed, 1 failed, 0 skipped. Packet: `VERIFY-phase2.md` on that branch.
- **Not started**: phase 3 (plan: gate must be on origin/main first; ledger names not confirmed), phases 4 and 5.

## Waiting on Michael
1. Merge PR 8, then PR 9 (then this branch's phase 6 files, if wanted, by a PR).
2. Yes to the ledger names: `ri-campaign-2026-12-04` (campaign, $5 ceiling in code) and `ri-repeat-2026-12-04` ($1, 300 calls). $10 total means a second campaign ledger later.
3. Rule 13 direction for rejected-clause counts.
4. Detector hand-off of `pipeline/defects.py` (decision 3): the benchmark owner's session has not confirmed.

## Next action after the merges
New branch from origin/main; re-record pytest baseline on the merge commit; phase 3: run unchanged detector on dev-fast and val
(`python -m pipeline.eval run --split tune --ids ... --cache <campaign dir outside checkouts> --budget-usd ... --max-calls ...`),
30-case repeat under the second ledger, write `gate-thresholds.json`.

