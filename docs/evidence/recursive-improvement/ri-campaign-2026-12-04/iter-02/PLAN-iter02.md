# Iteration 02: wrong rule on the right clause (2026-12-06)

Offline diagnosis and candidate design. No model calls, no spend. Predictions replayed from
`M:/Coding_Projects/quantify-ri/out/` (copied by the pruning thread).

## Diagnosis (dev-fast, 150 cases)

Extras (present findings not in gold), classified against the clauses gold labels:

| Run | Exact | FP | Same clause, other family | Same clause, same family | Other clause | Cases blocked only by same-clause extras |
|---|---|---|---|---|---|---|
| baseline-dev (ede5742) | 64 | 78 | 21 | 20 | 37 | 22 |
| iter01-dev (dedupe) | 77 | 57 | 14 | 16 | 27 | 20 |

Largest pairs on baseline (gold rule -> extra rule on the same clause): CONF_IP_RIGHTS_MISMATCH -> RESTRICTION_SCOPE_MISMATCH 4,
COC_REORG -> COC_TRIGGER 4, COC_DISCRETION -> COC_TRIGGER 3, COC_NOTICE -> TERM_NOTICE_MISMATCH 3. RESTRICTION_SCOPE_MISMATCH leaks
onto five other families.

Why: every (rule, clause) pair is judged on its own. A brief that names one term (say, notice) makes every sibling brief rule
in that family look "assessable", and the defect check then confirms it. Nothing ever compares the rules against each other.

Gold prior: in the 1,250 tune cases, 1,179 of 1,208 defective clauses (97.6%) carry exactly one rule; all 29 multi-rule clauses
are same-family, 25 of them COC. Dev-fast has 4.

Ceiling (`selection-ceiling.py`): a perfect one-rule-per-clause selector takes baseline 64 -> 85 exact (iter01 77 -> 96) with no
TP loss; forced to pick one even where gold has two, 84 with 2 TP lost. Cross-family pruning alone (pruning thread) gets 75.

## Candidate 02 (this branch, `pipeline/defects.py`, prompt `defects-1.3`)

New stage `rule_selection`, after evidence: for each clause with 2+ present findings, one choice question listing those rules
(title and applicability) plus `several_distinct`. The pick stays present; the others become `absent` (probability None, no
evidence). `several_distinct` or pick probability under 0.5 keeps all. Pre-selection findings are stored in the raw stage so any
policy can be replayed offline. Cost: one extra question per multi-rule clause (about 40 on dev-fast), batched with the rest.

Cross-family pruning is deliberately NOT in the code yet: the dev-fast run answers selection on every multi-rule clause, so
`selection-what-if.py` can score selection alone, pruning alone, and pruning then selection from one paid run, and the val
candidate is chosen from that.

## Paid runs (Michael's PC). Unverified on Windows: paths assume the repo at `M:\Coding_Projects\quantify`.

Step 1, dev-fast only (about $0.12, 150 cases, about 540 calls):

```powershell
cd M:\Coding_Projects\quantify
git fetch origin claude/project-thread-x0lb0d
git -c core.autocrlf=false worktree add .worktrees\ri-cand-02 FETCH_HEAD
cd .worktrees\ri-cand-02
$ids = python -c "import json;print(','.join(json.load(open('docs/evidence/recursive-improvement/splits.json'))['ids']['dev-fast']))"
$env:JEV_MODEL = "jev-1.14.0"
doppler run --project quantify --config dev --only-secrets TYPESAFE_API_KEY -- python -m pipeline.eval run --split tune --ids $ids --cache M:\Coding_Projects\quantify-ri\iter-02-dev-cache --budget-usd 0.25 --max-calls 700 --predictions M:\Coding_Projects\quantify-ri\out\iter02-dev.predictions.jsonl --output M:\Coding_Projects\quantify-ri\out\iter02-dev.run.json
$env:PYTHONPATH = "."
python docs\evidence\recursive-improvement\ri-campaign-2026-12-04\iter-02\selection-what-if.py M:\Coding_Projects\quantify-ri\out\iter02-dev.predictions.jsonl
```

Read the four rows against baseline 64. Go to val only if the best policy beats prune-only (75 on stored baseline) with TP
unchanged at 98 and clean_fa / overreach not worse.

Step 2, val judging (about $0.48, two runs, empty caches; counts as val judging 3 of 10; needs Michael's go). If the winner is
prune+select, add the pruning rule to `select_rules` first and re-run step 1 so the judged code is the code that ran.
Same command with `['ids']['val']`, cache `iter-02-val-cache-1` then `iter-02-val-cache-2`, outputs `iter02-val`, `iter02-val-rerun1`.
Then gate both pairings (run 1 vs `baseline-val`, run 2 vs `baseline-val-rerun1`), per STATE's 2026-12-05 procedure.

## Not verified
- No model has seen the new prompt; the ceiling is an upper bound, not a forecast. Iteration 01's offline +6 mostly vanished on val.
- Tuned on the same 150 cases it is measured on. Val is the first honest number.
- pytest: `test_contract_eval.py` and `test_eval_gate.py` pass here (60). The full suite was not run in this container
  (psycopg and other DB deps missing).
