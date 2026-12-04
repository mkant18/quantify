# Review packet: plain layer and run trace (2026-12-03)

Branch `plain-layer-run-trace`, base `e216b2c` (origin/main). **17 pass, 2 partial, 1 not run, 0 fail** (20 claim rows). The partials: plain text runs to three sentences on some
paths (the request said one or two), and only the "Moderate" confidence level was seen in a browser.

Not applied and not done: migration 0009 on hosted Supabase, any production deploy, the paid live check. Everything
below ran on a local, keyless stack (no paid model call, local Docker Postgres only).

## 1. Request

> make Quantify's process and outputs readable for a layperson, while keeping a detailed, structured trace of every run
> that tests and reviewers can use.

Requirements derived from the request and the approved design:

- R1 Default view: per clause, what was found, how sure and why, in one or two plain sentences, with no model names or
  statistics jargon.
- R2 Confidence in words, backed by real numbers where they exist.
- R3 Errors and progress say what happened and what to do next.
- R4 Simulated outcomes stay unmistakable; no caveat softened into something that reads as real evidence.
- R5 Detail layer one click away and in the API: everything shown today, unchanged in meaning.
- R6 One trace per run keyed by the spend `run_id`: per clause each decision step in order, timings, model and deployment
  ids, fallback path.
- R7 Plain text generated from the trace by one pure function; no extra paid model call.
- R8 Stored trace holds hashes, lengths and offsets, never clause text; no secrets, keys, tokens or connection strings in
  a trace or a log.
- R9 Trace returned in every successful response and stored in `run_trace` (migration 0009, 30-day retention).
- R10 Browser-made contract id sent with part and parts, so a long contract's runs can be found together.
- R11 No threshold, number or flagging outcome changes; existing strings byte-identical.
- R12 Existing 210 tests pass unchanged in meaning, no skips; chunk checks and build pass.
- R13 No new dependency, service or account.
- R14 Guide `docs/setup/run-trace.md` (query by run id and contract id; fingerprint risk), decisions row 46,
  spend-tracking cross-reference.
- R15 Reading test by a reader with no project context: 3 of 3.
- R16 Canadian English.
- R17 Works on the hosted stack (Vercel + Supabase).

## 2. Claims

| ID | Claim (observable) | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | A flagged clause shows a headline, a confidence chip and a short plain explanation; the detail is collapsed | `api/tests/test_plain.py::test_clause_exact` (exact text per case), `verify-plain.mjs` scenario A (collapsed) | 01, 04 | partial: the text is two or three sentences depending on the path, plus the notice; the request said one or two. No test counts sentences |
| R1 | A clause that is not flagged says so and why | `test_plain.py` (abstain cases) | 02 | pass |
| R1 | No model name or statistics term appears in any plain output | `test_plain.py::test_no_banned_words_and_no_percent_when_unmeasured` | 01, 02, 04 | pass |
| R2 | Confidence is one of Very low, Low, Moderate, Fairly high, High, with the held-out accuracy as a percentage when the cross-check supplies it | `test_plain.py` | 01 (Moderate only) | partial: only "Moderate" was seen in a browser; the other levels and the percentage wording are covered by unit tests only |
| R3 | A long contract shows "Checking your contract: N of M sections done…" | `check-plain.ts` | 05 | pass |
| R3 | When part 3 of 4 fails, the page says which part, that nothing partial is shown, what to do, and gives a reference | `check-plain.ts`, `api/tests/test_trace_api.py` (503 body) | 06 | pass |
| R4 | A flagged clause's plain view carries the "made up … Do not rely on them" notice; it is shown unless the trace says the figures are not simulated | `test_plain.py` (notice and fail-closed cases) | 01, 04 | pass |
| R4 | Simulated figures appear only inside the detail layer, still labelled "Synthetic outcomes" | `verify-plain.mjs` scenario A (with the detail closed, the visible region has no dollar figure, rate wording or "SYNTHETIC") and C | 01, 03 | pass |
| R5 | Opening the detail shows today's card plus "How we got here" steps and the run reference | `verify-plain.mjs` scenario C (old heading, badge, Synthetic block, one item per step, reference); that the old markup is otherwise unchanged rests on the diff, not on an assertion | 03 | pass |
| R6 | Each path records its steps in order with reasons: embedding, unusual wording, type only, key words, every abstain reason, cross-check incomplete, spend cap, 402, model outage | `api/tests/test_trace_paths.py` (all) | 03 (steps list) | pass |
| R7 | `render` is pure and total: same trace, same text; malformed traces do not raise; a render failure cannot turn a 200 or 503 into a 500 | `test_plain.py`, `test_trace_api.py` | n/a | pass |
| R8 | A stored row contains none of the clause text, headings, key terms or exception text | `test_trace_api.py` (canary tests), `pipeline/tests/test_trace.py`; `verify-plain.mjs` scenario G (16 text prefixes against 6 stored rows) | n/a | pass |
| R9 | One row per run is written; concurrent requests on the shared connection lose none; a failed write never fails the request | `pipeline/tests/test_trace.py` (thread test, write-failure test), `test_trace_api.py`; scenario G | n/a | pass (local Postgres). Scenario G: all 12 run ids the browser saw have a row. An earlier run, before commit 434979b, lost rows; that was the bug the thread test now pins |
| R10 | Rows for one contract are found by contract id with their part numbers | `test_trace_api.py`; scenario G `query_by_contract_id` returns parts 1 to 4 of the failed contract, part 3 `model_unavailable` | n/a | pass |
| R11 | Flagging, thresholds and existing strings are unchanged | the 210 pre-existing tests, unmodified, all pass; diff audit below | n/a | pass |
| R12 | 334 passed, 0 skipped (210 before); chunk checks, plain check, build and lint pass | commands in section 7 | n/a | pass |
| R13 | No dependency, lockfile or config file changed | `git diff --stat e216b2c` | n/a | pass |
| R14 | Guide, decisions row 46 and cross-reference exist; all five queries in the guide were run by hand against local Postgres and returned the expected rows | scenario G (two of the five; the other three were run by hand and their output is not saved) | n/a | pass |
| R15 | A reader with no context answered 3 of 3 correctly | section 8 | n/a | pass |
| R17 | Hosted Supabase write and RLS; production behaviour; embedding and paid cross-check paths in a browser | n/a | n/a | not run (each needs Michael's yes) |

R16 was checked by reading the strings; there is no automated check.

## 3. Screenshots

All from `web/scripts/verify-plain.mjs` against the local build; each is taken after its assertions pass. Captions written
from the images.

| File | What the image shows | Asserted first |
|---|---|---|
| `01-plain-single-flagged.png` | One clause checked: a headline naming the clause type, a "Confidence: Moderate" chip, three plain sentences, the made-up-figures notice, and a closed "Show the detail and how we got here" | headline, chip, text and notice equal the API's `plain`; notice visible and contains "made up"; detail closed; the old heading and the Synthetic block are hidden; the visible result region has no banned word, no "SYNTHETIC", no dollar figure or rate wording; no % without a measured accuracy |
| `02-plain-single-not-flagged.png` | The cafeteria sentence: "Nothing flagged", one sentence saying it reads as a volume restriction clause with no close example to compare, no chip, no notice, detail closed | response says not matched; headline, text, chip and notice equal the API's `plain` (no chip, no notice); detail closed |
| `03-detail-single-open.png` | The same flagged clause with the detail open: today's card including the Synthetic outcomes label and figures, then "How we got here" steps and the run reference with a clause fingerprint | detail open; "Flag:" heading, badge and Synthetic block visible with "fitted to simulated disputes"; one list item per trace step (at least 3); run reference and 12-character fingerprint equal the response |
| `04-plain-contract.png` | A full contract: the "Running with fewer checks" banner, the summary sentence, and one plain card per clause (Exclusivity, Change of control, Cap on liability, Nothing flagged) | request carried a UUID contract id with part 1 of 1; summary sentence equals the response counts; each card's headline and text equal that clause's `plain`; notice visible on every flagged card; no detail open; banner equals `plain_run` |
| `05-progress-long-contract.png` | A 46,128-character contract mid-run: "Checking your contract: 0 of 4 sections done. Long contracts take about a minute." | the progress line matches the pattern, with at least 4 sections |
| `06-failed-part-3.png` | Part 3 of 4 failed (real 503 from a local API with an unreachable embedding URL): what happened, that no partial results are shown, what to do next, and a reference | the 503 came from the API; the alert contains the headline, "Part 3 of 4 could not be checked, so we stopped.", the API's plain text and next step, and the 503's reference; no result cards, summary or banner on the page |

Outside the images: scenario G (stored rows) and Z (no page errors) are in `scenario-results.json`. The API logs for
the run had no "trace write failed" line.

## 4. Fails before, passes after

New tests copied onto base `e216b2c` (temporary worktree):

```
ImportError: cannot import name 'trace' from 'pipeline'
!!!!!!!!!!!!!!!!!!! Interrupted: 4 errors during collection !!!!!!!!!!!!!!!!!!!
4 errors in 0.63s
```

They fail at import because the feature does not exist on base; that is a weaker proof than an assertion failure. One
test has true red-green proof: the thread test in `pipeline/tests/test_trace.py` failed on the first write
implementation (`OutOfOrderTransactionNesting`, rows lost) and passes after commit 434979b.

On the branch:

```
334 passed in 45.53s          (base: 210 passed; no skip lines in either run)
chunk self-check ok
chunk edge self-check ok
plain self-check ok
✓ built in 98ms               (npm run build)
oxlint: no output, exit 0
verify-plain.mjs: ok: 8 scenarios passed
```

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none. No pre-existing test file is changed (`git diff --stat e216b2c -- api/tests pipeline/tests` lists only the four new files) |
| skip, only, xfail, ts-ignore, lint disables, `any` | `pipeline/tests/test_trace.py` has one `pytest.skip("no Postgres…")` in a fixture, the same pattern as the existing `test_core.db` fixture; it did not fire (0 skipped). `# noqa: F401/F811` on fixture imports in the new test files, as the existing tests do. No `ts-ignore`, no `any` |
| Fixtures or expected values edited to match new output | none in existing tests. `web/scripts/verify-specialist-models.mjs` and `verify-lawfirm-demo.mjs` each gained one line that opens the detail before clicking a button that now sits inside it; no assertion changed |
| Behaviour stubbed where the real thing could run | Path tests stub the type model, embedder and paid clients (no keys, no spend allowed). The browser run used the real local API and Postgres; the 503 in scenario F came from a real API pointed at an unreachable embedding URL, routed for part 3 only |
| Error swallowing or silent fallbacks | `pipeline/trace.py::write` and `log_trace` swallow a failed trace write and log the run id and exception class (by design: tracing must not fail a request). `api/main.py::_render` returns no plain text if the renderer raises, instead of a 500. The plain notice fails closed twice over: the trace marks a flag's figures as simulated unless its model run is named and is not a SYNTHETIC one, and the renderer shows the notice unless the trace says they are not simulated |
| Flags, env or config diverging from production | none changed. The local run had no provider keys, so it took the type-only path |
| Files the request did not need | the two one-line verify script edits above (kept so those scripts still work with the collapsed detail) |
| Requirements not implemented | none known. Deviations are in section 6 |

Also checked in the diff: no threshold or constant value changed in `api/repo.py` (two literals were named:
`_MIN_WORDS = 6`, `_JEV_WAIT_S = 12`, same values); verification dicts gained an additive `reason` key; every string literal on a removed line of
`api/repo.py` and `api/main.py` (58, checked by script) is still present byte-identical in the new files, except the `_metered` docstring, so existing
`message`, `summary`, `explanation` and `detail` strings are unchanged.

## Independent review

A read-only reviewer checked this packet against the code. It found one real defect: the built-in sample flag (used
when no estimates file or database is present) has no model run name, so its invented figures were not marked as
simulated and the made-up notice was dropped. Fixed: `pipeline/trace.py::outcome` now fails closed, with a test in
`api/tests/test_trace_api.py::test_memory_repo_trace_and_plain` that failed before the fix and passes after. It also
found overstated rows (sentence count, two citations, three guide statements); those are corrected above and in
`docs/setup/run-trace.md`. It found no path that puts clause text, headings, key terms or exception text into a
trace or a new log line.

## 6. Not verified, and deviations

Not verified:

- Hosted Supabase: migration 0009 is not applied there; the write, the prune and RLS were exercised on local Postgres only.
- Production: nothing deployed. Until 0009 is applied, a deployed build would log one failed trace write per request and
  store nothing (responses still carry the trace).
- The wording-comparison (embedding) path, the paid cross-check, and the "High", "Fairly high", "Low" and "Very low" levels in a
  real browser. Unit tests only.
- The Word add-in (receives the new fields; shows nothing new).
- An unexpected error (HTTP 500): the stored trace for that path has a unit test only, and the response carries no trace.
  A 503 carries `run_id` and `plain` but not the trace.
- The literal word "SYNTHETIC" appears only in the detail layer; the default view says "made up" and "simulated". The
  reading-test reader understood the notice but listed "simulated" among terms not explained.
- The browser screenshots were taken at a15095d. The later fix to the simulated-figures flag (below) changes only flags
  with no named model run, which none of the screenshot paths use; the browser run was not repeated after it.
- Verify scripts that need keys or a review token or that change review rows (`verify-change-of-control`,
  `verify-specialist-models`, `verify-lawfirm-demo`, `verify-demo-stack`, `verify-pr1`, `verify-live`). `verify-graph`
  passed locally.
- `/specialists` trace on Postgres in a browser.

Deviations from the approved design:

- The plain headline is a paragraph with `role="heading"`, not an `<h3>`, so existing scripts that count headings still pass.
- `plain` is on every `/analyze` clause item, not only on flags.
- Extra step names beyond the design's list: `gate_estimate`, `family_pick`, `keyword_match`.
- The `no_type_model` fallback reason is never emitted; the key-words path reports its own reason with path `keyword`.
- One abstain reason (`no_family_of_type_at_floor`) covers two causes.
- The failed-part wording is produced in the browser (`web/src/clientPlain.ts`), since only the browser knows which part failed.
- The "Association, not causation…" caveat now sits inside the detail layer; the plain notice says the figures are made up
  and not to be relied on.
- The failure block (`role="alert"`) sits inside a `role="status"` region; a screen reader may announce it twice.
- Process: the writing-plans skill was not used (the plan was written directly); some units were not test-first.
- Migrations 0008 and 0009 were applied to the local Docker Postgres that another worktree shares (additive, local only).

Seen and left alone (pre-existing): on the keyless type-only path "1. Term" is flagged as Exclusivity; the key-terms card
and stat tiles in the contract view still use internal words ("Extracted by ScaleDown", "abstained"); two older log lines
print exception text.

## 7. How to re-run

```
# from the worktree root
HF_HUB_OFFLINE=1 M:/Coding_Projects/quantify/.venv/Scripts/python.exe -m pytest -q -rs api/tests pipeline/tests
# from web/
node scripts/check-chunk.ts && node scripts/check-chunk-edges.ts && node scripts/check-plain.ts && npm run build
# browser evidence: with every provider key and Vercel variable unset, and DATABASE_URL on local Postgres with 0009 applied
#   healthy API:  python -m uvicorn api.main:app --port 8011
#   broken API:   EMBED_API_URL=http://127.0.0.1:9/embed python -m uvicorn api.main:app --port 8013
#   web:          VITE_API_URL=http://127.0.0.1:8011 npx vite --port 5193 --strictPort
APP_URL=http://localhost:5193 BROKEN_API=http://127.0.0.1:8013 node scripts/verify-plain.mjs ../docs/evidence/2026-12-03-plain-layer
```

## 8. Reading test

A reader with no project context was given three screens of plain text and asked what was found, how sure, and what to do.
3 of 3 correct:

1. Flagged clause: it looks like a change of control clause; confidence is moderate because the second check did not finish
   and the wording could not be compared; the figures cannot be relied on because they are made up.
2. Not flagged: it reads as a volume restriction clause with no close example to compare; the message does not say the
   clause is safe.
3. Failed long contract: the check stopped because part 3 of 4 could not be checked; no results are shown because a partly
   checked contract could be mistaken for a full one; try again in a few minutes and quote the reference.

Terms the reader said were not explained: "change of control clause", "volume restriction clause", "close example" / "the
example shown", "simulated", "one of our models", "Part 3 of 4", "second check" / "one check only".
