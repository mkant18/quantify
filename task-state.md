# Review, fix and merge PRs 3 and 4

Objective: Review both open Quantify PRs, repair findings, verify combined behavior, merge both into main.
Constraints: Isolated worktree only; owner checkout/other sessions preserved. Matching rules, provenance, reviewer write gate and Vercel production guard retained. No hosted migrations, paid inference or manual deployment.
Completed: PR4 repaired, checked and merged at 94ded0ce361c992465eac33dd24f26370d1d0512. Repairs clear stale results, show single fallback banner, refresh lazy trace metadata and remove public exception text. Concurrent test/evidence additions preserved.
Verified combined: 400 Python tests pass across full run (399 pass, one host-temp setup error) and project-local retry (1 pass), zero skips. Build/lint and three TypeScript checks pass. 143 package hashes/510 identities pass. API: 732 nodes, 1179 edges, 14 exact links, 20 comparison triples/17 judicial-text hashes match. Real graph, analogy, keyboard and mobile browser checks pass with no page errors.
PR3 fixes: reconcile attributes with main, additive RLS migration 0010 for all three evidence tables, real non-owner-role regression. Migration not applied to hosted/shared local tables. Actual browser graph API connection read-only.
Evidence: docs/evidence/2026-12-03-prs-3-4-review/REVIEW.md, logs, JSON and screenshots. Source checkout: .worktrees/review-prs-3-4, branch codex/review-pr3.
Remaining: push reviewed PR3, wait preview check, merge with expected head SHA, confirm both PRs merged and final remote tree equals checked source.
Next: stage scoped PR3 fixes/evidence, verify staged package hashes, commit and push.
