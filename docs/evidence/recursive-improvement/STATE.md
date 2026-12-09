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

## Update 2026-12-04: phase 4, iteration 01
- PR 10 merged; main ede5742; pytest baseline there 456 passed, 1 failed, 0 skipped. Evidence branch now `claude/ri-campaign-2026-12-04-evidence` (this worktree).
- Candidate 01: branch `claude/ri-iter01-dedupe` (208f175, worktree `.worktrees/ri-cand-01`). One finding per defect, placed by the evidence answer.
- dev-fast 64 -> 77 exact; val 136 -> 155 exact (45.3% -> 51.7%), lower bound +2.7 points.
- Gate: FAIL on rule 4 only (overreach 5 -> 6 of 23, allowance 0). Possible noise failure; not promoted. Details: `ri-campaign-2026-12-04/iter-01/`.
- Val judgings used: 1 of 10. Spend so far about $0.71 (campaign ledger 3,127 calls, $0.695; repeat ledger $0.015).
- Machine note: new checkouts get CRLF line endings (system git `core.autocrlf=true`), which breaks `verify-package.py` byte hashes; run rule 9 on `git -c core.autocrlf=false archive` output.

## Update 2026-12-04: candidate 01, second judging
- Michael approved one val re-run. Result: exact 143 of 300 (run 1 was 155; baseline 136). Gate fails rules 1 and 4. Candidate 01 dropped, not promoted.
- Same code, two runs: 22 of 300 val cases change exact status. Phase 3's noise figure (0, from 30 cases) is far too low; thresholds NOT changed.
- Val judgings used: 2 of 10. Spend about $0.95 across three ledgers (campaign $0.695, repeat $0.015, rerun1 $0.237).

## Update 2026-12-04: noise re-measured on 300 val cases
- Baseline re-run (ede5742, same fingerprint, ledger ri-campaign-2026-12-04-noise, 1,064 calls, $0.237): 137 exact vs 136; 21 of 300 cases flip exact status; 3 of 23 overreach flips; 0 of 35 clean flips.
- `gate-thresholds.json` re-fixed once by the plan's formulas: needed rise 14 points, context allowance 3, grounded drop 3.4, source drop 6.6, family loss 5. Old file kept as `gate-thresholds.phase3-superseded.json`.
- Candidate 01 against these: both runs would fail rule 2 (rises 6.3 and 2.3). Not re-judged.
- Spend about $1.18 over four ledgers. Val judgings used: 2 of 10.

## Update 2026-12-05: noise definition changed by Michael ("Use total difference")
- `gate-thresholds.json`: noise = 0.33 points (136 vs 137), rule 2 needs 2 points; overreach allowance 3; recall drops 3.4 / 6.6; family loss 5.
- Procedure: two runs per side, empty caches; candidate run 1 vs `baseline-val`, run 2 vs `baseline-val-rerun1`; must pass the gate in both. gate.py unchanged.
- Candidate 01 re-judged on stored runs: pairing 1 passes, pairing 2 fails rule 1. Dropped for good.
- Cost per candidate now about $0.60 (dev-fast $0.11, val twice $0.48). Spend so far about $1.18. Val judgings: 2 of 10 (count each candidate once).

## Update 2026-12-06: iteration 02 passes the gate in both pairings
- Candidate: cross-family pruning (margin 0.1 on P(assessable) x P(defect)) then one rule-selection question per multi-rule clause. Branch `claude/project-thread-x0lb0d`, judged commit a8c5ff9 (runs at 4093b6d, same detector bytes).
- Val exact 136 -> 159 and 137 -> 166 of 300; every rule passes in both pairings. Packet: `ri-campaign-2026-12-04/iter-02/VERIFY-iter02.md`.
- Spend about $1.90 (this iteration $0.72 including a first dev-fast run of selection alone). Val judgings 3 of 10.
- Rule 14 judged against main 2d5dbca (docs-only difference from ede5742).

## Update 2026-12-06 (later): iteration 02 merged; noise candidate; iteration 03
- Iteration 02 merged (PR 13, main 0a3073c; evidence PR 14, 2c5a0db). Pytest baseline on main: 464 passed, 1 failed (ONNX). Main val baseline: 159, 166, and a third run 162.
- Noise candidate (applicability voting x3, `claude/project-thread-basazd`): 20 exact-status flips between its two val runs vs baseline 21; gate flips 144 vs 246; exact 137/137. Not a win; not judged.
- Tuning set `dev-wide` (300 cases) drawn from the reserve with Michael's yes ("Pick A"). Tuning only. Ids live in `dev-wide.json`, not `splits.json`: `splits.json` must equal `gate.cut_splits()` (a test checks it), so its reserve still lists all 800; a fresh val drawn from the reserve must exclude the 300 in `dev-wide.json`.
- Iteration 03 (joint tuning; dedupe on, margin 0.05; `claude/ri-iter03-tune`, 8667662): pairing 1 passes (159 -> 187), pairing 2 fails rule 1 (166 -> 177, lower bound 0.0). Packet: `iter-03/VERIFY-iter03.md`.
- Third candidate val run 176. Under the means rule (below): main 162.3 vs candidate 180.0 mean exact, rise 5.9 points, lower bound +3.3; rules 3 to 14 pass in all three pairings. PASS.
- Spend about $4.27 of $10. Val judgings 4 of 10 (the third run belongs to the same judging).

## Procedure change 2026-12-07 (Michael: "Sure yea, go ahead"), written before iteration 03's third val run finished
- Three val runs per side, each with an empty cache. Rule 1 and rule 2 are judged on the means: the candidate's mean exact rate must exceed the baseline's mean by at least the rule 2 bar (2 points), and the per-case paired lower 95% bound, computed on each case's mean exact status over the three runs per side, must be above 0.
- Rules 3 to 14 must pass in every pairing (run k vs baseline run k).
- Baseline for main 2c5a0db: `iter02ps-val` (159), `iter02ps-val-rerun1` (166), `main2c5-val-run3` (162).
- This change was made after iteration 03's first two runs were seen (pairing 2 failed the old rule 1), so iteration 03's verdict under it is weaker evidence than a clean test; later candidates are the first clean test.

## Waiting on Michael
1. Push of the iteration 03 branches (blocked by the PC's safety check until he writes "push" in the thread).

## Next action
Depends on item 1. The run-to-run spread (up to 10 cases on identical code) is now the main obstacle; a pre-registered rule using more runs per side would make future judgings less of a coin flip.
