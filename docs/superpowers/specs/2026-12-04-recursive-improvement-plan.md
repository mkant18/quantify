# Recursive improvement plan for Quantify

Date: 2026-12-04. Status: design complete; phase 1 (the free offline baseline) has been run and its evidence is in `docs/evidence/recursive-improvement/baseline-main/`. Nothing else has been built. Nothing has been run for money. The plan and the phase 1 baseline were pushed and merged to main by PR 6 (merge commit 0772834); no code has been merged. Phase 2 waits on decision 2 in section 13 (step 0), phase 3 on decision 6, and phase 4 on decision 3.
Refs read (tips re-checked after the baseline, unchanged): `origin/main` f6beb00, `origin/codex/contract-benchmark` f134fef, `origin/codex/improve-wording-retrieval` b14f84d. Re-fetched for the 2026-12-04 revision: `origin/main` is now 0772834 (PR 6, which adds only this plan and the baseline folder); the other two tips are unchanged.

## 1. The answer

Quantify can run a real improvement loop, but only on one of its two engines today, and not from main. The 1,560-case benchmark scores the contract defect detector (`pipeline/defects.py`, `/defects`), and both the benchmark and its scorer sit on an unmerged branch. The matcher that main actually ships (`/score`, `/analyze`) has no labelled set that can be joined to its output: PR 3 gave it 510 researched contracts, of which only 12 have a verified dispute and 20 clauses have a reviewed analogy. So the plan is two tracks. Track D runs the full loop (test, measure, diagnose, propose, verify, promote) on the detector against a development and validation split of the 1,250 tuning cases, with holdout sealed. Track M gives the matcher regression gates only, until the wording-retrieval session's evaluator lands. Everything the loop learns (failure taxonomy, regression list, label challenges, how good its own diagnoses were) feeds the next iteration; labels, rules, holdout, the scorer and the gate are frozen and only a person can change them. The first step is free and offline. The first real tuning number costs money and needs Michael's yes.

## 2. What the corpus actually is

There is no single 1,000+ example set on main. Two different things exist.

| | On main (merged by PR 3) | On `origin/codex/contract-benchmark` (unmerged, no PR) |
|---|---|---|
| What | Litigation research package, `docs/research/litigation-2026-12-03/` | Synthetic contract defect benchmark, `benchmarks/contracts/` |
| Size | 510 CUAD contracts | 1,560 cases |
| Labels | 12 `verified_match`, 10 `candidate_match`, 488 `no_public_match_found`; 25 cases (14 verified, 11 candidate); 14 source-checked links; 3,364 retained queries | Tune: 1,000 faulty, 150 clean, 100 insufficient-context. Holdout: 250, 36, 24. 9 families (change of control 200 tune, the other eight 100 each). 25 rules and 9 authorities, version 1.2 |
| Analogies | `analogous/`: 19 cases reviewed, 17 published, 2 withheld; 20 published clause links over 12 contracts; 6 rejection entries naming 6 distinct clause ids | n/a |
| Who labelled | Research agents with source receipts; no lawyer sign-off claimed | One model reviewer ("Sol", 1,560 of 1,560); README says no lawyer certification |
| Integrity | `package-manifest.json`, 143 SHA-256 entries, checked by `verify-package.py` | `manifest.json` with 21 frozen holdout shard hashes; `pipeline.eval validate` |
| Scores which engine | Nothing today. `/graph` shows it (732 nodes, 1,179 edges in the recorded read-back), but that tests the importer, not the matcher | The defect detector only. Not `/score` or `/analyze` |

Other facts that shape the plan:

- PR 2 (live clause typing, wording families, spend tracking) and PR 4 (plain-language layer, stored run trace) added surfaces and instruments, not examples.
- The benchmark branch is 12 commits ahead of and 60 behind main. Its stats file lists 767 independent faulty scenario ids in tune; cases in one scenario (a clean control and its faulty variants) are not independent samples.
- Only 12 tuning cases have ever been run live against the detector, across three small runs (exact 4 of 6, 2 of 4, 2 of 2). No holdout inference has been run. There is no baseline at scale.
- `origin/codex/improve-wording-retrieval` adds an `eval/` folder for retrieval and API evaluation. Another session owns it.

"Over 1,000 examples" most plausibly means the 1,560 benchmark. This plan covers both sets and says at each step which one is in play.

## 3. Suite-to-surface table

| Suite | Surface it can score | Metric | Scorer | On main today |
|---|---|---|---|---|
| Benchmark tune (1,250 cases) | Defect detector, in-process (`DefectDetector.analyze`) | `exact_case_accuracy`, precision, recall, F1, `macro_f1`, `clean_false_alarm_rate`, `context_overreach_rate`, `grounded_recall`, `legal_source_recall`, repaired-pair accuracy; by family, rule, jurisdiction | Exists: `python -m pipeline.eval run` then `score` | No. Branch only |
| Benchmark holdout (310 cases) | Same | Same | Same, behind `--split holdout --evaluation-mode` | No. Branch only. Never used by the loop (section 7) |
| Litigation package (510 contracts) | Importer and `/graph` enrichment. Not the matcher: a flag from `/score` carries no contract, clause or docket id (`api/repo.py:63`) | Package consistency: 143 hashes, 510 contracts, counts unchanged | Exists for consistency: `verify-package.py`, `pipeline/tests/test_litigation_research.py` (8 tests). Missing for matching, and not worth building on 12 positives | Yes |
| Analogies (20 published clause links, 6 rejected clause ids) | Matcher: run `repo().match()` on each stored `clause_quote` and compare flag and `clause_type`. Only 9 of the 20 fall in the 7 clause types the matcher supports | Counts only: flagged with the right type, flagged with another type, abstained | Missing. Proposed `pipeline/link/analogy_probe.py` (section 12). Import is covered by `test_analogous_litigation.py` (7 tests) | Data yes, scorer no |
| Golden and adversarial (12 clause pairs, 4 unrelated texts) | Matcher, via `repo.match` | Top-1 count, abstain count, low-margin count, dangling graph edges | Exists: `python -m pipeline.link.self_test`. Prints JSON, stores nothing, has no baseline. Skips Change Of Control | Yes |
| Type bake-off (CUAD spans; data outside the repo) | Clause typing | Right, wrong-type, abstain rates | Exists: `pipeline.models.bakeoff_type`. Already tuned on, so regression use only | Yes (needs the gitignored data directory) |
| Wording retrieval dev and val | `/score`, `/analyze` retrieval | Paired bootstrap comparison per lane | Exists on `origin/codex/improve-wording-retrieval`: `eval/api_eval.py`, `eval/compare_api.py` | No. Other session's branch |
| Review queue decisions | Proposed dispute links | Would be approve and reject rates | Missing, and no usable data: the logs show no decided rows, and decisions overwrite in place with no who, when or model version | Table yes, signal no |
| pytest (282 test functions; 400 tests once parametrised) | Code correctness with stubbed models | Pass, fail and skip counts. Baseline: 399 passed, 1 failed, 0 skipped | Exists: `uv run pytest` | Yes |
| Browser checks | Web and API behaviour | Assertions pass | Exists: `web/scripts/verify-*.mjs` (11 scripts; `verify-live` hits the hosted app and is excluded) | Yes |

## 4. Two tracks

**Track D, the detector.** Full loop. Target code: `pipeline/defects.py`. Scored by the benchmark tune split. Every detector stage is a paid call to pinned Jev 1.14.0 or 1.13.0; there is no local or rule-based stage, so every measurement of a changed detector costs money. Precondition: the session that owns the detector has finished with `pipeline/defects.py` and step 0 is done, so the loop is that file's only writer.

**Track M, the matcher.** Regression gates only. The loop measures the matcher; it proposes no change to it. Matching thresholds, clustering and retrieval belong to the wording-retrieval and change-of-control sessions. Track M becomes a full loop only when the retrieval evaluator from `origin/codex/improve-wording-retrieval` is on main and Michael assigns the matcher to this loop; this plan consumes that evaluator and does not rebuild it.

The exposure estimate and interval are out of scope for both tracks. They are fitted to made-up dispute outcomes (`pipeline/stats/estimates.py:3-4`), so there is nothing real to score them against.

## 5. The loop

### 5.1 Splits used inside tune

Tune is cut once, by a hash of `scenario_id`, so a scenario never straddles two sets. Sizes are targets in tune's own proportions (80% faulty, 12% clean, 8% insufficient-context); because scenarios move whole, the real counts will be off by a few, and the real id lists are what get recorded.

- **dev-fast**: about 150 cases (120 faulty, 18 clean, 12 insufficient-context). Run every iteration. Diagnosis may read its gold.
- **val**: about 300 cases (240, 36, 24). Run only for candidates that improve dev-fast. Only scoring code reads its gold; no agent does. A sparse checkout cannot do this by itself: tune gold is 25 shard files (`gold/tune-0001.jsonl` to `tune-0025.jsonl`) and the hash cut puts dev-fast, val and reserve rows in the same files. So when the split is cut, the gate runner also writes `dev-fast-gold.jsonl`, the dev-fast gold rows copied unchanged, next to `splits.json`, and records its SHA-256 in `splits.json`. Agents read that file and their checkout leaves out the whole `gold/` and `reviews/` folders (section 13, decision 5). The gate re-extracts the rows and compares the hash on every run. This guards against reading val gold by accident, not on purpose: the shards stay in git history, so the rule that agents do not open them is still procedural.
- **reserve**: the remaining roughly 800 cases (640, 96, 64). Untouched until val is spent (section 7). It can supply two fresh val sets.

The lists are written once to `splits.json` and passed to the harness with the existing `--ids` flag. `splits.json`, the taxonomy, the regression list, the label challenges and the val-judging count sit one level above the campaign folders, in `docs/evidence/recursive-improvement/`, and carry over from one campaign to the next; only ledgers, baselines and `iter-NN/` folders are per campaign. Evidence files are never committed on a candidate commit, so they do not trip the allow-list check. The plan and the phase 1 baseline are on main (PR 6, merge commit 0772834), and the plan's old branch (`claude/quantify-recursive-improvement-a05469`) is merged. Evidence written after that is committed on a working branch cut from main and reaches main by a PR Michael merges; from phase 3 on, the gate runner commits it to one evidence branch named for the campaign. Candidate branches are cut from main, so the gate has to be on main before the first candidate (phase 2b in section 10; section 13, decision 12).

### 5.2 Who runs what

Two roles, kept apart:

- **The gate runner** is a fixed list of commands run by the orchestrator in clean checkouts (`git status --porcelain` empty). It alone holds the provider key and the ledger. It runs the candidate's detector from a checkout of the candidate commit, and it runs the scorer and gate from a checkout of the **baseline** commit, so a candidate cannot alter how it is scored (the scorer imports a helper from `pipeline/defects.py`). The baseline commit is a commit on main, so this needs `pipeline/eval/gate.py` on main (phase 2b). The baseline checkout is a full one, because scoring reads gold. The candidate checkout is a sparse checkout that leaves out `benchmarks/contracts/gold/` and `reviews/`: that is the only way it can be both clean and without those folders, since deleting them from a full checkout would make `git status --porcelain` non-empty.
- **Agents** diagnose and propose. They never run paid commands, never see val gold or val per-case results, and have no provider key.

### 5.3 Stages

| Stage | Command or module | Inputs | Outputs and where stored |
|---|---|---|---|
| **Test** | Track D: `python -m pipeline.eval validate` (offline), then `python -m pipeline.eval run --split tune --ids <list> --cache <campaign cache dir> --budget-usd <cap> --max-calls <n>`. Track M: `python -m pipeline.link.self_test`; `python -m pipeline.models.bakeoff_type` (recorded for reference only; no gate rule uses it, because Track D candidates cannot change typing and its classifier arms reuse saved predictions); analogy probe (**gap**, section 12) | Candidate commit, id list from `splits.json`, campaign ledger | `predictions.jsonl` and run manifest (with `code_commit` and detector fingerprint) under `<campaign cache dir>/runs/<ts>-<id>/`. The campaign cache directory is the one absolute path outside every checkout described in section 8, the same for the candidate and baseline checkouts; it is local and never in git |
| **Measure** | Track D: `python -m pipeline.eval score --split tune --ids <same list> --predictions <file> --output <scorecard>` (offline, deterministic; the id list must match the predictions exactly or `score` refuses). Track M: the JSON each tool prints, saved to a file | Predictions, gold for the same ids | dev-fast: full scorecard at `docs/evidence/recursive-improvement/<campaign>/iter-NN/scorecard-dev.json`. val: full scorecard stays in the campaign cache directory; only its summary totals are copied to `iter-NN/scorecard-val-summary.json` |
| **Diagnose** | Agent step (Track D only). Reads the dev-fast scorecard's per-case `details` (missed, extra, unsupported, wrong evidence) and dev-fast gold; groups failures by family, rule and kind. **Gap:** nothing groups or ranks failures today; the agent does it and writes the result. No new code | dev-fast scorecard and gold, the taxonomy from earlier iterations | `iter-NN/diagnosis.md`; updates `failure-taxonomy.json` |
| **Propose** | Agent step (Track D only). One candidate per iteration: one diff, one lever, limited to the allow-list (section 6), with a written hypothesis and the dev-fast case ids it expects to fix. **Gap:** no candidate generator exists and none is proposed; an agent writes the diff | Diagnosis | Candidate commit on a local branch; `iter-NN/candidate.diff`, `iter-NN/hypothesis.json` |
| **Verify** | Gate runner repeats Test and Measure on dev-fast; if dev-fast improves, on val. Then `python -m pipeline.eval.gate` (**gap**, section 12): `score` reports no regressions and nothing compares two runs | Baseline and candidate predictions, gold, `splits.json`, the two commits, pytest output, `verify-package.py` output | `iter-NN/gate.json` (every rule, its numbers, pass or fail); exit code non-zero on any fail |
| **Promote** | A person. The loop prepares a `verify-plus` review packet and stops. Michael merges or declines. After a merge the orchestrator updates the baseline pointer | Gate result, evidence packet | PR by Michael's decision; `baseline.json` in the campaign folder |

The gate gets per-case and per-scenario results without changing `score.py`: it imports `score()` and calls it once per case, reading `exact_cases` from each result's summary; per-scenario totals for the bootstrap are sums of those.

For Track M diagnosis, should the matcher ever be assigned to this loop: each `/score` response already carries a `trace` object with per-clause steps (type model, family match, gates, cross-check). The `run_trace` table has no read route, and it stores hashes rather than text, so the response body is the usable source.

### 5.4 What "recursive" means here

Each iteration leaves five things the next one starts from:

1. **The baseline.** A promoted candidate and its predictions replace the previous baseline.
2. **A failure taxonomy** (`failure-taxonomy.json`): failure groups by family, rule and kind, with every proposal already tried against each group and its result, so the loop does not retry a rejected idea.
3. **A regression list** (`regressions.jsonl`, append-only): ids of dev-fast cases a promoted change fixed. They must stay fixed. It holds ids of existing dev-fast cases only: no val ids, and the loop never writes a new label.
4. **Label challenges** (`label-challenges.jsonl`): dev-fast cases where the detector disagrees with gold the same way for three iterations and the diagnosis argues the gold is wrong. These go to Michael and the benchmark owner. A gold change happens only by the route the branch already uses: a corrigendum record (`legal-corrigendum.json`), a rule or authority version bump, and re-frozen hashes. This is how the test set improves.
5. **A record of its own diagnostic accuracy.** Each hypothesis names the cases it expects to fix; the next scorecard shows which it did. Failure groups whose proposals keep missing are ranked lower. The hit rate is kept in `failure-taxonomy.json` and reported. This is how the diagnosis improves.

New golden or adversarial texts the loop thinks of for the matcher go to `proposed-cases.jsonl` and count for nothing until a person accepts them.

Ideas for improving the loop's own tooling are written up as requests for a human-reviewed change. The loop never applies them.

**The loop must never modify:** gold, review or input shards; `rules.json`, `authorities.json`, `manifest.json`; anything in holdout or `staging/`; `pipeline/eval/` (scorer, validator, budget code, the gate); `splits.json` and `dev-fast-gold.jsonl` once written (the two changes section 7 allows, a fresh val drawn from the reserve and a val split retired as overfit, are made by the gate runner only after Michael's explicit yes to that change, by adding a new dated entry and marking the old lists retired, never by deleting or rewriting them); existing tests (it may add tests); the research package; stored estimates, provenance or review-queue rows (it never calls `POST /review/*`); the budget ledger file; its own stop conditions.

## 6. What may change and what is frozen

**May change in this loop (Track D, one lever per candidate, all in `pipeline/defects.py`):** prompt strings and `PROMPT_VERSION`, applicability logic, the evidence and reason stages, batching.

**May change only by a person's decision, outside a candidate diff:**

- The Jev version, between the two the ledger accepts. It is the env var `JEV_MODEL` (`pipeline/models/systemone.py`), not a line in the detector, so a diff check cannot see it. The gate runner sets it explicitly, and the run manifest's fingerprint records it.
- The detector's decision threshold. `score.py` requires a reported threshold of 0.5 and rejects a "present" finding below 0.5 or an "absent" one at or above it.
- Matcher levers: the abstain floor `FLOOR_SIM` (0.4), the unusual-wording line `MIN_SIM` / `MATCH_MIN_SIM` (0.6), cross-check limits and guards in `api/repo.py`, cluster cut and minimum family size (these need a family rebuild, a refit and a `PATTERN_VERSION` bump), embedder or classifier choice (needs re-embedding). They are listed so the plan is complete; this loop does not touch them (section 4).

One correction to the loop note already on main (`docs/setup/self-testing-refinement-loop.md`): with the type model loaded, the abstain lever is the constant `FLOOR_SIM`, not `MATCH_MIN_SIM`.

| Frozen | How the freeze is enforced |
|---|---|
| Gold, reviews, inputs, rule and authority catalogue, manifest | The gate compares `git rev-parse <commit>:benchmarks/contracts` for baseline and candidate; the tree hashes must be equal. Runs happen only in clean checkouts with the default `--root`, so uncommitted edits cannot be scored. The scorer also rejects predictions whose `rule_hash` does not match |
| Holdout | Same tree hash; `pipeline.eval validate` checks the 21 frozen shard hashes; the gate checks the campaign's `holdout-access.jsonl` has not grown |
| Scorer and gate | Tree hash of `pipeline/eval/` equal for baseline and candidate, and scoring runs from the baseline checkout. This holds only once `gate.py` is on main (phase 2b); the gate's thresholds are read from `gate-thresholds.json` in the evidence folder, so fixing them in phase 3 does not change `pipeline/eval/` |
| Reviewed research records | Tree hash of `docs/research/litigation-2026-12-03/`; `verify-package.py` (143 hashes, 510 contracts) |
| Existing tests | `git diff --no-renames --name-status <baseline>..<candidate>` over the test folders shows only added files |
| Everything else | `git diff --no-renames --name-only <baseline>..<candidate>` must be a subset of the allow-list (`pipeline/defects.py`, new test files) |
| The detector reading answers | The promotion review checks that the candidate diff adds no file or git access; that is the real guard. As a second layer the candidate detector runs in a sparse checkout with `gold/` and `reviews/` absent (sparse, because removing them from a full checkout would break the clean-checkout rule in section 5.2; the tree-hash checks read commits, not the working folder, so they are unaffected) (the reviewer's reading of the code is that `run` needs only inputs, manifest, rules and authorities; not tried) |
| Provenance, estimates, review decisions | The loop's database role is read-only; candidates never run migrations, ingests or refits |

What these checks do not do:

- They catch edits, not reads. Holdout shards are plain JSONL in git, and 51 holdout gold drafts sit under `benchmarks/contracts/staging/` on the branch.
- `validate` reads holdout gold and reviews to check them. That is a mechanical read by code that prints pass, fail and errors; no agent sees the contents. It does mean "nothing in the loop touches holdout" would be false.
- `holdout-access.jsonl` is written per cache directory. A run pointed at another cache directory would not show in the campaign's log. The protection is that only the gate runner holds the key and a funded ledger.

Keeping holdout and `staging/` out of the agents' checkout is one of Michael's decisions (section 13).

## 7. Promotion gate

A candidate is offered for promotion only if every rule passes. The gate writes each rule's numbers to `gate.json`.

**Improvement (Track D, on val, paired with the baseline on the same cases):**

1. `exact_case_accuracy` rises, and the 95% lower bound of the paired difference is above zero. The bootstrap resamples scenarios, not cases (2,000 resamples).
2. The rise is at least 2 percentage points, and at least twice the repeat-run noise measured in phase 3.

**No regression (on val unless stated):**

3. `clean_false_alarm_rate`: the count of clean cases with any finding is not higher than baseline, plus the repeat-run allowance phase 3 sets (starting value 0).
4. `context_overreach_rate`: the count of insufficient-context cases with overreach is not higher than baseline, plus the repeat-run allowance phase 3 sets (starting value 0).
5. `grounded_recall` and `legal_source_recall` do not fall by more than the measured noise. Starting value: 2 percentage points each.
6. No family loses more than two exact cases net.
7. Every id in `regressions.jsonl` is still exact (dev-fast), less the repeat-run allowance phase 3 sets (starting value 0).
8. pytest, run without provider keys: no test fails that passed in the baseline, pass count not lower, skip count not higher than baseline (a jump in skips means the database was down and the run proved nothing). The phase 1 baseline is 399 passed, 1 failed, 0 skipped. The one failure is `test_bundled_model_types_a_liability_cap_clause`, which needs the gitignored `api/models/legal-bert-cuad-int8/model.onnx`; that file has not been exported on this machine. It is the only failure the gate tolerates. If the model is exported later, the baseline is re-recorded at 400 passed and the rule becomes zero failures. Those counts belong to main at f6beb00. The pytest baseline is re-recorded, with its commit, every time main moves, and the gate compares a candidate with the counts recorded for the baseline commit it was cut from. Step 0 moves main and adds the benchmark's tests, and phase 2b adds the gate's tests, so both are followed by a re-record before any candidate is judged. Main has already moved to 0772834 (documents only); the counts have not been re-run there.
9. `verify-package.py` exits 0 and reports 143 files and 510 contracts.
10. `pipeline.eval validate` reports `ok: true`.
11. `self_test`: its `repo` field reads `postgres`, every reported similarity is a number (a null means the keyword fallback ran), there are no dangling graph edges, and top-1 and abstention counts are not below the phase 1 baseline of 12 of 12 and 4 of 4. A run on the in-memory fallback is a failed gate, not a pass. If the database's `clause_pattern` count (166) or `PATTERN_VERSION` (1) differs from the baseline's, another session has changed the shared database; the rule is then recorded as "baseline moved" and the phase 1 self-test is re-run before any candidate is judged.
12. If the diff touches `api/` or `web/`: the existing `verify-*.mjs` scripts for the affected pages pass (never `verify-live`). Track D candidates should not touch either.
13. Analogy probe (20 links, 6 rejected clause ids): once the phase 6 probe baseline exists, counts not worse than it; before that the rule is recorded as not applicable. No rates are reported.
14. The freeze checks in section 6 pass.

The figures in rules 2, 3, 4, 5, 6 and 7 are starting values. Phase 3 measures noise and replaces them once, before any candidate is judged; they are not adjusted afterwards.

How phase 3 sets them. The 30 repeat cases are taken from dev-fast as 10 faulty, 10 clean and 10 insufficient-context, so every rule has repeats to measure. The unchanged detector is run on them twice, once in the baseline and once under the second ledger with the cache bypassed. Phase 3 records, between the two runs: how many of the 30 cases change exact status; how many of the 10 clean cases change between no finding and any finding; how many of the 10 insufficient-context cases change overreach; and the difference in `grounded_recall` and `legal_source_recall` on the 10 faulty cases. Then:

- Rule 2's noise is the share of the 30 cases that changed exact status, in points.
- Rule 3's allowance is the clean flip rate times the number of clean cases in val, rounded up. Rule 4's is the same for insufficient-context cases.
- Rule 5's figure is the larger of 2 points and twice the difference seen for that metric.
- Rule 6's figure is the larger of two cases and the exact-status flip rate times the largest family's val case count, rounded up.
- Rule 7's allowance is the exact-status flip rate times the length of `regressions.jsonl`, rounded up.

If no case flips, the allowances in rules 3, 4 and 7 stay at zero. The figures are written once to `gate-thresholds.json` in the campaign folder, with the repeat-run counts they came from, and Michael sees them in the phase 3 report before any candidate is judged. Ten repeats per class is a small sample: seeing no flip in 10 does not show the flip rate is zero (it is consistent with a true rate of up to about a quarter), so an unchanged detector can still fail rule 3, 4 or 7 by chance. Such a failure is reported as a possible noise failure; it is not re-run without a further paid approval. With about 300 val cases, only fairly large gains will clear rule 1 (a rough guess is 5 points or more); smaller real gains will be turned down. That is intended.

**Catching overfitting to tune:**

- Agents never see val gold or val per-case results, only val summary totals.
- If dev-fast improves and val does not for two iterations in a row, the campaign stops.
- If the cumulative dev-fast gain exceeds the cumulative val gain by more than 5 points, the campaign stops.
- Val is judged at most 10 times. A fix cycle that re-runs val counts as another judging and is paid for again. The count carries across campaigns. After 10 judgings val is spent: agents may then read it for diagnosis (the 150-case dev-fast run list stays as it is), and a fresh val is drawn from the reserve at the start of the next campaign. Drawing it changes `splits.json`, so it needs Michael's explicit yes (section 8, human gates).

**Holdout:**

- No agent reads holdout, and the loop never runs the detector on it.
- At most once per campaign, after at least one promotion, and only on Michael's explicit message naming the commits. Each run needs its own yes.
- It is run by, or with, the session that owns holdout evaluation, as a paired run of the original baseline and the final promoted detector (about 620 case runs), under its own ledger.
- Only totals are reported. Holdout results never choose between candidates.
- If the val gain does not show on holdout (the paired interval includes zero), the campaign is declared overfit and its val split is retired. Retiring it changes `splits.json`, so it too needs Michael's explicit yes.

## 8. Cost and safety

**What exists and is reused:**

- The benchmark's budget ledger (`pipeline/eval/budget.py`): a hard $5 ceiling per ledger; a call cap (`--max-calls`, default 60, counted over the life of the ledger file, not per run); a reservation before every request; no retries; a full stop if any row is pending or of unknown cost. `--budget-usd` defaults to 0, so nothing paid runs by accident.
- Main's spend tracking (`pipeline/spend.py`, table `spend_event`) with a $10 monthly cap (`SPEND_CAP_USD`) on API routes. It records nothing outside an API run, so it does not see `pipeline.eval run`, `self_test` or the bake-offs. For Track D the ledger is the record. Track M checks run in a shell with no provider keys and no `EMBED_API_URL`, so they spend nothing.

**Sizing (inferred from 47 recorded requests costing about $0.0093, and 5 and 9 requests on two cases; phase 3 replaces these with measured figures):**

| Run | Cases | Calls (rough) | Cost (rough) |
|---|---|---|---|
| Default 60-call ledger | 7 to 12 | 60 | about $0.01 |
| dev-fast | 150 | 750 to 1,350 | $0.15 to $0.27 |
| val | 300 | 1,500 to 2,700 | $0.30 to $0.54 |
| Baseline, or one full iteration (dev-fast and val) | 450 | 2,250 to 4,050 | $0.45 to $0.81 |
| Whole tune split once | 1,250 | 6,250 to 11,250 | $1.25 to $2.25 |

Two things make real use tighter than the table. Any change to the detector changes its fingerprint and empties the cache for it, so each candidate pays in full. And the ledger refuses a request unless spend so far plus that request's reservation fits under the cap; reservations averaged about $0.08 a request in the recorded runs, so a cap needs that much headroom.

**Caps (recommended; Michael sets them):**

- One ledger per campaign, in its own cache directory named for the campaign. That directory is one absolute path outside every checkout, passed explicitly to every run, so the candidate and baseline checkouts share the same ledger. A ledger is never reset, deleted or reused for another campaign. Its caps go up only in the steps Michael approves:
  - Phase 3, baseline: up to $1.25 and 4,500 calls in total.
  - Phase 4, one supervised iteration: up to $2.25 and 8,600 calls in total.
  - Phase 5, up to three more iterations: up to $4.75 and 20,800 calls in total. This leaves $0.25 under the $5 ceiling.
- Per iteration: 1,350 calls for dev-fast and 2,700 for val. Each run is given the calls used so far plus that allowance.
- A second ledger for the phase 3 repeat-run check: $1 and 300 calls, expected real spend about $0.05. It is separate because a repeat must bypass the cache and the ledger lives in the cache directory; it is not smaller because of the reservation headroom.

**What the gate runner needs on this machine (found in phase 1):**

- The project Python is the owner checkout's `.venv`. Commands run from the checkout being tested, without `-I`, so that checkout's code is the code imported.
- A worktree has no `.env`. The runner sets `QUANTIFY_DATA_DIR`, `HF_HOME` and `HF_HUB_OFFLINE=1` itself and leaves provider keys and `EMBED_API_URL` unset.
- pytest needs `--basetemp` pointed at a scratch folder; the default temp folder is not writable from the agent shell.
- `bakeoff_type` writes into its data directory, so it runs against a scratch copy of its inputs.
- The local Postgres is a Docker container shared with other sessions. It is at migration 0009; the repo has 0010 (row-level security for the litigation tables). The loop does not apply it. Whether to apply it locally is the database owner's call, and the self-test baseline is re-recorded if it is.
- The exact commands are in `baseline-main/VERIFY.md`.

**Stop conditions (any one ends the campaign with a report):**

- Three iterations in a row with no candidate passing the gate.
- A promoted change is later found to have regressed a frozen check (pytest, package verification, `validate`, the regression list). The campaign stops until Michael decides whether to revert.
- The remaining dollars or calls cannot cover one full iteration at the measured cost.
- Any freeze check fails. This is an immediate stop, not a fix cycle.
- (Per iteration, not per campaign: a candidate that still fails after two fix cycles is dropped and recorded in the taxonomy, and the iteration counts as one with no pass. Fix-cycle re-runs come out of the same caps; at the high cost estimate phase 4 has no room for one, so a fix cycle there needs a further approval.)
- The ledger refuses dispatch (pending or unknown row, or cap reached). The loop reports; it does not work around it.
- Either overfitting rule in section 7 trips, or val has been judged 10 times.
- The recorded Jev price (checked 2026-12-03) has not been rechecked for the campaign.

**Human gates, all Michael's:**

- Step 0: how the benchmark and scorer reach main.
- Each paid step: its dollar cap, call cap and ledger name.
- Each holdout run.
- Each promotion: the merge of a candidate.
- Phase 2b: the merge that puts `pipeline/eval/gate.py` and its tests on main.
- Any change to gold, rules or authorities (corrigendum), and any change to the scorer, gate, gate thresholds, splits (including a fresh val drawn from the reserve and a val split retired) or stop conditions.
- Pushes to origin and opening PRs.
- Any hosted migration (none is needed by this plan), any deployment, exposing `/defects` on a deployed API, raising `SPEND_CAP_USD`.
- Changing the Jev version; any matcher lever; family rebuilds, refits, re-embedding and `PATTERN_VERSION` bumps.
- Turning the loop into a schedule. This plan sets up no recurring run.
- Anything outward-facing.

## 9. Step 0 (Michael's decision, not done): getting the benchmark and scorer onto main

A trial merge computed in memory (`git merge-tree`) shows six conflicts: `.gitattributes`, `.gitignore`, `api/main.py`, `api/repo.py`, `pipeline/link/self_test.py`, `task-state.md`. The branch changes 724 files; 692 are under `benchmarks/contracts`, of which 591 are `staging/` audit material, leaving 101 canonical benchmark files.

| Option | What lands | Risks |
|---|---|---|
| **A. Full rebase and PR** by the benchmark owner's session | Everything, including `/defects` and `self_test --suite drafting` | The `api/repo.py` conflict is reported as a real disagreement about the in-memory fallback. `/defects` appears not to go through main's spend wrapper, and its error response may return exception text. `benchmarks/` is not in `.vercelignore`. `staging/` with holdout drafts lands on main |
| **B. Subset PR** by the same session: the 101 canonical benchmark files, `pipeline/eval/`, `pipeline/defects.py`, the branch's `.gitattributes` line for JSONL line endings (the frozen hashes fail without it), the docs, and tests trimmed of their API imports | Data, scorer and detector. No route, nothing deployed | `/defects` and the drafting suite wait for a second PR. The detector fingerprint changes on main (it hashes `systemone.py`, which differs), so the branch's cached predictions do not carry over. Holdout shards are on main in plain text |
| **C. Do not merge**; run the loop in a separate checkout of the branch | Nothing | The loop would tune code 60 commits behind main. Improvements would not apply to what ships |

**Recommendation: B**, done by the session that owns the benchmark branch so there is one writer, with `staging/` left on the branch as the archive and `benchmarks/` added to `.vercelignore` in the same PR. Phase 1 below does not depend on this decision.

## 10. Phased rollout

Each phase ends at its done-check. No phase starts the next one on its own.

| Phase | What | Cost | Done-check |
|---|---|---|---|
| **0. Decisions** | Michael answers section 13 | None | Answers recorded in the campaign folder |
| **1. Offline baseline on today's main. Done 2026-12-04** | In a shell with no provider keys and no `EMBED_API_URL`: pytest (record pass, fail, skip); `verify-package.py`; `self_test` on Postgres; `bakeoff_type` if the data directory is present. Works before step 0 | None | Met, commit d429e8e, on main since PR 6 (merge commit 0772834): `scorecard.json` records main at f6beb00, `"repo": "postgres"`, no paid calls. pytest 399 passed, 1 failed (missing ONNX model), 0 skipped; package check 143 files, 510 contracts; self-test 12 of 12 and 4 of 4; bake-off run on 1,799 test spans. Review packet: `baseline-main/VERIFY.md` |
| **2. Offline harness check** (after step 0) | `pipeline.eval validate`; write `splits.json`; add the gate and its tests. The tests build their own small fixtures from a few tune gold rows (gold turned into predictions, and a flag-everything copy) | None | `validate` is ok. On the fixtures the gate (a) fails rules 1 and 2, and only those, for identical runs, (b) fails the no-regression rules for flag-everything against gold, (c) passes for gold against a degraded baseline |
| **2b. Land the gate on main** (after phase 2; Michael's decision 12) | A PR with `pipeline/eval/gate.py` and `pipeline/tests/test_eval_gate.py`, reviewed and merged by Michael. `splits.json` and `dev-fast-gold.jsonl` go with it or in an evidence PR. Re-record the pytest baseline on the new main (rule 8) | None | `gate.py` is on `origin/main`; `python -m pipeline.eval.gate` runs from a clean checkout of main; the pytest baseline for that commit is recorded. Phases 3 to 5 do not start before this |
| **3. Baseline** | Run the unchanged detector on dev-fast and val; repeat 30 cases under the second ledger; fix the gate's noise figures | About $0.5 to $0.9 (inferred); needs Michael's yes | Baseline predictions and scorecards, measured cost per case, measured repeat-run noise, final gate thresholds written down |
| **4. One supervised iteration** | Diagnose, one candidate, verify, evidence packet. Stop | About $0.15 to $0.8; needs Michael's yes | `gate.json` and a `verify-plus` packet in front of Michael, pass or fail |
| **5. Up to three more iterations** | The loop of section 5 under the caps of section 8, with taxonomy, regression list and label challenges in use | Within the ledger caps; needs Michael's yes | Campaign report: iterations, promotions, spend, diagnostic hit rate, label challenges raised |
| **6. Track M gates** | Analogy probe baseline; adopt `eval/api_eval.py` and `compare_api.py` once the retrieval branch is on main | None | Probe counts recorded in `docs/evidence/recursive-improvement/baseline-main/analogy-probe.json` (written by the baseline and evidence pod); retrieval numbers come from the other session's tool, not a new one |
| **7. Holdout check** | Once, per section 7 | About $0.6 to $1.1 (inferred); needs Michael's yes | Totals reported; campaign marked confirmed or overfit |

Phase 6 is independent of phases 2 to 5 and of decisions 2, 6 and 12, and can run any time after phase 1.

**Pod and worker split for a later fable-orchestrator run** (workers are `lean-worker` on Sonnet, Haiku for counts; one writer per file):

| Pod | Phases | Owns (sole writer) | Reads only |
|---|---|---|---|
| Harness | 2, 2b | `pipeline/eval/gate.py`, `pipeline/tests/test_eval_gate.py`, `splits.json`, `dev-fast-gold.jsonl` | `pipeline/eval/score.py`, tune inputs |
| Baseline and evidence (the gate runner's outputs) | 1, 3, then every Verify | `docs/evidence/recursive-improvement/baseline-main/**`; in each `iter-NN/`: `scorecard-dev.json`, `scorecard-val-summary.json`, `gate.json` | Everything else |
| Detector candidates | 4, 5 | `pipeline/defects.py` on a local candidate branch, one candidate at a time (read-only diagnosis workers, one proposer); in each `iter-NN/`: `diagnosis.md`, `hypothesis.json`, `candidate.diff`; `failure-taxonomy.json`, `label-challenges.jsonl`, `proposed-cases.jsonl` | dev-fast scorecards and gold |
| Matcher probe | 6 | `pipeline/link/analogy_probe.py`, `pipeline/tests/test_analogy_probe.py` | `analogous/curated-cases.json`, `analogous/verified-matches.json`, `api/repo.py` |
| Orchestrator | all | `<campaign>/baseline.json`, `regressions.jsonl`, the val-judging count, the campaign report | All pod outputs |

The orchestrator runs the cross-pod gate, sends consequential results to `michael-evidence-reviewer`, and delivers the `verify-plus` packet. No pod writes to `benchmarks/**`, the existing files in `pipeline/eval/`, `eval/`, `docs/research/**`, `api/repo.py`, `pipeline/link/patterns.py`, `pipeline/link/self_test.py` or the change-of-control checks.

**Inputs from other active sessions (referenced, not repeated):**

- Contract corpus and detector: `origin/codex/contract-benchmark`. Owner of step 0, of `pipeline/defects.py` until it hands off, and of any corrigendum.
- Holdout evaluation: owner of every holdout run.
- Wording retrieval: `origin/codex/improve-wording-retrieval`. Its `eval/` is the matcher's scorer; its README says its final split is already consumed.
- Change-of-control test diagnosis: owner of that diagnosis and of `verify-change-of-control.mjs`.

## 11. Limits: what the loop cannot prove

- **The benchmark is synthetic and model-reviewed.** No lawyer has certified a label. A higher score means better agreement with one reviewer's reading of 25 rules, not better legal judgment.
- **The 488 "no public match" contracts are not negatives.** The protocol says a no-hit is not no-litigation, and paid dockets were not searched. They cannot be used to measure false alarms.
- **The analogies are research judgments.** The report says they do not show that a contract was litigated, that its wording is defective, or that a decision governs it. The 6 rejected clause ids are weak negatives at best.
- **12 verified contracts and 20 analogy links cannot support accuracy figures.** One case is 5 to 8 points. They are used as "count did not get worse" checks only, and only 9 of the 20 analogy links are in clause types the matcher handles.
- **The benchmark does not touch the shipped matcher.** A better detector says nothing about `/score` or `/analyze`.
- **Exposure estimates and intervals are not tested at all.** Their inputs are made up.
- **Golden and type bake-off sets were tuned on.** Passing them shows no regression, not accuracy.
- **The review queue holds no usable decisions**, so there is no human signal yet.
- **Holdout is protected by procedure, not secrecy.** The freeze checks detect edits, not reads.
- **Repeated use of val wears it out.** The caps in section 7 limit this; they do not remove it.

So the loop can show that the detector agrees more often with a fixed synthetic key without raising false alarms or breaking existing checks. It cannot show that Quantify predicts disputes, that its flags are legally right, or that its dollar figures mean anything.

## 12. New files, each justified

| File | Why it has to exist |
|---|---|
| `pipeline/eval/gate.py` (roughly 250 lines) and `pipeline/tests/test_eval_gate.py` | Nothing today compares two runs or fails on a regression. It holds the split cutter, the per-scenario paired bootstrap (calling the existing `score()`), the rules of section 7 and the git freeze checks. If `eval/compare_api.py` is on main by then, reuse its bootstrap |
| `pipeline/link/analogy_probe.py` (roughly 40 lines) and its test | Nothing on main compares matcher output with the research labels. A separate file avoids a third writer on `self_test.py`, which main and the benchmark branch both changed |
| `docs/evidence/recursive-improvement/` (`splits.json`, `dev-fast-gold.jsonl`, `failure-taxonomy.json`, `regressions.jsonl`, `label-challenges.jsonl`, `proposed-cases.jsonl`; per campaign `baseline.json`, `gate-thresholds.json` and `iter-NN/`) | The loop's memory and audit trail, in the repo's existing evidence-folder convention. Plain files; no table, service or schema |

Not proposed: a scheduler, a dashboard, new database tables, a candidate generator, a failure-clustering tool, a fixture generator, a rule-based detector stage, a second scorer, changes to `score.py` or `__main__.py`, or a decision-history table for the review queue (needed before that queue can be a signal, but outside this plan).

## 13. Open decisions for Michael

| # | Decision | Options | Recommendation |
|---|---|---|---|
| 1 | Which corpus did "over 1,000" mean, and is the detector the right first target? | (a) Detector loop on the benchmark, matcher gates only. (b) Wait for a matcher evaluator and tune the matcher first. (c) Both at once | **Decided 2026-12-04 by Michael: (a), detector first.** It is the only place a scored loop is possible now |
| 2 | Step 0 (blocks phase 2) | A full PR, B subset PR, C no merge (section 9) | B, by the benchmark owner's session |
| 3 | Hand-off of `pipeline/defects.py` (blocks phase 4) | (a) The loop becomes its only writer once step 0 lands. (b) The detector session keeps it and the loop only diagnoses and writes proposals for that session | (a), confirmed with that session first |
| 4 | `staging/` and its 51 holdout gold drafts | (a) Keep on the branch only. (b) Land on main and deny-list. (c) Move to an archive branch | (a) now; (c) when the branch is retired |
| 5 | Holdout in the agents' checkout | (a) Present, procedural protection only. (b) Agents work in a sparse checkout without holdout shards, the `gold/` and `reviews/` folders or `staging/`, and read dev-fast gold from the extracted `dev-fast-gold.jsonl` (a sparse checkout cannot leave out val gold alone, because the 25 tune gold shards mix dev-fast, val and reserve rows); only the gate runner has a full checkout, because `validate` needs the holdout files. (c) A human-issued token for holdout runs as well | (b) |
| 6 | First paid step (blocks phase 3) | (a) Phase 3 only: up to $1.25 and 4,500 calls, plus the $1 repeat-run ledger. (b) Phases 3 to 5 approved together, up to $4.75. (c) No paid runs | (a), then decide the rest on measured costs |
| 7 | Size of dev-fast and val | (a) 150 and 300 with an 800-case reserve. (b) 300 and 500: about double the cost, tighter intervals, one ledger covers fewer iterations. (c) Whole tune, no reserve | (a) |
| 8 | Who may approve a promotion | (a) Michael, per candidate. (b) Michael per campaign, auto-merge inside it | (a) |
| 9 | Review-queue signal | (a) Leave out. (b) Add who, when and model version to decisions first, as separate work | (a) for this plan |
| 10 | Schedule | (a) Run only when asked. (b) Nightly | (a) |
| 11 | The missing ONNX type model (the one failing test) | (a) Leave it; the gate tolerates that one named failure. (b) Export it with `python -m pipeline.models.encoder_onnx export` and re-record the baseline at 400 passed | (a) for the loop; (b) is worth doing for its own sake, as production uses that model |
| 12 | How `pipeline/eval/gate.py` reaches main (phase 2b; blocks phase 3) | (a) Its own PR from the harness branch after phase 2, merged by Michael. (b) Folded into the step 0 subset PR by the benchmark owner's session. (c) Not merged; the gate runs from the evidence branch, which drops the rule that scoring and gating run from the baseline commit | (a). It keeps one writer per file and keeps the freeze check on `pipeline/eval/` meaningful |

Decided by Michael on 2026-12-04: decision 2 is B, to be done by the benchmark owner's session and not done yet; decision 3 is (a), but only after step 0 lands and the detector session confirms the hand-off; decisions 4, 5, 7, 8, 9, 10 and 11 are the recommendation in each case; decision 6 is not approved, so no paid run is allowed. Decision 12 is open. Phases 2 to 5 and 7 do not start until step 0 has landed (phase 2) and Michael has approved a paid step with a dollar cap, a call cap and a ledger name (phase 3 onward). Phase 6 depends on neither, and Michael approved its start on 2026-12-04. The benchmark owner's session has not been contacted.

## 14. Not verified

Checked by the orchestrator directly, against files: the 510, 12, 10, 488, 25, 14 and 3,364 counts; the analogy counts (19, 17, 2, 20, 6 entries) and the 9-of-20 type overlap; `verify-package.py` output (143 files, 510 contracts); the benchmark manifest counts (1,560 and both splits); `FLOOR_SIM`, `MIN_SIM` and their use in `api/repo.py`; `SPEND_CAP_USD`; the 282 test-function count; the `pipeline.eval` flags, the $5 ceiling, the 60-call default, the lifetime call count and the reservation check in `budget.py`; `score.py`'s id-match, threshold and per-case logic; `self_test`'s `repo` field; `JEV_MODEL`; the six merge conflicts; the three branch tips. An independent reviewer re-confirmed most of these.

Taken from pod reports, the reviewer or documents, not re-checked by the orchestrator:

- From the branch's stats file: family counts, the 767 scenario ids, the single reviewer.
- Benchmark input, gold and review field names.
- The detector's stages, prompts and limits in `pipeline/defects.py`; that it has no local stage.
- Cost per call, calls per case and every dollar and call figure in sections 8 and 10 (inferred from two small measurements). The "about 5 points" guess in section 7.
- Whether Jev gives the same answer twice (unknown; phase 3 measures it).
- That `/defects` bypasses `spend_event`, that its error response returns exception text, that the branch deletes the in-memory fallback, and that the branch adds no migration.
- The 101-file count's size (about 3.6 MB) and the 51 `staging/` holdout gold drafts (counted by file name only).
- The API routes' request and response fields; bake-off metric definitions and costs; statistics settings.
- That `run` works with `gold/` and `reviews/` absent; that `validate` fails without holdout files.
- That the branch's tests pass after a subset merge, and how many must be trimmed.
- The 732-node, 1,179-edge figure (from recorded evidence files; not re-run).
- The true cluster cut used for the live families (code default 0.25, `decisions.md` says 0.45).
- The retrieval branch's consumed final split (from its README) and the other sessions' state beyond their branch tips.
- The contents of PR 2 and PR 4 (from the launcher's summary).
- That the benchmark branch's frozen hashes fail without its `.gitattributes` line (section 9). Read at f134fef: the line is `benchmarks/contracts/**/*.jsonl text eol=lf`, and `validate.py` hashes each holdout shard's raw bytes, so a checkout that converts line endings (Windows with `autocrlf`) would change the hash. The failure itself was not tried, and a checkout that does not convert line endings would likely pass without the line.
- `verify-plus` was not run on the plan itself: it is a design document. It was run on phase 1.

Stated elsewhere in this plan and checked at the source on 2026-12-04 for this revision:

- The three live runs (section 2). `docs/evidence/contract-benchmark/live-scorecards.json` at f134fef holds three runs of 6, 4 and 2 cases with 4, 2 and 2 exact. That is 12 case runs; the branch's `VERIFY.md` says the third run repeated two earlier cases, so fewer than 12 distinct cases were run. The same file lists a fourth, one-case check (exact 1 of 1) that section 2 does not count. That no holdout inference has been run is the branch's own statement, not re-checked.
- Review decisions overwrite in place (section 3). `PgRepo.update` in `api/repo.py` runs one `UPDATE attribution SET status=...`, and the `attribution` table (`0001_init.sql`) has `created_by` and `created_at` but no column for who decided, when, or with which model version.
- `run_trace` has no read route (section 5.3). `api/main.py` on main declares 15 routes and none reads `run_trace`; `pipeline/trace.py` only inserts and prunes. Its docstring says the record holds fingerprints, counts, labels and exception classes, never contract text.
- The 25 tune gold shards (section 5.1): counted by file name on the branch, and the manifest's `split_files` maps 25 gold, 25 input and 25 review shards to tune. That dev-fast and val rows share shards follows from cutting by a hash of `scenario_id`; no gold shard was opened to check it.

Confirmed by the phase 1 run (evidence in `baseline-main/`): Postgres and the local model weights are available on this machine; `conftest.py` strips provider keys from every test, and the scorecard records `paid_calls: 0` with no provider key and no `EMBED_API_URL` in the shell. The scorecard also records that the `spend_event` and `run_trace` row counts were identical before and after the run; it does not record what the count was, and `spend_event` cannot see `self_test` or the bake-offs (section 8), so for those two the no-spend claim rests on the missing keys, not on that table; the self-test ran on Postgres with numeric similarities; the review queue holds 18 proposed rows and none decided; the bake-off test set is 1,799 spans; the 282 test functions expand to 400 tests.

Limits of phase 1, so the baseline is not over-read: the self-test is 16 hand-written sentences; the bake-off's classifier arms reuse predictions saved on 2026-12-02; the hosted embedder, the ONNX type model and the Jev cross-check were not exercised; no independent reviewer has checked the baseline packet.

<!-- PLAN-COMPLETE -->