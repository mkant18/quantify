# Review and integration of PRs 3 and 4

## PR 4

Reviewed the API metering and trace instrumentation, plain renderer, persistence migration, frontend response handling, chunk merge and layered result presentation against main e216b2c. Fixed:

- A single-clause rerun retained the previous result while pending and after failure. Clear it at request start; show the run-level degraded-mode banner for single-clause results too.
- Cold-start trace headers were captured before lazy model/estimate loading. Refresh the metadata after successful analysis so the stored trace identifies the models actually loaded.
- Public 503, health and specialist error responses included exception messages that can contain provider response bodies, URLs or credentials. Return a stable 503 message and exception classes only. Preserve status codes, matching thresholds, flagging and abstention behavior.

Regression assertions cover lazy model loading and absence of exception text. `web/scripts/verify-pr-review.mjs` drives a real local in-memory API for score and contract analysis and intercepts only one deliberately failed rerun. Screenshots and browser.json record fallback messaging, trace details, removal of stale results, failure behavior and 390px layout. This is keyless verification; it does not assert paid model accuracy or production behavior.

The initial isolated test run found missing gitignored ONNX files. The existing local model bundle was linked into this checkout; no weights or keys were downloaded. Final check results follow after execution.

## PR 3

Integration and final verification pending. Research corpus consistency checks establish retained evidence integrity, not legal correctness or exhaustive discovery.

## Deployment boundary

Main's existing Vercel Git production deployment guard is preserved. This request merges source; no hosted migration, paid inference or manual production deployment is performed.

PR 4 final verification: 381 Python tests passed, zero skipped; production build and lint passed; check-plain.ts, check-chunk.ts and check-chunk-edges.ts passed; real-browser regression journey passed with zero page errors. No paid calls.

Concurrent PR4 head 8b78809 added one ASGI regression and evidence updates only. Integrated without dropping either side. All 16 trace API tests passed on the combined head; prior full suite covered the unchanged application code.
