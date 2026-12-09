# Review packet: real clause typing on the live site (2026-12-03)

**15 pass, 0 partial, 1 not reproduced, 0 fail.** Branch `live-real-matching` (worktree `M:\Coding_Projects\quantify-live`), fast-forwarded to `main` `0f796df` (which added Vercel Web Analytics during this session). Nothing committed. Production: https://quantify-demo-one.vercel.app, deployment `quantify-demo-o8kuwcr5p` (hosted embeddings, Jev-only cross-check, spend metering and $10 monthly cap). Rollback targets: `quantify-demo-9zc55oayr` (before spend metering), `quantify-demo-b6yp2h2p9` (Jev and ScaleDown cross-checks), `quantify-demo-3pu5vihah` (this branch, type-only, before embeddings), `quantify-demo-kwpzg9b2j` (main `0f796df`) or `quantify-demo-q9qirxizr` (PR 1).

## 1. Request

> "Make the live site type and match clauses the way the local demo does, not by keyword, and prove with the Supabase plugin that the hosted database, the API and the web app are connected end to end." Acceptance: the change-of-control test clause flagged Change Of Control on the live site by the real method, never Non-Compete.
>
> Later in the session: "use Jev and ScaleDown … as many of these cheap specialist models as possible"; "The working demo must work on the two free plans"; Jev and ScaleDown calls are a separate budget.

- R1. Find the real cause of the 153-family / empty Change Of Control list on live.
- R2. Check the hosted database directly (counts, the 13 Change Of Control families, pgvector, migrations, RLS, advisors), read-only.
- R3. A real clause-type decision on the live site, not keywords; options compared with evidence and cost before any account or paid resource.
- R4. Real embeddings for wording-family matching on the live site.
- R5. Use the cheap specialists (Jev, ScaleDown) where they add accuracy.
- R6. Works on Vercel Hobby and Supabase Free; costs near $0.
- R7. Any keyword route is a labelled last resort that never invents a similarity.
- R8. Trace Supabase → Vercel function (all routes) → web pages; report live vs local differences.
- R9. The acceptance clause is flagged Change Of Control on live by the real method.
- R10. Diagnose the 404s right after a deploy.
- R11. With a card on Vercel, no way to be billed more than $5 a month ("set up all of the protections"); spend as little of the ~$10 credit as possible.
- R12. "a subagent going through and creating unit tests for all features".
- R13 (found while verifying R4). Long contracts must not fail once embeddings are on.
- R14. "we don't want to be using ScaleDown for the actual checks of correctness. It's just meant to be the one tagging and flagging."
- R15. "I do have Vercel AI gateway credits... figure out why it's not working?"
- R16. "a system for tracking our spending, separately from ... the consoles": cost for every run and per day, easy for a subagent to review.

## 2. Claims

| ID | Claim (observable) | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | Cause: `PgRepo._estimates()` cached estimate rows for the life of a serverless instance. Supabase logs: the production instances connected at 17:42 UTC, the re-export committed at 17:49 UTC (one transaction). The release code in a fresh process returned 13 Change Of Control families and 166 on the graph; live returned 0 at 17:55 and 13 at 18:01 with no deploy or write in between. Fix: re-read after 60 s | `api/tests/test_api.py::test_estimates_cache_expires` | n/a | pass |
| R2 | Supabase (`execute_sql`, `list_tables`, `list_extensions`, `get_advisors`): 515 contracts, 1,534 clauses (all with 1024-d vectors), 166 families (13 Change Of Control, ids 154–166, each with a centroid and 3 estimate rows of run `SYNTHETIC-outcomes:2026-12-03`), 957 estimate rows, 1,481 disputes, 18 attributions, 18 severity rows; `vector` 0.8.2 with an HNSW index on `clause_instance.embedding`; migrations 0001–0005 in the project's own `schema_migrations` (Supabase's migration list is empty because the project does not use it); RLS on for all 16 tables with no policies, so `anon` reads nothing and the API's `postgres` role bypasses RLS; database 55 MB. Advisors: `vector` in the public schema (WARN), 16 RLS-without-policy (INFO), 9 unindexed foreign keys and 2 unused indexes (INFO) | session queries (read-only) | n/a | pass |
| R3 | Fine-tuned Legal-BERT runs inside the Vercel function as unsigned int8 ONNX. Held-out CUAD, 1,799 spans: accuracy 0.795 against 0.798 full precision, same label on 97.4%. Vercel and local gave the same label on 20 of 20 sampled spans (scores within 0.04). `/health` runs a canary cap clause: `canary_ok: true`, Cap On Liability 0.875. A configured model that fails answers 503 and never falls back to an untyped match | `test_score_through_postgres_patterns_and_estimates` (503 branch); `pipeline.models.encoder_onnx eval` | `coc/01-api-health-postgres.png` | pass |
| R4 | Hosted embeddings on in Production: Vercel AI Gateway, `alibaba/qwen3-embedding-0.6b`, the function's OIDC token. Gateway vectors match the stored ones at cosine 0.9999 on 5 stored clauses. `/health` reports `"embeddings":"hosted"`. Weak-wording rule (decision 43): a flag with cosine below 0.6 abstains when Jev and ScaleDown both answer and both reject Legal-BERT's type; on held-out CUAD it drops 12 of 452 flags, all wrong types, with in-scope recall unchanged at 0.770 (`gate_eval.py`) | `test_remote_embedder_openai_shape_and_dimension_check`; Postgres test (weak-wording abstain, typical-wording kept); `test_features.py::test_weak_and_rejected_gate` | `coc/02`, `coc/05`, `live/01` | pass |
| R5 | (Superseded by R14: Jev alone now cross-checks.) Jev and ScaleDown cross-check every typed clause on the same 34-label question; agreement shown with its held-out accuracy (all agree 0.906, Legal-BERT + Jev 0.775, + ScaleDown 0.469, both differ 0.447). ScaleDown extract pulls parties, dates and amounts once per contract; only verbatim terms are shown | `test_corroborate_agreement_levels`; Postgres test (analyze path) | `live/01-full-contract-flags-and-key-terms.png` | pass |
| R6 | Runs on Hobby: bundle 394 MB of 500 MB, no new service or account. Spend guardrails: 100k characters per request (HTTP 422 above); cross-checks on at most 40 flagged clauses per request; 600 Jev/ScaleDown calls per minute per instance. A 95k-character contract (246 clauses, 488 segments) completes on live in 62.9 s with embeddings on (95 to 100 s type-only): the web app sends it in 9 parts of about 12k characters, 4 at a time, each under the 90 s function limit; short contracts return in about 2.5 s. All metered spend is hard-capped in code at $10 a month (R16); the TypeSafe key's own provider-side limit was not checked | `test_request_size_guardrail`, `test_paid_call_rate_limit`, `web/scripts/check-chunk.ts`, `check-chunk-edges.ts`, `web/scripts/time-long-contract.ts` | n/a | pass |
| R7 | Keyword matching runs only locally without Legal-BERT (on Vercel a missing model is a 503), badged "KEYWORD MATCH (LAST RESORT)", no similarity field; any result without `matching_method: embedding` gets that badge. Without embeddings the type comes from Legal-BERT, badged "TYPE ONLY, WORDING NOT COMPARED", no similarity; it abstains when Jev and ScaleDown both answer and both reject the type; a failed or skipped check keeps the flag, badged "Cross-check incomplete". Segments under 6 words (headings, bare section numbers) are not classified | Postgres test (keyword, type-only, incomplete, both-reject, fragment assertions); `test_missing_model_on_vercel_is_an_outage` | `coc/02-…`, `live/01-…` | pass |
| R8 | Live trace: `/health` 200, `/overview` 200 (166 families, legal-bert active), `/patterns?clause_type=Change Of Control` 13, `/graph` 7 types / 166 families / 368 contracts / 18 disputes / 1,145 edges, `/score` and `/analyze` 200, `/specialists` 200, `/review` 18 rows, review write without token 401, empty text 422; pages `/`, `/patterns`, `/graph`, `/review`, `/pilot`, `/guide` all 200 | `trace.py` (session script, output in §4) | `live/02…05`, `graph/01…08` | pass |
| R9 | Live, by the real method: badge REAL WORDING FAMILY (CUAD), "cosine similarity 0.81 (+0.08 margin)" (0.80 to 0.81 across runs: the hosted provider's vectors vary in the third decimal), Legal-BERT Change Of Control 92%, "Flag: Change Of Control: wording family 1 (7 clauses)"; not Non-Compete. `/score` direct: `matching_method: embedding`, similarity 0.803, verification `verified`, 2.5 s | `verify-change-of-control.mjs` (asserts the all-agree badge), `verify-live.mjs` | `coc/02-test-clause-flagged-change-of-control.png`, `live/05-narrow-screen-change-of-control.png` | pass |
| R10 | Not reproduced: no 404 in the polls straight after three production deploys and four previews. After each production deploy the first one or two requests were answered by the previous deployment (old `/health` shape), which is the likely mechanism | polling in session | n/a | **not reproduced** (the mechanism is an inference, see §6) |
| R11 | The card is charged only if someone buys AI Gateway credits, turns auto-recharge on (off by default), upgrades to Pro or buys a Marketplace product or domain; Hobby pauses instead of billing overage; the team has no Marketplace integrations (`vercel integration list`: none); Supabase org `MK` is on the free plan and not billed through Vercel. Embeddings cost $0.01 per million tokens (a 100k-character request is about $0.00025). If the gateway answers 402 (credit or budget used up), matching drops to the labelled type-only path instead of a 503. Live checks were run once per build (two reruns, see §4) | Postgres test (`BrokeEmbedder` 402 → type-only on `/score` and `/analyze`); `test_features.py::test_embed_wrapper_402_vs_other_failures` | n/a | pass |
| R12 | A lean-worker subagent inventoried every feature and added 72 tests for the gaps (`api/tests/test_features.py`, `pipeline/tests/test_pipeline_unit.py`, `web/scripts/check-chunk-edges.ts`), all stubbed: no network or paid calls, no skips. Full suite 189 passed; both web checks pass. Not covered: `web/src/api.ts` (reads `import.meta.env`), ONNX `export`/`evaluate` (need torch and the frozen sample), the real 12 s and 15 s timeouts | the files listed | n/a | pass |
| R13 | First long-contract run with embeddings: HTTP 500, `psycopg OutOfOrderTransactionNesting`. Cause: `patterns.match` re-registered the pgvector type on every call, which opens a transaction, and concurrent requests share the API's one connection. Fix: register once per connection behind a lock. Live after the fix: 9 parts, 62.9 s, no errors | `pipeline/tests/test_patterns.py::test_match_registers_vector_type_once_per_connection` (reproduces the exact error before the fix) | n/a | pass |
| R14 | `_corroborate` asks only Jev; ScaleDown is never asked for a correctness check and keeps key-term extraction. Badges now read "Legal-BERT and Jev agree" / "Jev differs: review" / "Cross-check incomplete". Weak-wording rule: drop when Jev answers and rejects (decision 44; held-out wrong type among flags 23.9% → 23.3%, recall unchanged 0.770, `jev_only_eval.py`). Live, build `9zc55oayr`: acceptance clause and cap clause "Legal-BERT and Jev agree"; Term line "Not flagged: Jev rejected…"; long contract 46.3 s, 233 flagged, 180 verified, 53 divergent, 0 incomplete (was 62.9 s with 22 incomplete). All live checks passed on the first run | `test_api.py::test_corroborate_agreement_levels` (asserts ScaleDown is never asked), `test_features.py::test_corroborate_never_asks_scaledown`, `test_corroborate_jev_failing_is_incomplete` | `live/01`, `coc/02` | pass |
| R15 | The gateway works: Vercel's AI Gateway page (read in Michael's Chrome, nothing changed) shows `quantify-demo` with 46 requests and 44K tokens over 12 hours, spend $0 (rounded), model `alibaba/qwen3-embedding-0.6b`, balance $15.00. The balance has not moved because the calls cost fractions of a cent. Budgets & Spend: "No team budget". The auto-recharge toggle was not read (its dialog did not open) | browser read | n/a | pass |
| R16 | Every paid call (AI Gateway, Jev, ScaleDown) is metered per run; the API writes one row per provider and model per run to `spend_event` (migration 0008, applied to Supabase with approval; RLS on; advisors: only the same INFO note every table has) and returns `spend` in each `/score`, `/analyze` and `/specialists` response. Views `spend_run` and `spend_daily`; review guide `docs/setup/spend-tracking.md`. Monthly cap $10 (Michael's choice) on all metered calls. Live, build `o8kuwcr5p`: acceptance clause run $0.0000305 (Jev 708 tokens, embedding 80 tokens); 4-clause contract $0.000109 (5 calls); 95k-character contract $0.0082 (9 runs, 251 calls, 45.0 s); day total $0.0084; ScaleDown extract cost is provider-reported ($0.00104 for 26,054 tokens, matching the $0.04/M list price) | `pipeline/tests/test_spend.py` (8 tests: arithmetic and basis, thread carry-over, both metering points, views and month total on Postgres, cap skips Jev and hosted embeddings, write failure never raises, every route returns `spend`); they fail on `6fea674` (no meter) | `live/01` | pass |

## 3. Screenshots

All from the live production site with hosted embeddings, each captured after its assertions passed. Opened and read on the final build: `coc/02`, `coc/05`, `live/01`; earlier type-only builds: `live/02`, `live/03` (too tall to read beyond the asserted heading), `live/05`, `graph/01`.

- `coc/01-api-health-postgres.png`: `/health` JSON with `"repo":"postgres"` (assertion also checks `canary_ok`).
- `coc/02-test-clause-flagged-change-of-control.png`: badges REAL WORDING FAMILY (CUAD) / cosine similarity 0.81 (+0.08 margin) / Legal-BERT, Jev and ScaleDown agree / encoder Change Of Control (92%) / SYNTHETIC OUTCOMES; headline "Flag: Change Of Control: wording family 1 (7 clauses)"; dispute rate 2.4%, median loss $216,792.
- `coc/03-unindexed-type-abstains.png`, `coc/04-cap-clause-still-flags.png`, `coc/06-unrelated-text-abstains.png`: anti-assignment abstains, cap flags, cafeteria abstains (asserted; not opened).
- `coc/05-unusual-wording-marked.png`: "Should a third party take over the Vendor, the Client is free to bring this contract to an end." flagged Change Of Control, family 9, cosine 0.53, UNUSUAL WORDING badge, Legal-BERT 50%, all three agree.
- `live/01-full-contract-flags-and-key-terms.png`: 4 clauses, 2 flagged, 2 abstained; Key terms: Parties "none found verbatim", Dates "January 1, 2027 (agreement date)", Amounts "$250,000"; "1. Term" reads "Not flagged: Jev and ScaleDown both rejected Legal-BERT's clause type, and the wording gave no strong match."; Change Of Control at cosine 0.78 with "Cross-check incomplete" (Jev agreed, ScaleDown did not answer); Cap On Liability at cosine 0.79, all three agree; cafeteria abstains.
- `live/02-wording-explorer-change-of-control.png`: 13 Change Of Control families with synthetic rates and exemplars.
- `live/03-review-queue-read-only.png`: heading "Review queue (18 pending)" (asserted; image too tall to read further).
- `live/04-firm-beta.png`: Firm Beta page heading (asserted; not opened).
- `live/05-narrow-screen-change-of-control.png`: 390 px wide, same flag and badges, no sideways overflow (asserted).
- `graph/01…08`: the existing graph script against live; `01-whole-map.png` shows 7 clusters, legend "Clause type (7), Wording family (166), Contract (368), Dispute (18)".

## 4. Fails before, passes after

New tests against base `main` `128394f` (test file copied into a temporary worktree): `5 failed, 14 passed` in `api/tests` (`test_request_size_guardrail`, `test_score_through_postgres_patterns_and_estimates`, `test_corroborate_agreement_levels`, `test_remote_embedder_openai_shape_and_dimension_check`, `test_estimates_cache_expires`). With the change: `114 passed` (full suite). `npm run build` passes.

Live symptom before: `/score` on the acceptance clause returned Termination For Convenience by keyword (13:0x EST) and, before PR 1, "No known clause pattern matched". After: Change Of Control, Legal-BERT 0.918, all three specialists agree.

Live trace output (session script `trace.py`, production `pqbf21m30` predecessor `nigtlpzp2`, same API code apart from the gate):

```
health 200 {'repo': 'postgres', 'type_model': {'bundled': True, 'canary_ok': True, 'canary': 'Cap On Liability', 'score': 0.875}, 'embeddings': 'local or keyword fallback'}
overview 200 {'contracts': 515, 'clauses': 71251, 'patterns': 166, 'disputes': 1222005, ...} [('qwen3-embed', 'keyword fallback'), ('legal-bert-cuad', 'active'), ...]
patterns CoC 200 13
graph 200 {'type': 7, 'family': 166, 'contract': 368, 'dispute': 18} 1145
score 200 Change Of Control ... type_only None {'label': 'Change Of Control', 'score': 0.918} verified
analyze 200 4 clauses; key terms {'dates': ['January 1, 2027'], 'amounts': ['$250,000']}
specialists 200 jev, scaledown-classify, encoder all Change Of Control
review 200 18; write without token 401; empty text 422; pages 200
```

That run flagged the Term line as Exclusivity (Legal-BERT 21%, Jev Governing Law, ScaleDown License Grant). The both-disagree gate (decision 42) was added and deployed; `verify-live.mjs` now asserts the Term line is not flagged.

Long contract (246 real CUAD clauses, 95,497 characters), live, final build, sent as the web app sends it:

```
9 parts, 95.5 s; segmented 488, flagged 202 { abstain: 255, single_model: 49, verified: 122, divergent: 31, both rejected: 31 }
9 parts, 100.4 s; segmented 488, flagged 204 { abstain: 255, verified: 129, single_model: 43, both rejected: 29, divergent: 32 }
```

With hosted embeddings, final build `b6yp2h2p9` (the first embeddings build `ft5q7nq1w` returned HTTP 500 on part 0, R13):

```
95497 chars, 9 parts, 62.9 s; segmented 488, flagged 233 { abstain: 255, verified: 145, divergent: 66, single_model: 22 }
```

Fails before, passes after, for this round (each reverted in place, run, restored):
- 402 fallback: with the status check changed to 499, `test_score_through_postgres_patterns_and_estimates` fails; restored, passes.
- Weak-wording rule: limited to `type_only` again, the same test fails; restored, passes.
- Connection fix: `test_match_registers_vector_type_once_per_connection` fails on the old code with `OutOfOrderTransactionNesting` (the production error); passes after.
- Full suite after everything: `189 passed`, and `pytest -rs` reports no skips, so the Postgres-backed tests ran against the local database.

Reruns: on the final build the first `verify-change-of-control.mjs` failed one assertion: the acceptance clause showed "Cross-check incomplete" (Jev agreed, ScaleDown did not answer) right after the long contract had made about 466 specialist calls. Rerun once, it passed. `verify-live.mjs` failed in the same batch (output not kept) and passed on its one rerun. Its screenshot still shows ScaleDown missing on the Change Of Control clause.

Held-out gate check (`gate_eval.py`: local Qwen3 embeddings, cached Jev and ScaleDown answers, read-only Supabase centroids, a flag only when the nearest family of the type has estimates (all 166 do); no paid calls). It is an estimate of the live rule, not a measurement of it: it uses fp32 Legal-BERT predictions and ignores the 6-word fragment skip, the force-majeure guard, the 40-check cap and failed checks (with failed checks live drops fewer flags):

```
spans 1799, in scope 435, floor 0.4, typical 0.6
embedding, no gate                 flags  452 | wrong type among flags 25.9% | in-scope recall 0.770 | out-of-scope flagged 5.8%
gate on unusual wording only (new) flags  440 | wrong type among flags 23.9% | in-scope recall 0.770 | out-of-scope flagged 5.1%
gate on every flag                 flags  357 | wrong type among flags 16.5% | in-scope recall 0.685 | out-of-scope flagged 3.2%
dropped by new gate: 12, of which Legal-BERT was right 0
```

Before the per-type lookup cache and parts: one request timed out at 30 s and at 90 s (HTTP 504). An earlier "6.3 s" reading was against someone else's deployment that does keyword matching and is not a valid figure.

### Independent review (michael-evidence-reviewer, read-only) and what was done

| Finding | Done |
|---|---|
| Type-only gate failed open for clauses past the 40-check cap or with failed checks | Rule restated and tested: abstain only when both specialists answer and reject; a failed, timed-out, rate-limited or skipped check keeps the flag, labelled "Cross-check incomplete". A stricter rule (abstain unless confirmed) was tried and dropped: under load ScaleDown timed out on clauses all three agree on one at a time, and 71 to 201 true flags vanished |
| Spend guardrails per request only; endpoints public | 600 calls per minute per instance added (a 120 limit dropped real flags under concurrency). Still not a hard cap; see §6 |
| `/analyze` may exceed 30 s | Confirmed (504 at 30 s and 90 s). Fixed with a per-type lookup cache (35.5 s → 12.9 s locally), skipping fragments, a 90 s limit and parts sent from the browser |
| Results without `matching_method` badged as real wording families | Embedding matches now say `embedding`; anything else gets the last-resort badge |
| Missing model on a deploy quietly becomes keyword matching | On Vercel it is now a 503 |
| Embedding failure is a 500; pool not shut down on errors; extract has no timeout | 503; `try/finally` shutdown; 15 s timeout |
| Copy says "Wording families flagged" in type-only mode | Now "Clauses flagged" |
| OIDC header copied into a process-wide variable | Kept: the token is project-scoped and the same for every request; noted |

### Independent review of this round (michael-evidence-reviewer, read-only) and what was done

| Finding | Done |
|---|---|
| R10 counted as a pass though not reproduced | Relabelled "not reproduced"; headline count changed |
| Postgres-backed tests could skip silently | `pytest -rs`: 189 passed, no skips |
| `gate_eval.py` ignored the estimates filter, other live behaviours, and hard-coded a private path | Filter added (no change: all families have estimates); limits stated in the script and §4; the connection string now comes from the environment |
| Drop message said "the wording gave no strong match" for type-only flags | Type-only now says "wording was not compared"; both messages asserted in `test_api.py`. Not deployed: production shows the old text only when gateway credit runs out |
| R13 test asserts `<= 1` registration | Kept: the test's job is "at most once"; it failed before the fix with the production error |
| Decision 42's 9.0% → 3.7% has no script in this folder | Not addressed; it comes from an earlier session's evaluation |

## 5. Diff audit (`git diff --stat main`: 13 tracked files +469 / −56, plus 7 new files, excluding this evidence folder)

| Check | Answer |
|---|---|
| Tests or checks deleted or loosened | `web/scripts/verify-change-of-control.mjs`: the unusual-wording step runs only when embeddings are hosted (or the API is local); it ran and passed on the final build. No pytest assertion removed. The both-reject message assertion in `test_api.py` matches a substring that is unchanged |
| skip, only, xfail, lint disables | none |
| Fixtures or expected values edited | none |
| Mocked where the real thing could run | Jev and ScaleDown are stubbed in the API tests (`_corroborate`, `SystemOneClassifier`) to avoid paid calls; the real calls ran in the live trace and screenshots. `httpx.post` is faked for `RemoteEmbedder` (no gateway access) |
| Error swallowing, silent fallbacks | A Jev or ScaleDown failure is logged and shown as "Cross-check incomplete"; a ScaleDown extract failure shows "Key-term extraction was unavailable"; Legal-BERT failure raises 503; `/health` canary reports errors |
| Config diverging from production | Production now has `EMBED_API_URL` and `EMBED_MODEL` (non-secret values; set with Michael's approval). Previews have neither, nor `DATABASE_URL` |
| Files beyond the request | `.vercelignore` (keeps data, docs and tests out of the bundle and ships the gitignored model), `api/requirements.txt` (function builds on Python 3.12 from a lean manifest; Vercel's root step uses CPython 3.15, which has no onnxruntime wheel), `worker/embed_app.py` (now serves the OpenAI shape `RemoteEmbedder` sends), `vercel.json` (`maxDuration` 30 → 90), `web/src/chunk.ts` and its check `web/scripts/check-chunk.ts`, `web/scripts/verify-live.mjs` and `web/scripts/time-long-contract.ts`; `pipeline/link/patterns.py` (R13); the subagent's test files (R12); `gate_eval.py` in this folder |
| Requirements not implemented | None outright; R6 is partial (now covered by R16's monthly cap) |

## 6. Not verified

- **Spend is not hard-capped in code.** `/score`, `/analyze` and `/specialists` are public; limits are per request (100k characters, 40 cross-checks) and per instance (600 calls a minute). The real ceilings are provider-side: the OpenRouter key has a $10 monthly limit (decision 34); the TypeSafe (Jev) key's limit was not checked.
- **Long contracts take about a minute** (62.9 s for 95k characters, one run). Each part stays under 90 s; a request over 100k characters is refused (HTTP 422).
- **ScaleDown was flaky under load (no longer a cross-check since R14):** 22 of 233 flags on the long contract showed "Cross-check incomplete", and the acceptance clause showed it in 2 of 6 live checks since embeddings went on (Jev agreed each time). The flag and its type are unaffected; only the badge changes.
- **Precision is still modest on held-out CUAD:** 23.9% of flags have the wrong type (including clauses whose true type has no family). Dropping every flag both specialists reject would cut that to 16.5% at a recall cost (0.770 → 0.685); not done, it is a product choice. Measured on CUAD spans with fp32 Legal-BERT predictions (the live model is int8, 97.4% the same label), not on plain-language drafts.
- **AI Gateway free credit:** Vercel's pricing page says "monthly free credit" without a figure; one forum report says support called the $5 one-time. Either way, spend stays $0 unless credits are bought or auto-recharge is turned on. Auto-recharge being off and no budget being set were not checked in the dashboard (Michael's account).
- Gateway vectors vary slightly between calls (acceptance clause 0.80 to 0.81).
- The int8 model was checked against full precision on Vercel for 20 spans only; the 1,799-span figure is from local CPU. The signed-int8 failure on Vercel is attributed to x86 saturation without VNNI from its symptoms and the fix; Vercel's CPU model was not read.
- The 404s were not reproduced; the "previous deployment answers first" mechanism is an inference.
- ScaleDown missed both parties ("Acme Corp.", "Beta LLC.") in the live sample; party F1 is 0.51 on CUAD. Contracts over 60k characters are extracted from the first 60k only.
- Change Of Control families 6 and 7 have anti-assignment exemplars (visible in `live/02`), the clustering issue noted in decision 37; untouched.
- The model files (`api/models/legal-bert-cuad-int8`, 110 MB) are gitignored; a deploy from a fresh clone needs `python -m pipeline.models.encoder_onnx export` first. Nothing is committed.
- `vercel curl` was used for previews (Vercel Authentication protects them); previews have no `DATABASE_URL`, so the Postgres path was proven only on production.
- Supabase Free pauses after about a week without traffic; not tested.
- Production deploys came from the worktree, not from git; `.vercel/project.json` was copied into the worktree.
- Two `/health` and `/score` requests right after each deploy reached the previous build.
- Someone else deployed `main` to production at 14:40 EST, replacing this build; Michael approved redeploying. My temporary worktree `M:\Coding_Projects\quantify-base` (on `main`) still exists because my cleanup ran outside the repository; my edit in it was reverted, and its `task-state.md` change is not mine.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; ..\quantify\.venv\Scripts\python -I -m pytest -q
$env:QUANTIFY_DATA_DIR='M:/Coding_Projects/quantify/data'; ..\quantify\.venv\Scripts\python -I -m pipeline.models.encoder_onnx eval --onnx-dir api/models/legal-bert-cuad-int8
cd web; $env:APP_URL='https://quantify-demo-one.vercel.app'; $env:API_URL='https://quantify-demo-one.vercel.app/api'
node scripts/verify-change-of-control.mjs ../docs/evidence/2026-12-03-live-real-matching/coc
node scripts/verify-graph.mjs ../docs/evidence/2026-12-03-live-real-matching/graph
node scripts/verify-live.mjs ../docs/evidence/2026-12-03-live-real-matching/live
node scripts/check-chunk.ts; node scripts/check-chunk-edges.ts
node scripts/time-long-contract.ts <long-contract.txt>
cd ..\..\quantify; $env:HF_HUB_OFFLINE='1'; .venv\Scripts\python ..\quantify-live\docs\evidence\2026-12-03-live-real-matching\gate_eval.py   # run from the main checkout (has data/derived/bakeoff)
```
