# Embed 4B parallel layer — build plan (standby)

**Status: planned, not implemented.** Nothing here changes the shipped path until Gate 0 passes and the phases are
executed. `PATTERN_VERSION` stays `1`, the primary embedder stays the hosted 0.6B (AI Gateway / worker), and the
corpus-model guard stays at `qwen3-0.6b`.

**Goal.** Run the same clauses through two wording-family spaces side by side — the stored hosted 0.6B
(`clause_instance.embedding`, version 1) and the hosted OpenRouter 4B at 1024 dims (version 2) — and compare them on
real clauses before committing to either. The live shadow in Phase 2 is the "run side by side" layer; Phase 1 builds
the corpus it needs.

**Non-goals for the first cut:** swapping the production embedder, touching `clause_instance.embedding`, changing the
reference index, changing the web UI, or changing any primary response field.

## 0. What is already known

- The earlier bake-off measured edit sensitivity and ACORD retrieval, not wording-family grouping; 4B was not better
  there and was ~5x slower locally (`docs/setup/bakeoff-results.md`).
- MTEB says 4B is better on general retrieval/clustering, but MTEB clustering is semantic, not "wording family".
- A 6-clause smoke with `qwen/qwen3-embedding-4b` at 1024 dims put the five-clause corpus (cap and uncapped-liability
  clauses) into **one** family at threshold 0.5, where the 0.6B test expects cap and uncapped to split. n=5, but it is
  the exact risk this plan gates on.
- The comparison tool exists: `pipeline/eval/embed_compare.py` (pushed in `42c175b`). It reads `stored` vectors or a
  live embedder, reports family counts, ARI, family Jaccard, held-out similarity/margin, and a side-by-side sample.

## Gate 0 — measure before building (≈1 h, <$0.01)

```bash
doppler run --project quantify --config dev --only-secrets OPENROUTER_API_KEY,DATABASE_URL -- \
  .venv/bin/python -m pipeline.eval.embed_compare \
    --left stored --right openrouter \
    --out data/derived/embed-compare.json
```

`pipeline.db.connect()` uses `DATABASE_URL`; it must point at the DB that holds the version-1 0.6B vectors. Those
are the hosted 0.6B space: the AI Gateway vectors matched the stored ones at cosine 0.9999 (`decisions.md:43`), so
`stored` is the hosted 0.6B run, not a local approximation.

**Go if all of these hold** (record the numbers in this file before starting Phase 1):

- 4B family count is in the same order of magnitude as 0.6B (e.g. 100–200 vs 153), not collapsed into a handful.
- Unassigned rate is not materially worse.
- Cross-model family Jaccard is meaningfully above 0 (the two spaces agree on some groupings) but below 1 (they are
  not identical); ARI is recorded, not used alone.
- Held-out nearest-family similarity/margin is at least as good as 0.6B, and the `--sample` rows look like the same
  wording family to a human reader.

**No-go:** stop here. Keep `embed_compare` as a tool, unset the plan, and revisit when a new model or a labelled set
exists. Do not build v2.

## Phase 1 — v2 pattern corpus, version 1 untouched (≈half a day)

The key design choice: **do not null or overwrite `clause_instance.embedding`.** Build v2 from an explicit vector set
so the 0.6B column, v1 patterns, and v1 estimates all stay intact and rollback is a `DELETE`.

### 1.1 Export the 4B vectors

- Extend `pipeline/eval/embed_compare.py` with `--right-vectors-out PATH` (JSONL `{id, embedding}`) so the exact
  vectors used in Gate 0 are the ones used to build v2. Re-running the embedder must not be necessary.
- Also record the provider identity (see Risks): a probe file of 20 texts embedded twice, and the OpenRouter endpoint
  list at build time. If the vectors differ across calls/providers beyond a small tolerance, pin a provider or build
  from a first-party deployment before proceeding.

### 1.2 Build without touching the shared column

- Add `vectors: dict[int, np.ndarray] | None = None` to `patterns.build` (`pipeline/link/patterns.py`). When set:
  select `id, text` for the requested types (no `embedding` read, no `UPDATE clause_instance`), require a vector for
  every selected id, and use it for clustering and `clause_pattern_member.similarity`.
- The existing `build` path stays the default; `build` with no `vectors` behaves exactly as today.
- `build` already deletes only the requested types for the given `version`, so v1 is untouched.

### 1.3 Pick the 4B threshold

- Run `embed_compare` at `--threshold` 0.30, 0.35, 0.40, 0.45, 0.50, 0.55 (no new code; one run each) and record
  family count, unassigned, median family size, and held-out similarity/margin per threshold.
- Choose the cut that keeps the family structure comparable to v1 and the held-out margin at least as good. Record the
  choice and the numbers in this file. Do not reuse 0.45 just because v1 used it.

### 1.4 Build v2

```bash
PATTERN_EMBED_MODEL=qwen3-4b python -m pipeline.link.patterns \
  --types "Cap On Liability,Uncapped Liability,Termination For Convenience,Non-Compete,Exclusivity,Liquidated Damages" \
  --threshold <chosen> --version 2 --vectors data/derived/embed-4b-vectors.jsonl
```

- `PATTERN_EMBED_MODEL=qwen3-4b` only declares the corpus model for tooling/health; the guard does not apply to the
  offline build.
- Verify: `SELECT version, count(*) FROM clause_pattern GROUP BY version` (v1 unchanged, v2 present), and
  `clause_instance.embedding` still holds the 0.6B values (count unchanged, spot-check one vector's cosine to itself).

### 1.5 Estimates v2

```bash
python -m pipeline.stats.estimates --version 2
```

- The synthetic generator is automated; it gives v2 the same gate the primary uses, so the comparison is
  apples-to-apples.
- Record the v2 pattern count and estimate row count.

### 1.6 Validate

- Re-run `embed_compare` with `--right-vectors` pointing at the exported file (same vectors) to confirm the report is
  reproducible.
- Parameterize `docs/evidence/2026-12-03-live-real-matching/gate_eval.py` with `--embedder`/`--version` (it currently
  hard-codes `get_embedder("qwen3-0.6b")` and version 1) and run it for v2/4B; compare coverage, unusual rate, and
  flag counts with v1. The cached Legal-BERT/Jev predictions stay the same; only the embeddings change.
- Keep the v1 numbers next to the v2 numbers in this file.

### 1.7 Rollback

```sql
DELETE FROM clause_pattern_member WHERE pattern_version = 2;
DELETE FROM clause_pattern WHERE version = 2;
DELETE FROM estimate WHERE pattern_version = 2;
```

`PATTERN_VERSION` was never changed, `clause_instance.embedding` was never touched, and v1 is intact.

## Phase 2 — live shadow family match (≈1 day)

Only after Phase 1. The shadow computes the 4B family match for the same clause and attaches it to the response; the
primary result is never changed. Start with the family match; the reference lane is Phase 4.

### 2.1 Configuration

| Env | Default | Meaning |
|---|---|---|
| `COMPARE_PATTERN_VERSION` | unset | Set to `2` to enable the shadow. Unset = no shadow, no cost. |
| `COMPARE_EMBED_MODEL` | `openrouter` | Embedder name for the shadow (`get_embedder`). |
| `COMPARE_TIMEOUT_S` | `8` | Wall-clock budget for the shadow embed; on expiry the shadow is skipped. |

The primary `PATTERN_EMBED_MODEL` stays `qwen3-0.6b`; the shadow's corpus model is declared separately and is not
consulted by `_get_embedder` (the shadow constructs its embedder directly, so the guard does not block it).

### 2.2 Code

- `PgRepo.__init__`: cache `self._shadow = None` (embedder, estimates, version) and read the env once.
- `_shadow_match(text, enc_cls, vec4)`:
  - `patterns.match(self.conn, vec4, COMPARE_VERSION, min_sim=patterns.FLOOR_SIM, clause_type=enc_cls["label"] if enc_cls else None)`
  - gate on `estimates.read(self.conn, COMPARE_VERSION)` exactly as the primary gates on `self._estimates()`;
    report `estimates: true/false` rather than dropping the family when an estimate is missing.
  - return `{model, pattern_version, pattern_id, label, clause_type, similarity, margin, exemplar, unusual_wording, estimates}`.
  - wrap in `try/except Exception`; on failure trace `compare_error` with the class name only and return `None`.
- `_match_vec`: add optional `shadow_out: list | None` and `shadow_vec=None`. After `enc_cls` is known, compute the
  shadow once (reusing the encoder result; **do not** run Legal-BERT twice) and append it to `shadow_out`. This covers
  every early return, including abstains.
- `/score` (`PgRepo.match`): pass `shadow_out=[]`; when the primary returns a dict, attach `out["compare"] = shadow[0]`.
  When the primary abstains, leave the shadow in the trace step (`compare_family`) only; do not change the abstain
  response shape in the first cut.
- `/analyze`: embed the 4B vectors for `idx` in **one batch** before the per-clause loop, pass `shadow_vec=vec4_by_idx[i]`
  to `_match_vec`, and attach `compare` to each clause's `flag` when the primary matched. This keeps the shadow to one
  paid call per analyze.
- `_format_flag`: add `"compare"` to the passthrough tuple.
- `web/src/api.ts`: add `compare?: {...}` to the flag/Score type (type only; no UI change yet).

### 2.3 Timeout, cost and failure isolation

- Add a `timeout` argument to `OpenRouterEmbed` (default 120) and use `COMPARE_TIMEOUT_S` for the shadow instance, so a
  slow provider cannot hold the response. httpx timeouts are per operation; the shadow is best-effort and must never
  delay the primary by more than the budget.
- The shadow goes through `spend.http_attempt`, so the ledger/cap sees it. Skip it when `spend_cap_reached()` and trace
  `compare_skipped: spend_cap`.
- Never let a shadow failure change the primary status, cost summary, or response code.

### 2.4 Tests

- Env unset: no `compare` key, no shadow embed call.
- Env set with a fake shadow embedder and a scratch v2 corpus: `/score` and `/analyze` attach the expected family;
  the primary result is byte-identical to the no-shadow run.
- Shadow raises / times out: primary unchanged, `compare_error`/`compare_skipped` in the trace.
- Cap reached: no shadow call, `compare_skipped`.
- `/analyze` makes exactly one shadow embed call for N clauses.
- The shadow uses the same encoder label as the primary (no second Legal-BERT call).

### 2.5 Rollback

Unset `COMPARE_PATTERN_VERSION`. No primary code path changed; v2 rows remain but are unused.

## Phase 3 — promote or drop (≈1 h)

Run the shadow for a defined window (e.g. 50 `/score` and 20 `/analyze` calls, or a fixed clause set), then compare:

- Shadow family match rate, agreement with the primary, and human review of the `compare` pairs.
- Latency delta and shadow spend from the run summary.
- If 4B is better: set `PATTERN_VERSION=2`, `PATTERN_EMBED_MODEL=qwen3-4b`, and the primary embedder
  (`OPENROUTER_EMBED_MODEL`/`LOCAL_EMBED_MODEL`), remove the shadow, and continue to Phase 4.
- If not: unset the compare env, delete v2 rows (1.7), and keep the tool.

## Phase 4 — reference index for 4B (only if promoted, ≈1 day)

The pattern lane is only half the retrieval story; the reviewed-reference index is the other half.

- `api/reference_index.py`: `MODEL`/`SCHEMA` become a declared model identity; `build` accepts an embedder whose
  declared model matches the identity (hosted `OpenRouterEmbed` included), and `model_revision()` stops requiring an
  HF cache snapshot for a hosted model (record provider/model/dimensions instead).
- `_retrieve_candidate`, `_retrieve_precedents`, `_retrieve_reviewed_mechanisms`: replace the
  `isinstance(Local) and name == "qwen3-0.6b"` guards with "the query embedder's declared model matches the index
  model", and pass the existing query vector.
- The typed lane uses `item["embedding"]` (reference clause vectors). Either add a parallel 4B reference-clause vector
  store or disable the typed lane for the 4B index and report `reference_typed_lane: disabled`. Decide before building.
- Regenerate the npz, set `QUANTIFY_REFERENCE_INDEX`/`_SHA256` in Doppler/Vercel, keep the 0.6B artifact for rollback.
- Re-run the reference retrieval checks and the `reference_embeddings_missing` reason behavior.

## Risks and open questions

- **Wording-family definition.** 4B may merge same-meaning/different-drafting clauses (the smoke hint). If the Gate 0
  sample reads as "same meaning, different wording", 4B is the wrong model for this lane even if it scores better on
  MTEB. This is the main no-go.
- **Provider/quantization.** OpenRouter 4B has PrimeIntellect (`bf16`) and DeepInfra (`unknown`) endpoints. Different
  quantization = different vectors. Record the provider identity and probe for stability; pin a provider or build from
  a first-party deployment if the API does not pin it for embeddings.
- **Thresholds are per-model.** `0.45`/`0.4`/`0.6` are not calibrated and do not transfer. Re-pick and record.
- **No lawyer labels.** All metrics are structure/agreement/separation plus human review, not accuracy. The plan does
  not claim otherwise.
- **Cost/latency at scale.** 4B is 2x the gateway 0.6B price and slower; the shadow doubles embedding calls while it
  runs. The cap and the run summary bound it; the shadow is off by default.
- **Index revision.** A hosted model has no HF revision; the index metadata must carry a reproducible identity instead.

## Effort

| Step | Estimate |
|---|---|
| Gate 0 | 1 h, <$0.01 |
| Phase 1 (vectors, build, threshold, estimates, validation) | half a day |
| Phase 2 (shadow + tests) | 1 day |
| Phase 3 (decide) | 1 h + the observation window |
| Phase 4 (reference index) | 1 day, only if promoted |

## Tomorrow's first 30 minutes

1. `git pull`; confirm `pipeline/eval/embed_compare.py` is present.
2. Run Gate 0 with `--left stored --right openrouter` against the pooler DB.
3. Open `data/derived/embed-compare.json`; check the family counts, ARI, held-out similarity/margin, and the sample.
4. If the sample reads as the same wording family, start Phase 1.1. If not, stop and record the no-go in this file.

## Files this plan would touch

- `pipeline/eval/embed_compare.py` — `--right-vectors-out`, optional threshold sweep.
- `pipeline/link/patterns.py` — `build(..., vectors=...)`; no change to the default path.
- `pipeline/stats/estimates.py` — no code change (`--version 2` already works).
- `docs/evidence/2026-12-03-live-real-matching/gate_eval.py` — `--embedder`/`--version`.
- `api/repo.py` — shadow cache, `_shadow_match`, `_match_vec` hook, `_format_flag`.
- `pipeline/models/embed.py` — `OpenRouterEmbed(timeout=...)`.
- `api/tests/*`, `pipeline/tests/*` — shadow and build tests.
- `web/src/api.ts` — `compare` type only.
- `api/reference_index.py` — Phase 4 only.
