Continue Quantify's interrupted <=200-example optimization. Implement and verify the remaining work; do not restart the research or trust the previous agent's headline metrics.

Use this prepared local worktree:
M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning
Branch: codex/audit-antigravity-tuning
Base: f6beb004bfc341d42141e69137edaac0b8828177

Its dirty application/eval files are an exact snapshot of the unfinished Antigravity run. Audit notes/scripts were added separately. Preserve them and the original session. Create a codex/ continuation branch here without discarding these changes. Keep all development on M: under the existing project. Read applicable AGENTS.md and C:/Users/micha/.codex/harness-tools.md. Never reset the owner checkout or work in the original C: worktree.

Read first:
docs/evidence/2026-12-04-antigravity-audit/REVIEW.md
docs/evidence/2026-12-04-antigravity-audit/metadata.json
docs/evidence/2026-12-04-antigravity-audit/runtime.json
task-state.md
eval/build_manifest.py and eval/run_eval.py
The scoped diff of api/litigation.py, api/main.py, api/plain.py, api/repo.py, web/src/api.ts and web/src/components/FlagCard.tsx.

Objective: make Quantify use its source-reviewed litigation research appropriately in real scoring/analyzing, and improve demonstrated matching/abstention weaknesses. Choose the simplest effective intervention from evidence. Do not assume weight fine-tuning or a runtime model replacement is needed. A useful small improvement is preferable to an unproven claim of global optimality.

What happened:
- Antigravity exhausted its quota at 4/6 plan steps. It created 167 evaluation records/87 declared groups: 100 dev, 34 validation, 33 final test. No saved final-test run exists, and the independent audit did not execute it.
- Candidate A adds published-analogy retrieval/exact-contract summaries. Candidate B adds confidence and boilerplate guards plus stricter retrieval eligibility. API/plain/UI integration was edited after the last saved validation run. No new model checkpoint or fine-tuning job exists.
- Saved B results: dev correct typing 21/28 unchanged; abstention 23/26 ->26/26; expected precedent hit 0/10 ->10/10. Validation typing 12/19 unchanged; abstention 2/3 unchanged; expected precedent hit 0/5 ->5/5. These are integration results with significant measurement limits, not reliable generalization estimates.
- Independent snapshot checks: all 400 existing Python tests passed across a 399-pass run and one missing-model setup retry; frontend build and lint passed after using complete existing dependencies. No new feature regressions or real UI journey were verified.

Required work, in order:

1. Repair the reproduced runtime boundary bug. load_published_analogies reads raw pgvector values; PgRepo.retrieve_precedents treats them as numeric arrays. The API connection is initially unregistered, unlike eval's connection. Local read-only reproduction: nine stored vectors are strings and retrieval raises ValueError until vector registration. Cover a cold API request reaching retrieval before pattern matching initializes pgvector. Preserve safe errors, write authentication, RLS, spend limits and genuine model-unavailable behavior. Add meaningful regression tests.

2. Repair evaluation validity before optimizing further. Unify contract/case/near-duplicate grouping across tasks. Contract 7 currently crosses dev/validation under different group prefixes. Consolidate duplicate inputs/reference labels where appropriate. Contract 367 currently has conflicting expected statuses and both count correct because the scorer ignores status. Resolve labels using provenance. Diagnose contract 266's exact versus successor relationship distinction; do not promote successor litigation into an exact-contract match to satisfy a faulty label.

Preserve the original manifest/results as historical evidence. Keep final-test membership protected where possible. Any grouping correction must document movement and prior exposure; do not reshuffle known failures into a test set and call it fresh. Count repeated observations correctly and use group-aware uncertainty. Verify source and label provenance; agent-reviewed research is not lawyer-validated gold.

3. Separate lookup/integration tests from generalization. Published retrieval queries currently reuse the exact stored clause text whose case links are indexed. Keep those as wiring tests. Design defensible new-query checks without answer-bearing query-clause links in the index, while retaining legitimate reference authorities. Do not remove all authorities and make retrieval impossible. Every added semantic example or variation counts toward the total cap of 200; do not casually consume the remaining allowance. Unknown search outcomes are not negatives, and analogous cases concern different agreements.

4. Fix scoring and instrumentation. Score relevant and irrelevant returned cases, all required expected cases and explicit relationship markers. Require correct evidence status and supported source/limitation presentation. Record actual model identity, source/configuration/index hashes, trace, timing and spend for the complete request. Dedicated retrieval currently runs outside the measured context. Evaluate real POST /score and /analyze, plus embedding, type-only and keyword paths separately. Candidate B lacks fallback measurements. Verify local resource/configuration compatibility and avoid paid calls unless already authorized and budgeted. Use isolated local data for evaluation writes.

5. Finish honest evidence presentation. Stored material_differences/similarity_basis describe an existing reviewed CUAD comparison; do not present them as a legal analysis of an arbitrary submitted draft. Show the reference clause, applicable sources and limitations, distinguish draft retrieval similarity from the reviewed comparison, and preserve exact-agreement versus analogous-case distinctions. Do not derive actual litigation risk/loss from this selected corpus; existing synthetic figures remain synthetic. Preserve allegation/award/payment/unknown and overlapping-amount distinctions.

6. Define the candidate selection metric and coverage/critical-error constraints before new experiments. Use dev for changes and validation for selection. Run a small purposeful comparison with unchanged main as baseline and matching model/configuration, not a file merely tagged 'baseline' while executing candidate code. Avoid a broad parameter sweep. Retain baseline if no defensible gain exists. Freeze source/configuration before the final test, then evaluate it once. Changes after seeing final-test results invalidate that test's untouched status.

7. Verify the actual UI/API journey for retrieved precedent, supported flag, abstention, fallback and failure, including plain-language layers, source navigation, full-contract path and mobile layout. Existing audit build/tests do not establish these. Run appropriate regression checks after your fixes. Do not repeat broad checks without a reason.

Deliver a reviewable scoped branch, reproducible <=200-example manifest/splits, honest baseline-versus-candidate per-example results with group-aware limits, final source/configuration hashes, meaningful regression tests, actual entry-point/browser evidence and a concise report of what improved versus what remains unproven. Update task-state.md at milestones so another quota interruption loses no progress.

No merge, deployment, production data changes, new separately billed training or automatic runtime provider replacement. Do not launch Replit. Do not ask for permission for ordinary reversible local work already authorized; proceed until the reviewable result and evidence are complete or a concrete external dependency blocks further work.
