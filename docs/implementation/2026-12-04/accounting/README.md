# Physical-attempt accounting evidence

The live API routes /score, /analyze and /specialists ran through FastAPI's TestClient with fake provider responses and real commits to disposable PostgreSQL 16. Actual provider sends and paid spend were zero. Inputs were structural placeholders. This qualifies local transaction, dispatch and response behavior. It leaves hosted thread lifetime, provider billing rules and invoice reconciliation unqualified.

A confirmed commit precedes each paid send. Settlement compares and updates one attempt key, including after the response closes. The API and stored trace use the same snapshot, and the operator views pick up late cost independently. The UTC-month comparison refreshes known spend at each admission. Concurrent admitted work and observed unknown usage can still produce charges beyond known spend.

A durably settled unknown receipt means the attempt is recorded and its price or outcome is unresolved. It can contribute known partial spend and coexist with a permitted retry. A failed or unconfirmed write latches the affected run. Later runs on the process verify or replay an uncertain settlement before a fresh read. A stale pending row requires reconciliation. Zero cap prevents the provider HTTP helper from sending even outside the API.

## Test receipts

- [Initial shared integration run](01-existing-before-structural.log). 119 passed and 10 failed before the accounting and retrieval test changes were complete. The wait test and the moved or additive retrieval trace expectations were addressed in later edits.
- [Ledger and trace structural run](02-ledger-structural.log). 55 passed and one old trace unit assertion called the removed aggregate helper. The updated assertion checks the empty public provider summary.
- [Ledger, trace and real API entry points](03-ledger-and-api.log). 68 passed before the final backoff test and malformed receipt validation changes.
- [Final focused run](04-final-focused.log). 195 passed of 198. All accounting, new API lifecycle and retry tests passed. The three failures were exact legacy plain-render shapes that omitted the newly added retrieval_status field. Those assertions belong to the separate presentation work.
- [Late settlement transaction receipt](05-late-score-reconciliation.json). A separate database connection saw the pending row before the fake provider replied. The delivered response and persisted trace stayed pending at zero known cost after the operator rollup reached USD 0.042. Replaying settlement left one receipt. The two spend tables use RLS, and the five reporting views use security_invoker.

Fault cases include retries after 429 or 503, exhausted retries, interrupted backoff, timeouts and lost replies, unusable response and usage, valid zero, malformed semantic output, structured-output repair, admission refusal and acknowledgement loss, settlement acknowledgement loss and duplicate replay, a stale pending row from a killed process, UTC-month rollover, concurrent runs, queued cancellation, early analysis failure, 402 handling, request-scoped embedding reuse and an additional batch. The sanitized 503 carries its spend snapshot and retrieval availability. The generic 500 preserves the plain body and returns an X-Run-Id for operator correlation.

The final integrated suite at application df7fd00 passed all 556 tests; the earlier focused failures above remain preserved as historical receipts. policy-rollback-retention.json additionally records real scratch-PostgreSQL schema, legacy/attempt receipt and reporting-total retention across fresh qwen_joint and frozen PgRepo construction. Its USD 0.000966 is simulated fixture cost. The earlier bootstrap import failure is retained in rollback-bootstrap-failure.md.

## Reproduce

Use a disposable PostgreSQL 16 instance bound to loopback and set QUANTIFY_TEST_ACCOUNTING_DSN and DATABASE_URL to that instance. The ledger suite creates and drops uniquely named scratch schemas. For wider application tests, use the same disposable server because the existing repository fixtures read DATABASE_URL. The accounting evidence instance used Docker container quantify-accounting-20261204-sol on 127.0.0.1 port 55634, with automatic container removal on stop and no attached volume.

Run from the isolated worktree with the installed project Python.

    $quantifyPython = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
    & $quantifyPython -B -m pytest -v pipeline/tests/test_spend.py pipeline/tests/test_trace.py pipeline/tests/test_systemone.py pipeline/tests/test_extract_local.py api/tests/test_spend_api.py api/tests/test_features.py api/tests/test_trace_api.py api/tests/test_trace_paths.py

For a raw reconciliation trace, choose an unused output path. The replay refuses to overwrite an existing artifact.

    Get-Content -Raw -LiteralPath 'docs/implementation/2026-12-04/accounting/replay-late-score.py' |
      & $quantifyPython -B - 'docs/implementation/2026-12-04/accounting/replay-late-score-new.json'

The disposable container remains running for inspection of the retained rollback schema policy_retention_cfbe1db68c504ea7bc51486d38aee643. When that scratch database is no longer needed, docker stop quantify-accounting-20261204-sol removes it because it was created with --rm and no volume; committed evidence receipts remain. The migration is additive. Retain application attempts and reporting views on policy rollback, and disable paid dispatch while running an old reader that only sees legacy receipts.
