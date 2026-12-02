# Review packet: specialist-model demo (prompt 05)

Branch `claude/quantify-demo-specialist-models-b02342`, compared with base `1348a64` (`demo-stack-setup`). Nothing is pushed.

**Claims: 12 pass, 6 partial, 1 not done, 1 not run.** Partial and not-done rows are listed first under "Not verified".

## 1. Request

From the prompt 05 session brief: turn the skeleton into a working demo, with real models on real data, measured. Use small specialist models first for each of the five jobs; a frontier LLM is only a baseline. Later the user set the goal: "Create a working, fully functional demo of the program".

| ID | Requirement derived from the request |
|---|---|
| R1 | Postgres (runbook step 1) runs and holds the loaded data |
| R2 | `/score` matches by embedding against real wording-family patterns and reads `estimate` rows from Postgres |
| R3 | Unrelated text is not forced into a flag (abstain) |
| R4 | The review queue shows real dispute-to-clause proposals with verbatim evidence; approve, reject and edit persist |
| R5 | Loaders: one dispute per board decision; CourtListener, ICAT and Contractual Events load |
| R6 | Embed and rerank bake-off: Qwen3-Embedding-0.6B, BGE-M3, bge-reranker-v2-m3, Qwen3-Reranker; Kanon if keyed |
| R7 | Segment bake-off: Kanon 2 Enricher vs the rules splitter |
| R8 | Classify bake-off: fine-tuned RoBERTa-large (or DeBERTa) and Legal-BERT on LEDGAR and CUAD, vs Kanon and Lawma (Lawma swapped for Jev and Laya, agreed with Michael) |
| R9 | Extract bake-off: GLiNER2, NuExtract, a strict-JSON small decoder; every number verbatim |
| R10 | Explain: Saul-7B or a small Qwen, with template fallback |
| R11 | Jev, Laya and ScaleDown clients; Jev and Laya used for presence and type, linking, and severity bands |
| R12 | Licences recorded in `decisions.md`, checked at the source; licence gate and download ledger in `data/MANIFEST.md` |
| R13 | Judgement calls recorded in `decisions.md`; new logic has tests |
| R14 | Hard limits: no accounts or new keys; downloads under 5 GB each and 20 GB total; EDGAR only with a real user agent; untrusted data read with `python -I`; no Word, registry or trust-store changes |
| R15 | Commits on the branch; nothing pushed |
| R16 | The demo runs end to end in the browser |

## 2. Claims table

| ID | Claim (observable) | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | `/health` reports `"repo":"postgres"`; the DB holds 515 contracts, 71,251 clauses and 1,222,005 disputes (from the `load_all` output) | `pipeline/tests/test_core.py` DB tests (they skip without Postgres; 0 skipped in the run below) | 01 | pass |
| R2 | A liability-cap clause gets "Cap On Liability: wording family 31", cosine 0.81, the CUAD exemplar, a template diff, interval rows and `Model run: SYNTHETIC-outcomes:2026-12-02` | `api/tests/test_api.py::test_score_through_postgres_patterns_and_estimates`, `pipeline/tests/test_patterns.py`, `test_estimates.py` | 02 | pass |
| R3 | A cafeteria sentence returns "No known clause pattern matched this text closely enough." | `test_patterns.py::test_nearest_abstains_below_min_similarity` | 03 | pass |
| R4 | The queue shows 18 ASBCA proposals with highlighted evidence spans. Approve removes one, and after a reload it is still gone; the row reads `approved` in Postgres. Edit and 404 are covered by the test | `api/tests/test_api.py::test_review_flow_on_postgres`, `test_propose.py` (3 tests) | 04, 05 | pass |
| R5 | Same docket on different dates gives two rows; CourtListener (HTML stripped), ICAT and Contractual Events load | `pipeline/tests/test_loaders_more.py` (6 tests) | none | partial: CBCA texts are not parsed, 71 CourtListener rows are broken, `.ann` files are not loaded (decision 27) |
| R6 | ACORD pool nDCG@10: Qwen3-0.6B 0.634, + bge-reranker 0.686, + Qwen3-Reranker 0.699, BGE-M3 0.571 | `pipeline/tests/test_rerank.py` (6 tests) | none (results in `specialist-bakeoff-results.md`) | partial: Kanon skipped, no `ISAACUS_API_KEY` |
| R7 | Rules splitter with inline headings: integrity 0.732, locality 0.137 on 102 CUAD test contracts | `pipeline/tests/test_segment.py` (2 tests) | none | partial: Kanon 2 Enricher skipped, no key |
| R8 | LEDGAR micro-F1: RoBERTa-large 0.870, Legal-BERT 0.869, Jev 0.743, Laya 0.262. CUAD: 0.809, 0.798, 0.772, 0.490 | `pipeline/tests/test_encoder_cls.py` (4 tests), `test_systemone.py` (7 tests) | none | partial: DeBERTa not run, Kanon classifier not run (no key) |
| R9 | GLiNER2 party F1 0.805 on CUAD windows; regex amounts are 100% verbatim; amounts failing `number_in_source` are dropped | `pipeline/tests/test_extract_local.py` (14 tests) | none | partial: NuExtract and Qwen strict-JSON have only 3-document smokes |
| R10 | Qwen3-1.7B answered 44 of 60 pairs locally; the other 16 fell back to the template with a reason | `test_models.py::test_local_explainer_keeps_verbatim_quotes_and_falls_back` | none | pass (Saul skipped, decision 16) |
| R11a | Jev and Laya clients work; presence: Jev AUROC 0.985, Laya 0.731; linking uses Jev | `test_systemone.py` | 04 (Jev proposals) | pass |
| R11b | ScaleDown runs | `test_systemone.py::test_http_transports_skip_without_key` (skip path only) | none | not run: the OpenRouter key returns 401 "API key expired" |
| R11c | Jev or Laya assign severity bands | none | none | **not done** |
| R12 | Licence table in `decisions.md`; session weight ledger in `data/MANIFEST.md` | none (document) | none | pass |
| R13 | Decisions 14–31 recorded; 85 tests pass | full suite | none | pass |
| R14 | Total new downloads 15.6 GB; the largest is NuExtract at 4.43 GB; EDGAR not run; no sideload | none | none | pass (from the ledger and logs; not independently re-measured) |
| R15 | 13 commits on the branch, this packet's included (`git log 1348a64..HEAD`); working tree clean after the packet commit | `git log 1348a64..HEAD` | none | pass |
| R16 | The browser run of all four flows in one script, with assertions before each capture | `web/scripts/verify-specialist-models.mjs` | 01–05 | pass |
| R16b | The Word add-in builds and calls the same `/score` | `cd addin; npm run build` (exit 0) | none | partial: not run inside Word (trust store and registry change, left to Michael) |

## 3. Screenshots (real runs; each captured right after its assertions)

Script: `web/scripts/verify-specialist-models.mjs`, run against the live API (Postgres repo) on :8000 and Vite on :5173.

- `01-api-health-postgres.png`: the body reads `{"status":"ok","repo":"postgres"}`.
- `02-clause-matched-real-pattern.png`: "Flag: Cap On Liability: wording family 31 (10 clauses)", "cosine similarity 0.81". The exemplar is expanded ("COMPANYS' MAXIMUM LIABILITY..."). Shown: "Dispute rate 3.3% per contract-year (90% interval 2.6% to 4.0%)", "Median loss $303,462", a caveats list headed by the SYNTHETIC-outcomes caveat, and "Model run: SYNTHETIC-outcomes:2026-12-02".
- `03-unrelated-text-abstains.png`: the cafeteria sentence, with "No known clause pattern matched this text closely enough."
- `04-review-queue-asbca-proposals.png` (full page, 8,259 px tall): ASBCA proposals, each with a clause quote, a yellow evidence span and Approve, Reject and Edit. The count of 18 comes from the script's assertion, not from reading the image; at full-page scale the text is too small to count by eye.
- `05-approve-persists-after-reload.png`: after Approve and a reload, the first card is ASBCA 60647; the approved ASBCA 61932 card is gone. The script asserts the queue has one fewer card after the reload and that the id is no longer in `/review`. `web/scripts/restore_review_row.py` then asserted the row's status was `approved` in Postgres and set it back to `proposed`. Its output: "attribution 6: was approved in Postgres; restored to proposed". Afterwards the queue held 18 again.

## 4. Fails before, passes after

The new and changed test files were copied into a detached worktree at `1348a64` and run there with the branch's venv.

- Nine files fail at collection because their modules don't exist at base: `systemone`, `patterns`, `estimates`, `propose`, `segment`, `extract_local`, `loaders` (courtlistener/icat/events), `rerank`, `encoder_cls`.
- Files that import at base: `3 failed, 30 passed`. Failed:
  - `test_score_through_postgres_patterns_and_estimates` (no `pipeline.link.patterns`)
  - `test_local_explainer_keeps_verbatim_quotes_and_falls_back` (no `LocalExplainer`)
  - `test_get_embedder_accepts_repo_id`, with `KeyError: 'Qwen/Qwen3-Embedding-0.6B'`. This is the same error the live `/score` returned as HTTP 500 before the fix.
- `test_review_flow_on_postgres` ran red on the branch before its fix: `assert 1 == 0` at its last line. `PgRepo.update` committed, so the test's scratch schema survived its rollback. After the commit was removed it passes, and the leftover `scratch` schema was dropped (before 1, after 0).
- Branch, fresh run: `85 passed` (`pytest -q -rs`, no skips reported). `web` and `addin` builds exit 0.

## 5. Diff audit (`git diff --stat 1348a64`: about 50 files, +2,700 / −45)

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | One. `pipeline/tests/test_core.py::test_migrate_tracks_and_is_repeatable`: `== 2` became `== len(MIGRATIONS.glob("*.sql"))`. Migration 0003 was added; the assertion still requires every migration to be applied. `test_split_clauses` expected labels were updated for the inline-heading splitter (decision 25). |
| skip, only, xfail, lint disables | None added. `noqa` is used only for pytest fixture imports (F401/F811), lambdas (E731) and import order after env setup (E402). |
| Fixtures or expected values edited to match output | New fixtures only (`courtlistener`, `icat`, `contractual_events`), built from real-format samples. |
| Mocked where the real thing could run | Tests use `HashEmbedder` and `FakeClient` instead of Qwen and Jev, to stay offline and free. The real models ran in the bake-offs and in screenshots 02–05. |
| Catch-alls and silent fallbacks | `pipeline/models/encoder_cls.py`: `except Exception: pass` around `torch.cuda.empty_cache()` (clean-up only). `pipeline/models/laya.py`: `except Exception as e` turns into `BackendUnavailable` with the reason (it skips and says why). `api/repo.py get_repo` falls back to the in-memory repo when Postgres is down (existing behaviour; `/health` reports which repo is live). |
| Flags or config diverging | `USE_HUB_KERNELS=NO` (decision 22). `HF_HUB_OFFLINE=1` in `.claude/launch.json`. |
| Files the request did not need | `.claude/launch.json` (dev-server config for the preview), `web/scripts/restore_review_row.py` (puts back the row the screenshot run approves). |
| Requirements not implemented | R11c (severity bands with Jev or Laya). DeBERTa. Full NuExtract and Qwen extraction runs. Fine-tuned classifiers not wired into `/score`. |

## 6. Not verified, and deviations

- **Severity bands with Jev or Laya (R11c): not done.** Severity comes only from the SYNTHETIC PyMC fit.
- **Outcome numbers in the UI are SYNTHETIC.** No public data links clauses to dispute outcomes (decision 19). The UI and the caveats say so.
- **The link proposals are unchecked.** No lawyer has reviewed the 18. In screenshot 05, one card (ASBCA 62938) pairs a limitation-period clause with a decision about when a claim accrued; it may be a weak match.
- **Extraction accuracy for amounts and outcomes is unknown** (no gold). NuExtract and Qwen strict-JSON ran 3-document smokes only.
- **Kanon (all four jobs) and ScaleDown were not run** (no key, and an expired key). DeBERTa and Lawma were not run.
- **Word add-in:** builds only; not sideloaded or run in Word.
- **EDGAR:** not pulled; `EDGAR_USER_AGENT` is a placeholder.
- **Download total (15.6 GB)** is from the session ledger; not re-measured on disk.
- **Bake-off timings** are from a GPU shared with other jobs. There are no significance tests: 56 ACORD queries, single runs.
- The fine-tuned encoders (Legal-BERT is the pick) are saved but not used by `/score`; the matched pattern supplies the clause type.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; .venv/Scripts/python -I -m pytest -q -rs
cd web; npm run build; cd ..; cd addin; npm run build; cd ..
.venv/Scripts/uvicorn api.main:app --port 8000          # terminal 1 (Postgres up)
cd web; npm run dev                                     # terminal 2
cd web; node scripts/verify-specialist-models.mjs ../docs/evidence/2026-12-02-specialist-models
$env:PYTHONPATH='.'; .venv/Scripts/python web/scripts/restore_review_row.py <approved id printed by the script>
```
