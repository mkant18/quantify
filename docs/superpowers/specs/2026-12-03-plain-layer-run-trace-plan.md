# Plain layer and run trace: implementation plan (2026-12-03)

Design: `2026-12-03-plain-layer-run-trace-design.md` (same folder). One writer per file. Each unit is reviewed against its
acceptance criteria before the next starts. Tests first where a unit adds logic.

## Baseline (orchestrator's run, branch at e216b2c)

- `pytest -q -rs api/tests pipeline/tests`: 210 passed, 0 skipped (database host localhost)
- `node web/scripts/check-chunk.ts`: `chunk self-check ok`
- `node web/scripts/check-chunk-edges.ts`: `chunk edge self-check ok`
- `npm run build` in `web/`: built
- Playwright `toContainText` matches text inside a closed `<details>` (probe run in `web/`): existing `verify-*.mjs`
  assertions survive a collapsed detail layer.

## Invariants (checked in every review)

1. No threshold, number or flagging outcome changes.
2. Existing `message`, `summary`, `explanation`, `detail` strings byte-identical.
3. The 210 existing tests pass unchanged in meaning, no skips.
4. No clause text, heading, key terms, exception text, secret, key, token or connection string in a stored trace or a log.
5. No new dependency. No extra paid model call.

## Units

| Unit | Files (owner) | Depends on | Acceptance |
|---|---|---|---|
| U1 Recorder and storage | `pipeline/trace.py` (new), `pipeline/spend.py` (hook only), `pipeline/db/migrations/0009_run_trace.sql` (new), `pipeline/tests/test_trace.py` (new) | none | Steps recorded from `spend.carry` worker threads land on the caller's run under the right clause; every call is a no-op outside a run; `finish()` returns the schema-1 object; `write()` inserts one row, prunes rows older than 30 days at most once an hour, logs and swallows a failure; migration applies through `migrate()` |
| U3 Plain function | `api/plain.py` (new), `api/tests/test_plain.py` (new) | schema only | Pure `render(trace)`; a table test asserts one exact text per case in the design; no banned word in any output; missing steps do not crash |
| U2 Instrument paths | `api/repo.py`, `api/tests/test_trace_paths.py` (new) | U1 | Each branch records its step and reason; match functions return exactly what they did; path tests cover embedding match, unusual wording, type-only, keyword last resort, every abstain reason, cross-check incomplete, over spend cap, 402, model outage |
| U4 API wiring | `api/main.py`, `api/tests/test_trace_api.py` (new) | U1, U2, U3 | `plain`, `plain_run`, `trace` in responses; 503 keeps `detail` and adds `run_id` and `plain`; `contract_id`, `part`, `parts` accepted and stored; a row is written per run; failed write does not fail the request; no clause text, heading, key term, exception text or secret in the stored row |
| U5 Web data | `web/src/api.ts`, `web/src/chunk.ts`, `web/src/clientPlain.ts` (new), `web/scripts/check-plain.ts` (new), `web/scripts/check-chunk-edges.ts` (only if a signature changes) | U4 | Error body read and kept on the thrown error with its status; contract id, part and parts sent; failed part index known; client messages checked under Node |
| U6 Web view | `web/src/components/FlagCard.tsx`, `web/src/App.tsx`, `web/src/index.css` | U5 | Default view shows plain only; `<details>` holds today's markup unchanged plus steps; headline not an `<h3>`; notice not `.synthetic`; `npm run build` passes |
| U7 Docs | `docs/setup/decisions.md` (row 46), `docs/setup/run-trace.md` (new), `docs/setup/spend-tracking.md` (one cross-reference) | U4 | Guide gives working queries by `run_id` and by contract id, and states the fingerprint risk |
| U8 Verify | `web/scripts/verify-plain.mjs` (new), `docs/evidence/2026-12-03-plain-layer/` | all | Local browser run with assertion-backed screenshots of the plain view, the detail view and a failed part; reading test 3 of 3; verify-plus packet; PR opened, not merged |

## Order

U1 and U3 in parallel, then U2, U4, U5 with U6 (one worker, in that order), U7, U8.

## Waiting on Michael (not done by this plan)

Apply migration 0009 to hosted Supabase; production deploy by CLI; the single paid live check.
