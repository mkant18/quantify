# Review packet: phase 3 baseline (2026-12-04)

## Request
"Phase 3 the dollar cap is $10, call cap is nonexistent"; ledger names accepted ("Good on (2)"); rule 13 and the hand-off question delegated.
- R1 Unchanged detector run on dev-fast and val.
- R2 30-case repeat under a second ledger; noise measured.
- R3 Cost per case measured, inside the caps.
- R4 `gate-thresholds.json` written.
- R5 Rule 13 direction decided.

## Claims
| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | 150 of 150 dev-fast and 300 of 300 val cases completed at main 295efeb, no execution errors | `baseline.json` (`runs_ok`, `summaries`) | pass |
| R1 | Baseline exact-case accuracy: dev-fast 64 of 150 (42.7%), val 136 of 300 (45.3%) | `baseline.json` | pass |
| R2 | 30 repeat cases (10 faulty, 10 clean, 10 insufficient-context): 0 exact-status flips, 0 clean flips, 0 overreach flips, 0 recall difference; 18 of 950 finding statuses changed | `gate-thresholds.json` (`from_repeat_run`) | pass |
| R3 | Campaign ledger: 1,561 calls, about $0.347 for 450 cases ($0.00077 and 3.5 calls per case). Repeat ledger: 69 calls, about $0.015. Total about $0.36 | `baseline.json` (`cost`) | pass, on the ledger's own estimate |
| R4 | Thresholds stay at the starting values: 2 points, allowances 0, recall drops 2 points, family loss 2 | `gate-thresholds.json` | pass |
| R4 | The gate command runs on real val predictions: baseline against itself fails rules 1 and 2 only | `baseline.json` (`gate_self_check`) | pass |
| R5 | Published links gate; rejected-clause counts are report-only | `baseline-main/analogy-probe.json` (`rule_13`) | pass |

No screenshots: nothing here has a user interface.

## Fails before, passes after
Not a code change. Before: no baseline, no thresholds, `judge` never run on real predictions. After: the files above.

## Diff audit
| Check | Answer |
|---|---|
| Tests or checks deleted or loosened | none |
| skips, lint disables | none |
| Fixtures or expected values edited | none |
| Mocked where the real thing could run | the gate self-check used a hand-written external file marking rules 8 to 13 as pass; those rules were not being tested |
| Silent fallbacks | none |
| Config diverging from the plan | campaign cap $1.25 and 4,500 calls, repeat cap $1 and 300 calls (the plan's option (a)), inside Michael's $10. A 5-case smoke run came first on the same ledger; its cases were reused from cache. |
| Files the request did not need | `phase3.py`, kept so the figures can be recomputed |
| Requirements not implemented | none for phase 3. Phases 4 and 5 not started. |

## Not verified
- Cost against a provider invoice; the figure is the ledger's estimate from reported tokens.
- That val gold was not read by an agent beyond code: `phase3.py` scores val and prints totals only; per-case val results were never printed.
- The detector is not deterministic at the finding level (18 of 950 changed), so 0 case flips in 30 is a small sample.
- Rules 8 to 13 were not re-run for the self-check.
- Predictions live outside the repo in `M:/Coding_Projects/quantify-ri/`; they are not backed up.

## Re-run (from a clean checkout of main, no further spend because of the cache)
```
PYTHONPATH=. python docs/evidence/recursive-improvement/ri-campaign-2026-12-04/phase3.py full
python -m pipeline.eval.gate judge --baseline-commit HEAD --candidate-commit HEAD --baseline-predictions <val preds> --candidate-predictions <val preds> --thresholds <gate-thresholds.json> --external <file> --cache <campaign dir> --holdout-access-rows 0 --output gate.json
```
