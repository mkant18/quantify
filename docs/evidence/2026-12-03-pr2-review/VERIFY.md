# Review packet: PR 2 review fixes and the merge guard (2026-12-03)

**8 pass, 0 fail, 1 partial (R7, browser behaviour not exercised), 0 not run.** Branch `live-real-matching`, base for the
before/after runs `cbef313` (the PR head before this round). No screenshots: none of these changes alters a rendered page
(see §6). Post-merge production checks are reported in the session, not here.

## 1. Request

> "review, fix and merge https://github.com/mkant18/quantify/pull/2 … Fix (sonnet, one writer per file): only confirmed
> findings. Add a regression test for each bug fix and show it fails before the fix. … BLOCKING pre-merge check: determine
> … whether the Vercel project auto-deploys production from `main` via Git. … Do not merge until this is resolved."

Michael chose "vercel.json + guard" for the blocking check. Five read-only area reviews (sonnet) produced the findings;
`michael-evidence-reviewer` confirmed F1 to F6 against the source before any fix.

- R1. A merge to `main` must not put a model-less build into production.
- R2 (F1). A failed month-total read must not reopen the spend cap.
- R3 (F2). Metering must never fail a billed call or store a cost that disables the cap.
- R4 (F3). The pgvector type registration must be complete before any thread queries with a vector.
- R5 (F4). Non-finite model output must fail (503), never answer a label.
- R6 (F5). `/health` must not load the 110 MB model on every call.
- R7 (F6). When one part of a long contract fails, no further paid parts are sent, and old results are not shown.
- R8. Tests that passed on broken code are strengthened (embedding order, failure wrapping, registration count).
- R9. Tests can never make paid calls through keys inherited from the shell.

## 2. Claims

| ID | Claim (observable) | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | Vercel project is Git-connected with Production Branch `main` (`vercel project inspect`; the `Vercel` status on `0f796df` landed 43 s after the commit). `vercel.json` now sets `git.deploymentEnabled.main: false`, and the build script `vercel-build.sh` exits 1 when `VERCEL_ENV=production` and any of `model.onnx`, `weights-0.bin`, `weights-1.bin` is missing | guard run in `sh` four ways (§4) | n/a | pass (local simulation; Vercel's own behaviour is confirmed only by the merge, see §6) |
| R2 | After a good read of 9.9, a failing read returns 9.9, not 0; a never-read total stays 0 (no table before 0008: no cap, as documented) | `pipeline/tests/test_spend.py::test_month_to_date_keeps_the_last_total_when_a_read_fails` | n/a | pass |
| R3 | `record` with a string usage, a non-numeric, NaN, infinite or negative cost, or non-numeric tokens does not raise, counts the call and stores a finite cost ≥ 0; a priced model with no tokens and no cost is `unpriced`, not `list_price` | `test_spend.py::test_record_never_raises_and_never_stores_a_bad_cost` (6 cases), `::test_priced_model_without_tokens_or_cost_is_unpriced` | n/a | pass |
| R4 | A second thread's `_ensure_vector` returns only after the first thread's registration has finished | `pipeline/tests/test_patterns.py::test_ensure_vector_waits_for_registration_to_finish` | n/a | pass |
| R5 | `classify` raises on NaN, inf or -inf logits (the API wraps that into 503) | `pipeline/tests/test_pipeline_unit.py::test_onnx_classify_rejects_non_finite_logits` (3 cases); wrapping pinned by `api/tests/test_features.py::test_classify_encoder_wraps_failures_and_strips_heading` | n/a | pass |
| R6 | Three `GET /health` build the classifier once; a load that fails is retried on the next call | `api/tests/test_features.py::test_health_builds_canary_classifier_once_and_does_not_cache_failures` | n/a | pass |
| R7 | With 12 parts, 4 at a time and part 1 failing: no part starts after the failure, progress is not reported after it; happy path keeps part order and at most 4 in flight. `runContract` clears the previous contract's result at the start | `web/scripts/check-chunk-edges.ts` (runParts section) | n/a | partial: the pool logic is checked; the page itself (button state, cleared flags) was not exercised in a browser |
| R8 | Embedding rows are checked against their input index with one-hot vectors; a raising encoder must give `ModelUnavailable`; the registration count is exactly 1 | `test_features.py::test_remote_embedder_model_selection_ordering_and_unit_norm`, `::test_classify_encoder_wraps_failures_and_strips_heading`, `test_patterns.py::test_match_registers_vector_type_once_per_connection` | n/a | pass |
| R9 | An autouse fixture removes every provider key and `EMBED_API_URL` for each test | `conftest.py`; worker demonstration with three keys exported (a temporary test saw none of them) | n/a | pass |

## 3. Screenshots

None. See §6.

## 4. Fails before, passes after

Orchestrator's own run, source files reverted with `git stash` (`pipeline/spend.py`, `pipeline/link/patterns.py`,
`pipeline/models/encoder_onnx.py`, `api/main.py`), new tests kept:

```
== BEFORE   14 failed, 196 passed, 1 warning in 28.52s
== AFTER    210 passed in 27.01s        (pytest -q -rs api/tests pipeline/tests: no skips; database host localhost)
```

The 14: 8 in `test_spend.py` (F1, six F2 cases, unpriced), 1 race test and 3 non-finite cases, 2 health tests (those two
fail with `AttributeError` because the cached helper does not exist on the old code; with a no-op `cache_clear` stubbed in,
the worker got `assert 3 == 1`, three model builds for three requests). Baseline before any change: `197 passed`.

Workers' failing output, before each fix:

```
F1  assert 0.0 == 9.9
F2  AttributeError: 'str' object has no attribute 'get' | ValueError: could not convert string to float: 'abc'
    assert (1 == 1 and 0 <= nan) | assert (1 == 1 and inf < inf) | assert (1 == 1 and 0 <= -1.0)
    ValueError: invalid literal for int() with base 10: 'x' | 'list_price' == 'unpriced'
F3  assert False        (the second thread returned before registration finished)
F4  Failed: DID NOT RAISE <class 'ValueError'>   (nan, inf, -inf)
F6  7 !== 0             (seven parts started after the failure; runParts as a copy of the old loop)
```

Strengthened tests bite (worker runs with scratch plugins outside the repo): embedding order fails when the sort by index
is bypassed; failure wrapping fails with `DID NOT RAISE ModelUnavailable` when `_classify_encoder` returns None.

Web: `node web/scripts/check-chunk.ts` → `chunk self-check ok`; `node web/scripts/check-chunk-edges.ts` →
`chunk edge self-check ok`; `npm run build` → `✓ built`.

Build guard, `sh vercel-build.sh`. The first push put the guard inline in `buildCommand`; Vercel failed that deployment
with a project-configuration error (the field was 398 characters; its limit is most likely 256, not confirmed), so the
guard moved into a script. `.gitattributes` keeps the script LF for CLI uploads from Windows:

```
no model,  VERCEL_ENV=production → "Refusing a production build…"  exit 1
no model,  VERCEL_ENV=preview    → continues                       exit 0
model present, production        → continues                       exit 0
one weight file missing, production → "Refusing…"                  exit 1
```

## 5. Diff audit (`git diff --stat cbef313`: 16 files +368 / −33, including `conftest.py`, `vercel-build.sh`, `.gitattributes` and this file)

| Check | Answer |
|---|---|
| Tests or checks deleted or loosened | none. `test_patterns.py` `<= 1` became `== 1` (tighter). `test_health_type_model_canary_ok_and_broken` gained `cache_clear()` calls between cases; its assertions are unchanged |
| skip, only, xfail, lint disables | none |
| Fixtures or expected values edited | `test_features.py` `_capture` stub now returns a one-hot at each row's index instead of `[i+1, 0, …]`: the old rows were identical after normalising, so order was never checked |
| Mocked where the real thing could run | F3's test uses a fake connection and a slow fake `register_vector` (the real gap is a few statements wide and cannot be hit on demand); F5 uses a counting stub for the classifier |
| Error swallowing, silent fallbacks | `spend.record` now swallows unparseable usage and records the call as `unpriced` at $0: deliberate, a billed call must not fail on metering, and the row is visible in `cost_basis`. `month_to_date` keeps the last total on a read error (logged) |
| Config diverging from production | `vercel.json`: Git deployments off for `main`; production changes only by CLI deploy. Preview builds from Git still run and still lack the model |
| Files beyond the request | `conftest.py` (R9); `vercel-build.sh` and `.gitattributes` (R1) |
| Requirements not implemented | none of R1 to R9. Review findings left unfixed are listed in §6 |

## 6. Not verified, and confirmed findings not fixed

- **No screenshots.** No change alters a rendered page. R7's page behaviour (Analyze stays disabled, old flags cleared, no
  further requests after a failed part) was checked through `runParts` only, not in a browser.
- **The guard's production path ran only in a local `sh`.** Vercel's docs state `git.deploymentEnabled` per branch; they do
  not state that CLI deploys are unaffected. The merge is the first real test; rollback target `quantify-demo-o8kuwcr5p`.
- The preview build log on `9f6a424` prints `vercel-build: VERCEL_ENV=preview`, so the guard's input is set at build time.
- Second evidence review of the fixes (read-only): no blocking defects. Left as found: an empty-string or `false` reported
  cost is stored as a reported $0 instead of falling back to list price; an absurdly large token count is not bounded;
  `RemoteEmbedder` reads `usage` from a non-dict body before `record` can guard it (already there before this round).
- **None of these fixes is live** until a CLI production deploy, which needs Michael's yes.
- F3's race is a few Python statements wide; it was never observed in production. The test proves the lock, not the crash.
- `lru_cache` takes no lock: two simultaneous first `/health` calls can each build the model once.
- Requests already in flight when a part fails still complete (up to three), and their cost is spent.

Confirmed by the evidence reviewer, not fixed here (hardening or already on `main`):

- `get_repo()` falls back to the in-memory SYNTHETIC repo if the first database connect fails, for the life of the
  instance, with no Vercel guard; a dropped connection is never re-opened (then the cap reads its last total and spend
  writes fail). Already on `main` (decision 12).
- The 600 calls a minute limit covers only the Jev cross-check; `/specialists`, embeddings and key-term extraction are
  bounded by the monthly cap alone. The cap is soft: per instance, re-read at most once a minute.
- Paid calls that finish after their timeout are billed but not written (already in the PR's open items).
- `_get_encoder` has no lock (concurrent cold requests each load the model); `_cached` can raise `KeyError` during a
  refresh; `/analyze` has no clause-count limit.
- `/specialists` reports a model failure as `ok: false`, not 503, and returns upstream error text.
- A single line longer than a part is never split by `chunk.ts`; a forced mid-section cut can drop text before the next
  heading. The web app does not show `spend`, and the 40 cross-check limit applies per part.
- `api/index.py` copies any request's `x-vercel-oidc-token` header into the process environment; whether Vercel strips a
  client-sent copy was not checked.
- `meta.json` in the bundled model says "reduce_range" while the export code writes "unsigned weights". The bundled
  weights are unsigned (77 `UINT8` quantized initializers); whether reduce-range was also applied was not determined.
- Weak tests left as they are: the values 40 and 600 and the 6-word threshold are not pinned; the cap is tested on
  `_paid_embedder` and `_corroborate`, not through `match`, `_analyze`, key terms or `specialists`; no test asserts a
  route writes a `spend_event` row.
- There is no test CI: the only checks on the PR are Vercel's preview build, which passes without the model.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; M:\Coding_Projects\quantify\.venv\Scripts\python.exe -m pytest -q -rs api/tests pipeline/tests
node web/scripts/check-chunk.ts; node web/scripts/check-chunk-edges.ts
cd web; npm run build
```
