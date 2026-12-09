# Review, fix and merge PRs 3 and 4

Objective: Review both open Quantify PRs, repair findings, verify combined behavior, merge both into main.
Constraints: Isolated worktree only; owner checkout and other sessions preserved. Preserve matching rules, source provenance, reviewer write gate and Vercel production build guard. No hosted migration, paid inference or manual deployment.
Verified: PR4 reviewed against e216b2c. Fixed stale single results, missing single-run fallback banner, lazy-load trace metadata and exception disclosure in public responses. Browser smoke passes real local API score/contract journey, failed-rerun regression and 390px layout. Build, lint and three TypeScript check scripts pass. Final Python run pending.
Evidence: docs/evidence/2026-12-03-prs-3-4-review/REVIEW.md, browser.json and screenshots. Full logs under common .git/pr4-*.
Remaining: finish PR4 tests/push/merge, reconcile PR3 with updated main, review import/graph boundaries, tests/package/browser validation, push and merge PR3, verify remote main contains both.
Next: read PR4 test result and commit scoped repairs.
