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

## Update 2026-12-04, after "Merge all open prs and delete the branches and work trees that are stale"
- PR 8 merged (4294871), PR 9 retargeted to main and merged (295efeb). origin/main = 295efeb has the benchmark, scorer, detector and gate.
- 2b done-check met: `python -m pipeline.eval.gate` runs from a clean checkout of main; validate ok; pytest on 295efeb is 453 passed, 1 failed (ONNX), 0 skipped (`baseline-main/pytest-baselines.json`).
- Removed worktrees: ri-step0, ri-gate, litigation-pr, continuation-main-baseline, .pr1-verified. Deleted 11 merged local and 13 merged remote branches.
- This branch (`claude/ri-phase6-analogy-probe`) now has main merged in; it still holds the probe, its test and this file, with no PR.

## Update 2026-12-04: phase 3 done
- Michael: "Good on (2)" (ledger names), rule 13 and hand-off delegated to this session.
- Rule 13: published links gate; rejected counts report-only (`baseline-main/analogy-probe.json`).
- Hand-off: `pipeline/defects.py` treated as owned by this loop.
- Baseline at main 295efeb: dev-fast 64/150 exact (42.7%), val 136/300 (45.3%). Cost about $0.36 total, $0.00077 per case.
- Repeat run: 0 case flips in 30; 18 of 950 finding statuses changed. Thresholds = starting values (`ri-campaign-2026-12-04/gate-thresholds.json`).
- Campaign cache: `M:/Coding_Projects/quantify-ri/ri-campaign-2026-12-04` (ledger used about $0.35 of $1.25; 1,561 of 4,500 calls). Predictions in `M:/Coding_Projects/quantify-ri/out/`.
- Runner checkout: `.worktrees/ri-runner` (detached at main). Run with `doppler run --project quantify --config dev --only-secrets TYPESAFE_API_KEY -- env JEV_MODEL=jev-1.14.0 python -m pipeline.eval run ...`.
- val_judgings: 0 (the baseline is not a judging).

## Waiting on Michael
1. Sight of the phase 3 thresholds before any candidate is judged (plan, section 7). Phases 4 and 5 are approved but phase 4 has not started.
2. PR for this branch (probe, rule 13 baseline, campaign evidence) to reach main.

## Next action
Phase 4: diagnose on dev-fast only (gold from `dev-fast-gold.jsonl`), one candidate changing only `pipeline/defects.py`, run dev-fast, then val if dev-fast improves, judge, packet, stop.
