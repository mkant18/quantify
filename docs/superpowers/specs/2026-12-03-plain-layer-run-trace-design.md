# Plain layer and run trace: design (2026-12-03)

Approved by Michael on 2026-12-03 ("Approve all picks"). Branch `plain-layer-run-trace`, off `origin/main` e216b2c.

## Intent

A lawyer or client should read a Quantify result without knowing what a cosine, a margin or "Jev" is: what was found, how
sure we are, and why, in one or two plain Canadian-English sentences. Everything shown today stays one click away and in the
API, unchanged in meaning. Behind both sits a structured trace of each run, keyed by the spend `run_id`, that tests and
reviewers can use. The plain text is generated from the trace by one pure function, so the two layers cannot drift.

## Goals

- Plain layer by default: per clause a headline, a confidence word, one or two sentences, and a made-up-figures notice.
- Detail layer: today's card, unchanged, inside a native `<details>`, plus the trace steps for that clause.
- One trace record per run: per clause every decision step in order, why each gate passed or abstained, cross-check
  status and votes, final outcome, timings, model and deployment identifiers, and which fallback ran.
- Errors and progress that say what happened and what to do next.

## Non-goals

- No change to what gets flagged, to any threshold, or to any number. Presentation and logging only.
- No new dependency, paid service, account or paid model call. The plain text is templated from data the run already has.
- The Word add-in is not changed (it receives `plain` from the API for free).
- No partial results for a contract with a failed part (today's all-or-nothing stays; it is explained in plain words).

## Anti-goals

- A caveat softened into something that reads as evidence. Simulated figures never appear in the plain view.
- Clause text, headings, key terms, exception text, secrets, keys, tokens or connection strings in a trace or a log.
- A confidence word backed by a number that does not exist in the code today.

## Constraints

- Vercel Hobby (logs about an hour, 90 s functions), Supabase Free (500 MB).
- Existing `message`, `summary`, `explanation` and 503 `detail` strings stay byte-identical: tests pin substrings.
- `web/scripts/verify-*.mjs` pin today's UI strings. Checked on 2026-12-03: Playwright `toContainText` matches text inside
  a closed `<details>`, so the old assertions keep working if the detail layer keeps today's markup. Two consequences:
  the plain headline must not be an `<h3>` (scripts use `status.locator('h3')` as a single element), and the plain notice
  must not use the class `synthetic` (one script uses `.synthetic` as a single element).
- Applying the migration to hosted Supabase, deploying, and the paid live check each need a fresh yes from Michael.

## Approaches considered

1. **Python owns the plain function (picked).** A recorder hangs on the spend `Run`; each branch in `api/repo.py` records
   a step; `api/plain.py` renders the trace; the API returns `plain` and `trace`; the web prints the strings.
   One implementation, testable in pytest, available to every API user, and stored traces can be re-rendered.
2. TypeScript owns it. Python tests could not assert sentences; API users get no plain text.
3. Both, from shared templates. Two implementations is the drift this work exists to prevent.

Limit of 1: progress and transport failures (offline, timeout, a failed part) exist only in the browser. A second small
pure function, `web/src/clientPlain.ts`, covers those events only. The two functions cover disjoint events.

## Decisions (Michael's)

1. The trace is returned in every response (no flag) and stored in a new Supabase table `run_trace`, 30-day retention,
   migration `0009_run_trace.sql`.
2. Simulated rate and loss figures stay in the detail layer. The plain view carries a one-line "figures are made up" notice.
3. The browser makes a random contract id and sends it with the part number and part count.
4. Clause fingerprints are plain SHA-256. Risk, to be written in the guide: someone with database access could confirm a
   guessed boilerplate clause.

## Calls made by the orchestrator (not Michael's; correct them if wrong)

- Recorder: `pipeline/trace.py`, one `Trace` per `spend.Run` (`run.trace`), so `spend.carry` already carries it into pools.
  Return values of the match functions do not change.
- The current clause is a context variable (`trace.clause(i)`), default 0 for `/score`.
- Cross-check skip reasons become an additive `reason` key on the `verification` dict (`spend_cap`, `rate_limit`,
  `no_answer`, `over_limit`); the `summary` strings are untouched. The `crosscheck` step is recorded at the call site
  from that dict, so it also works when a test stubs `_corroborate`.
- `patterns.match` returns `None` both when a type has no families and when its nearest family is under the floor. The
  trace records one honest reason for both (`no_family_of_type_at_floor`) instead of adding a query.
- Inline literals 6 (minimum words) and 12 (Jev wait, seconds) may be hoisted to named constants with the same values.
- Confidence scale (clause type and wording only, never the simulated figures):

  | Word | When | Number shown |
  |---|---|---|
  | High | cross-check `verified`, method `embedding`, not `unusual_wording` | `held_out_accuracy` (0.894) |
  | Fairly high | cross-check `verified`, and `unusual_wording` or method `type_only` | 0.894 for the type |
  | Moderate | cross-check did not run or did not finish, or no type model | none |
  | Low | cross-check `divergent` and the flag stands | 0.453 |
  | Very low | method `keyword` | none ("not measured") |

  The Legal-BERT score and the margin have no threshold today, so neither feeds a word.
- Errors are stored as exception class and HTTP status only. Pruning is a delete on write, at most once an hour per instance.
- `run_trace` has RLS on with no policies and no foreign key to `spend_event` (runs with no paid calls write no spend row).
- A failed trace write is logged (run id and exception class) and never fails the request.

## Trace schema (version 1)

The same object is returned as `trace` and stored in `run_trace.trace`. It never holds draft text.

```json
{
  "schema": 1, "run_id": "uuid", "route": "/analyze",
  "outcome": "ok | model_unavailable | error",
  "error": null,
  "contract": {"id": "uuid", "part": 3, "parts": 9},
  "input": {"chars": 11840, "sha256": "hex"},
  "models": {"type": "encoder:legal-bert-base-cuad", "embed": "alibaba/qwen3-embedding-0.6b", "crosscheck": "jev-1.14.0",
             "pattern_version": 1, "estimates_run": "SYNTHETIC-outcomes:2026-12-03", "deployment": "local"},
  "thresholds": {"floor_sim": 0.4, "typical_sim": 0.6, "min_words": 6, "max_crosschecks": 40, "crosscheck_wait_s": 12},
  "path": "embedding | type_only | keyword | memory_keyword | null",
  "fallback_reason": "null | no_estimates | no_embedder | spend_cap | credit_out_402 | no_type_model",
  "ms_total": 1234,
  "run_steps": [{"step": "segment", "ms": 2, "clauses": 31}, {"step": "embed_batch", "ms": 410, "n": 27},
                {"step": "key_terms", "ok": true, "parties": 2, "dates": 1, "amounts": 1}],
  "clauses": [{
    "position": 4, "start": 1820, "end": 2264, "chars": 444, "words": 71, "sha256": "hex",
    "steps": [
      {"step": "segment", "result": "pass"},
      {"step": "prefilter_floor", "result": "pass"},
      {"step": "type_model", "label": "Cap On Liability", "score": 0.93, "backend": "encoder:legal-bert-base-cuad", "ms": 61},
      {"step": "family_match", "result": "pass", "pattern_id": 12, "similarity": 0.81, "margin": 0.08, "ms": 9},
      {"step": "gate_force_majeure", "result": "pass"},
      {"step": "gate_typical", "result": "pass", "unusual_wording": false},
      {"step": "crosscheck", "status": "verified", "votes": {"jev": "Cap On Liability"}, "held_out_accuracy": 0.894, "ms": 840},
      {"step": "gate_weak_and_rejected", "result": "pass"}
    ],
    "outcome": {"flagged": true, "method": "embedding", "clause_type": "Cap On Liability", "pattern_id": 12,
                "unusual_wording": false, "synthetic_outcomes": true, "abstain_reason": null}
  }]
}
```

- `error` when not null: `{"class": "ModelUnavailable", "stage": "embedding | type_model", "cause_class": "HTTPStatusError", "status": 500}`.
- Gate steps carry `result` `pass` or `abstain`; an abstaining step carries `why`. Abstain reasons (also
  `outcome.abstain_reason`): `too_short`, `below_floor_any_type`, `no_family_of_type_at_floor`, `no_family_above_cut`
  (no type model), `no_estimate`, `force_majeure_guard`, `crosscheck_rejected`, `no_keyword`, `no_family_of_type`.
- `crosscheck.status`: `verified`, `divergent`, `single_model`; with `reason` when it did not run or finish.
- Every clause entry has `position, start, end, chars, words, sha256, steps, outcome`. Steps may be missing when a test
  stubs a method; the plain function must not crash on a missing step.

## Plain output

`api/plain.py`: `render(trace) -> {"run": {...} | None, "clauses": [{"headline", "confidence", "text", "notice"}, ...]}`.
Pure: no I/O, no clock, no environment. `run` is set for run-level events (model outage, error, spend cap, wording
comparison unavailable, key words only) as `{"headline", "text", "next"}`.

The API adds `plain` to each flag (`/score`: top level; `/analyze`: `clauses[i].flag.plain`), `plain_run` and `trace`
at the top level, and on a 503 keeps `detail` byte-identical and adds `run_id` and `plain`.

Sentences (templates). `{type}` is `_type(label)` in `api/plain.py`: the label in lower case with its article and a short
plain gloss from `_GLOSS`, for example "a cap on liability clause (terms that limit how much a party can be made to pay if
something goes wrong)". A label with no gloss is shown bare ("a zzz clause"); a missing label reads "a clause type we
track". `{other}` is the same for the second reading's label, or "something else" when there is none. Every label the
repo can emit has a gloss (`api/tests/test_plain.py::test_label_coverage`). `{acc}` is the measured accuracy as a whole
percentage; text in square brackets appears only when that accuracy is measured.

| Case | Text |
|---|---|
| High | "This looks like {type}, and two independent readings of the clause agreed on its type[; in tests on public contracts that kind of result was right {acc}% of the time]. Its wording is close to a known group of real clauses." |
| Fairly high, unusual | "This looks like {type}, and two independent readings of the clause agreed on its type[ ({acc}% right in tests on public contracts)]. It is worded unlike the real clauses we hold, so the comparison to known wording is loose." |
| Fairly high, type only | "This looks like {type}, and two independent readings of the clause agreed on its type[ ({acc}% right in tests on public contracts)]. We could not compare its wording this time, so the sample wording in the details is the most common wording of this type, not a match to your draft." |
| Moderate | "This looks like {type}, but a second, independent reading of the clause type {did not finish this time / was skipped because this month's budget for paid checks is used up / was skipped because the service was busy / was skipped because this section already had many flagged clauses}, so this rests on one reading only." plus the wording sentence for the method |
| Moderate, no type model | "This looks like {type}, but only the comparison of its wording with real clauses ran this time, so this rests on that comparison alone." plus the wording sentence for the method |
| Moderate, wording sentence | Close: "Its wording is close to a known group of real clauses." Unusual: "It is worded unlike the real clauses we hold, so the comparison to known wording is loose." Type only: "We could not compare its wording this time, so the sample wording in the details is the most common wording of this type, not a match to your draft." Any other method: none. |
| Low | "This looks like {type}, but a second, independent reading of the clause type took it for {other}. In tests, when the two readings disagreed, the first was right {acc}% of the time, so this is worth a lawyer's look." |
| Low, accuracy not measured | "This looks like {type}, but a second, independent reading of the clause type took it for {other}. Worth a lawyer's look." |
| Very low | "This may be {type}, but our main checks were not available, so this rests only on key words in the text. Treat it as a prompt to look, not a finding." |
| Abstain, default | "Nothing flagged here. This clause does not closely resemble any of the clause types we track." |
| Abstain, too short | "Not checked: this is a heading or a fragment too short to assess." |
| Abstain, typed but no family | "Nothing flagged here. It reads as {type}, and we have no similar real clause of that type on file to compare it with." |
| Abstain, cross-check rejected | "Nothing flagged here. Our first reading of the clause type suggested {type}, but a second, independent reading disagreed and {its wording gave no strong match to real clauses / its wording could not be compared with real clauses}, so we are not flagging it." |
| Abstain, force majeure | "Nothing flagged here. This reads as a clause about events outside the parties' control, not a limit on liability." |
| Notice (flagged, synthetic) | "The dispute and loss figures for this clause are made up: we invented them to show how the tool will work, and they are not based on real disputes. Do not rely on them for any decision." |
| Run: model outage | Headline "We could not check this text". "A service we rely on to read the text is not available right now, so nothing was guessed." Next: "Please try again in a few minutes." |
| Run: error | Headline "We could not check this text". "Something went wrong on our side before the check finished, so nothing was guessed." Next: "Please try again. If it keeps happening, send us the reference below." |
| Run: spend cap | Headline "Running with fewer checks". "This month's budget for paid checks is used up, so wording was not compared with real clauses and the second, independent reading of each clause type was skipped. Results are less certain until next month." |
| Run: wording comparison unavailable | Headline "Running with fewer checks". "The wording comparison is not available right now, so clauses were identified by type only. Results are less certain." |
| Run: key words only | Headline "Running on key words only". "Our main checks are not available right now, so results rest only on key words in the text. Treat them as prompts to look, not findings." |

Every clause text, notice, run text and next step is at most two sentences. The model-outage and error run texts are one
sentence each, because on a failed part the browser puts one sentence in front of them. No plain string carries a digit
other than a measured percentage. No plain string may contain a model name (Legal-BERT, Jev, ScaleDown, Qwen), "cosine",
"embedding", "margin" or "SYNTHETIC".

Browser-only (`clientPlain.ts`): progress "Checking your text. This usually takes a few seconds." for a single part and
"Checking your contract: {done} of {total} sections done. Long contracts take about a minute." for several. A failed part
of a long contract shows the headline "We could not finish checking this contract" and the text "We check a long contract
in sections, and section {k} of {n} could not be checked, so we stopped and show no results, because a partly checked
contract could be mistaken for a full one.", followed by the server's `plain.text` when the failed response carries one.
Otherwise a server `plain` with a headline and text is shown as given; failing that, the wording follows the HTTP status:
401 or 403 "You are not signed in for this action" / "The server refused the request."; 413 or 422 "This text could not
be sent" / "It is empty or too long for one check."; 429 "Too many requests" / "The service is busy."; no connection "We
could not reach the service" / "Your text was not checked."; anything else "Something went wrong" / "Your text was not
checked.". On the Wording Explorer, Review queue and Firm Beta pages, any failure but a 401 or 403 reads "Something went
wrong" with the server's `detail`, or "The request did not go through." when there is none. The next step is the server's
`plain.next`, else the status advice ("Check your review token and try again.", "Shorten the text or split it, then try
again.", "Wait a minute and try again.", "Check your connection and try again."), else "Please try again."; the last
fallback adds "If it keeps happening, send us the reference below." when there is a reference. The status code and run id
are not in the sentences: the block ends with "Reference: {run id, or the HTTP status and its text}" when either exists.

## Storage

```sql
CREATE TABLE IF NOT EXISTS run_trace (
  run_id uuid PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), route text NOT NULL,
  contract_id uuid, part int, parts int,
  outcome text NOT NULL, clauses int NOT NULL, flagged int NOT NULL, ms_total int NOT NULL,
  deployment text, trace jsonb NOT NULL);
```

Indexes on `at` and `contract_id`; RLS on, no policies. Estimated size: under 100 KB per 95k-character contract, under
20 MB at 200 contracts a month with 30-day retention (estimate; the hosted database size was not measured).

## UI

Default card: section heading, plain headline with a confidence chip, the plain text, the made-up-figures notice and, under
it, one line: "The figures show a pattern across contracts, not that this clause causes disputes or losses." One click:
`<details>` "Show the detail and how we got here", holding today's card unchanged and a list of the clause's trace steps
with timings and the run reference.

Contract view, in order: a run banner when `plain_run` is set; the summary "We checked {N} {clause|clauses}. {X} {is|are}
flagged for a closer look and {Y} {is|are} not."; plain tiles "Clauses checked", "Flagged for a closer look" and "Not
flagged"; a plain card "Names, dates and amounts" (Parties, Dates, Amounts, each "None found" when empty; "We could not
pick out the names, dates and amounts for this contract." when extraction failed; then "We only show words that appear
exactly as written in your contract."); today's tiles and key-terms card, byte-identical, inside a closed
`<details class="contract-detail">` labelled "Show the detail for the whole contract"; then one card per clause.

The failure block (`role="alert"`) is a sibling placed before the `role="status"` region, not inside it.

## Left to the builder

Exact function names inside `pipeline/trace.py`, CSS, the wording of step labels in the "how we got here" list, and test
fixtures, within the schema, the templates and the invariants above.
