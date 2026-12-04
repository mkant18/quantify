# Complete: contract defect corpus and detector

Objective: deliver1,560 independently reviewed synthetic contract cases, structured defect detection, reusable scoring/self-test integration and GitHub-ready artifacts. Implementation, verification and GitHub publication are complete. Data/code delivery commit c29483c15beeeb3baaa54ad492faab31a4da6ead is pushed to origin/codex/contract-benchmark and its remote SHA was verified. This final state-only commit records the completed delivery.

Worktree: M:/Coding_Projects/quantify/.worktrees/contract-benchmark. Branch codex/contract-benchmark, base e86aa05e387a86900403f740a230c0623a9446b6. Owner checkout was not modified by this task; its earlier merge is no longer active and it has independent ongoing work. Do not transfer, clean, merge or overwrite that work. Published delivery: c29483c15beeeb3baaa54ad492faab31a4da6ead. Prior pause checkpoint: d92299a. Use Python M:/Coding_Projects/quantify/.venv/Scripts/python.exe.

## Delivered

Exactly1,560 reviewed records: tuning1,000 faulty+150 clean+100 insufficient-context; holdout250 faulty+36 clean+24 insufficient-context. CoC200/50 faulty; each of eight other families100/25. Legal faults125NY+125DE tuning and30+30 holdout. Independent faulty scenario IDs767/191, multi-defect cases234/75, repaired clean pairs66/25. Sole substantive reviewer was Sol, with two gpt-6-luna authors at a time. All authors/reviewer are stopped. Every accepted row has a matching reviewed verdict; returned changes were reviewed again.

Separate POST /defects and shared typed Jev detector, fixed0.5 threshold, full document/context gates, typed reasons/evidence and explicit statuses/provenance. Existing classifier-first integration preserved. Heading-removal and unrelated-statistics fallback regressions fixed. pipeline.eval validate/run/score and existing self-test --suite drafting integrated; hash caching/resume outsideGit, explicit holdout evaluation gate/access record, strict rule/clause/evidence/source scoring and backend/fallback reporting.

Ordinary UTF-8 JSONL:96 canonical shards, max50 rows. Inputs/gold/reviews separated, shared25-rule/9-authority catalogue v1.2, manifest release_ready:true. Author/reviewer text drafts retained as audit history under user's save request, excluded from runtime loaders. No LFS/archives/new host. Final storage evidence in docs/evidence/contract-benchmark/corpus-stats.json, below15MiB including audit files/evidence. Raw predictions/provider responses/ledger remain local and ignored.

## Verification

154 Python tests passed21.15s, including API route behavior and focused failure/scoring/custody regressions. Evidence docs/evidence/contract-benchmark/pytest.txt. Last full run.cache/regression-source-dates.txt, explicit M: pytest basetemp. Default Windows temp denied access earlier; isolated M: run passed.

Strict real entry point `python -m pipeline.link.self_test --suite drafting validate` passes all1,560, zero errors/warnings/near-duplicate flags. Initial final gate caught B13-023 facts string; reviewer preserved exact facts in an object, rechecked unchanged labels and updated hashes/review note, then strict gate passed. Initial failure evidence retained locally.

Tuning-only scorer CLI fixtures: oracle1250/1250 exact,1239 positives; always-flag0 exact,54036 extras,150 clean false alarms,100 missing-context overreaches. Fixture results are scorer verification, not detector accuracy. Compact scoring-fixtures.json committed; raw predictions local. No holdout inference or scoring occurred, even with fixtures.

Source corrigendum:42 existing cases,15 holdout, recorded old/new input AND gold hashes in benchmarks/contracts/legal-corrigendum.json. Parent matched all changes against d92299a and verified21 old+21 revised frozen holdout hashes; current staged Git blob hashes also match all21. B13-023 later schema-only correction is in its review note. Metadata v1.2 adds official original effective dates/date bases/current applicability; operative rules and gold unchanged from1.1. DE section316 archive-link discrepancy documented; primary original/current texts support selected scope. Evidence corrigendum-integrity.json, catalogue-metadata-check.json and delivery-checks.json.

Latest live development HTTP check used catalogue1.1: amended B-0182 positive grounded/sourced,0 extras,exact1/1; development copy lacking value fact returned insufficient_context on focal rule. Preserve its hash/snapshot; date-only1.2 update did not trigger more paid calls. Earlier runs remain separately fingerprinted; original legal run was superseded for old B-0182. Tiny purposive samples do not establish corpus-wide accuracy.

Original same ledger.cache/contract-eval/budget.sqlite:47 requests,220800 reported input tokens,$0.0092736 estimated direct Jev charge, all reconciled. Latest aggregate preflight bound$3.695914026 within$5/60calls; no retries/unknown billing. Server stopped, port8027 closed. No further paid calls planned. Never reset ledger to bypass cap. Provider outputs never supplied to corpus team.

## Boundaries and next action

Source-checked synthetic benchmark labels, not lawyer certification. Legal scope is four NY/DE Article2 rules for domestic B2B goods; services/licensing mostly drafting and explicit briefs. Authority matches measure source consistency, not independent research or complete free-form legal reasoning. No retraining, threshold sweep, improvement cycle, deployment or production database writes. Holdout stays unrun until separately authorized evaluation mode.

Read docs/setup/contract-benchmark.md for usage and docs/evidence/contract-benchmark/VERIFY.md for measured outcomes/limits. Historical staging scripts can be stale or contain placeholders; do not rerun them blindly. No outstanding authoring, review, implementation or verification work. No remaining implementation or delivery work. Do not resume model improvement or run holdout automatically; those require a new user instruction.
