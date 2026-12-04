# Review packet: plain layer and run trace (2026-12-03)

Branch `plain-layer-run-trace`, base `e216b2c` (origin/main), code head `829e4bf`. **27 pass, 2 partial, 0 not run,
0 fail** (29 claim rows). The reading test at this head is 3 of 3 (R15, section 8); the launcher's same test at
`eafff3f` got 2 of 3, which is why the contract view changed. The partials: the "Fairly high", "Low" and "Very low" confidence levels were not seen in a
browser ("Moderate" was seen locally and "High" live); and the offline print fixes were checked by reading and
compiling (the skip message was also seen once), not by a committed test.

`829e4bf` is the last commit that touches code, tests or scripts. It adds one test only
(`api/tests/test_trace_api.py`); the last commit that changes what is deployed is `5a67543` (`web/src/App.tsx`, with
its check in `web/scripts/verify-plain.mjs`). Every commit after `829e4bf` is this packet only. Production runs the
deployed code of this head: it was redeployed from `5a67543` at 02:06 UTC (section 11, step 5), and `api/tests` is
not part of a deploy.

Release (section 11), each step done after Michael's yes on 2026-12-04 UTC: migration 0009 applied to hosted Supabase
and confirmed there; production deployed by CLI from this worktree; one paid live `/analyze` run and its stored row
read back. The PR is not merged. Sections 2 to 10 ran on a local, keyless stack (no paid model call, local Docker
Postgres only), except where rows R1, R2 and R17 cite the live run of section 11.

This packet replaces the one written at `119fe08`. Since then a second pass (sections 9 and 10) audited the earlier
work, reworded the plain texts, changed the contract view, fixed five log lines, then (wave 2b) fixed the offline
prints, then (wave 2c) stopped an unhandled API error from reaching the server's traceback with its text, then
(wave 2d) added two lines to the top of the contract view, after the launcher's stricter reading test failed on that
screen (section 8). Every check below was rerun on `5a67543` by the orchestrator, with both local APIs restarted on that head first, and
then again on the final head `829e4bf` by the launcher, with both local APIs and the web app freshly started on that
head (section 12). The images and `scenario-results.json` in this folder are from the launcher's run.

## 1. Request

> make Quantify's process and outputs readable for a layperson, while keeping a detailed, structured trace of every run
> that tests and reviewers can use.

Rules for the second pass, in the user's words:

> Presentation and logging only. Do not change what gets flagged, any threshold or any number. Existing
> message/summary/explanation/detail strings stay byte-identical. No new dependency, no new paid service, no extra
> paid model call.
>
> No clause text, heading, key terms, exception text, secret, key, token or connection string in a stored trace or a
> log line.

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
- R8 Stored trace holds hashes, lengths and offsets, never clause text; no secrets, keys, tokens, connection strings or
  exception text in a trace or a log line.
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
| R1 | A flagged clause shows a headline, a confidence chip and a plain explanation of at most two sentences; the detail is collapsed | `api/tests/test_plain.py::test_clause_exact` (exact text per case), `::test_sentence_counts`; `verify-plain.mjs` scenario A | 01, 04 | pass |
| R1 | A clause that is not flagged says so and why | `test_plain.py` (abstain cases); scenario B | 02 | pass |
| R1 | No model name or statistics term appears in any plain output | `test_plain.py::test_no_banned_words_and_no_percent_when_unmeasured`; scenario A and D word lists | 01, 02, 04 | pass |
| R1 | Every clause type the tool can name is followed by a short explanation in brackets | `test_plain.py::test_every_label_on_every_path`, `::test_label_coverage`, `::test_gloss_values_are_plain`, `::test_unknown_label_is_bare` | 01, 02, 04 | pass (that each explanation is legally accurate is not reviewed; see section 6) |
| R1 | The contract view opens with a plain summary sentence, three plain tiles and a "Names, dates and amounts" card; the older tiles and key-terms card sit in a closed "Show the detail for the whole contract" | scenario D (tile labels and numbers equal the response; old labels present but hidden; no internal word visible) | 04, 07 | pass |
| R1 | When names, dates and amounts are found they are listed in plain words, each once | scenario H (local, patched response); live check (section 11) | 08, 09 | pass: locally `key_terms` was patched into an otherwise real response; live, the real extraction listed the date and the amount once each (image 09). It listed no parties for that contract, which is the extractor's own result and not changed here |
| R2 | Confidence is one of Very low, Low, Moderate, Fairly high, High, with the held-out accuracy as a percentage when the cross-check supplies it | `test_plain.py`; live check (section 11) | 01 (Moderate), 09 (High, with "right 89% of the time") | partial: "Moderate" was seen locally and "High" with the percentage wording live; "Fairly high", "Low" and "Very low" are covered by unit tests only |
| R3 | A long contract shows "Checking your contract: N of M sections done…" | `check-plain.ts`; scenario E | 05 | pass |
| R3 | When section 3 of 4 fails, the page says which section, that no results are shown and why, what to do, and gives a reference | `check-plain.ts` (exact text, at most two sentences), `api/tests/test_trace_api.py` (503 body); scenario F | 06 | pass |
| R3 | The failure message is a single alert and is not inside the status region | scenario F (`closest('[role=status]')` is null; no alert inside a status region) | 06 | pass (not tried with a screen reader) |
| R4 | A flagged clause's plain view carries the "made up … Do not rely on them" notice; it is shown unless the trace says the figures are not simulated | `test_plain.py` (notice and fail-closed cases); scenario A, D | 01, 04 | pass |
| R4 | Under the notice a flagged card says the figures show a pattern, not a cause; a card that is not flagged has no such line | scenario A (text, visible, placed after the notice), B (absent), D (per card) | 01, 02, 04 | pass |
| R4 | Simulated figures appear only inside the detail layer, still labelled "Synthetic outcomes" | scenario A (with the detail closed, the visible region has no dollar figure, rate wording or "SYNTHETIC") and C (the Synthetic block is visible and says "fitted to simulated disputes"; the label itself is seen in image 03, not asserted) | 01, 03 | pass |
| R1, R4 | In the contract view, when a clause is flagged, two lines sit between the summary sentence and the tiles: "Each flagged clause below shows a confidence level and the reason for it." and one notice saying the dispute and loss figures for flagged clauses are made up and not to be relied on. Each flagged card keeps its own notice and pattern line. With nothing flagged neither line shows | scenario D (both lines have the exact text, each once and visible; order is summary, guide, notice, tiles; the notice equals the card notice from the response with "for this clause" swapped for "for flagged clauses"; neither is inside a card or a detail; notices in the region = flagged cards + 1; the first `p.plain-text` is still the summary sentence); scenario N (a real one-clause response with nothing flagged, nothing patched: both lines absent, no notice anywhere) | 04, 07, 08 | pass (red on the app as at `eafff3f`, section 4). Whether a reader now finds both is the launcher's third reading test (section 8) |
| R5 | Opening the detail shows today's card plus "How we got here" steps and the run reference; opening the contract detail shows today's tiles and key-terms card | scenario C (old heading, badge, Synthetic block, one item per step, reference); scenario D (old tile labels, "Key terms", the "Extracted by ScaleDown…" line). That the old markup is otherwise unchanged rests on the diff, not on an assertion | 03, 07 | pass |
| R6 | Each path records its steps in order with reasons: embedding, unusual wording, type only, key words, every abstain reason, cross-check incomplete, spend cap, 402, model outage | `api/tests/test_trace_paths.py` | 03 (steps list) | pass |
| R7 | `render` is pure and total: same trace, same text; malformed traces do not raise; a render failure cannot turn a 200 or 503 into a 500 | `test_plain.py`, `test_trace_api.py` | n/a | pass |
| R8 | A stored row contains none of the clause text, headings, key terms or exception text | `test_trace_api.py` (canary tests), `pipeline/tests/test_trace.py`; scenario G (17 text prefixes against 14 stored rows) | n/a | pass |
| R8 | Five API log lines that used to print the exception's text now print its type, and the run id on four of them (`api/repo.py:1227` runs at start-up, outside any run, and prints the type only) | `test_trace_paths.py::test_n_jev_failure_log_has_exception_type_and_run_not_text`, `::test_n_scaledown_extract_failure_log_has_exception_type_and_run_not_text`, `::test_n_postgres_unavailable_log_has_exception_type_not_text`, `pipeline/tests/test_spend.py::test_spend_failure_logs_name_the_exception_type_and_run_never_its_text` | n/a | pass (red at `119fe08`, section 4; not run against base `e216b2c`) |
| R8 | Ten offline command-line prints, the "skipped" values four of those scripts store, and one test skip message now show the exception's class name, not its text or the database URL | none. Checked by reading the 13-line diff of commit `4c87dc5` and compiling the eight files. The skip message was run once by hand: `pipeline/tests/test_core.py` with `DATABASE_URL` set to a dead local port gave `8 passed, 5 skipped`, each skip reading "no Postgres (start Docker: …): ConnectionTimeout". A grep of `api`, `pipeline` and `worker` for exception text in f-strings, `str()`/`repr()`, logging calls and tracebacks returns only the sites section 9 still lists | n/a | partial: no committed test runs these lines. The seven scripts need paid or networked backends and were not run |
| R8 | An unhandled API error (not `ModelUnavailable`, not `HTTPException`) no longer leaves the app, so the server no longer prints a traceback ending with the exception's text. One error record is logged with the class name and stack frames only. The client still gets the same plain 500 | `test_trace_api.py::test_unhandled_error_is_a_plain_500_and_logs_no_exception_text` (status, body, content type, no CORS header with an allowed origin sent, one `api.main` error record with the class and a `File "` line, canary absent from the log, stdout and stderr, stored row `error` without the canary). By hand: a real uvicorn server through the `api/index.py` entry, before and after (section 4) | n/a | pass (red on the code of `4c87dc5`, section 4). Deployed at 01:42 UTC (section 11, step 4); what the Vercel runtime itself prints was not observed (section 6) |
| R9 | One row per run is written; concurrent requests on the shared connection lose none; a failed write never fails the request | `pipeline/tests/test_trace.py` (thread test, write-failure test), `test_trace_api.py`; scenario G | n/a | pass (local Postgres). Scenario G found 14 rows for the 14 run ids the browser saw (counts in `scenario-results.json`; the script itself asserts only that rows exist and hold no clause text). A grep of both API logs by hand found no "trace write failed" line |
| R10 | Rows for one contract are found by contract id with their part numbers | `test_trace_api.py`; scenario G `query_by_contract_id` returns parts 1 to 4 of the failed contract, part 3 `model_unavailable` | n/a | pass |
| R11 | Flagging, thresholds and existing strings are unchanged | the 210 pre-existing tests all pass; hunk-by-hunk audit of `api/repo.py` (section 9); since `119fe08` the only changes to `api/repo.py` and `pipeline/` code are the five log lines and the thirteen offline print lines of `4c87dc5`; `api/main.py` gained only the wave 2c middleware (`eafff3f`), which changes logging and not the response; `5a67543` touches only `web/src/App.tsx` (two fixed lines of text in the contract view, no number) and the browser check | n/a | pass |
| R12 | 381 passed, 0 skipped at `829e4bf` (210 on base, 334 at `119fe08`, 379 at `4c87dc5`, 380 at `eafff3f` and `5a67543`); chunk checks, plain check, build and lint pass | commands in section 7 | n/a | pass |
| R13 | No dependency, lockfile or config file changed | `git diff --name-only e216b2c 5a67543` lists no package, lock, requirements or config file; the only migration is 0009 | n/a | pass |
| R14 | Guide, decisions row 46 and cross-reference exist | scenario G runs two of the guide's five queries; the other three were run by hand at `119fe08` and not repeated (the guide is unchanged since) | n/a | pass |
| R15 | A reader with no context answers 3 of 3 correctly | section 8 | n/a | pass at `5a67543`: 3 of 3 on the third test (launcher, answer key set beforehand, a free summary and four fixed questions per screen). History: first test 3 of 3 with three looser questions and the orchestrator's own grading; second test (launcher, at `eafff3f`, same method as the third) 2 of 3, the contract screen failed; wave 2d is the fix. The reader is a small model reading the page's text, not a person looking at the page |
| R17 | Hosted Supabase write and RLS; production behaviour; embedding and paid cross-check paths in a browser | section 11: destination queries on the hosted project; `/api/health`; `verify-plain-live.mjs` (one live `/analyze`) | 09 | pass (the 30-day prune has not fired on the hosted table: no row is old enough) |

R16 was checked by reading the strings; there is no automated check.

## 3. Screenshots

All from `web/scripts/verify-plain.mjs` against the local build at `829e4bf`, the launcher's run at 02:15 UTC, in one run (`ok: 10 scenarios passed`, no
rerun needed). Images 01, 02 and 05 came out byte-identical to the run at `eafff3f`; 03, 04, 06, 07 and 08 differ in
bytes (04, 07 and 08 show the two new lines above the tiles; 03 and 06 show new run references and timings); the five
were viewed again. The new scenario N (nothing flagged) takes no screenshot; the text it saw is in
`scenario-results.json` (`samples.contractNothingFlagged`). Image 09 is from the live run of section 11 and was not retaken. Each is taken after its assertions pass. Captions written from the images.

| File | What the image shows | Asserted first |
|---|---|---|
| `01-plain-single-flagged.png` | One clause checked: the headline "Change of control", a "Confidence: Moderate" chip, two sentences (the type is explained in brackets), the amber made-up-figures notice, a smaller grey line saying the figures show a pattern and not a cause, and a closed "Show the detail and how we got here" | headline, chip, text and notice equal the API's `plain`; notice visible and contains "made up"; the pattern line has the exact text, is visible and comes after the notice; detail closed; the old heading and the Synthetic block are hidden; the visible result region has no banned word, no "SYNTHETIC", no dollar figure or rate wording; no % without a measured accuracy |
| `02-plain-single-not-flagged.png` | The cafeteria sentence: "Nothing flagged", then "Nothing flagged here. It reads as a volume restriction clause (terms that add a fee or need consent once use passes a set level), and we have no similar real clause of that type on file to compare it with." No chip, no notice, no pattern line, detail closed | response says not matched; headline, text, chip and notice equal the API's `plain` (no chip, no notice); no pattern line; detail closed |
| `03-detail-single-open.png` | The same flagged clause with the detail open: today's card with its badges, the "SYNTHETIC outcomes" label over the dispute rate and loss figures, the caveats, then "How we got here" with four steps, the run reference and a clause fingerprint | detail open; "Flag:" heading, badge and Synthetic block visible with "fitted to simulated disputes"; one list item per trace step (at least 3); run reference and 12-character fingerprint equal the response |
| `04-plain-contract.png` | A four-clause contract: the "Running with fewer checks" banner, "We checked 4 clauses. 3 are flagged for a closer look and 1 is not.", then "Each flagged clause below shows a confidence level and the reason for it." and an amber notice "The dispute and loss figures for flagged clauses are made up: we invented them to show how the tool will work, and they are not based on real disputes. Do not rely on them for any decision.", then tiles "4 Clauses checked", "3 Flagged for a closer look", "1 Not flagged", a "Names, dates and amounts" card saying they could not be picked out, a closed "Show the detail for the whole contract", and one plain card per clause (Exclusivity, Change of control, Cap on liability, Nothing flagged) | request carried a UUID contract id with part 1 of 1; summary sentence, tile labels and tile numbers equal the response counts; each card's headline and text equal that clause's `plain`; the two contract-level lines have the exact text, each once and visible, between the summary sentence and the tiles and outside any card or detail; the contract-level notice equals the card notice with one phrase swapped; notice and pattern line on every flagged card (the region holds one notice per flagged card plus one), no pattern line on the other; no detail open; banner equals `plain_run`; the contract detail is closed and the old tile labels are in the page but hidden; the visible text has none of five detail-only words (segmented, abstained, ScaleDown, verbatim, extraction) |
| `05-progress-long-contract.png` | A 46,128-character contract mid-run: "Checking your contract: 0 of 4 sections done. Long contracts take about a minute." | the progress line matches the pattern, with at least 4 sections. |
| `06-failed-part-3.png` | Section 3 of 4 failed (real 503 from a local API with an unreachable embedding URL): a red block with "We could not finish checking this contract", two sentences on what happened and why nothing is shown, "Please try again in a few minutes." and a reference. No result cards | the 503 came from the API; the alert contains the headline, the section sentence, the API's plain text and next step, and the 503's reference; no result cards, tiles or banner; exactly one alert, not inside the status region |
| `07-contract-detail-open.png` | The contract from 04 with "Show the detail for the whole contract" open: tiles "Clauses segmented", "Clauses flagged", "Unflagged / abstained", and the "Key terms" card with "Key-term extraction was unavailable for this contract." and the "Extracted by ScaleDown…" line. The two contract-level lines sit above the plain tiles | detail open; the three old tile labels, the "Key terms" heading and the "Extracted by ScaleDown…" line are visible |
| `08-key-terms-patched.png` | The same contract with `key_terms` patched in the response: "Names, dates and amounts" lists Parties "Acme Corp.; Beta LLC", Dates "January 1, 2027", Amounts "$250,000", then "We only show words that appear exactly as written in your contract." The two contract-level lines sit above the tiles | each of the four values is visible exactly once; the exact-words line is visible; the visible text has no "ScaleDown" and no "verbatim"; the contract detail is closed and still holds the "Key terms" card. Only `key_terms` is patched; the rest is the real local response |

Outside the images: scenario G (stored rows), N (a contract with nothing flagged) and Z (no page errors) are in `scenario-results.json`, which also holds
the exact text a user sees (`samples.reading`). The API logs for the run had no "trace write failed" line.
`scenario-results.json` keeps the 503's `detail` string, which carries a local connection-refused message; that string
is an existing response field and is unchanged.

## 4. Fails before, passes after

Second pass. The tests at `52ac8ca` were copied onto a copy of `119fe08` (the head before the second pass). The
offline print fixes of `4c87dc5` have no test, so they have no red run:

```
api/tests/test_plain.py                         65 failed, 37 passed
  e.g. AttributeError: module 'api.plain' has no attribute '_GLOSS'
four log-line tests (-k "not_text or never_its_text")   4 failed, 48 deselected
  e.g. AssertionError: assert ('RuntimeError' in 'spend write failed (run 547b…): postgresql://u:CANARY-pw@h/db')
node scripts/check-plain.ts                     AssertionError (exit code not recorded)
```

The log-line failure shows the defect itself: on `119fe08` the log line printed a connection string. The pod lead also
reverted only the five-line patch on the branch and saw the same four tests fail, then pass with the patch back.
`verify-plain.mjs` was not run against `119fe08`.

Wave 2c. The new test was copied onto a copy of the code before the fix (`git archive` of `a32d239`, whose code equals
`4c87dc5`), then run on the branch:

```
before:  E       RuntimeError: ZEBRA-QUARTZ-7731
         api\tests\test_trace_api.py:134: RuntimeError
         FAILED api/tests/test_trace_api.py::test_unhandled_error_is_a_plain_500_and_logs_no_exception_text
         1 failed, 13 deselected in 3.91s
after:   1 passed, 13 deselected in 2.07s
```

It fails before because the exception escapes the app into the test client. By hand, not committed: a real uvicorn
server running the `api/index.py` entry with an in-memory repo whose `analyze` raises `RuntimeError` with that canary,
one `POST /api/analyze` with an allowed `Origin`. Before the fix the server log held the canary (1 line, at the end of
uvicorn's traceback); after it, 0 lines, and one "Unhandled RuntimeError" record with frames. The response was
the same both times: status 500, `content-type: text/plain; charset=utf-8`, `content-length: 21`, body
`Internal Server Error`, no CORS header.

Wave 2d. The new browser assertions were run against the app before the change (`web/src/App.tsx` as at `eafff3f`),
then on the branch:

```
before:  FAIL D full contract, plain view: Error: expect(locator).toHaveCount(expected) failed
           Locator:  getByRole('status').locator('p.contract-guide')
           Expected: 1
           Received: 0
         PASS N full contract, nothing flagged
         FAILED 1 of 10 scenarios          (exit 1)
after:   ok: 10 scenarios passed            (exit 0)
```

Scenario D stops at its first failed assertion, so the red run shows the missing guide line only; the notice
assertions come after it and were first reached in the green run. Scenario N passes before and after: it guards
against the lines showing when nothing is flagged and proves nothing about the change by itself.

First pass (unchanged from the earlier packet). New tests copied onto base `e216b2c`:

```
ImportError: cannot import name 'trace' from 'pipeline'
4 errors in 0.63s
```

They fail at import because the feature does not exist on base; that is a weaker proof than an assertion failure. The
thread test in `pipeline/tests/test_trace.py` has true red-green proof (it failed on the first write implementation and
passes after commit 434979b).

On the branch at `829e4bf` (the launcher's run, section 12; the orchestrator's run at `5a67543` gave 380 passed and the
same other lines):

```
381 passed in 49.01s          (base e216b2c: 210 passed; 119fe08: 334 passed; 4c87dc5: 379 passed; eafff3f and 5a67543: 380 passed; no skip lines in any run)
chunk self-check ok
chunk edge self-check ok
plain self-check ok
✓ built in 105ms              (npm run build; the CSS asset is the same file as at eafff3f, the JS asset hash is new)
oxlint: no output, exit 0
verify-plain.mjs: ok: 10 scenarios passed
```

## 5. Diff audit

`git diff --shortstat e216b2c 5a67543`: 49 files, 4961 insertions, 126 deletions (this includes the evidence folder).
Second pass alone, leaving out `docs/evidence` (`119fe08..5a67543`): 24 files, 677 insertions, 141 deletions.
Commit `eafff3f` alone: 2 files, 54 insertions, 1 deletion. Commit `5a67543` alone: 2 files, 71 insertions, 1 deletion.

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none loosened. Against base, five test files show additions only (`git diff --numstat e216b2c 5a67543 -- api/tests pipeline/tests`; `pipeline/tests/test_spend.py`, which existed on base, gained one test). The sixth, `pipeline/tests/test_core.py`, has one line changed: the fixture's skip message (no assertion). In the second pass five assertion lines were replaced one for one with the new wording, each as strict or stricter: `test_plain.py` (`"an exclusivity clause"` became `"an exclusivity clause ("`; the "agreed" sentence), `check-plain.ts` (two exact failed-part texts), `verify-plain.mjs` (the failed-part sentence). 76 assertion lines were added. Wave 2c added one test (20 lines) to `test_trace_api.py` and changed no existing test: no test relied on an exception escaping the app (every `pytest.raises` in `api/tests` and `pipeline/tests` wraps a direct call, none wraps a client request, and no test sets `raise_server_exceptions`). Wave 2d added assertions to scenario D and a new scenario N in `verify-plain.mjs` and changed no existing assertion: the one removed line is the list of sent texts, which gained the new one-line contract. Every older `.notice-fake` locator is scoped to a card and is untouched; the new region-wide count is asserted on purpose (flagged cards + 1) |
| skip, only, xfail, ts-ignore, lint disables, `any` | none added in the second pass (grep of the diff). From the first pass: `pipeline/tests/test_trace.py` has one `pytest.skip("no Postgres…")` in a fixture, the same pattern as the existing `test_core.db` fixture; it did not fire (0 skipped). `# noqa: F401/F811` on fixture imports in the new test files, as the existing tests do |
| Fixtures or expected values edited to match new output | yes, by design: the second pass reworded the plain texts, so the exact sentences in `test_plain.py`, `check-plain.ts` and two strings in `verify-plain.mjs` were updated to the new wording. Those texts were all added on this branch; no string that existed on base changed. `web/scripts/verify-specialist-models.mjs:32` and `verify-lawfirm-demo.mjs:21` each gained one line that opens the detail before clicking a button that now sits inside it; no assertion changed. Wave 2d edited no expected value |
| Behaviour stubbed where the real thing could run | Path tests stub the type model, embedder and paid clients (no keys, no spend allowed). The browser run used the real local API and Postgres; the 503 in scenario F came from a real API pointed at an unreachable embedding URL, routed for part 3 only. Scenario H replaces `key_terms` in a real response (the extraction service needs a key). Scenario N patches nothing: it sends a one-line contract ("1. Cafeteria. The cafeteria serves lunch on weekdays.") and the real local response has nothing flagged |
| Error swallowing or silent fallbacks | one added in wave 2c, by design: `api/main.py::_QuietServerErrors` catches an unhandled `Exception`, logs its class and frames at error level, answers the same plain 500 and does not re-raise. The message is no longer in any log, so a 500 is diagnosed from the class, the frames and the stored trace row. Nothing else added in the second pass. From the first pass: `pipeline/trace.py::write` and `log_trace` swallow a failed trace write and log the run id and exception class (by design: tracing must not fail a request). `api/main.py::_render` returns no plain text if the renderer raises, instead of a 500. The plain notice fails closed twice over |
| Flags, env or config diverging from production | none changed. The local run had no provider keys, so it took the type-only path |
| Files the request did not need | the two one-line verify script edits above (kept so those scripts still work with the collapsed detail) |
| Requirements not implemented | none known. Deviations are in section 6 |

Also checked in the diff: no threshold or constant value changed in `api/repo.py` (two literals were named:
`_MIN_WORDS = 6`, `_JEV_WAIT_S = 12`, same values); verification dicts gained an additive `reason` key; every string
literal on a removed line of `api/repo.py` and `api/main.py` is still present byte-identical in the new files, except
the `_metered` docstring, so existing `message`, `summary`, `explanation` and `detail` strings are unchanged. In the
second pass the only edits to `api/repo.py` and `pipeline/spend.py` are the five logging calls. Commit `4c87dc5` changes
thirteen lines in seven offline scripts and one test fixture: each swaps an exception's text for its class name, and
nothing else on the line changes. It stands alone so it can be reverted if the old developer output is wanted. Commit `eafff3f` adds one middleware class
and its registration to `api/main.py` and one test; `_metered`, the handlers and every response string are untouched,
and it too can be reverted alone. Commit `5a67543` adds one constant and two conditional elements to the contract view
in `web/src/App.tsx`, and their checks. `FlagCard.tsx`, `index.css`, `api/` and `pipeline/` are untouched, so the
single-clause view, every card and every number are as before; it can be reverted alone.

## Independent review

First pass: a read-only reviewer checked the earlier packet against the code. It found one real defect (the built-in
sample flag had no model run name, so its invented figures were not marked as simulated and the notice was dropped).
Fixed in fc04bb3 with a test that failed before and passes after. It also found overstated rows, corrected at the time.

Second pass: three audits by a separate reviewer are in section 9, and a second read-only review of this packet is
recorded at the end of section 9. That review was done at `52ac8ca`; commits `4c87dc5`, `eafff3f` and `5a67543` were read by the orchestrator only.

## 6. Not verified, and deviations

Not verified:

- Wave 2d: whether a reader now finds the confidence and the made-up-figures statement on the contract screen. The
  orchestrator ran no reading test at `5a67543`; the third test is the launcher's (section 8).
- Wave 2d is deployed (section 11, step 5) but no contract was analysed on that build, so the two new lines were seen
  in the served bundle and in the local browser run, not on a live result page.
- Wave 2d had no lead and no independent review: the diff of `5a67543` was read by the orchestrator only.
- Wave 2d added no CSS. Spacing was judged from images 04, 07 and 08 only (light theme, desktop width).
- The guide line shows whenever the response's `flagged_count` is above 0. Every flagged clause the renderer handles
  gets a confidence level, but if the plain text of a flagged clause were missing (the renderer failing, which
  `_render` turns into no plain text), that card would show no chip and the line would still show. Not exercised.
- The contract-level notice is a second copy of the notice text, kept as a constant in `App.tsx`. Only the browser
  run (scenario D) compares it with the API's notice; `check-plain.ts` and pytest do not, so drift would show only there.
- That the single-clause view is unchanged rests on the diff (the two elements are inside the contract block), on
  scenarios A, B and C passing, and on `samples.reading.flagged` and `notFlagged` being identical to the `eafff3f` run.
- Hosted Supabase: the 30-day prune has not fired there (no row is old enough). The write and RLS are confirmed
  (section 11). The anon and authenticated roles hold the usual Supabase table grants, as on `spend_event`; with RLS
  on and no policy they see no rows, but that rests on RLS alone.
- Production: checked by `/api/health`, the served bundle and one `/analyze`. `/score`, `/specialists`, a long
  contract in several parts and a failed part were not tried live. The Vercel runtime log was read for the paid run only (section 12); the stored
  row shows the trace write succeeded for the one run.
- The "Fairly high", "Low" and "Very low" levels were not seen in a real browser. Unit tests only.
- The live extraction listed no parties for a contract that names two. That is the extractor's own output, which this
  work does not change; it was not looked into.
- The 37 clause-type explanations in `api/plain.py::_GLOSS` have not had a legal review. Two are deliberately broad
  (Post-Termination Services; Unlimited/All-You-Can-Eat-License).
- Dark mode, phone width and a screen reader were not tried.
- The Word add-in (receives the new fields; shows nothing new).
- An unexpected error (HTTP 500): the stored trace for that path has a unit test only, and the response carries no trace.
  A 503 carries `run_id` and `plain` but not the trace.
- The paid live check ran on the first production build (code `4c87dc5`); it was not repeated on the two later
  builds (code `eafff3f`, then `5a67543`), because one paid check was agreed. The later builds differ from the first
  only in how an unhandled error is logged and in the two lines at the top of the contract view. What the Vercel Python runtime itself
  prints on a 500 was not observed, before or after: no 500 has happened in production and none was provoked. The
  runtime log of the paid run was read (section 12). The local check used uvicorn
  through the same `api/index.py` entry.
- `worker/embed_app.py` (a separate FastAPI app, the embedding worker) has no such guard: an unhandled error there
  still reaches its server's traceback with the exception text. It was in the wave 2b grep for prints and logging
  calls (no hits) but was not swept for this path and is unchanged.
- The guard covers errors raised inside the app. An error raised outside it (in the `api/index.py` wrapper itself,
  or at import or start-up) prints as before. The logged frames show source code lines, not values.
- Swept after the fix for other text the runtime itself could print (a bare thread, or a task whose error is never
  read): a grep of `api`, `pipeline` and `worker` for threads, executors and asyncio tasks found only thread-pool
  futures (`api/repo.py:463`, `:740`, `:935`). Their errors are kept on the future and caught where the result is
  read, so none is printed. No bare thread and no asyncio task was found. `api/repo.py` was not re-read line by line.
- The three check scripts were first run in wave 2c with `npx tsx`, which is not a project package (npx used a copy
  already in the npm cache; no project file changed). They were rerun with `node` on `eafff3f`; at `5a67543` they were
  run with `node` only (section 4).
- Wave 2c had no lead and no independent review: the leak was found by the launcher in review, and the fix was
  checked by the orchestrator only.
- The offline print fixes of `4c87dc5` were not exercised: the seven scripts were not run. The skip message was seen
  once by hand with a dead local database port (not a committed test); in the full run Postgres was up, so 0 skipped.
- Wave 2b had no lead and no independent review: commit `4c87dc5` and these packet edits were checked by the
  orchestrator only.
- Response fields that carry exception text are unchanged (section 9 lists them). This is a conflict between two of
  the rules: existing response strings must stay byte-identical, and exception text must not be shown or logged. It
  is left for Michael to decide.
- `pipeline/db/export_supabase.py:58` (an uncaught traceback, not a log line) is unchanged.
- `pipeline/models/bakeoff_cls.py:59` stores `f"ERROR: {e}"[:200]` as a predicted label, which the offline script
  writes to its `cls-…-pred.json` result file. It is not printed and was outside the agreed list; found during wave 2b
  and left alone.
- Whether a provider echoes request content in an error body, and whether the database driver echoes a password from
  a malformed URL, were not tested. The five fixed log lines no longer print either.
- Verify scripts that need keys or a review token or that change review rows (`verify-change-of-control`,
  `verify-specialist-models`, `verify-lawfirm-demo`, `verify-demo-stack`, `verify-pr1`, `verify-live`).
- `/specialists` trace on Postgres in a browser.
- `verify-plain.mjs` was not run against `119fe08` to show its new assertions fail there.
- Checks done by hand or by a one-off command, not by a committed test: the grep of the API logs for "trace write
  failed"; that image 05 came out byte-identical (git showed no change to it); the git diffs behind R11 and R13; and
  the check that every string on a removed line of `api/repo.py` and `api/main.py` is still present.
- `web/src/clientPlain.ts:83` (a detail-layer label) says "fewer than 6 words", repeating `_MIN_WORDS = 6` from
  `api/repo.py`; the two would drift apart if the constant ever changed.

Deviations from the approved design:

- The plain headline is a paragraph with `role="heading"`, not an `<h3>`, so existing scripts that count headings still pass.
- `plain` is on every `/analyze` clause item, not only on flags.
- Extra step names beyond the design's list: `gate_estimate`, `family_pick`, `keyword_match`.
- The `no_type_model` fallback reason is never emitted; the key-words path reports its own reason with path `keyword`.
- One abstain reason (`no_family_of_type_at_floor`) covers two causes.
- The failed-part wording is produced in the browser (`web/src/clientPlain.ts`), since only the browser knows which part failed.
- The "Association, not causation…" caveat stays inside the detail layer, unchanged; the plain view now carries its own
  line under the notice ("The figures show a pattern across contracts, not that this clause causes disputes or losses.").
- The design's decision 2 still says the plain view carries a "one-line" notice; the notice as shipped is two sentences.
  The decision record was left as written.
- Open point, no rewording done: plain texts are at most two sentences, but they are long, because each term is
  explained in place. The wording lead measured a median of 59 words per clause text. The longest clause text is 85
  words (computed over every pair of clause types on the paths the tests cover):

  > This looks like an affiliate license-licensor clause (terms under which companies related to the party granting a
  > licence also grant rights, or have their rights included), but a second, independent reading of the clause type
  > took it for a source code escrow clause (terms that place software source code with a third party, to be released
  > to the customer if certain events happen). In tests, when the two readings disagreed, the first was right 45% of
  > the time, so this is worth a lawyer's look.

  Its first sentence is 63 words, which is the longest single sentence found (the same sentence with the two clause
  types the other way round is also 63 words). The earlier wording of this bullet ("single sentences … the longest about 85") mixed the two
  measures. The percentage in the quote comes from the test fixture.
- Process: the writing-plans skill was not used in the first pass; some units were not test-first.
- Migrations 0008 and 0009 were applied to the local Docker Postgres that another worktree shares (additive, local only).

Resolved since the earlier packet: three-sentence texts (now at most two, with a test); the alert inside the status
region (now a sibling, with an assertion); internal words on the contract tiles and key-terms card (now behind the
contract detail); the log lines that printed exception text (five, not two as the earlier packet said; all fixed); the ten offline prints
and the test skip message (fixed in `4c87dc5`); the traceback an unhandled API error left in the server log (fixed in `eafff3f`).

Seen and left alone (pre-existing, and changing them would change what gets flagged): on the keyless type-only path
"1. Term" is flagged as Exclusivity, and the cafeteria line reads as a volume restriction clause. One older alert
(the provenance error inside the clause detail) is unchanged.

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

Restart both APIs after any change to `api/` or `pipeline/` before the browser run; a stale server gives a false pass.
No step above makes a paid call when the key variables are unset (responses report `cost_usd: 0, calls: 0`).

## 8. Reading test

Three tests. The first (below) gave 3 of 3; a stricter second test by the launcher gave 2 of 3; the third is pending.

### First reading test (orchestrator, at 52ac8ca): 3 of 3

A reader with no project context (a small model, no tools, no files) was given three screens of the default view,
copied from `scenario-results.json` `samples.reading` exactly as a user sees them: one flagged clause, one clause that
is not flagged, and one contract view with the banner, tiles and four cards. It was asked what was found, how sure,
and what to do, and to list any term the screen did not explain. **3 of 3 correct:**

1. Flagged clause: the tool thinks the text is a change of control clause (terms that apply when ownership or control
   changes); confidence is moderate because only one reading finished and the wording could not be compared, so the
   sample wording is generic; the figures are invented and show a pattern, not a cause; do not rely on them.
2. Not flagged: the tool reads it as a volume restriction clause and raised no flag; there is no confidence level and
   no similar real clause to compare with; do not treat it as cleared.
3. Contract: four clauses checked, three flagged for a closer look (exclusivity, change of control, cap on liability),
   the cafeteria clause not flagged; results are less certain because the wording comparison was unavailable and the
   second reading did not finish; names, dates and amounts could not be picked out, so check those by hand.

Terms the reader said were not explained, verbatim:

- Screen 1: "Confidence: Moderate" (the scale is not explained)
- Screen 1: "second, independent reading of the clause type" (the method is not explained)
- Screen 1: "sample wording in the details" (not clear what it is or where it appears)
- Screen 1: "dispute and loss figures" (referred to, but not shown on the screen)
- Screen 2: "on file" in "we have no similar real clause of that type on file" (unclear what the store is)
- Screen 2: "Confidence" (the label is absent here, so it is unclear whether a level was expected)
- Screen 3: "wording comparison" (not explained)
- Screen 3: "clauses were identified by type only" (not clear what identification by type involves)
- Screen 3: "Section: 1. Term" (the heading "Term" is not explained as a contract section)
- Screen 3: "4. Cafeteria" (no clause type is given, so it is unclear what this clause is)

Against the earlier test's list: the two clause types, "simulated", "one of our models" and "Part 3 of 4" did not come
back. Two ideas did, in their new words: "second check" is now "second, independent reading of the clause type", and
"close example" is now "no similar real clause of that type on file". Five of the ten items are the tool's own phrases,
three are about what the screen leaves out (the confidence scale, the figures, a level on a clause that is not
flagged), and the last two are the user's own contract headings. The 3 of 3 is the orchestrator's grading of the
reader's answers. The prompt added one framing sentence (text copied from a web page after pasting contract text) and
three questions (what was found, how sure, what to do). No rewording was done after this test. It was not
repeated at `4c87dc5` or `eafff3f`: no plain-view string changed, and `samples.reading` from each of those runs is
identical to the text the reader was given.

### Second reading test (launcher, at eafff3f): 2 of 3

Run by the launcher, not by the orchestrator: a fresh haiku reading test on the three `samples.reading` texts from the
`eafff3f` run, with a pre-set answer key and four fixed questions per screen (what was found; how sure and why; what
the screen says about dispute and loss figures; what to do or not do).

- Screens 1 and 2: all correct.
- Screen 3 (the contract view): the reader answered "The screen does not say" about the dispute and loss figures, and
  "The screen does not give a confidence level for the contract as a whole or for each clause", although both are on
  every flagged card.

So 2 of 3. The contract view's top block (banner, summary sentence, tiles, names card) said nothing about the figures
or about where confidence is shown; a reader who takes in the top and skims the cards misses both.

The earlier 3 of 3 used three looser questions (what was found, how sure, what to do) and the orchestrator's own
grading, with no answer key set beforehand. It asked nothing about the dispute and loss figures.

Fix (wave 2d, `5a67543`): the contract view now says both once, directly under the summary sentence and above the
tiles (section 2, row R1, R4; image 04). `samples.reading.contract` from the `5a67543` run holds the two new lines;
`samples.reading.flagged` and `samples.reading.notFlagged` are identical to the `eafff3f` run. No per-card text
changed. The orchestrator did not run a reading test at `5a67543`.

### Third reading test (launcher, at 5a67543): 3 of 3

Same method as the second test, run once, by the launcher: a new haiku reader with no tools, no files and no project
context was given the three `samples.reading` texts from the `5a67543` run, exactly as captured from the page. The
whole prompt was: "Below are three screens of text. For each screen, do two things: 1. Say in your own words, in two to
four sentences, what the screen tells the reader. 2. List every word or phrase on that screen that the screen itself
does not explain and that you would need explained." Then, in a second message, four fixed questions per screen: "(a)
What did the tool find? (b) How sure is the tool, and what reason does the screen give for that? (c) What does the
screen say about dispute and loss figures? (d) What does the screen tell the reader to do or not to do?"

The answer key was written before the second test and not changed. A screen passes only if no answer contradicts it.

| Screen | Key | Reader's answers | Result |
|---|---|---|---|
| 1, flagged clause | a change of control clause; moderate, because one reading only and the wording was not compared; figures made up, a pattern and not a cause; do not rely on the figures | all four as in the key | pass |
| 2, clause not flagged | nothing flagged, reads as a volume restriction clause; no level given, no similar real clause to compare; says nothing about figures; no instruction | all four as in the key ("The screen does not give a confidence level"; "The screen does not say") | pass |
| 3, contract | 4 checked, 3 flagged, 1 not; less certain because the wording comparison was unavailable, and each flagged clause carries its own level; figures made up, do not rely on them | "checked 4 clauses and flagged 3 for a closer look: exclusivity, change of control and cap on liability"; "less certain because the wording comparison was not available ... Each flagged clause has a confidence level, and the three flagged clauses are each rated moderate"; "The figures are invented to show how the tool works and are not based on real disputes. The reader should not rely on them for any decision." | pass |

In the second test, with the same prompt, questions and key, the reader's answers on screen 3 were "The screen does
not give a confidence level for the contract as a whole or for each clause" and, on the figures, "The screen does not
say". Screens 1 and 2 are word for word the same text in both tests.

Terms the third reader said were not explained, verbatim:

- Screen 1: "Confidence: Moderate" (what the scale means)
- Screen 1: "clause type" and "second, independent reading" (what a reading is and why one failed)
- Screen 1: "sample wording" and "match to your draft" (how the comparison works)
- Screen 1: "dispute and loss figures" (where they come from and what they measure)
- Screen 2: "Nothing flagged" and "flagged" (what triggers a flag)
- Screen 2: "real clause" (real compared with what)
- Screen 2: "on file" (which reference set is meant)
- Screen 3: "Running with fewer checks" and "wording comparison" (what is compared and why it matters)
- Screen 3: "identified by type only" (how type is assigned)
- Screen 3: "Flagged for a closer look" and "flagged" (criteria)
- Screen 3: "independent reading" and "sample wording" (as on Screen 1)
- Screen 3: "Names, dates and amounts" (what extraction covers)
- Screen 3: "exact" in "appear exactly as written" (why only exact matches are shown)
- Screen 3: "4. Cafeteria" (why a cafeteria clause is named and how that name was assigned)

Two of the terms Michael named still come back in their new words: "second, independent reading" (was "second check")
and "on file" (was "close example"). None of these was reworded after this test. Limits: one reader, one run per
head; a small model reading captured text, which has no colour, boxes or layout; the launcher wrote the key and did
the grading.

## 9. Second pass: audits of the earlier work

A separate reviewer (read-only) checked three things in the first-pass diff.

**A1. `api/repo.py`, hunk by hunk: no behaviour change found.** 177 insertions, 41 deletions, 49 hunks. Every hunk is
either trace or log only, or additive: a new `"reason"` key on verification dicts (`spend_cap`, `rate_limit`,
`no_answer`, `over_limit`), two named literals with the same values (`_MIN_WORDS = 6`, `_JEV_WAIT_S = 12`), and new
methods `trace_context`, `log_trace`, `_no_embedder_reason`. The only new trace code inside an old broad `except` is in
`_embed` (a timing wrapper), which cannot change what is caught. Two edge cases were classed as no change: in
`_match_vec` a rounding of the similarity now runs before `_estimates()` (only a test double with no "similarity"
could differ), and `_unavailable` now sets `__cause__`. All 27 distinct string literals on removed lines are still
present.

**A2. The two one-line verify script edits** (`web/scripts/verify-lawfirm-demo.mjs:21`,
`web/scripts/verify-specialist-models.mjs:32`) each open the detail before a click. Neither weakens an assertion or
can mask a failure. Caveat: a nearby `toContainText` never checked visibility, before or after.

**A3. Lines that print exception text.**

- Five API log lines, all older than this branch, now fixed (type only, plus the run id on four; `api/repo.py:1227` has no run): `api/repo.py:470`, `:847`, `:1227`;
  `pipeline/spend.py:113`, `:127`. The earlier packet said two.
- A sixth API-runtime leak, found by the launcher in review and not by the sweep. The audit and the wave 2b grep
  looked only at prints and logging calls. An exception that is not `ModelUnavailable` or `HTTPException` left
  `_metered` and the app; Starlette's `ServerErrorMiddleware` sent the 500 and re-raised, so the server printed a
  traceback ending with the exception's text (which can hold a provider body from `systemone.py:55`, `:57`, or a
  database error). Fixed in `eafff3f` by `api/main.py::_QuietServerErrors`; local evidence in section 4; deployed at
  01:42 UTC (section 11, step 4).
- Ten offline command-line prints, older than this branch, fixed in `4c87dc5` (class name only; the stored "skipped"
  values at `bakeoff_cls.py:142`, `:164`, `bakeoff_flaws.py:124` and `bakeoff_rerank.py:83` get the same, which covers
  the two indirect prints): `pipeline/models/bakeoff.py:260`;
  `bakeoff_cls.py:141`, `:163`; `bakeoff_extract.py:136`; `bakeoff_flaws.py:123`, `:134` (indirect);
  `bakeoff_rerank.py:82`, `:111` (indirect); `pipeline/link/severity.py:88`;
  `pipeline/ingest/sources/courtlistener.py:145`.
- Test only: `pipeline/tests/test_core.py:35` printed the full `DATABASE_URL` and the exception text in a skip message.
  Fixed in `4c87dc5`: it keeps the Docker hint and the exception's class name.
- Still listed, unchanged: response fields that carry exception text. `api/main.py:32` (the 503 `detail`),
  `api/main.py:113` (`/health` `error`), `api/repo.py:890`, `:898` (`/specialists` `error`), and the messages built at
  `api/repo.py:430`, `:445`, `:446`, `:575` that feed the 503 `detail`. Existing response strings must stay
  byte-identical, and exception text must not be shown: the two rules conflict here, so these are left for Michael to
  decide.
- Still listed, unchanged: `pipeline/db/export_supabase.py:58` lets a connection error surface as a traceback (not a
  log line); whether that can include a password was not checked.
- Found in wave 2b, unchanged: `pipeline/models/bakeoff_cls.py:59` (see section 6).
- Found in wave 2b, unchanged: `pipeline/models/systemone.py:55`, `:57` put up to 200 or 300 characters of a provider's
  HTTP response body into the exception message. It is not printed there; it is the source of exception text that
  the response fields above can carry. Not changed on this branch. Whether a provider echoes a key was not checked.
- The stored trace cannot receive exception text or draft text by any committed path.

**Second review of this packet.** A read-only reviewer checked this packet against the code and the images. It could not run
commands, so it did not re-check the test counts or the git diffs. It found no wrong row, and no change to flagging,
thresholds or numbers in `api/plain.py`, `clientPlain.ts`, `App.tsx` or `FlagCard.tsx`. Its sweep of `api/`,
`pipeline/spend.py` and `pipeline/trace.py` found no remaining logging call that formats an exception into a log line.
It found five overstated lines, all corrected above: the run id is on four of the five log lines, not five; the
red run was at `119fe08`, not base; the log grep and the 13-row count are not asserted by the script; the contract
view's word check covers five words, not the full list; and the "Synthetic outcomes" label is seen, not asserted.
It also noted that `api/repo.py:430`, `:445`, `:446` and `:575` build messages with exception text; they reach the
user only through the 503 `detail` field listed above. The `api/repo.py` hunk audit (A1) was not redone by it.

## 10. Second pass: how it was run

Three tiers: one orchestrator, three lead reviewers (audit, wording, web view), and workers under each lead. One
writer per file. All three leads could dispatch their own workers; no fallback was needed.

| Step | UTC |
|---|---|
| Start, baseline checks at `119fe08` (334 passed, 0 skipped; 8 browser scenarios) | 2026-12-04 00:21:54 to 00:23:50 |
| Wave 1 dispatched (audit; wording; web view) | 00:27:44 |
| Wave 1 leads back | 00:40:00 (web view), 00:41:34 (audit), 00:42:55 (wording) |
| Wave 1 spot-check of the diffs done (375 passed, 0 skipped) | 00:45:17 |
| Wave 2 dispatched (log lines; browser check; design doc) | 00:45:55 |
| Wave 2 leads back | 00:50:22 (log lines), 00:50:33 (browser check), 00:51:15 (design doc) |
| Final checks on `52ac8ca` done (379 passed, 0 skipped; 9 browser scenarios) | 00:53:01 |
| Reading test, second review, packet written | 2026-12-04 01:01:16 |
| Local servers stopped | 01:02:31 |
| Wave 2b: decisions received, one worker dispatched for the offline prints | 01:04:58 |
| Wave 2b: worker back, diff read, commit `4c87dc5` | 01:06:09 |
| Wave 2b: servers restarted; all checks and the browser run done on `4c87dc5` (379 passed, 0 skipped; 9 scenarios) | 01:07:51 |
| Wave 2b: packet updated | 01:11:57 |
| Wave 2b: local servers stopped | 01:12:10 |
| Wave 2b: skip message run by hand, wider grep, packet corrected | 01:15:17 |
| Wave 2c: start (one more leak, found by the launcher in review); one worker dispatched | 01:27:46 |
| Wave 2c: worker back, diff read, red and green runs, commit `eafff3f` | 01:30:32 |
| Wave 2c: servers restarted; all checks and the browser run done on `eafff3f` (380 passed, 0 skipped; 9 scenarios) | 01:32:07 |
| Wave 2c: packet updated | 01:34:05 |
| Wave 2d: start (the launcher's stricter reading test got 2 of 3 at `eafff3f`); two workers dispatched, one after the other | 01:47:50 |
| Wave 2d: workers back, diff read, red and green browser runs, commit `5a67543` | 01:51:03 |
| Wave 2d: servers restarted; all checks and the browser run done on `5a67543` (380 passed, 0 skipped; 10 scenarios) | 01:52:30 |
| Wave 2d: packet updated | 01:58:02 |

Questions the leads raised: wave 1, audit 3, wording 2, web view 1; wave 2, audit 0, design doc 1 (an escalation), browser check 2
observations. Seven were settled from the task and the repo. Four points were passed up. Decided since: the
offline prints and the test skip message are fixed (wave 2b); the "one-line" wording in the design's decision 2 stays
as written; sentence length is an open point with no rewording now; the legal review of the clause-type explanations
stays with Michael. Waves 2b and 2c each used one worker directly under the orchestrator, with no lead and no questions (in 2c the same
kind of worker made one further one-line test edit). Wave 2d used two such workers, no lead and no questions: one wrote the
browser assertions, then one wrote the two lines in `App.tsx` and moved one key in the browser check's output. Fix cycles: none
were needed after the leads' own reviews; each lead caught one worker slip itself (a missed indirect print, a missing
digit rule, a dropped sentence in the design doc).

## 11. Release (2026-12-04 UTC)

Production was first deployed from code `4c87dc5` (step 2), and the one paid live check (step 3) ran on that build.
After the wave 2c fix it was redeployed from code `eafff3f` (step 4), and after the wave 2d change from code `5a67543`
(step 5), which is what it runs now.

Each step ran only after Michael's explicit yes to that step. Nothing else was changed: no Vercel variable or setting,
no other table, no merge.

**Step 1, migration 0009 on hosted Supabase (project `jjmpgzvhypoxgrejvelg`), applied 01:17:10.** Before: no
`run_trace` table; `public.schema_migrations` listed 0001 to 0005 and 0008. The file's SQL, unchanged, and the
`0009_run_trace.sql` row in `schema_migrations` were run in one transaction, as `pipeline/db/export_supabase.py` does.
Confirmed at the destination by query:

- `run_trace` has the 12 columns of the file, with the same types and NOT NULLs.
- Indexes: `run_trace_pkey` (run_id), `run_trace_at` (at), `run_trace_contract` (contract_id).
- Row level security: enabled, 0 policies. With one row in the table, `SET LOCAL ROLE anon; SELECT count(*)` returns 0.
- `schema_migrations` holds `0009_run_trace.sql`.

**Step 2, production deploy, 01:17:52 to 01:18:33.** `vercel deploy --prod --yes` (CLI 68.5.0) from this worktree at
`e13dfe2`, whose code equals `4c87dc5`. Deployment `dpl_5XKv1eSDhxTRipUEsPe835zuAgAS`
(`quantify-demo-9xu7rqfzf-mk-e590.vercel.app`), serving at `https://quantify-demo-one.vercel.app`. Confirmed there:

- `/api/health`, three times: 200, `status ok`, `repo postgres`, `type_model.canary_ok true`, `embeddings hosted`.
- The page serves `assets/index-BuM3Ie9y.js`, the same file name the local build of this head produces, and it holds
  the three new strings looked for ("Flagged for a closer look", "Names, dates and amounts", the pattern line).

**Step 3, the one paid live check, 01:19:58 to 01:20:06.** `verify-plain-live.mjs` (kept in this folder; it needs
`web/node_modules`, so copy it into `web/scripts/` to run it) opened the live site in a browser, pasted the four-clause
sample contract and clicked "Analyze full contract" once. The script blocks any second `/analyze` request. It saved the
response's trace, spend and plain texts to `live-check.json` (no clause text), then asserted what the page shows, then
took image 09, and only after the image asserted that exactly one `/analyze` had been sent.

The hosted queries behind steps 1 and 3, and the two production fetches behind step 2, are written out with the results
that came back in `release-queries.md`. They were run through the Supabase connector and `curl` in the release session;
nothing saved them automatically, so that file is the author's record and each query can be run again read-only.

| What | Result |
|---|---|
| Response | 200, run `bb973c74-f051-4fea-9463-2e9812990e9f` |
| Path | `embedding` (the wording comparison), no fallback |
| Clauses | 4 checked, 2 flagged, 2 not |
| Confidence shown | "High" on Change of control and on Cap on liability, each with "right 89% of the time"; no chip on the two that are not flagged |
| Not flagged | "1. Term": the first reading suggested exclusivity, the second reading disagreed (`crosscheck_rejected`). "4. Cafeteria": no resemblance (`below_floor_any_type`). Locally, without the paid checks, "1. Term" was flagged |
| Cost | $0.00010914 over 5 paid calls: Jev 3 calls $0.00008501, ScaleDown extract 1 call $0.00002244, embeddings 1 call $0.00000169 (`spend_event`, same run id) |
| Page | each card's headline, text and chip equal the response's `plain`; the made-up-figures notice is on both flagged cards; no detail open |

The stored row, read back by run id: one row in `run_trace`; route `/analyze`, outcome `ok`, 4 clauses, 2 flagged, part
1 of 1 with a contract id, 4,007 ms, deployment `dpl_5XKv1eSDhxTRipUEsPe835zuAgAS`, path `embedding`, schema 1, 4,267
characters of JSON. Its top-level keys are `path`, `error`, `input`, `route`, `models`, `run_id`, `schema`, `clauses`,
`outcome`, `contract`, `ms_total`, `run_steps`, `thresholds`, `fallback_reason`; each clause holds only `position`,
`start`, `end`, `chars`, `words`, `sha256`, `steps`, `outcome`. A case-insensitive search of the whole stored JSON for
19 words and phrases from the contract (party names, the date, the amount, phrases from each clause, the two headings
with their full stop) and for `postgres`, `password`, `sk-`, `Bearer`, `api key` and `token` found nothing.

| File | What the image shows | Asserted first |
|---|---|---|
| `09-live-contract.png` | The live site after the one run: "We checked 4 clauses. 2 are flagged for a closer look and 2 are not.", the three plain tiles, "Names, dates and amounts" with Parties "None found", Dates "January 1, 2027 (agreement date)", Amounts "$250,000", then four cards: "Nothing flagged" for 1. Term, "Change of control" and "Cap on liability" each with "Confidence: High", the made-up-figures notice and the pattern line, and "Nothing flagged" for 4. Cafeteria | response 200; one card per clause; each card's headline, text and chip equal the response; notice contains "made up" where the response has one; no detail open. Asserted after the image was taken: exactly one `/analyze` sent |

Launcher's own reruns on the pushed head before the release: 379 passed, 0 skipped; the three check scripts ok; build ok.

**Step 4, production redeploy with the wave 2c fix, 01:42:09 to 01:42:53.** After Michael's yes to this redeploy:
`vercel deploy --prod --yes` from this worktree at `40e5c3f`, whose code equals `eafff3f`. Deployment
`dpl_CsAgocGkkhBz8qp4HxVEFXCCaLAA` (`quantify-demo-plt1xce3r-mk-e590.vercel.app`), serving at
`https://quantify-demo-one.vercel.app`. Confirmed there at 01:43: `vercel inspect` on the production URL shows that
deployment id, target production, Ready; `/api/health` three times: 200, `status ok`, `repo postgres`,
`canary_ok true`, `embeddings hosted`; the page still serves `assets/index-BuM3Ie9y.js` (the web build did not change);
an unknown pattern id still answers 404. No paid request was sent to this build, and no 500 was provoked on it, so the
new log line was not seen in the Vercel log.

**Step 5, production redeploy with the wave 2d change, 02:06:07 to 02:07:11.** After Michael's yes to this redeploy:
`vercel deploy --prod --yes` from this worktree at `282f12f`, whose code equals `5a67543`. Deployment
`dpl_AsrNBtpjaeu7PPcqZ5RGptKosqZE` (`quantify-demo-hle829shi-mk-e590.vercel.app`), serving at
`https://quantify-demo-one.vercel.app`. Confirmed there at 02:07: `vercel inspect` on the production URL shows that
deployment id, target production, Ready; `/api/health` three times: 200, `status ok`, `repo postgres`,
`canary_ok true`, `embeddings hosted`; the page serves `assets/index-BTbJtNKW.js`, the file name the local build of
this head produces, and that file holds, once each, "Each flagged clause below shows a confidence level and the reason
for it." and the contract-level made-up-figures notice. No paid request was sent to this build.

**Launcher's own checks on the final code (`5a67543`).** pytest `api/tests pipeline/tests`: 380 passed, 0 skipped;
`check-chunk.ts`, `check-chunk-edges.ts`, `check-plain.ts`: ok; `npm run build`: ok. Images 01 to 08 from the
`5a67543` browser run and image 09 were opened and match their captions. The full `api/repo.py` diff against
`e216b2c` was read again at this head: the trace helpers do nothing outside a run and never swallow an exception,
each refactored condition is the same expression as before, the only numbers on removed lines are `12` and `6`, now
`_JEV_WAIT_S` and `_MIN_WORDS` with the same values, and `pipeline/extract/parse.py`, `pipeline/link/patterns.py` and
`pipeline/stats` are unchanged from base. An independent read-only review of the wave 2c fix (`eafff3f`) and of every
logging call in the served path passed all seven of its criteria; it could not run commands, and it noted that the
"response already started" branch of the new middleware has no test and that third-party library logging was not
checked.

## 12. Final head: the launcher's own runs (`829e4bf`, 2026-12-04 02:12 to 02:20 UTC)

Everything in this section was run by the launcher, not taken from a report.

**The missing test.** The independent review of the wave 2c fix noted that the "response already started" branch of
`_QuietServerErrors` had no test. `829e4bf` adds
`test_unhandled_error_after_the_response_started_sends_nothing_more_and_logs_no_text`: an inner app sends the start
and one body message and then raises with a canary message. The guard must not raise, must send nothing more, and must
log one record with the class name and frames and no canary; a non-http scope must pass straight through. With
`if not started:` changed to `if True:` the test fails ("Left contains 2 more items, first extra item:
'http.response.start'"), and passes with the line restored. Test file only; nothing deployed changes.

**Checks on `829e4bf`.**

```
381 passed in 49.01s                 (pytest -q -rs api/tests pipeline/tests; no skip lines)
chunk self-check ok
chunk edge self-check ok
plain self-check ok
✓ built in 117ms                     (npm run build; dist/assets/index-BTbJtNKW.js, the file production serves)
verify-plain.mjs  02:15:17 to 02:15:32
PASS A, B, C, D, N, E, F, H, Z, G
ok: 10 scenarios passed              (exit 0, one run)
```

The browser run used a keyless shell (no provider key or Vercel variable set, no `.env` file in the worktree) and the
local Docker Postgres, with the healthy API on 8011, the API with an unreachable embedding URL on 8013 and the web app
on 5193, all started on `829e4bf` for this run and stopped after it. Scenario G read 14 stored rows for the 14 run ids
the browser saw and found none of 17 text prefixes in them. Neither API log from the run has an "Unhandled",
"Traceback" or "trace write failed" line, or any of five words from the test clauses.

**Images.** 01, 02 and 07 came out byte-identical to the committed files, which the launcher had opened. 03, 04, 05,
06 and 08 were compared pixel by pixel with the committed files: 03 differs only in the step timings and run
reference lines, 06 only in the reference line, 04 and 08 only at the "Analyze full contract" button, 05 only in the
text box and button area. 04 and 05 from this run were opened again and match their captions.

**The 500 path on a real server.** A local uvicorn server serving the Vercel entry (`api/index.py`), with a route
made to raise `RuntimeError` with a canary message: the response was 500, `text/plain; charset=utf-8`,
`content-length: 21`, body `Internal Server Error`; the server log held the canary on 0 lines and one "Unhandled
RuntimeError" record with stack frames. (The script is not committed; it sits in the session's scratch folder.)

**Production's runtime log for the paid run.** `vercel logs runtime --deployment dpl_5XKv1eSDhxTRipUEsPe835zuAgAS
--since 2026-12-04T01:17:00Z --until 2026-12-04T01:42:00Z --json`: 60 records, all level info: 55 on `/api/health`
(dependency install lines at cold start and one onnxruntime telemetry warning) and 5 on `/api/analyze`, the paid run.
Those five are `HTTP Request: POST <url> "HTTP/1.1 200 OK"` lines from the HTTP client: three to
`https://api.typesafe.ai/v1/systemone`, one to `https://openrouter.ai/api/v1/chat/completions`, one to
`https://ai-gateway.vercel.sh/v1/embeddings`. A search of all 60 records for 16 words and phrases from the contract,
`Traceback`, a `postgres://` URL, `password`, `Bearer ` and an `sk-` key found nothing. So for the one real run, no
log line held clause text, a heading, key terms, exception text or a secret; the provider URLs carry no query string.
What production prints on a 500 is still unobserved, because none has happened.

## 13. The commit that holds this section is the final head

Each time a run is written into this packet, the commit that records it moves the head one step past the run. To end
that, this commit is the last one. After it, on this exact commit with a clean working tree, the launcher runs once
more: pytest, the three check scripts, the build, `verify-plain.mjs` (writing its images and results to a scratch
folder outside the repository, so the tree stays clean) and a fresh reading test with the method of section 8 on the
`samples.reading` text of that run. Those results are in the session record and in the launcher's final report to
Michael, not in this file; nothing is committed after this section. If one of those runs had failed, this section
would have been followed by another commit saying so.

What stays unobserved whatever is run locally: what production prints when an unhandled error happens there. None has
happened, and causing one on purpose in production was not done and would need Michael's yes. The guard that keeps the
exception from leaving the app is covered by two tests (response not started, response started), by a run on a real
local server through the Vercel entry point, and by an independent read-only review of the code.
