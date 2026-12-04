# Review packet: step 0 and phase 2 (2026-12-04)

## Request
"Can you not figure it out and get through this?" Read as: do step 0 in this session (reversing decision 2), then phase 2 and 2b.
- R1 Step 0, option B: benchmark, scorer and detector subset on a branch from main, PR open.
- R2 `pipeline.eval validate` reports ok.
- R3 `splits.json` and `dev-fast-gold.jsonl` written.
- R4 `pipeline/eval/gate.py` and `pipeline/tests/test_eval_gate.py` meet the phase 2 done-check.
- R5 Gate PR open (phase 2b).
- R6 pytest baseline re-recorded (rule 8).
- R7 Phase 3 onwards.

## Claims
| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | PR 8 holds the 101 canonical files, `pipeline/eval`, `pipeline/defects.py`; byte-identical to `origin/codex/contract-benchmark`; no `staging/` | `git diff --stat HEAD origin/codex/contract-benchmark -- pipeline/eval pipeline/defects.py benchmarks/contracts ':!benchmarks/contracts/staging'` empty; 0 staging paths in the tree | pass |
| R2 | validate ok on step 0 head and gate head, clean checkouts, no keys | exit 0, `ok: true`, 1,560 records, 0 errors, 0 warnings | pass |
| R3 | Split is 150 / 300 / 800, whole scenarios, no id in two sets; dev-fast gold matches the shards | `test_eval_gate.py::test_split_is_whole_scenarios_and_dev_gold_matches_the_shards` | pass |
| R4a | Identical runs fail rules 1 and 2 and only those | `::test_identical_runs_fail_rules_1_and_2_only` | pass |
| R4b | Flag-everything against gold fails rules 1, 2, 3, 4 and 6, exactly (5 holds because every true defect is still found and grounded) | `::test_flag_everything_fails_the_no_regression_rules` | pass |
| R4c | Gold against a degraded baseline passes every rule | `::test_gold_against_degraded_baseline_passes` | pass |
| R4d | Freeze checks, rule 7, missing external checks, bootstrap, and the `judge` command end to end | the other six tests in the file | pass |
| R5 | Gate PR open, stacked on PR 8 | PR 9, base `claude/ri-step0-benchmark-subset` | pass |
| R6 | pytest: 443 passed, 1 failed, 0 skipped at bf2b40d; 453 passed, 1 failed, 0 skipped at 42e51a5 | `baseline-main/pytest-baselines.json`, `pytest-tail-step0.txt`, `pytest-tail-gate.txt` | partial: branch heads, not main |
| R7 | Phase 3, 4, 5 | none | not run: plan requires the gate on origin/main first; no paid call was made |

No screenshots: nothing here has a user interface.

## Fails before, passes after
- Before: `pipeline/tests/test_eval_gate.py` cannot be collected without `gate.py` (import error); main has no `pipeline/eval` at all.
- Mutation: with rule 3 forced to pass, `test_flag_everything_fails_the_no_regression_rules` fails (1 failed, 9 passed). Restored: 10 passed.
- After: 10 passed in the gate file; 44 passed in `test_contract_eval.py`.

## Diff audit
| Check | Answer |
|---|---|
| Tests deleted or loosened | Five tests removed from `test_contract_eval.py` relative to the source branch, because they need the `/defects` route, `api/repo.py` or `self_test.py` changes left for a second PR: `test_api_real_route_and_complete_context`, `test_failures_are_errors_not_clean`, `test_heading_keeps_operative_sentence_and_fallback_keeps_types`, `test_required_postgres_cannot_be_satisfied_by_memory`, `test_api_is_disabled_without_budget`. Nothing on main was removed or loosened. |
| skip, xfail, lint disables | none |
| Fixtures or expected values edited | none; gate fixtures are built at run time from dev-fast gold |
| Mocked where the real thing could run | the freeze test uses a temporary git repo; the end-to-end test uses dev-fast in place of val so no val gold is read |
| Silent fallbacks | none; a missing external check or freeze result is a fail |
| Feature flags or config | `benchmarks/` added to `.vercelignore`; `.gitattributes` JSONL rule added |
| Files the request did not need | `pipeline/eval/smoke_http.py` and the benchmark evidence docs came with the subset as the plan lists them |
| Requirements not implemented | R7. Rules 8 to 13 are not run by the gate; their results are passed in with `--external`. Rule 13's direction for rejected clauses is still open. The gate does not count or enforce the 10-judging cap on val: `val_judgings` in `splits.json` is written as 0 and kept by hand. |

## Not verified
- PR 8 carries no packet in its own tree; this packet, in PR 9, covers both.
- After the last gate change (only rules 12 and 13 may be "not applicable"; an unchecked holdout-access log fails rule 14) the gate test file was re-run (10 passed); the full suite was not.
- The 2b done-check (gate on origin/main) is not met until both PRs are merged.
- The `judge` command on real val predictions (none exist until phase 3).
- The detector against the live Jev API on main; only its imports were checked without keys.
- The sparse-checkout layer for agents (section 6).
- pytest counts on main itself after the merges.
- The source branch's `.gitignore` and `.env.example` changes were left out; `.cache/` is already ignored on main.
- Hashes in `dev-fast-gold.jsonl` are over canonical rows, not file bytes.

## Re-run
```
python -m pipeline.eval validate
python -m pytest pipeline/tests/test_eval_gate.py pipeline/tests/test_contract_eval.py -q -p no:cacheprovider --basetemp=<tmp>
python -m pytest -q -p no:cacheprovider --basetemp=<tmp>
```
