# Quantify: Full-Application Test Suite Plan

**Date:** 2026-12-10
**Branch:** `feat/real-product-workbench`
**Companion Plan:** [Real Product Workbench Plan](./2026-12-10-real-product-workbench-plan.md)

---

## 1. Current State Audit (Why Testing Is Fragile Today)

An inventory of the repository on `2026-12-10` reveals **10,219 lines of test/verification code** spread across four disconnected silos with **zero CI** and major blind spots:

| Surface | Current Files | Observed Status Today | Core Problems |
|---|---|---|---|
| **Backend + Pipeline Pytest** | `api/tests/` (11 files) + `pipeline/tests/` (29 files) = **646 tests** | `517 passed, 5 failed, 124 skipped` | 5 broken tests (`max_questions` drift, missing `onnxruntime`, missing `api/models/legal-bert-cuad-int8`, `torch`/`torchvision` CUDA mismatch); **124 tests silently skip** when Postgres or `QUANTIFY_TEST_ACCOUNTING_DSN` is absent. |
| **Eval Harness Pytest** | `eval/test_*.py` (6 files) = **56 tests** | `39 passed, 1 failed, 16 errors` | Excluded from `pyproject.toml` `testpaths`; `eval/test_scoring.py` errors on `Cohort ledger changed` hash drift; `eval/test_wording_eval.py` fails on byte-hash guard. |
| **Frontend Logic & UI Unit Tests** | `web/scripts/check-*.ts` (4 ad-hoc Node scripts) | Not wired into `web/package.json` | Zero React component/DOM tests (`App.tsx`, `FlagCard.tsx`, `GraphView.tsx`, future `Workbench.tsx` and `RunInspector.tsx` have 0 unit coverage). |
| **Browser E2E Tests** | `web/scripts/verify-*.mjs` (11 ad-hoc Playwright scripts) | Manual-only, Windows-only | Hardcoded Windows interpreter paths (`M:/Coding_Projects/quantify/.venv/Scripts/python.exe` in `verify-plain.mjs:17`); requires manually launching 2–3 servers on fixed ports; no Playwright test config (`playwright.config.ts`). |
| **CI / Single Entrypoint** | None (`.github/workflows/` does not exist) | No automated gate | No single command runs backend + eval + frontend + E2E; regressions merge silently. |

---

## 2. Target Architecture: 5-Tier Pyramid

Every test belongs to one explicit tier with clear speed, isolation, and zero-silent-skip rules:

```text
Tier 5: Efficacy, Stability & Promotion Gate   (on-demand / pre-release, budgeted ≤ $4.00, 14-rule gate + messy stress suite)
Tier 4: Cross-Platform Browser E2E             (< 60s, Playwright + auto-managed FastAPI/Vite loopback, zero paid calls)
Tier 3: Frontend Unit & React Component DOM    (< 10s, Vitest + React Testing Library + MSW/fetch stubs)
Tier 2: Postgres, pgvector & Spend Integration (< 30s, isolated ephemeral Postgres test DB, 0 skips)
Tier 1: Fast Unit & API Contract               (< 10s, pure Python + FastAPI TestClient, zero DB/network/GPU)
```

### Non-Negotiable Test Rules
1. **Zero Paid Network Leakage**: Keep `conftest.py`'s `autouse` fixture stripping all provider keys (`OPENROUTER_API_KEY`, `TYPESAFE_API_KEY`, etc.) for Tiers 1–4. Tier 5 live runs require an explicit `--live` flag and enforce hard ledger caps.
2. **Zero Silent Skips in CI**: Enforce `--strict-markers` in `pyproject.toml`. In CI, Tier 1 (`-m "not postgres and not accounting and not legacy_local and not live"`) and Tier 2 (`-m "postgres or accounting"`) must report **`0 skipped`**—a missing DB or broken fixture fails loudly instead of turning green via skips.
3. **Zero OS-Specific Hardcoded Paths**: Ban `M:/...` and `.venv/Scripts/python.exe` across all test and verification scripts; detect Python via `process.env.PYTHON ?? (existsSync('.venv/bin/python') ? '.venv/bin/python' : '.venv/Scripts/python.exe')`.
4. **Epistemic & Privacy Assertions Everywhere**: Every API/UI test suite asserts (a) zero contract text stored in `run_trace`, (b) synthetic notices fail closed when synthetic preview is enabled, and (c) degraded/error states emit explicit reason codes rather than silent fallbacks.

---

## 3. Concrete Plan by Tier

### Tier 1 — Fast Backend & Pipeline Unit + API Contract (`< 10s`)
- **Scope**:
  - All pure logic in `pipeline/` (segmentation, `.docx`/`.pdf` fixture parsing, `DefectDetector` routing/adaptive voting/symbolic verifiers/dedupe/rule-selection, `OpenRouterEmbed` & `OpenRouterReranker` HTTP mocks including `200`/`402`/`404`/`429`/timeout/bad-index, `trace.py` schema-2 serialization & PII canary leak tests, `spend.py` state machine, `eval/score.py`, `eval/gate.py`, `eval/validate.py`).
  - All FastAPI routes via `TestClient` with a deterministic fake repo (`FakeRepo`) and mocked HTTP transports: `/health`, `/score`, `/analyze`, `/defects`, `/review`, `/review/stream` (SSE event ordering & cancellation), `/parse`, `/runs`, `/runs/{run_id}`, `/patterns`, `/graph`, `/review/{id}/{approve,reject,edit,reopen}` (including auth write-gating `401`/`503`).
  - **Fault-Injection Contract Matrix (`api/tests/test_fault_matrix.py`)**: parametrized tests simulating Postgres offline, 402 credit out, monthly spend cap hit, defect budget hit, provider timeout, malformed JSON, and missing keys—verifying HTTP status, explicit reason code, `plain` message, and reconciled spend status for every route.
- **Cleanup**:
  - Add `eval` to `pyproject.toml` `testpaths` and repair `eval/test_scoring.py` & `eval/test_wording_eval.py` (normalize LF line endings / update cohort fixture handling cleanly without altering historical custody locks).
  - Tag legacy local-weight/ONNX/CUDA tests (`test_onnx_*`, `test_bundled_model_*`, `test_qwen_last_token_*`, `test_laya_*`, `test_span_relation*`, `test_grounded_*`) with `@pytest.mark.legacy_local` (per D48) so they remain runnable on local GPU boxes without breaking hosted CI.
- **Command**:
  ```bash
  .venv/bin/python -m pytest -q -m "not postgres and not accounting and not legacy_local and not live"
  ```

### Tier 2 — Postgres, pgvector & Spend Ledger Integration (`< 30s`)
- **Scope**:
  - Unlocks all **124 currently skipped tests** across `api/tests/test_api.py`, `api/tests/test_precedent_api.py`, `api/tests/test_spend_api.py`, `api/tests/test_trace_api.py`, and `pipeline/tests/`.
  - Spins up or connects to an isolated test database (`quantify_test` on `infra/docker-compose.yml` pgvector Postgres 16) with automatic migration (`pipeline.ingest.migrate`) and a deterministic miniature seed fixture (3 contracts, 12 clauses with real 1024-d normalized vectors, 4 wording families, 3 published analogous precedents, 2 attributions, 1 synthetic estimate set).
  - Sets `QUANTIFY_TEST_ACCOUNTING_DSN` automatically in the test runner so `test_spend_api.py` exercises real concurrent PostgreSQL `spend_attempt` reservations, stale-pending reconciliation, UTC-month cap enforcement, and rollback/settlement invariants.
  - Adds DB integration tests for `GET /runs`, `GET /runs/{run_id}`, `run_trace` 30-day pruning, and `PgRepo` zero-duplicate-query assertions (counting SQL queries per clause via psycopg instrumentation).
- **Command**:
  ```bash
  ./scripts/test-postgres.sh   # ensures pgvector container + isolated stratify_test DB + runs -m "postgres or accounting"
  ```

### Tier 3 — Frontend Unit & React Component DOM Suite (`< 10s`)
- **Tooling**: Add **Vitest** + **@testing-library/react** + **@testing-library/jest-dom** + **jsdom** as devDependencies in `web/package.json` (lightweight, native Vite 8 integration, zero extra bundler config).
- **Scope**:
  - **Pure logic tests** (migrate/wrap existing `web/scripts/check-*.ts` so they run under `npm test` with coverage): `clientPlain.ts`, `chunk.ts`, SSE stream parser, highlight offset-to-DOM range mapper (overlapping spans, Unicode/emoji offsets, cross-clause evidence spans).
  - **React Component & State Tests (`web/src/__tests__/`)**:
    - `Workbench.test.tsx`: auto-detect single clause vs. full contract, file upload (`.txt`/`.docx`/`.pdf` via mocked `/parse`), Deal Brief bar submission, bidirectional highlight ↔ finding click sync, default hiding of clean/abstained clauses + toggle reveal, keyboard `j`/`k` navigation.
    - `RunInspector.test.tsx`: live SSE stage progress updates (`segment → route → defect → rerank`), final 1-line Run Receipt, expanded decision tree showing exact scores/margins/votes, `/runs` history switcher.
    - `EpistemicGuards.test.tsx`: synthetic PyMC preview is **off by default** (zero synthetic numbers rendered); toggling it on shows fail-closed `NOTICE` + `PATTERN_NOT_CAUSE`; degraded/offline backend displays explicit reason pill; hosted-runtime badge shows `"Zero-Egress Local-Only Edition: Planned"` (D48).
    - `CorpusEvidence.test.tsx`: Wording Explorer filter/compare, Graph node focus, Review Queue approve/reject/edit + token gating.
- **Command**:
  ```bash
  npm --prefix web run lint && npm --prefix web test && npm --prefix web run build
  ```

### Tier 4 — Cross-Platform Playwright E2E Suite (`< 60s`)
- **Tooling**: Add `web/playwright.config.ts` using Playwright's built-in `webServer` array to **automatically start and tear down** both:
  1. Loopback FastAPI server (`eval/e2e_server.py` running real FastAPI app against seeded Postgres or deterministic fault-fixture repos — zero external paid calls).
  2. Vite preview/dev server pointed at the loopback API.
- **Consolidation**: Replace the 11 fragile, Windows-hardcoded `web/scripts/verify-*.mjs` scripts with 5 clean, deterministic Playwright spec files under `web/e2e/`:
  1. `workbench-happy.spec.ts`: paste contract + Deal Brief, upload `.docx` fixture, watch live SSE stage progress complete, click finding → verify left-pane evidence highlight scrolls into view, verify abstained clauses collapsed by default, open Run Inspector → verify `run_id` matches `GET /runs/{run_id}`.
  2. `synthetic-and-honesty.spec.ts`: confirm synthetic figures absent by default, toggle Simulated Risk Preview on → assert fake-data disclaimers present, check System Status popover shows Hosted API mode + Local-Only roadmap notice.
  3. `fault-degradation.spec.ts`: hit real fault-fixture endpoints (503 provider down, 402 credit out, spend cap reached, 413 oversized) → assert calm plain-language error banner, `Reference: <run_id>`, reconciled accounting notice, zero uncaught `pageerror`s.
  4. `corpus-and-review.spec.ts`: browse Wording Explorer, navigate GraphView by click & keyboard, approve/edit/reopen item in Review Queue (with `X-Review-Token` auth check) and confirm persistence after reload.
  5. `responsive-a11y.spec.ts`: desktop (1440×900) + narrow/mobile (390×844) viewport checks, zero horizontal overflow, focus-visible & ARIA live-region assertions.
- **Command**:
  ```bash
  npm --prefix web run test:e2e
  ```

### Tier 5 — Real-World Efficacy, Stability & Promotion Gate (Budgeted ≤ $4.00)
- **Offline Structural Gate (free, runs in CI)**:
  - `python -m pipeline.eval validate` (1,560 corpus records + frozen holdout SHA-256 integrity).
  - `python -m pipeline.eval.stress --mode offline` (messy contract segmentation, `.docx`/`.pdf` parsing, symbolic verifiers, fault matrix).
- **Live Paid Efficacy & Stability Gate (manual / pre-promotion, hard-capped at `$4.00`)**:
  - `python -m pipeline.eval.stress --mode live --budget-usd 4.00 --repeats 3` (runs stratified `val` 3× + 30-case messy/adversarial real-contract suite).
  - `python -m pipeline.eval.gate judge` (all 14 promotion rules: paired bootstrap 95% lower bound > 0, mean exact rise ≥ 2 pts, clean false alarms, context overreach, grounded & source recall, worst family loss, regression list, freeze check, plus new **flip-rate < 2%** and **prompt-injection hijack = 0** gates).
  - Never touches `holdout` (`holdout-access.jsonl` row count asserted unchanged).

---

## 4. Unified Test Runner & CI Pipeline

### Single Local Command (`scripts/test-all.sh`)
```bash
./scripts/test-all.sh                     # Tier 1 + Tier 3 (fast dev loop, < 20s, no Docker needed)
./scripts/test-all.sh --full              # Tier 1 + Tier 2 (Docker Postgres) + Tier 3 + Tier 4 (Playwright) + offline Tier 5
./scripts/test-all.sh --tier integration  # Run a specific tier only
```

### GitHub Actions CI (`.github/workflows/ci.yml`)
Four parallel jobs on every push & PR to `main` and `feat/*`:
1. **`python-unit`**: Python 3.12 + `uv sync`, runs Tier 1 (`0 skipped` enforced) + `pipeline.eval validate` + `pipeline.eval.stress --mode offline`.
2. **`python-postgres`**: `pgvector/pgvector:pg16` service container, runs migrations + Tier 2 (`postgres` + `accounting` markers, `0 skipped` enforced).
3. **`web-unit`**: Node 22, runs `oxlint`, `vitest --run`, and `vite build`.
4. **`e2e-playwright`**: depends on `python-unit` + `web-unit`, installs Chromium, runs `npm --prefix web run test:e2e` with trace/screenshot artifacts uploaded on failure.

---

## 5. Rollout Order (Aligned with Phases 0–4)

| Phase | Test Suite Deliverables |
|---|---|
| **Phase 0** | Fix 5 failing pytest tests + 16 eval errors; add pytest markers (`postgres`, `accounting`, `legacy_local`, `live`); create `scripts/test-all.sh`, `api/tests/test_fault_matrix.py`, and `pipeline/eval/stress.py` (offline + baseline capture); wire `web/scripts/check-*.ts` into `npm test`. |
| **Phase 1** | Add OpenRouter embedder/reranker mock & smoke tests, `.docx`/`.pdf` parsing + messy segmentation tests, zero-duplicate-query Postgres assertions, and `scripts/test-postgres.sh` (unlocking all 124 skipped DB tests). |
| **Phase 2** | Add SSE streaming tests (`api/tests/test_stream_api.py`), schema-2 trace & PII-leak canary tests, unified spend reconciliation tests, and `/runs` + `/health` contract tests. |
| **Phase 3** | Add Stage-0 router recall tests, adaptive voting & symbolic verifier unit tests, and execute the ≤ **$4.00** 3-repeat `val` + messy-contract live stress gate via `pipeline.eval.gate`. |
| **Phase 4** | Install Vitest + React Testing Library (`web/src/__tests__/`), consolidate `web/scripts/verify-*.mjs` into cross-platform `web/playwright.config.ts` + `web/e2e/*.spec.ts`, and add `.github/workflows/ci.yml`. |
