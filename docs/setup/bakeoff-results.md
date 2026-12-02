# Embedder bake-off: no-key results (2026-12-02)

Code: `pipeline/models/bakeoff.py`. Raw result files: `M:/Coding_Projects/quantify/data/derived/bakeoff/<backend>[-norm].json`.
Design: doc 11, "Two-day embedder bake-off". Data: ALEA same-diff (CC BY 4.0) and ACORD test split (CC BY 4.0), both under `data/raw/`.

**Short answer.** The doc 11 decision rule cannot be applied yet. It needs lawyer same-pattern labels and flipped-meaning triples, and neither exists. What the run does show:
1. Every local embedder ranks a one-number edit below a layout-only copy (98 to 100%), but by a cosine margin of about 0.005 to 0.008. Detecting an edit needs a very tight threshold.
2. At cosine 0.999, 10 to 27% of synthetic number edits are indistinguishable from a copy (BGE-M3 and Qwen3, whitespace squashed).
3. Qwen3-4B is not better than Qwen3-0.6B on any metric here, and is about 5x slower.
4. BGE-M3 ignores whitespace and Qwen3 does not. Embed whitespace-normalised text, or comparisons across models mislead.

## Setup actually run

All three backends ran on the full sets, on one RTX 4080 SUPER, fp16, `max_seq_length` 1024 (no clause was truncated; counts in the table). Each backend ran twice: **raw** (text as filed) and **norm** (`--norm`: whitespace collapsed, quotes straightened, nothing else). Cosine similarity, L2-normalised vectors. Qwen3 got its built-in `query` prompt for ACORD queries and none for documents. BGE-M3 got no prompt.

| Set | Size |
|---|---|
| ALEA same-diff pairs (`compare` rows only; the `summarize` rows repeat the same pairs) | 11,544 pairs: 5,772 Same + 5,772 Different (4,565 real edits, 1,207 synthetic number edits) |
| Of the Same pairs | 3,047 byte-identical as filed, 2,725 differ in layout or quotes only |
| Synthetic triples (x, its Same twin y, edited y) | 1,207; 624 have x identical to y as filed, 583 do not |
| Unique clauses embedded | 17,354 raw, 14,498 norm |
| ACORD | 56 test-split queries with at least one rated clause, whole 3,931-clause corpus ranked |

## Results

Columns: **AP** = average precision with Same as the positive class, byte-identical Same pairs removed (base rate of a random scorer 0.321). `all` = every Different pair, `synth` = synthetic number edits only, `real` = real amendment pairs only. **blind** = share of Different pairs with cosine at least 0.999 (the embedder cannot tell them from a copy). **minpair** = share of the 1,207 triples where cos(x, y) is greater than cos(x, edited y); `nontriv` uses only the 583 where x and y differ as filed. Ties fail. **margin** = mean cos(x,y) minus cos(x, edited y) on the non-trivial triples. **ARI** = see the cluster caveat. **nDCG** = ACORD nDCG@10, graded gain 0 to 4 (linear), and binary (rating at least 1).

Raw text as filed:

| backend | AP all | AP synth | AP real | blind all | blind synth | minpair nontriv | minpair all | margin | ARI | nDCG@10 graded | nDCG@10 binary | dim | s per 1k clauses |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3-0.6b | 0.439 | 0.679 | 0.551 | 0.069 | 0.134 | 0.981 | 0.991 | 0.008 | 0.465 | 0.141 | 0.183 | 1024 | 3.3 |
| bge-m3 | 0.995 | 0.998 | 0.997 | 0.102 | 0.192 | 1.000 | 1.000 | 0.006 | 0.859 | 0.128 | 0.168 | 1024 | 1.6 |
| qwen3-4b | 0.415 | 0.677 | 0.515 | 0.061 | 0.102 | 0.983 | 0.992 | 0.007 | 0.431 | 0.133 | 0.178 | 2560 | 16.0 |

Whitespace and quotes squashed (`--norm`):

| backend | blind all | blind synth | minpair all | margin | nDCG@10 graded | nDCG@10 binary | s per 1k clauses |
|---|---|---|---|---|---|---|---|
| qwen3-0.6b | 0.162 | 0.267 | 1.000 | 0.003 | 0.138 | 0.181 | 3.2 |
| bge-m3 | 0.103 | 0.196 | 1.000 | 0.005 | 0.128 | 0.167 | 1.6 |
| qwen3-4b | 0.147 | 0.199 | 1.000 | 0.005 | 0.140 | 0.184 | 15.4 |

In norm mode all but 4 Same pairs become byte-identical, so pair AP and ARI are degenerate there and are not reported; the other columns are in the JSON files.

Latency is seconds to embed 1,000 clauses, batch 16, after warm-up, on a GPU shared with nothing else. Single run, so expect noise of a few percent.

### How to read the raw-mode AP (important)

BGE-M3's raw AP of 0.995 is an artefact, not a win. 2,192 of its 2,725 layout-only Same pairs have cosine 1.0 to six places, because its tokenizer discards whitespace. Qwen3 sees line breaks and spacing, so its layout-only Same pairs score below 1 and sit among the Different pairs. The AP gap measures whitespace handling, not wording sensitivity. For the same reason the raw-mode ARI for BGE-M3 (0.859) is not comparable with Qwen3's. Use the norm-mode blind rates and the margins to compare models on edit sensitivity.

ALEA's "Different" is a near-duplicate with a small recorded edit. So this tests edit sensitivity, not doc 11's "same wording family versus different family" AP.

### ACORD

All three models score low and close together (graded nDCG@10 0.128 to 0.141). With 56 queries the differences are well inside noise, and Qwen3-4B does not beat 0.6B. I did not compare against published ACORD numbers (not looked up). Scale confirmed from the dataset README: ratings 0 to 4 are 1 to 5 stars, 0 is an explicit "irrelevant", and 50% of queries are the test split. Whether the paper ranks the whole corpus or a per-query pool was not checked; I ranked the whole corpus.

## Deviations from the design

| Design | What was run | Why |
|---|---|---|
| About 500 lawyer-labelled same-pattern / different-pattern pairs on 3 to 4 CUAD types | ALEA same-diff pairs (SEC filings, real clauses, labels made by code) | No lawyer labels exist. The measure is edit sensitivity, not pattern membership. |
| 100 generated minimal-pair triples per type (original, meaning-flipping edit, paraphrase) | 1,207 paired triples from ALEA synthetic number edits: anchor x, positive y (the Same twin), negative y with one number changed | Generating flips needs a keyed LLM. The ALEA triple is meaning-changing but only for numbers, and the positive is a copy, not a paraphrase, so it is much easier than the design. Negation, carve-out and standard-of-effort flips are untested. |
| Cluster agreement: ARI on half the pairs, threshold tuned on the other half | Threshold (best F1 for Same) tuned on half the groups, agglomerative average-linkage on the other half's clauses, ARI against groups formed by linking Same pairs | No grouping label exists. This gold is weak (identical-after-layout clauses only), and in norm mode it degenerates to singletons (ARI 0.0, so not informative). Treat ARI as a smoke test. |
| Embed clause text with each vendor's recommended setting | Qwen3 query prompt for ACORD queries only; documents and ALEA clauses with no prompt; BGE-M3 none | Doc 11 asks to log the setting. This is it. |
| Cost per million tokens | Not measured | Local models only so far. |
| Seven models | Three (Qwen3-0.6B, Qwen3-4B, BGE-M3) | The other backends need keys. |
| CUAD type retrieval | Not run | Doc 11 calls it too easy. |
| Cross-encoder spot test | Not run | Out of scope for this step. |

ACORD is an addition to the design (query-to-clause retrieval with graded ratings), requested for this run.

## Decision rule, and what can be concluded

Doc 11: pick the best open model if it is within 3 points of the best API model on pair AP and not worse on minimal-pair accuracy. Otherwise use the API model for the demo and fine-tune the open model on the hard negatives.

- **Can conclude:** among the three local models there is no case for Qwen3-4B over Qwen3-0.6B on this data, and BGE-M3 is the fastest. All three rank a one-number edit below a layout copy, with a margin of about 0.005, so a similarity threshold alone is a weak detector of number edits. Number checks should come from extraction (the extract job already checks every figure against the source), not from the embedding.
- **Cannot conclude:** which embedder best groups clauses the way a lawyer would, anything about negations and carve-outs, or any comparison with Kanon, Voyage, Cohere or OpenAI. The rule cannot be evaluated until the keyed backends run on the same sets, and until a lawyer pair set and generated flip triples exist.
- **Threshold note:** the cluster thresholds (0.99 to 1.0) are tuned on a weak label and must not be reused as a pattern definition.

## Commands

Keyed backends, one line (skips with a message for any missing key; each needs its key in `.env`; read Cohere's benchmarking terms first):

```
.venv/Scripts/python -I -m pipeline.models.bakeoff --backends voyage-law-2,voyage-4-large,voyage-4-nano,cohere,isaacus,openai --norm
```

Everything that can run now (a missing key or weight is reported by `.venv/Scripts/python -I -m pipeline.models.registry`):

```
.venv/Scripts/python -I -m pipeline.models.bakeoff --all-available --norm
```

Quick check (about 30 s): add `--limit 400`. Generate flip triples (keyed, then lawyer-check a sample), then add `--triples`:

```
.venv/Scripts/python -I -m pipeline.models.bakeoff --gen-triples anthropic --n 100
.venv/Scripts/python -I -m pipeline.models.bakeoff --backends qwen3-0.6b --norm --triples M:/Coding_Projects/quantify/data/derived/bakeoff/triples.jsonl
```

Run the keyed backends in both raw and `--norm` modes if comparing with the table above.

## Not verified

- The Isaacus endpoint and response shape (`ISAACUS_URL` in `pipeline/models/embed.py`, marked TODO), plus the Voyage, Cohere and OpenAI embedder calls and the Anthropic and OpenAI LLM paths. None was called, since no keys exist. The model ids `claude-haiku-5-5` (default updated from `claude-haiku-4-5` by the main session) and `gpt-4.1-mini` and the Voyage `voyage-4-*` names are assumptions to check against vendor docs.
- fp16 versus fp32 effect on the tiny margins (0.005) was not tested; ties are zero, so it did not hide ordering, but the blind rates could shift slightly.
- Qwen3-4B was downloaded to `HF_HOME` (about 8 GB, Apache 2.0, per doc 11).
- The `--gen-triples` code path has not been run.
