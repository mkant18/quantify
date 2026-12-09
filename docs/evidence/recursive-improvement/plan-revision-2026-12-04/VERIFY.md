# Review packet: step 1, plan corrections (2026-12-04)

Counts: 12 pass, 0 partial, 0 not run. Documents only; no code changed and nothing was run for money.

The `verify-plus` skill is not installed in the cloud session that did this work. This packet follows the layout of `baseline-main/VERIFY.md` by hand. No independent reviewer (`michael-evidence-reviewer`) has checked it.

## 1. Request

Step 1 of the scheduled task: correct the plan (`docs/superpowers/specs/2026-12-04-recursive-improvement-plan.md`) for twelve review findings and keep the existing wording elsewhere.

## 2. Claims

"Where" names the section of the revised plan. Every item is a wording change; the evidence is the diff of the commit that adds this file.

| ID | Finding | What changed | Where | Status |
|---|---|---|---|---|
| 1 | Val gold cannot be hidden by a sparse checkout | Agents get an extracted `dev-fast-gold.jsonl` (hash in `splits.json`, re-checked by the gate) and a checkout without `gold/` and `reviews/`. The plan also says the rest is still procedural | 5.1, 13 (decision 5), 12, pod table | pass |
| 2 | Nothing lands `gate.py` on main | New phase 2b, new decision 12 (open), a new human gate, and notes where the baseline checkout is relied on | 5.1, 5.2, 6, 8, 10, 13 | pass |
| 3 | Rules 3, 4, 7 allow no noise; rule 5 has no starting figure | Starting values stated (0, 0, 2 points, 0). A new paragraph says how phase 3 measures and sets each figure, where it is written, and what a 10-repeat sample cannot show | 7 | pass |
| 4 | Two cache paths | One: the absolute campaign cache directory outside every checkout | 5.3 (three places) | pass |
| 5 | "Clean" and "gold/ and reviews/ absent" need a sparse checkout | Said in both places | 5.2, 6 | pass |
| 6 | Phase 6 timing contradiction | The closing paragraph of section 13 now says phase 6 depends on neither decision 2 nor 6 | 10, 13 | pass |
| 7 | `splits.json` "never modified" but two rules change it | The two changes are named, each needs Michael's explicit yes, and old lists are marked retired, not deleted | 5.4, 7 (two places), 8 | pass |
| 8 | Rule 8 pins counts at f6beb00 | Baseline is re-recorded each time main moves, including after step 0 and phase 2b | 7 | pass |
| 9 | "`spend_event` stayed at 0 rows" | Reworded to what `scorecard.json` holds: counts identical before and after, count not recorded, table blind to `self_test` and bake-offs | 14 | pass |
| 10 | Four facts listed nowhere | Three checked at source and listed; the `.gitattributes` failure listed as not verified, with what was read | 14 | pass |
| 11 | Stale status | Plan lines 3 and 4, the two "this branch" statements, and `baseline-main/VERIFY.md` line 45 | header, 5.1, 10, VERIFY.md | pass |
| 12 | 6,000 to 11,000 | Now 6,250 to 11,250 | 8 | pass |

Source checks made for item 10 (all read-only, by `git show` or `grep`):

| Fact | Source | Result |
|---|---|---|
| Three live runs | `docs/evidence/contract-benchmark/live-scorecards.json` and `VERIFY.md` at `origin/codex/contract-benchmark` f134fef | 3 runs of 6, 4, 2 cases; exact 4, 2, 2. 12 case runs, not 12 distinct cases. A fourth one-case check exists |
| Decisions overwrite in place | `api/repo.py` `PgRepo.update`; `pipeline/db/migrations/0001_init.sql` | One `UPDATE`; no decided-by, decided-at or model-version column |
| `run_trace` has no read route | `api/main.py` (15 routes), `pipeline/trace.py` | No route reads it; only insert and prune |
| Hashes fail without `.gitattributes` | Branch `.gitattributes`, `pipeline/eval/validate.py` line 67 | Mechanism confirmed by reading; failure not tried |
| 25 tune gold shards | `git ls-tree` file names; manifest `split_files` | 25 gold, 25 input, 25 review shards for tune |

## 3. Screenshots

None. Nothing here has a screen.

## 4. Fails-before / passes-after

Not applicable. No test or code was added or changed.

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none |
| Skips, xfail, lint disables | none |
| Fixtures or expected values edited | none |
| Files changed | the plan, `baseline-main/VERIFY.md` (one table cell), this file |
| Files owned by another session edited | none. `baseline-main/VERIFY.md` was edited because the request names it |
| Holdout shards, val gold, `staging/` opened | none. Benchmark shards were listed by file name only |
| Paid or API inference | none |
| Database writes | none. No database was contacted |
| Pushes, PRs, merges | none |

Changes that go beyond the literal wording of a finding, so Michael can reject them:

- Item 12: the cost in the same row changed from $1.20 to $2.20 to $1.25 to $2.25, so it matches the corrected call counts at the rate the other rows use ($0.0002 a call).
- Item 3: the 30 repeat cases are now 10 faulty, 10 clean and 10 insufficient-context from dev-fast, not 30 in tune's proportions, so rules 3 and 4 have repeats to measure. Rule 6 was given a setting rule too, because the plan already called it a starting value.
- Item 3 and item 2 together: the gate's thresholds live in `gate-thresholds.json` in the campaign folder, so that fixing them in phase 3 does not change `pipeline/eval/` and trip the freeze check.
- Item 6: the closing paragraph of section 13 now records Michael's 2026-12-04 decisions (2, 3, 4 to 11, and 6 not approved). The table rows above it were left as written, apart from decision 5 (item 1) and the new decision 12.
- Item 8: the plan now says main has moved to 0772834 and the pytest counts have not been re-run there.

## 6. Not verified

- pytest was not run. The change is documents only: a `grep` for the plan's file name across `*.py` finds nothing, and the package hash check covers `docs/research/` only.
- The branch is "12 ahead of and 60 behind main" in sections 2 and 9. After PR 6 it is 12 ahead and 64 behind. Left as written, because it was not one of the twelve findings.
- That dev-fast and val rows really share shard files: it follows from the hash cut, but no gold shard was opened.
- That a sparse checkout leaves `git status --porcelain` empty with those folders excluded: standard git behaviour, not tried on this repo.
- That `pipeline.eval run` works without `gold/` and `reviews/`: still untried, as the plan already says.
- Whether the benchmark's "no holdout inference" statement is true.
- The noise-setting formulas in section 7 are a design choice of this revision. No statistician or reviewer has checked them.

## 7. How to re-check

```
git diff 0772834 -- docs/superpowers/specs/2026-12-04-recursive-improvement-plan.md docs/evidence/recursive-improvement/baseline-main/VERIFY.md
git show origin/codex/contract-benchmark:docs/evidence/contract-benchmark/live-scorecards.json
git show origin/codex/contract-benchmark:.gitattributes
grep -n "UPDATE attribution" api/repo.py
grep -n "@app\." api/main.py
```
