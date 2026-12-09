# Review and integration of PRs 3 and 4

## PR 4

Reviewed the API metering and trace instrumentation, plain renderer, persistence migration, frontend response handling, chunk merge and layered result presentation against main e216b2c. Fixed:

- A single-clause rerun retained the previous result while pending and after failure. Clear it at request start; show the run-level degraded-mode banner for single-clause results too.
- Cold-start trace headers were captured before lazy model/estimate loading. Refresh the metadata after successful analysis so the stored trace identifies the models actually loaded.
- Public 503, health and specialist error responses included exception messages that can contain provider response bodies, URLs or credentials. Return a stable 503 message and exception classes only. Preserve status codes, matching thresholds, flagging and abstention behavior.

Regression assertions cover lazy model loading and absence of exception text. `web/scripts/verify-pr-review.mjs` drives a real local in-memory API for score and contract analysis and intercepts only one deliberately failed rerun. Screenshots and browser.json record fallback messaging, trace details, removal of stale results, failure behavior and 390px layout. This is keyless verification; it does not assert paid model accuracy or production behavior.

The initial isolated test run found missing gitignored ONNX files. The existing local model bundle was linked into this checkout; no weights or keys were downloaded. Final check results follow after execution.

## PR 3

Reconciled with merged PR 4/main 94ded0c. The only textual merge conflict was .gitattributes: retained both byte-preserving research paths and LF shell scripts. Inspected both importers, migrations, graph enrichment, frontend navigation and source/amount presentation; retained distinct actual-agreement, analogy and wording-proposal relationships.

Fixed missing database client isolation with additive migration 0010_litigation_evidence_rls.sql, enabling RLS without client policies on all three research/evidence tables. A real PostgreSQL regression grants a non-owner client table privileges and proves it cannot see or delete retained research; the role and grants roll back with the scratch test transaction. Migration is committed, not applied to hosted or shared local evidence tables.

Combined validation: 399 Python tests passed, zero skips, with one additional test blocked during setup by Windows permissions on the host's shared pytest temp directory. That exact test passed with --basetemp under the project's common .git directory. All 400 collected tests therefore passed across these two runs. Full logs preserve the initial setup error and successful retry. Build, lint and three TypeScript checks passed.

Retained package verification passes all 143 payload hashes and all 510 contract identities. Actual API/database consistency passes 732 unique nodes, 1,179 resolving edges, 14 agreement links, all 20 reviewed clause-comparison triples and 17 judicial-text hashes. The API connection used for the browser graph is explicitly read-only. Existing outcome, attribution, estimate and dispute-contract counts are recorded in pr3-api.json.

The actual local graph passes the existing eight-screenshot navigation/keyboard/zoom/mobile regression and contract-to-litigation/source/judicial-language/payment journey. A further browser check opens the published SIGA analogy, its exact clause comparison and material differences; distinguishes overlapping reported USD217m payment from approximately USD195m judgment, and checks 390px layout. Zero browser page errors. These checks establish retained evidence consistency and software behavior, not legal correctness or exhaustive discovery.

## Deployment boundary

Main's existing Vercel Git production deployment guard is preserved. This request merges source; no hosted migration, paid inference or manual production deployment is performed.

PR 4 final verification: 381 Python tests passed, zero skipped; production build and lint passed; check-plain.ts, check-chunk.ts and check-chunk-edges.ts passed; real-browser regression journey passed with zero page errors. No paid calls.

Concurrent PR4 head 8b78809 added one ASGI regression and evidence updates only. Integrated without dropping either side. All 16 trace API tests passed on the combined head; prior full suite covered the unchanged application code.
