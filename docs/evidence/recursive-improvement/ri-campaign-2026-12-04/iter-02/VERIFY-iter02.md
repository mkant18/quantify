# Review packet: phase 5, iteration 02 (2026-12-05)

## Request
"Yes, start it" (iteration 02, about $0.60), under the re-fixed thresholds and two runs per side.

## Claims
| Claim | Evidence | Status |
|---|---|---|
| Diagnosis from dev-fast only: stray findings from an unrelated rule family; all 21 dev-fast gold cases with two defects keep both in one family | `dev-fast-what-if.py` | pass |
| Diff is `M pipeline/defects.py`, `A pipeline/tests/test_defect_family.py`; freeze checks pass | `gate-pairing1.json` rule 14 | pass |
| dev-fast exact 64 -> 77 of 150 | `summary.json` | pass |
| Pairing 1: every rule passes; val exact 136 -> 153, rise 5.7 points, lower bound +2.4 | `gate-pairing1.json` | pass |
| Pairing 2: val exact 137 -> 149, rise 4.0 points, lower bound 0.0; rule 1 fails, every other rule passes | `gate-pairing2.json` | fail |
| Candidate 02 not promoted, not merged | branch left unmerged | pass |

No screenshots: no user interface.

## Fails before, passes after
`test_defect_family.py` on main ede5742: 1 failed, 2 passed. On the candidate: 3 passed. Full pytest on the candidate: 459 passed, 1 failed (ONNX), 0 skipped.

## Diff audit
| Check | Answer |
|---|---|
| Tests deleted or loosened; skips; edited fixtures | none |
| Mocked where the real thing could run | unit test uses a fake client; the real model ran on dev-fast and val twice |
| Silent fallbacks | none |
| Config | margin 0.05 chosen on dev-fast by offline sweep (0, 0.03, 0.06, 0.1) |
| Requirements not implemented | none; no promotion because pairing 2 failed |

## Not verified
- Whether the pairing 2 miss is chance: the lower bound sits exactly on zero. No further run was made.
- The "one family per document" assumption was checked on dev-fast gold only; it may not hold for real contracts, which can have defects in several families. That is a product question as well as a benchmark one.
- dev-fast clean false alarms went 1 -> 2 (val: 1 -> 1 in both runs).
- Rule 9 on committed bytes; cost is the ledger's estimate.
