# Specialist-model bake-off (prompt 05, 2026-12-02)

Policy: each job uses the smallest task-specific model that wins on held-out data. A frontier LLM is only a baseline or fallback, and no frontier key exists, so none ran. Raw results are in `M:/Coding_Projects/quantify/data/derived/bakeoff/`. Keyed runs used `doppler run -p quantify -c dev --`.

**Short answer** (details per job below):

| Job | Pick for the demo | Runner-up / note |
|---|---|---|
| Embed | Qwen3-Embedding-0.6B | Unchanged. On ACORD with the corrected protocol it scores 0.634 graded nDCG@10. |
| Rerank | bge-reranker-v2-m3, on top 50 | About +5 points of nDCG@10 for 1.5 s per query. Qwen3-Reranker-0.6B scores slightly higher but is 8 times slower. 56 queries; no significance test. |
| Clause presence (yes/no) | Jev (`jev-1.14.0`) | Laya is well behind (AUROC 0.73 vs 0.99). |
| Clause type | Fine-tuned Legal-BERT-base | Within about 1 point of RoBERTa-large at a third of the size, and faster. Both fine-tuned encoders beat Jev by 4–13 points of micro-F1. See the table below. No significance test. |
| Segment | Rules splitter with inline headings | Kanon 2 Enricher needs `ISAACUS_API_KEY`; it skipped. |
| Extract | GLiNER2 (parties, dates) + regex amounts; every amount must pass `number_in_source` | CUAD test (102 contracts, first 4,000 chars): GLiNER2 party F1 0.805, date F1 0.660, 0.09 s/doc. ASBCA (50 decisions): regex 76 amounts, all verbatim; GLiNER2 69, 95.7% verbatim. NuExtract-2.0-2B, full run: CUAD party F1 0.778 (precision 0.872, recall 0.702), date F1 0.763, 3.9% invalid JSON; ASBCA 74 amounts, 95.9% verbatim, an outcome for 88% of decisions, 12% invalid JSON, 11.5 s/doc (`extract-nuextract2.json`). Better dates than GLiNER2, slightly worse parties, about 100 times slower, so GLiNER2 stays the pick. Qwen3-1.7B strict-JSON, full run: CUAD party F1 0.776 (precision 0.950, recall 0.656), date F1 0.780, 0% invalid JSON; ASBCA 132 amounts but only 78.0% verbatim, an outcome for 94% of decisions, 6.6 s/doc (`extract-qwen3-1.7b-json.json`). ScaleDown `scaledown/extract` (OpenRouter), full run: CUAD party F1 0.506 (precision 0.900, recall 0.352), date F1 0.610, 0% invalid JSON, 3.02 s/doc; ASBCA 20 amounts, 100% verbatim, an outcome for 62% of decisions, 0% invalid JSON, 2.48 s/doc (`extract-scaledown-extract.json`). GLiNER2 stays the pick. No hand-checked gold for amounts or outcomes. |
| Link (dispute to clause) | Retrieval + Jev noul and role, then a lawyer | No gold exists; proposals go to the review queue. |
| Severity band (money at stake) | Jev Score, shown as "uncertain" below confidence 0.5 | See the table below. Laya trails the always-commonest baseline. |
| Explain | Template (deterministic diff against the exemplar) | Qwen3-1.7B, quote-only with a verbatim check, answered 44 of 60 pairs locally (16 fell back: 11 invalid JSON, 4 quotes not in the source, 1 no quotes) at 38.7 s per pair. In the hand-check sample, some local answers misstate the change (one says a phrase was changed to itself). Too slow and too unreliable for the demo; kept as an option. Saul-7B skipped (decision 16). |

## Clause type: frozen test samples (LEDGAR: seeded 1,000 of 10,000; CUAD: all 1,799 spans from 102 held-out contracts, 34 labels)

| System | LEDGAR micro / macro F1 | CUAD micro / macro F1 | s/item (CUAD) |
|---|---|---|---|
| RoBERTa-large, fine-tuned (LEDGAR 3 epochs, CUAD 5) | 0.870 / 0.796 | 0.809 / 0.710 | 0.0016 |
| Legal-BERT-base, fine-tuned (same recipe) | 0.869 / 0.781 | 0.798 / 0.705 | 0.0004 |
| Jev `jev-1.14.0` (choice over the label list, zero-shot) | 0.743 / 0.607 | 0.772 / 0.671 | 0.023 (API, 8 threads) |
| ScaleDown `scaledown/classify-1` (choice, zero-shot) | 0.717 / 0.594 | 0.724 / 0.623 | 0.126 (API, 8 threads) |
| Laya typed-decisions (local, zero-shot) | 0.262 / 0.230 | 0.490 / 0.400 | 0.22 |

On the full test sets: RoBERTa-large LEDGAR accuracy 0.869 (n 10,000), CUAD 0.809; Legal-BERT LEDGAR 0.870, CUAD 0.798. Laya's label options are cut short by its 256-token head. Encoder timings are on a shared GPU. Jev needs no training data, which matters for clause types outside LEDGAR and CUAD.

## Clause presence: CUAD windows (1,000 balanced items, 10 types; decision 23; `presence-cuad.json`)

| System | Accuracy | Brier | AUROC | s/item |
|---|---|---|---|---|
| Jev `jev-1.14.0` | 0.911 | 0.064 | 0.985 | 0.0215 |
| ScaleDown `scaledown/classify-1` | 0.898 | 0.079 | 0.986 | 0.101 |
| Laya typed-decisions | 0.664 | 0.219 | 0.731 | 0.17 |

## Severity band: ASBCA decisions (200 drawn by hash, 163 with a dollar figure; decision 32; `severity-jev.json`, `severity-laya.json`, `severity-scaledown-classify.json`)

The silver label is the band of the largest verbatim dollar figure in the same excerpt. It is a weak label (it often catches a contract's total value instead of the claim), so these are agreement rates, not accuracy.

| System | Exact | Within one band | Mean error (levels) | s/item |
|---|---|---|---|---|
| Jev `jev-1.14.0` | 0.546 | 0.871 | 0.60 | 0.17 (API) |
| Jev, confidence ≥ 0.5 (141 items) | 0.617 | 0.894 | | |
| Jev, confidence < 0.5 (22 items) | 0.091 | 0.727 | | |
| ScaleDown `scaledown/classify-1` | 0.288 | 0.724 | 1.06 | 0.80 (API) |
| Laya typed-decisions | 0.282 | 0.853 | 0.87 | 0.13 (sees about 1,000 tokens) |
| Always the commonest band | 0.331 | 0.613 | | |

## Segment: CUAD test contracts (102 contracts, 2,526 gold spans; `segment-cuad.json`)

| Splitter | Gold spans kept in one segment | Median gold share of its segment | Segments per contract (median) | Single-segment contracts |
|---|---|---|---|---|
| Rules, line-start headings only (before) | 0.832 | 0.013 | 2.5 | 47 |
| Rules + inline headings (pick) | 0.732 | 0.137 | 31.5 | 7 |

Extraction numbers above come from `extract-gliner2.json` and `extract-regex.json`. Every file is in `M:/Coding_Projects/quantify/data/derived/bakeoff/`.

## Embed and rerank: ACORD (56 test queries, ranking each query's rated pool of about 1,083 clauses; decision 24)

| System | nDCG@10 graded | nDCG@10 binary | First-stage Recall@50 | s/query |
|---|---|---|---|---|
| Qwen3-Embedding-0.6B | 0.634 | 0.884 | 0.782 | 2.1 (includes embedding the corpus) |
| + bge-reranker-v2-m3 (top 50) | 0.686 | 0.903 | | 1.5 |
| + Qwen3-Reranker-0.6B (top 50) | 0.699 | 0.929 | | 12.5 |
| BGE-M3 | 0.571 | 0.806 | 0.668 | 2.2 |
| + bge-reranker-v2-m3 (top 50) | 0.660 | 0.865 | | 2.4 |

Ranked across the whole corpus, as in `bakeoff-results.md`, Qwen3-0.6B scores 0.141 and the rerankers add about 1 point. Unrated clauses fill the top 10 there and count as irrelevant. For reference, the paper's BM25 baseline scores 54.0. These are single runs on a shared GPU, so the times are rough. With 56 queries, the reranker gains are not tested for significance.

## Link: dispute to clause (no gold; proposals only)

`pipeline.link.propose`, run on the first 200 ASBCA decisions (by id) with Jev:
- Each decision is cut into 1,200-character windows (verbatim spans), and each window's nearest wording-family pattern is found.
- For each clause type, the best window above cosine 0.5 goes to Jev as a noul ("does the dispute turn on a clause like this?") plus a role choice.
- A link is proposed when the noul is at least 0.5 and the role is not "none".

Result: 18 proposals from 200 decisions, using 350 calls and 303k input tokens (about $0.01). All are written as `attribution` rows with status `proposed`, so they appear in the review queue.

| Clause type | Role | Proposals | Mean noul |
|---|---|---|---|
| Termination For Convenience | primary | 6 | 0.78 |
| Termination For Convenience | contributing | 3 | 0.60 |
| Liquidated Damages | primary | 3 | 0.81 |
| Liquidated Damages | contributing | 2 | 0.77 |
| Cap On Liability | primary | 4 | 0.55 |

Not an accuracy figure: no lawyer has checked these. In a first 50-decision run, I read the 5 proposals. Two were clearly right (liquidated damages, termination for convenience). Two were weak cap-on-liability matches, which came from a bug that allowed two proposals of the same clause type per decision; it is fixed.

## Not run, and why

| Backend | Reason |
|---|---|
| ScaleDown summarize (OpenRouter) | Probed (HTTP 200 in 2.31 s) and not built (decision 36). It condenses/paraphrases clauses rather than comparing them or citing verbatim differences, so it adds nothing over the deterministic template explainer (decision 29). |
| Kanon 2 Embedder, kanon-2-reranker, Kanon 2 Enricher, Kanon universal classifier | No `ISAACUS_API_KEY`. |
| Lawma 8B, Saul-7B-Instruct | Over the download limits; decision 16. |
| Frontier LLM baseline (Anthropic, OpenAI) | No key in `.env` or Doppler `quantify`. |
