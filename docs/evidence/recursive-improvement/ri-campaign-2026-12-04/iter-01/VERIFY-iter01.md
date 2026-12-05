# Review packet: phase 4, iteration 01 (2026-12-04)

## Request
"Merge, then phase 4." Phase 4 in the plan: diagnose, one candidate, verify, evidence packet, stop.
- R1 PR 10 merged; pytest baseline re-recorded on the new main.
- R2 Diagnosis from dev-fast only.
- R3 One candidate, one lever, only `pipeline/defects.py` plus new tests.
- R4 Candidate run on dev-fast, then val; judged by the gate.
- R5 `gate.json` and this packet, pass or fail. Stop.

## Claims
| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | PR 10 merged; main is ede5742; pytest 456 passed, 1 failed (ONNX), 0 skipped; fingerprint unchanged with no new call | `summary.json`, STATE.md | pass |
| R2 | 57 of 86 non-exact dev-fast cases had an extra finding; the largest single group (25 extras) was the right rule on a second clause | counts in this packet; script `dev-fast-what-if.py` | pass |
| R3 | Diff is `M pipeline/defects.py`, `A pipeline/tests/test_defect_dedupe.py`; freeze checks pass | `gate.json` rule 14 | pass |
| R4 | dev-fast exact 64 -> 77 of 150; val exact 136 -> 155 of 300 (45.3% -> 51.7%), paired 95% lower bound +2.7 points | `summary.json`, `gate.json` rules 1, 2 | pass |
| R4 | Rules 1, 2, 3, 5 to 14 pass | `gate.json` | pass |
| R4 | Rule 4 fails: insufficient-context overreach 5 -> 6 of 23, allowance 0 | `gate.json` rule 4 | fail |
| R5 | Gate verdict: FAIL. Candidate not promoted, not merged | `gate.json` (`pass: false`) | pass (the packet exists; the candidate did not pass) |

No screenshots: nothing here has a user interface.

## Fails before, passes after
- `test_defect_dedupe.py` on main ede5742: 1 failed, 3 passed (the dedupe case fails). On the candidate: 4 passed.
- Full pytest on the candidate: 460 passed, 1 failed (same ONNX test), 0 skipped.

## Diff audit
| Check | Answer |
|---|---|
| Tests deleted or loosened | none |
| skips, lint disables | none |
| Fixtures or expected values edited | none |
| Mocked where the real thing could run | the new unit test uses a fake client; the real model ran on dev-fast and val |
| Silent fallbacks | none |
| Config diverging | `--max-calls 12000` and `--budget-usd 2.5` for this iteration (phase 3 used 4,500 and 1.25); inside the $5 ledger ceiling and Michael's $10 |
| Files the request did not need | none in the candidate |
| Requirements not implemented | none; no promotion because the gate failed |

## Not verified
- Whether the rule 4 failure is noise. The argument and the offline check say the dedupe rule cannot add an overreach, but only a paid re-run, or a look at val cases, would settle it, and neither was done.
- Rule 9 was run on the committed bytes, not the working checkout: the machine's git setting writes CRLF line endings into new checkouts, and the package check's byte hashes then fail on main too.
- Rule 11: `clause_pattern` count and `PATTERN_VERSION` were not re-read.
- The dev-fast gain (13 cases) is larger than the offline what-if predicted (6); the rest is run-to-run variation, so the true gain is uncertain. The val lower bound is +2.7 points.
- Cost is the ledger's estimate, not an invoice.

## Re-run
```
python -m pipeline.eval.gate judge --baseline-commit ede5742 --candidate-commit 208f175 --baseline-predictions <baseline-val> --candidate-predictions <iter01-val> --dev-predictions <iter01-dev> --thresholds docs/evidence/recursive-improvement/ri-campaign-2026-12-04/gate-thresholds.json --external iter-01/external.json --cache <campaign dir> --holdout-access-rows 0 --output gate.json
python -m pytest pipeline/tests/test_defect_dedupe.py -q
```

## Addendum: second judging (re-run approved by Michael, "Yes, re-run val")
| Claim | Evidence | Status |
|---|---|---|
| Re-run completed 300 of 300 at 208f175, empty cache, own ledger, 1,061 calls, about $0.24 | `rerun1.json` | pass |
| Gate on the re-run fails rules 1 and 4: exact 143 of 300 (47.7%), lower bound -1.0 points; overreach 6 against 5 | `gate-rerun1.json` | fail |
| Candidate 01 is dropped; nothing promoted or merged | branch `claude/ri-iter01-dedupe` left unmerged | pass |
| The same code changed exact status on 22 of 300 val cases between its two runs | `rerun1.json` | pass |

Not verified: why the two runs differ so much (model non-determinism is the working explanation; provider-side changes between runs were not ruled out). External rules 8 to 13 were not re-run for the second judging; the candidate commit is the same. The baseline is itself a single run, so its 136 carries the same uncertainty.

## Addendum 2: re-judged under the re-fixed thresholds (2026-12-05)
Michael chose the run-to-run difference in the total as the noise measure, with two runs per side; a candidate must pass the gate in both pairings. No new model calls.
| Claim | Evidence | Status |
|---|---|---|
| Pairing 1 (baseline run 1 vs candidate run 1): every rule passes; rise 6.3 points, lower bound +2.7 | `gate-v2-pairing1.json` | pass |
| Pairing 2 (baseline run 2 vs candidate run 2): rule 1 fails; rise 2.0 points, lower bound -1.7 | `gate-v2-pairing2.json` | fail |
| Candidate 01 does not pass both pairings; it stays dropped | | pass |

Not verified: the thresholds were re-fixed after candidate 01's results were known. The rule chosen does not favour it (it still fails), but later candidates are the first clean test of the new procedure.
