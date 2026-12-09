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

## Earlier main state (kept on merge): Review, fix and merge PRs 3 and 4

Objective: Review both open Quantify PRs, repair findings, verify combined behavior, merge both into main.
Constraints: Isolated worktree only; owner checkout/other sessions preserved. Matching rules, provenance, reviewer write gate and Vercel production guard retained. No hosted migrations, paid inference or manual deployment.
Completed: PR4 repaired, checked and merged at 94ded0ce361c992465eac33dd24f26370d1d0512. Repairs clear stale results, show single fallback banner, refresh lazy trace metadata and remove public exception text. Concurrent test/evidence additions preserved.
Verified combined: 400 Python tests pass across full run (399 pass, one host-temp setup error) and project-local retry (1 pass), zero skips. Build/lint and three TypeScript checks pass. 143 package hashes/510 identities pass. API: 732 nodes, 1179 edges, 14 exact links, 20 comparison triples/17 judicial-text hashes match. Real graph, analogy, keyboard and mobile browser checks pass with no page errors.
PR3 fixes: reconcile attributes with main, additive RLS migration 0010 for all three evidence tables, real non-owner-role regression. Migration not applied to hosted/shared local tables. Actual browser graph API connection read-only.
Evidence: docs/evidence/2026-12-03-prs-3-4-review/REVIEW.md, logs, JSON and screenshots. Source checkout: .worktrees/review-prs-3-4, branch codex/review-pr3.
Remaining: push reviewed PR3, wait preview check, merge with expected head SHA, confirm both PRs merged and final remote tree equals checked source.
Next: stage scoped PR3 fixes/evidence, verify staged package hashes, commit and push.

## Merge of main (105 commits) into codex/contract-benchmark

Resolved conflicts: .gitignore keeps both sides' ignores (.worktrees/, benchmarks/contracts/staging/ plus supabase/.temp/ and api/models/). api/main.py and api/repo.py keep main's spend/trace/plain/ONNX/RemoteEmbedder/hosted work plus the branch's POST /defects detector wiring and heading whitelist (extended with `restriction` so main's heading tests still strip it). pipeline/defects.py and pipeline/tests/test_contract_eval.py take main's later detector iterations (per-stage cuts, rule pruning, dedupe, typed-reason confirmation) with the branch's API/self-test tests kept on top. pipeline/link/self_test.py keeps the branch's backend enforcement, --suite drafting entry point and actual-backend/report naming plus main's evaluation_scope and null-unless-Postgres pg metrics. MemoryRepo.match keeps main's later, clearly disclosed synthetic fallback ("SYNTHETIC-fallback", invented outcomes, no borrowed similarity) rather than the branch's abstention, so both sides' endpoint tests stay meaningful.
