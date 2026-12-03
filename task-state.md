# PR 1 review and Vercel deployment

Objective: Review and repair PR 1, merge into main, redeploy the existing quantify-demo Vercel project.
Constraints: Preserve main classifier-first behavior and navigable graph; preserve hosted reviewer write gate and serverless runtime; no live review mutations or database changes; no secrets in evidence or Git.
Verified: PR head daa4f82 conflicts with main 3c8e6ca. Combined main/PR passes 105 tests (46.28s), web build passes; lint has one pre-existing unused API warning in verify-lawfirm-demo.mjs.
Review repairs: Retain main graph semantics (deduplicate disputes, omit rejected/none attributions), retain all-label classifier-first matching and unusual-wording flag; remove circular independent-verification claim; retain PR guide and review queue context/reopen.
Deployment: Existing project mk-e590/quantify-demo, production https://quantify-demo-one.vercel.app, currently CLI deployment BC2zewhWH9nrkRBLaLvtP2EU5jLV from release-merge-graph. origin/prepare_quantify_demo_release 03e641c has serverless adapter, review-token gate, hosted fallback and corpus metadata support. Deployment support must survive.
Evidence: .git/review-pr1/original.patch; docs/evidence/2026-12-03-pr1-review/ (new evidence to follow).
Remaining: integrate reviewed deployment support; regression tests for reopen/auth/fallback; browser verify desktop/mobile and API; update PR, push repair, merge, wait for Vercel ready, verify live production.
Next action: finish main conflict resolution commit, merge release support and reconcile conflicts without changing database state.
