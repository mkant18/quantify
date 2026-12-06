# Review packet: iteration 02, cross-family pruning then rule selection (2026-12-06)

## Request
Michael: "Sure, please do" (add the pruning rule to `select_rules`, re-run dev-fast, two val runs), then "Go ahead, do it all" (finish the gate, push, open a PR; merging stays his call).
- R1 Pruning added ahead of selection in `pipeline/defects.py`; only that file plus a new test file change.
- R2 Dev-fast run on the code that is judged.
- R3 Two val runs, empty caches, own ledgers.
- R4 Gate, both pairings (run 1 vs `baseline-val`, run 2 vs `baseline-val-rerun1`), all 14 rules.
- R5 This packet; branches pushed; PR opened, not merged.

## Claims
| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | Candidate diff from main is `M pipeline/defects.py`, `A pipeline/tests/test_rule_selection.py` | `checks/candidate-diff.txt` (`git diff --name-status 2d5dbca a8c5ff9`); gate rule 14 passes | pass |
| R1 | A present finding is dropped when another-family rule on the same clause beats it on P(assessable) x P(defect) by more than 0.1; the selection question then lists survivors only, and is skipped when one survives | `test_rule_selection.py::test_rule_selection_prunes_weaker_other_family_first`, `::test_rule_selection_skips_question_when_pruning_leaves_one` | pass |
| R2 | Dev-fast at 4093b6d: 81 of 150 exact (baseline stored 64), TP 99, 529 calls, $0.114; as-run equals the prune+select replay (81) | `runs.json`, `what-if-output.txt` | pass |
| R3 | Val run 1: 300/300, 1,109 calls, $0.242. Run 2: 300/300, 1,107 calls, $0.242 | `runs.json` | pass |
| R4 | Pairing 1: exact 136 -> 159 of 300, lower 95% +3.9 points, rise 7.7 (needs 2) | `gate-pairing1.json` | pass |
| R4 | Pairing 2: exact 137 -> 166 of 300, lower 95% +6.1 points, rise 9.7 | `gate-pairing2.json` | pass |
| R4 | Rules 3 to 7 pass in both: clean 1 -> 1; overreach 5 -> 7 and 6 -> 5 (allowance 3); grounded drop 1.4 and 0 points; worst family net loss 1 and 0 (allowance 5) | `gate-pairing*.json` | pass |
| R4 | Rules 8 to 13: pytest 456 passed / 1 failed on 2d5dbca, 464 / 1 on the candidate (same ONNX failure); verify-package 143 / 510; validate ok; self_test postgres 12/12, 4/4, 0 dangling, 0 null; rule 12 n/a; analogy probe 7 matched with type agreeing (9 links in handled types, 13 abstained), 6 rejected texts found | `external.json`, raw outputs in `checks/` | pass |
| R5 | Gate verdict: PASS in both pairings | `gate-pairing1.json`, `gate-pairing2.json` (`pass: true`) | pass |

No screenshots: nothing here has a user interface.

## Fails before, passes after
- `test_rule_selection.py` copied onto main 2d5dbca: 6 failed, 2 passed (run with `-rA` in a temporary copy, file removed afterwards). The 2 that pass there (`test_rule_selection_skipped_for_single_rule`, `test_rule_selection_low_confidence_keeps_all`) assert that nothing is dropped, which main also does.
- On the candidate: 8 passed. Full suite on the candidate: 464 passed, 1 failed (the tolerated ONNX test), 0 skipped.

## Diff audit
| Check | Answer |
|---|---|
| Tests deleted or loosened | none; `test_contract_eval.py` is unchanged from main |
| skips, lint disables | none |
| Fixtures or expected values edited | none |
| Mocked where the real thing could run | unit tests use a fake client; the real model ran on dev-fast and val |
| Silent fallbacks | none; a selection pick that is not a survivor cannot occur (question lists survivors), and `several_distinct` or p < 0.5 keeps all |
| Config diverging | `--budget-usd` 0.75 (dev) and 2.5 (val), `--max-calls` 700 / 4500; the plan's 0.25 dev ceiling halted the first attempt at 32 cases because the ceiling counts the next request's worst-case reservation |
| Files the request did not need | none in the candidate; plan, scripts and results live on this evidence branch |
| Requirements not implemented | none |

## Not verified
- Rule 14 was judged against 2d5dbca (main, PR 11 merge), not ede5742, which the baseline predictions came from. `git diff ede5742 2d5dbca` outside `docs/` is empty, so the detector is the same; against ede5742 the check lists PR 11's evidence files.
- The val runs and gate ran at 4093b6d; the judged commit a8c5ff9 only moves tests and removes docs. `pipeline/defects.py` is byte-identical, so the detector fingerprint is unchanged.
- Pruning margin 0.1 and the selection prompt were tuned on dev-fast; val is the first honest number, and it was run once per side.
- Rule 11: `clause_pattern` count and `PATTERN_VERSION` not re-read. Pytest and the matcher checks used the main checkout's virtualenv with this worktree's code first on the path.
- Run-to-run noise on dev-fast: the no-selection replay of the 688c99f run gave 71 against the stored baseline's 64 on identical detector code.
- The replay in `what-if-output.txt` for the 688c99f run applies selection answers given when all flagged rules were offered; the live 4093b6d run asks over survivors only, so the two can differ. On the 4093b6d run itself, as-run and the replay both give 81.
- Pytest outputs in `checks/` carry no commit stamp; they were run in the worktrees at 2d5dbca and the candidate branch (tests identical between e491f4c and a8c5ff9). Rule 13 "same as iteration 01" compares with `iter-01/external.json`, not a stored probe baseline.
- No unit test pins the exact 0.1 boundary or a same-family pair with a large gap.
- Cost is the ledger's estimate, not an invoice. Campaign spend after this iteration: about $1.90; val judgings 3 of 10.

## Re-run
```
python -m pipeline.eval.gate judge --baseline-commit 2d5dbca --candidate-commit a8c5ff9 --baseline-predictions <baseline-val> --candidate-predictions <iter02ps-val> --dev-predictions <iter02ps-dev> --thresholds docs/evidence/recursive-improvement/ri-campaign-2026-12-04/gate-thresholds.json --external iter-02/external.json --cache <campaign dir> --holdout-access-rows 0 --output gate-pairing1.json
python -m pytest pipeline/tests/test_rule_selection.py -q
PYTHONPATH=. python docs/evidence/recursive-improvement/ri-campaign-2026-12-04/iter-02/selection-what-if.py <iter02ps-dev predictions>
```
Prediction files are on MKs_PC under `M:\Coding_Projects\quantify-ri\out\` (`iter02sel-dev`, `iter02ps-dev`, `iter02ps-val`, `iter02ps-val-rerun1`).
