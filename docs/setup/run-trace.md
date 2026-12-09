# Run trace

Every `/score`, `/analyze` and `/specialists` request records how each clause was decided: which steps ran, in what order,
how long they took, which models answered and which fallback was taken. The record is keyed by the same `run_id` as spend
(`spend-tracking.md`). It is returned in every successful response as `trace` (a 503 carries only `run_id` and `plain`; look the run up by that
id) and stored as one row in `run_trace`
(migration `0009_run_trace.sql`). The plain sentences the web app shows by default are produced from this record by one pure
function, `api/plain.py::render`; no model is called to write them.

## What is in a trace (schema 1)

Built in `pipeline/trace.py` (`Trace.finish`). Design: `docs/superpowers/specs/2026-12-03-plain-layer-run-trace-design.md`.

| Field | Meaning |
|---|---|
| `run_id`, `route`, `ms_total` | The run, its endpoint and its total time |
| `outcome` | `ok`, `model_unavailable` or `error` |
| `error` | Stage, exception class, cause class and HTTP status only, never the message |
| `contract` | `{id, part, parts}`: the browser makes one id per contract and sends it with every part |
| `input` | `{chars, sha256}` of the text sent |
| `models`, `thresholds` | Model and deployment ids and the thresholds in force |
| `path`, `fallback_reason` | Which matching path ran (`embedding`, `type_only`, `keyword`, `memory_keyword`) and why a weaker one was used (`spend_cap`, `credit_out_402`, `no_embedder`, `no_estimates`) |
| `run_steps` | Steps for the whole run (`segment`, `embed_batch`, `key_terms`) with timings |
| `clauses[]` | Per clause: `position`, `start`, `end`, `chars`, `words`, `sha256`, ordered `steps`, and `outcome` (`flagged`, `method`, `clause_type`, `pattern_id`, `unusual_wording`, `synthetic_outcomes`, `abstain_reason`) |

A stored trace holds hashes, lengths, offsets, labels and numbers. It does **not** hold clause text, headings, key terms,
exception messages, secrets, keys, tokens or connection strings. Tests: `api/tests/test_trace_api.py`,
`pipeline/tests/test_trace.py`.

## How to query (read-only)

Use the Supabase MCP `execute_sql` on the project named in `spend-tracking.md`. Never write to this table by hand.

```sql
-- One run, by the reference shown in the app ("Run reference: ...") or by the run_id in an API response or a 503 body
SELECT run_id, at, route, outcome, clauses, flagged, part, parts, ms_total, deployment
FROM run_trace WHERE run_id = '00000000-0000-0000-0000-000000000000';

-- The full decision record for that run
SELECT jsonb_pretty(trace) FROM run_trace WHERE run_id = '00000000-0000-0000-0000-000000000000';

-- Every part of one contract, in order (a long contract is several /analyze runs sharing a contract id)
SELECT part, parts, run_id, outcome, clauses, flagged, ms_total
FROM run_trace WHERE contract_id = '00000000-0000-0000-0000-000000000000' ORDER BY part;

-- The steps for one clause of a run (position is 0-based within the part)
SELECT c -> 'steps' AS steps, c -> 'outcome' AS outcome
FROM run_trace, jsonb_array_elements(trace -> 'clauses') c
WHERE run_id = '00000000-0000-0000-0000-000000000000' AND (c ->> 'position')::int = 0;

-- Recent failures
SELECT at, run_id, route, outcome, trace -> 'error' AS error FROM run_trace
WHERE outcome <> 'ok' AND at > now() - interval '7 days' ORDER BY at DESC;
```

To get the same sentences the app showed, pass the stored `trace` to `api.plain.render`.

## Retention and access

- Rows older than **30 days** are deleted by the API itself when it writes a new row, at most once an hour per
  server instance (a fresh serverless instance prunes on its first write). There is no
  cron job.
- Row level security is on with no policies: the anon and authenticated roles read nothing. Only the API's database role
  and the service role can read or write. Checked on hosted Supabase on 2026-12-04: with a row present, the anon role reads none.
- A failed write is logged (run id and exception class only) and never fails the request. On a database without
  migration 0009 every request logs one such line and stores nothing; the response still carries `trace`. Hosted
  Supabase has had 0009 since 2026-12-04.
- A trace is about 0.6 KB of JSON per clause, about 0.15 KB once Postgres compresses it (measured locally over 824
  clauses). At demo volumes with 30-day retention this is small against the Supabase Free
  500 MB limit, but check `pg_total_relation_size('run_trace')` if traffic grows.

## Risk: fingerprints of guessable text

The `sha256` values are plain, unsalted SHA-256 of the input text and of each clause. A hash cannot be reversed, but anyone
who can read `run_trace` and who **guesses** the exact text (standard boilerplate, a known template clause) can hash the
guess and confirm that it was submitted, and when. Treat read access to `run_trace` as access to "which known clauses were
checked". This was accepted (decision 46) because the fingerprints let a reviewer match a trace to a clause without the
table holding any contract text. If that changes, switch to an HMAC with a server-side key; old and new fingerprints will
not match.

## Not covered

- The trace also travels in every API response, so a client or proxy that logs response bodies keeps it for as long as
  that log lives. It still holds no text.
- Calls that finish after the run is written (a Jev call past its 12 s wait) are not in the trace.
- The Word add-in does not show the plain layer or the steps yet; it receives them in the response.
