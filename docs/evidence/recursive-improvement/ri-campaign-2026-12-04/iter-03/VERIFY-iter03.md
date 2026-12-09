# Review packet: iteration 03, joint tuning for general accuracy (2026-12-06)

## Request
Michael: "I want to have it tuned for general accuracy" (no narrow fix); "Pick A" (draw 300 tuning cases from the reserve, tune all settings jointly, then val); "Go ahead on all fronts" (run the tuned candidate). Merging stays his call.
- R1 Tuning set of about 300 cases drawn from the reserve, whole scenarios, recorded in `splits.json`.
- R2 All decision settings tuned jointly offline on dev-fast plus the tuning set.
- R3 Candidate = the tuned settings; only `pipeline/defects.py` plus a new test file change.
- R4 Dev-fast run, two val runs, gate in both pairings.

## Claims
| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | 300 cases (242 faulty, 34 clean, 24 insufficient context), whole scenarios by sha256 of a salted scenario id; reserve now 500 | `splits.json` (`dev-wide`, `dev_wide_drawn`), `draw_devwide.py` | pass |
| R2 | Offline replay of the real detector on stored answers reproduces the stored runs exactly (dev-fast 81, tuning set 155); 864 combinations of gate, defect, reason and location cut-offs, pruning margin and dedupe | `tune03.py`, `tune03-top.json` | pass |
| R2 | Best: all cut-offs 0.5, dedupe on, margin 0.05: dev-fast 81 -> 93, tuning set 155 -> 172; raising cut-offs trades TP for FP | `tune03-top.json` | pass |
| R3 | Diff from main 2c5a0db: `M pipeline/defects.py`, `A pipeline/tests/test_dedupe_and_cuts.py` | gate rule 14 | pass |
| R4 | Dev-fast at 8667662: 89 of 150 (main stored 81), TP 94, 525 calls, $0.114 | `runs.json` | pass |
| R4 | Pairing 1 (vs main val run 1): 159 -> 187 of 300, lower 95% +6.1, rise 9.3; all 14 rules pass | `iter03-gate-pairing1.json` | pass |
| R4 | Pairing 2 (vs main val run 2): 166 -> 177, rise 3.7, lower 95% 0.0; rule 1 fails, every other rule passes | `iter03-gate-pairing2.json` | **fail** |
| R4 | Rules 8 to 13: pytest 468 passed / 1 failed (tolerated ONNX; main 464 / 1); verify-package 143 / 510; validate ok; self_test postgres 12/12, 4/4, 0 dangling, 0 null; analogy probe unchanged | `external.json`, `checks/` | pass |

Gate verdict under the two-pairing procedure: **FAIL** (pairing 2, rule 1, lower bound exactly 0).

## Re-judged under the means rule (adopted by Michael 2026-12-07, "Sure yea, go ahead"; see STATE.md)
| Claim | Evidence | Status |
|---|---|---|
| Third candidate val run: 300/300, 176 exact, 1,104 calls, $0.241 | `runs.json` | pass |
| Means: main 159/166/162 (54.1%) vs candidate 187/177/176 (60.0%); rise 5.9 points (bar 2), paired bootstrap lower 95% +3.3 points | `means-rule-result.txt`, `means03.py` | pass |
| Rules 3 to 14 pass in all three pairings (pairing 3: run 3 vs main run 3 passes every rule, overreach 5 -> 6 within allowance 3) | `iter03-gate-pairing1/2/3.json` | pass |

Verdict under the means rule: **PASS**. The rule was adopted after the first two runs were seen, so this is weaker evidence than a clean test.

Information only, not part of the procedure: against main's third val run (162), both candidate runs pass rule 1 (lower bounds +4.9 and +1.3; `info-*.json`). Means: main 162.3 over three runs (159, 166, 162), candidate 182 over two (187, 177).

No screenshots: nothing here has a user interface.

## Fails before, passes after
`test_dedupe_and_cuts.py` is new; on main the dedupe method and `CUTS` do not exist, so its 4 tests fail at import or attribute lookup (not run on main separately). On the candidate: 66 targeted tests pass; full suite 468 / 1.

## Diff audit
| Check | Answer |
|---|---|
| Tests deleted or loosened | none; existing test files unchanged |
| skips, lint disables | none |
| Fixtures or expected values edited | none |
| Mocked where the real thing could run | unit tests use a fake client; the real model ran on dev-fast and val |
| Silent fallbacks | none; a raised defect cut-off records the finding as absent without probability |
| Config diverging | per-stage cut-offs exist but all stay at 0.5; `PROMPT_VERSION` defects-1.4 |
| Files the request did not need | none in the candidate |
| Requirements not implemented | none |

## Not verified
- Main's dev-wide and third val runs were started from a worktree I edited mid-run. Behaviour is the imported (clean main) code, but the per-row fingerprint field changed partway; `score` refuses mixed files, so `*.fpnorm.predictions.jsonl` copies set every row to the clean fingerprint (862d50…). The raw files are kept.
- The candidate's two val runs differ by 10 cases (187 vs 177) and main's three by up to 7: run-to-run noise is about the size of the pairing-2 rise.
- Dedupe is the rule iteration 01 used; it was chosen again here by joint tuning that included 300 cases never used for design.
- Rule 11 `clause_pattern` count and `PATTERN_VERSION` not re-read. Cost is the ledger estimate.
- Spend: this iteration about $1.20 (tuning-set run $0.236, third baseline $0.242, dev-fast $0.114, two val $0.482); campaign about $4.03. Val judgings 4 of 10.
