# Accuracy, Speed, and OpenRouter Integration Plan

### 1. Verified OpenRouter Access (via Doppler `quantify/dev` `OPENROUTER_API_KEY`)

I checked your live Doppler `OPENROUTER_API_KEY` (`sk-or-v1-941...904`, `$9.43` remaining of `$10` limit) against OpenRouter's model catalogs:

- **Dedicated Embedding Models Accessible (`1 / 42` allowed by current guardrail):**
  - **`qwen/qwen3-embedding-4b`** — the *only* embedding model currently enabled on this key. It is a strong fit (already referenced as `"qwen3-4b"` in [pipeline/models/embed.py:9](file:///home/micha/dev/quantify/pipeline/models/embed.py#L9)), and supports Matryoshka `dimensions=1024` to match your 1024-dim `pgvector` / `ReferenceIndex` store.
  - *If you want additional embedders, add them to your OpenRouter guardrail's **Allowed Models** list:*
    - `mongodb/voyage-4` ($0.06/1M, 32K ctx) or `mongodb/voyage-4-large` ($0.12/1M, 32K ctx) — top legal/retrieval quality.
    - `cohere/embed-5-fast` ($0.08/1M, 128K ctx) — ultra-long contract context.
    - `baai/bge-m3` ($0.01/1M, 8K ctx, native 1024-dim) or `nvidia/nemotron-3.5-embed-1b:free` ($0, 32K ctx).

- **Dedicated Reranking Models Accessible (`13 / 13` visible):**
  - **Best bang-for-your-buck (32K ctx, ~$0.02/1M prompt tokens):** `cohere/rerank-5-fast` and `mongodb/rerank-3-lite`. Both avoid the 512/2048-token truncation drops in [api/reference_index.py:259](file:///home/micha/dev/quantify/api/reference_index.py#L259) at a fraction of per-request pricing.
  - **Highest accuracy for complex clauses:** `cohere/rerank-5-pro` ($0.05/1M, 32K ctx) or `mongodb/rerank-3` ($0.05/1M, 32K ctx).
  - **Zero-cost / local-parity:** `nvidia/nemotron-3.5-rerank-8b:free` ($0, 32K ctx) and `qwen/qwen3-reranker-0.6b` / `qwen/qwen3-reranker-8b` (removes the CPU `self.lock` bottleneck in [api/reference_index.py:232](file:///home/micha/dev/quantify/api/reference_index.py#L232)).

---

### 2. Full Implementation Plan

#### Phase A — OpenRouter Dedicated Embedding & Reranking Adapters
1. **OpenRouter Embedder ([pipeline/models/embed.py](file:///home/micha/dev/quantify/pipeline/models/embed.py), [api/repo.py](file:///home/micha/dev/quantify/api/repo.py))**:
   - Add `OpenRouterEmbed` to `pipeline/models/embed.py` calling `POST https://openrouter.ai/api/v1/embeddings` using `OPENROUTER_API_KEY` (with optional `dimensions=1024` for 1024-dim store compatibility, `index` validation `0..n-1` before sorting, and `BackendUnavailable` on missing key / `402` / `404`).
   - Register `"openrouter"` (and `"qwen/qwen3-embedding-4b"`) in `embed.REGISTRY` and `embed.KEYS`.
   - Fix `Isaacus.embed` in [pipeline/models/embed.py:99-105](file:///home/micha/dev/quantify/pipeline/models/embed.py#L99-L105) to validate `index` coverage `0..n-1` as well.
   - Update `PgRepo._get_embedder` / `RemoteEmbedder` in [api/repo.py](file:///home/micha/dev/quantify/api/repo.py#L128-L173) so `OPENROUTER_API_KEY` + `OPENROUTER_EMBED_MODEL` (default `qwen/qwen3-embedding-4b`) works as a first-class remote embedder with `spend` tracking.
2. **OpenRouter Reranker ([pipeline/models/rerank.py](file:///home/micha/dev/quantify/pipeline/models/rerank.py), [api/reference_index.py](file:///home/micha/dev/quantify/api/reference_index.py), [api/repo.py](file:///home/micha/dev/quantify/api/repo.py))**:
   - Add `OpenRouterReranker` to `pipeline/models/rerank.py` calling `POST https://openrouter.ai/api/v1/rerank` (default `cohere/rerank-5-fast`, configurable via `OPENROUTER_RERANK_MODEL`). Map `results` back by `index`, expose `score(query, docs)` and `logits(query, docs)`, and handle `402` (credit out), `404` (guardrail/model blocked), `429`, and timeouts cleanly.
   - Fix `QwenReranker` token validation in [pipeline/models/rerank.py:72](file:///home/micha/dev/quantify/pipeline/models/rerank.py#L72) (run outside `if snapshot is not None`) and `p_yes` overflow in [pipeline/models/rerank.py:18-20](file:///home/micha/dev/quantify/pipeline/models/rerank.py#L18-L20).
   - Add `"openrouter"` policy support to `ReferenceReranker` in [api/reference_index.py:185](file:///home/micha/dev/quantify/api/reference_index.py#L185) so it scores `(composite, differences)` without holding the CPU model `self.lock`, gated by `admit_clause` and `spend_cap_reached()`.

#### Phase B — Accuracy, Calibration & Speed Fixes
3. **Retrieval & Analysis Pipeline ([api/repo.py](file:///home/micha/dev/quantify/api/repo.py))**:
   - Thread the prefilter `patterns.match()` result into `_match_vec` ([L1419-1424](file:///home/micha/dev/quantify/api/repo.py#L1419-L1424)) to eliminate duplicate SQL round-trips.
   - Pass the already-computed encoder classification into `search_precedents` ([L1478](file:///home/micha/dev/quantify/api/repo.py#L1478)) so unmatched clauses don't run Legal-BERT twice.
   - Skip `_retrieve_precedents` and `_retrieve_reviewed_mechanisms` in `search_precedents` ([L717-726](file:///home/micha/dev/quantify/api/repo.py#L717-L726)) when an assessor policy is active (which discards them at L752).
   - Compute `reference_types` *after* `unconfirmed` nulling ([L1446-1448](file:///home/micha/dev/quantify/api/repo.py#L1446-L1448)) so Jev-rejected clauses don't get precedents attached.
   - In `_retrieve_candidate` ([L830-843](file:///home/micha/dev/quantify/api/repo.py#L830-L843)), prioritize reranker/assessor-accepted references ahead of legacy 0.72-cosine hits when capping at `limit`.
4. **Index & Reranker Concurrency ([api/reference_index.py](file:///home/micha/dev/quantify/api/reference_index.py))**:
   - Move `.npz` SHA-256 verification and `np.load` outside `IndexCache.lock` ([L167-182](file:///home/micha/dev/quantify/api/reference_index.py#L167-L182)) and use a small bounded dict cache instead of a single slot.
   - Load local reranker weights outside the `0.5s` `RERANKER_LOCK_WAIT_S` acquire window in `ReferenceReranker.assess`.
5. **Local Model Calibration & GPU Isolation ([pipeline/models/laya.py](file:///home/micha/dev/quantify/pipeline/models/laya.py), [grounded_constrained.py](file:///home/micha/dev/quantify/pipeline/models/grounded_constrained.py), [span_relation.py](file:///home/micha/dev/quantify/pipeline/models/span_relation.py))**:
   - Use `self.m.temperature` in `Laya.system_one` ([L145-148](file:///home/micha/dev/quantify/pipeline/models/laya.py#L145-L148)) instead of silently ignoring the loaded buffer.
   - Unify `request_started` / deadline math on `time.monotonic()` in `grounded_constrained.py:345` and `span_relation.py:327`.
   - Isolate `CONTEXT` overflow per-row in `grounded_constrained.py` `assess_batch` instead of failing all 12 rows in the microbatch; deduplicate `word_splitter` calls in `CheckedGLiNER2` (`span_relation.py:148-155`).
6. **Defect Detector Stability ([pipeline/defects.py](file:///home/micha/dev/quantify/pipeline/defects.py))**:
   - Use `set(families)` (not `families[0]`) in `select_rules` ([L175-179](file:///home/micha/dev/quantify/pipeline/defects.py#L175-L179)) and defer `absent()` mutation until after `self.ask()` succeeds.
   - Resolve multi-hop chains in `dedupe()` ([L213-223](file:///home/micha/dev/quantify/pipeline/defects.py#L213-L223)).
   - Reconcile `max_questions` (`32` vs `64`) with [pipeline/tests/test_kev_backend.py:110](file:///home/micha/dev/quantify/pipeline/tests/test_kev_backend.py#L110).

---

### 3. Prompt for a New Session to Run the Implementation Plan with Subagents

Copy and paste this into a fresh session in `/home/micha/dev/quantify`:

```text
Implement the accuracy, speed, and OpenRouter embedding/reranking plan in /home/micha/dev/quantify.

Orchestration rules:
- Use `delegate_task` with `providerInstanceId: "pi"` and `model: "openrouter/qwen/qwen4-35b-a3b"` to parallelize independent work across non-overlapping file sets, and review every subagent's diff before accepting it.
- Call `orchestrator_capabilities` once first, then launch parallel subagents with clear file ownership:

1. Subagent A (OpenRouter Embedder & Reranker + Model Fixes):
   - Owns: `pipeline/models/embed.py`, `pipeline/models/rerank.py`, `pipeline/models/laya.py`, and new/updated unit tests in `pipeline/tests/`.
   - Tasks:
     - Add `OpenRouterEmbed` (`POST https://openrouter.ai/api/v1/embeddings`, default `qwen/qwen3-embedding-4b`, optional `dimensions=1024`, strict `0..n-1` index validation, `OPENROUTER_API_KEY` via `config.key`, clean `BackendUnavailable` on missing key/402/404). Register in `REGISTRY` & `KEYS`.
     - Validate `index` coverage `0..n-1` in `Isaacus.embed`.
     - Add `OpenRouterReranker` (`POST https://openrouter.ai/api/v1/rerank`, default `cohere/rerank-5-fast` via `OPENROUTER_RERANK_MODEL`, `score()` & `logits()` aligned by `index`, clean 402/404/429/timeout handling). Register in `REGISTRY`.
     - Fix `QwenReranker` yes/no token validation (run outside `if snapshot is not None`) and `p_yes` overflow warning.
     - Fix `Laya.system_one` to apply the loaded `self.m.temperature` buffer instead of ignoring it.

2. Subagent B (API Retrieval, Caching & Concurrency):
   - Owns: `api/repo.py`, `api/reference_index.py`, and tests in `api/tests/`.
   - Tasks:
     - Thread prefilter `patterns.match()` result into `_match_vec` in `api/repo.py` to avoid duplicate SQL queries; pass already-computed `clause_type` into `search_precedents` so unmatched clauses don't run Legal-BERT twice; skip `_retrieve_precedents` and `_retrieve_reviewed_mechanisms` when an assessor policy is active.
     - Compute `reference_types` after `unconfirmed` nulling in `_analyze` so Jev-rejected clauses don't receive precedents; prioritize vetted `_retrieve_candidate` hits ahead of legacy 0.72-cosine hits up to `limit`.
     - Wire `OpenRouterReranker` as an `"openrouter"` policy on `ReferenceReranker` in `api/reference_index.py` (with `admit_clause`, `spend_cap_reached()`, and `spend.submit` accounting), and wire `OpenRouterEmbed` into `PgRepo._get_embedder` / `RemoteEmbedder`.
     - Move `.npz` SHA-256 + `np.load` out of `IndexCache.lock` (use a bounded multi-slot dict cache) and separate cold model loading from `ReferenceReranker.self.lock`.

3. Subagent C (GPU Assessors & Defect Detector Stability):
   - Owns: `pipeline/models/grounded_constrained.py`, `pipeline/models/span_relation.py`, `pipeline/defects.py`, and their unit tests.
   - Tasks:
     - Unify `request_started` / deadline checks on `time.monotonic()` in `grounded_constrained.py` and `span_relation.py`.
     - Isolate `CONTEXT` overflow per-row in `grounded_constrained.py` `assess_batch` instead of failing all 12 rows in the microbatch; deduplicate `word_splitter` calls in `CheckedGLiNER2` (`span_relation.py`).
     - In `pipeline/defects.py`, use full `set(families)` in `select_rules` and defer `absent()` mutations until after `self.ask()` succeeds; resolve multi-hop chains in `dedupe()`; reconcile `max_questions` (`32` vs `64`) with `pipeline/tests/test_kev_backend.py`.

After all three subagents complete:
- Review every diff carefully for correctness, edge cases, and adherence to existing interfaces/trace schemas.
- Run `.venv/bin/python -m pytest -q api/tests/ pipeline/tests/` (and `npm --prefix web run lint && npm --prefix web run build` if any web/shared contract changed).
- Optionally run a quick live smoke test of `OpenRouterEmbed` (`qwen/qwen3-embedding-4b`) and `OpenRouterReranker` (`cohere/rerank-5-fast`) using `doppler --no-check-version run --project quantify --config dev --only-secrets OPENROUTER_API_KEY` (1 tiny call each) to verify end-to-end compatibility.
```
