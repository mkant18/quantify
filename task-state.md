# PR 1 review and Vercel deployment

Objective: Review and repair PR 1, merge into main, redeploy the existing quantify-demo Vercel project.
Constraints: Preserve main classifier-first behavior and navigable graph; preserve hosted reviewer write gate and serverless runtime; no live review mutations or database changes; no secrets in evidence or Git.
Verified: PR head daa4f82 conflicts with main 3c8e6ca. Combined main/PR passes 105 tests (46.28s), web build passes; lint has one pre-existing unused API warning in verify-lawfirm-demo.mjs.
Review repairs: Retain main graph semantics (deduplicate disputes, omit rejected/none attributions), retain all-label classifier-first matching and unusual-wording flag; remove circular independent-verification claim; retain PR guide and review queue context/reopen.
Deployment: Existing project mk-e590/quantify-demo, production https://quantify-demo-one.vercel.app, currently CLI deployment BC2zewhWH9nrkRBLaLvtP2EU5jLV from release-merge-graph. origin/prepare_quantify_demo_release 03e641c has serverless adapter, review-token gate, hosted fallback and corpus metadata support. Deployment support must survive.
Evidence: .git/review-pr1/original.patch; docs/evidence/2026-12-03-pr1-review/ (new evidence to follow).
Remaining: integrate reviewed deployment support; regression tests for reopen/auth/fallback; browser verify desktop/mobile and API; update PR, push repair, merge, wait for Vercel ready, verify live production.
Next action: finish main conflict resolution commit, merge release support and reconcile conflicts without changing database state.


## Contract litigation research (concurrent authorized task)
Objective: Research every CUAD contract/version for litigation/dockets, judicial language and final dollar outcomes; add supported evidence to local graph/corpus. This is independent of PR/deployment work above. Preserve its files and constraints.
Baseline verified 2026-12-03: 510 real CUAD contracts (ids 5-514), 5 corpus holders, 1,222,005 disputes, zero dispute_contract rows, 18 wording-similarity proposals. CUAD labels indicate clause presence, not defects.
Constraints: public/free sources, low-cost GPT-6 Luna agents; exact agreement identity; claimed/awarded/settled/paid/fees separate; failed searches are not negatives. No paid docket access. Do not modify synthetic estimates.
Evidence: data/research/litigation-2026-12-03/{inventory.json,contract-ID.json,batch-01..17.json,RESEARCH-PROTOCOL.md}. Three workers own batches 1-6,7-12,13-17 and persist results-NN.json at milestones.
Progress: research running. Strong lead contract 383 Flotek terpene supply: Delaware C.A.2021-0288-JTL opinion and SEC 2021 year-end contingencies report $1.75m settlement paid Jan 3,2022. Parent retrieved both sources; version identity check pending.
Implementation: additive migration 0006 and litigation_research importer plus api/litigation.py drafted. Search history retained separately from independently checked actual-contract links. No database changes applied yet.
Next: finish evidence import/graph display, independently verify worker matches, import completed searches, verify through real local API/browser, retain complete 510-contract coverage report. Do not treat dispatch alone as completion.

Milestone: existing serverless release support integrated; reopen uses the write gate and hosted writes fail closed without a token. Keyword paths no longer invent cosine scores. 110 tests passed before final assertions; build/lint clean; 8 graph screenshots and all-six-route mobile/read-only plus isolated synthetic review journey passed. Concurrent litigation changes appeared in api/repo.py and GraphView.tsx and untracked files; they are excluded from this review and remain untouched. Final verification will use an isolated checkout of the staged commit.

Exact-source verification: isolated fcbc32f checkout, 110 tests passed in 24.63s with zero skips, TypeScript/Vite build and Oxlint clean, minimal requirements-only serverless runtime passed six routes and all mutation gates, graph regression passed 8 captures; built-app journey rerun in isolation passed. All concurrent litigation work is outside this commit. Next: push reviewed head to PR, wait for preview check, merge with head-SHA guard, verify new production deployment and browser routes.
