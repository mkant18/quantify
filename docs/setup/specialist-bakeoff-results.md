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

## Clause type or abstain, end to end (2026-12-03; `bakeoff_type.py`, `type-cuad.json`)

CUAD held-out contracts: 1,799 spans, 34 labels. Wording families and the kNN index are built from the 7,227 train-contract spans only, in memory (the Postgres families include the test contracts). Classifier rows reuse the saved per-item predictions from the table above, so no paid calls were made. 17.5% of test spans share their text with another label, so "lenient" counts any gold label of that text. A 95% interval on these rates is about ±1.8 points; differences under 2 points are not separable.

**All 34 types indexed (an abstain counts as wrong)**

| Method | Right | Lenient | In scope: right / wrong type / abstain | Out of scope flagged |
|---|---|---|---|---|
| vote: roberta + legal-bert + kNN10 + jev + scaledown | 0.811 | 0.907 | 0.811 / 0.189 / 0.000 | n/a |
| roberta-large | 0.809 | 0.905 | 0.809 / 0.191 / 0.000 | n/a |
| vote: roberta + kNN10 + jev | 0.808 | 0.903 | 0.808 / 0.192 / 0.000 | n/a |
| vote: roberta + legal-bert + kNN10 (local only) | 0.807 | 0.902 | 0.807 / 0.193 / 0.000 | n/a |
| legal-bert | 0.798 | 0.886 | 0.798 / 0.202 / 0.000 | n/a |
| jev | 0.772 | 0.866 | 0.772 / 0.228 / 0.000 | n/a |
| scaledown | 0.724 | 0.819 | 0.724 / 0.276 / 0.000 | n/a |
| kNN k=10 over train clauses | 0.702 | 0.788 | 0.702 / 0.298 / 0.000 | n/a |
| kNN k=1 over train clauses | 0.654 | 0.729 | 0.654 / 0.346 / 0.000 | n/a |
| family, no cut | 0.601 | 0.677 | 0.601 / 0.399 / 0.000 | n/a |
| laya | 0.490 | 0.555 | 0.490 / 0.510 / 0.000 | n/a |
| family, cut 0.6 (old demo) | 0.473 | 0.538 | 0.473 / 0.212 / 0.315 | n/a |
| family, cut 0.6 + guard (current) | 0.473 | 0.538 | 0.473 / 0.212 / 0.315 | n/a |

**Demo scope: 7 types indexed (right = gold type in scope, abstain out of scope)**

| Method | Right | Lenient | In scope: right / wrong type / abstain | Out of scope flagged |
|---|---|---|---|---|
| vote: roberta + kNN10 + jev | 0.911 | 0.923 | 0.763 / 0.085 / 0.152 | 0.043 |
| vote: roberta + legal-bert + kNN10 + jev + scaledown | 0.909 | 0.922 | 0.772 / 0.087 / 0.140 | 0.047 |
| roberta-large | 0.906 | 0.918 | 0.779 / 0.076 / 0.145 | 0.054 |
| vote: roberta + legal-bert + kNN10 (local only) | 0.904 | 0.917 | 0.777 / 0.085 / 0.138 | 0.055 |
| legal-bert | 0.900 | 0.912 | 0.770 / 0.090 / 0.140 | 0.059 |
| jev | 0.897 | 0.909 | 0.745 / 0.106 / 0.149 | 0.055 |
| scaledown | 0.879 | 0.892 | 0.694 / 0.108 / 0.198 | 0.062 |
| family, cut 0.6 + guard (current) | 0.861 | 0.872 | 0.494 / 0.140 / 0.366 | 0.022 |
| kNN k=10 over train clauses | 0.856 | 0.868 | 0.637 / 0.138 / 0.225 | 0.074 |
| kNN k=1 over train clauses | 0.834 | 0.847 | 0.595 / 0.163 / 0.241 | 0.089 |
| laya | 0.755 | 0.759 | 0.329 / 0.223 / 0.448 | 0.109 |
| family, cut 0.6 (old demo) | 0.726 | 0.737 | 0.529 / 0.154 / 0.317 | 0.211 |
| family, no cut | 0.176 | 0.189 | 0.726 / 0.274 / 0.000 | 1.000 |

Reading: apart from Laya, the family matcher is the weakest way to decide the type (0.47 with the cut, 0.60 without, against 0.81 for RoBERTa-large and 0.80 for Legal-BERT; the two encoders are not separable at this sample size). Votes across models add under half a point, inside the noise. The guard shipped in decision 37 cuts out-of-scope flags from 21% to 2% at a cost of 3.5 points of in-scope recall. Pick: let the fine-tuned encoder decide the type, then use the nearest family *within that type* for the exemplar and statistics. Not built yet.

## Drafting-flaw checks: feasibility (2026-12-03; `bakeoff_flaws.py`, `flaws-synthetic.json`)

SYNTHETIC test set: 17 change-of-control termination clauses (Michael's test clause plus 16 written for this test), 5 flaws each switched on or off by construction, 85 yes/no decisions. Written by the model, not lawyer-reviewed. One request per clause with five noul questions. This shows whether the approach can work; it is not a benchmark.

| System | Accuracy | AUROC | Brier | Flaws found in the test clause | Per-flaw accuracy (discretion / low trigger / no carve-out / no notice / no refund) |
|---|---|---|---|---|---|
| jev | 1.000 | 1.000 | 0.007 | 5 of 5 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 |
| mean(jev, scaledown-classify) | 1.000 | 1.000 | 0.052 | 5 of 5 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 |
| keyword | 0.871 | 0.855 | 0.129 | 4 of 5 | 0.65 / 1.00 / 0.94 / 1.00 / 0.76 |
| scaledown-classify | 0.847 | 0.830 | 0.159 | 5 of 5 | 1.00 / 1.00 / 0.88 / 1.00 / 0.35 |
| laya | 0.612 | 0.732 | 0.226 | 4 of 5 | 0.41 / 0.41 / 0.53 / 0.71 / 1.00 |

Two runs. Run 1 (`flaws-synthetic-run1.json`) worded the refund question as "give the terminated party a refund", which is ambiguous about who is refunded: Jev 1.000, ScaleDown 0.776 (0 of 17 on that question). The question was reworded once and everything re-run; the table is run 2. That is tuning on the test set, so ScaleDown's run-2 figure is optimistic.

Reading: Jev answered all 85 correctly in both runs and found all five intended flaws in the test clause. The regex baseline gets 0.87 and misses paraphrases ("as it sees fit", "for any reason") and negation ("without refund" reads as a refund). ScaleDown is unreliable on the refund question; Laya is near chance on two. Spend: Jev 34 requests (18,900 input tokens), ScaleDown 34 requests (53,360 input tokens). A perfect score on 17 clean, single-topic clauses written by the same model that wrote the questions will not hold on real contracts; the next step is a lawyer-labelled set.

### Addendum: the recommended arm, the cut, and the flaw questions on real clauses

Rows labelled "(current)" above describe the app when this ran. Decision 39 has since built the recommended arm into scoring.

Demo scope has 435 in-scope spans of 1,799, so the blended "right" column is mostly out-of-scope abstains. Read the in-scope and out-of-scope columns: RoBERTa-large gets 0.779 of in-scope spans right and flags 0.054 of out-of-scope ones; the current matcher with the guard gets 0.494 and 0.022. The guarded matcher flags less out of scope, and finds far fewer in scope.

**Abstain cut for the family matcher, demo scope** (tuned on test: this shows the trade-off, it is not a calibrated pick):

| Cut | 0.40 | 0.50 | 0.55 | 0.60 | 0.65 | 0.70 | 0.80 |
|---|---|---|---|---|---|---|---|
| In scope, right type | 0.724 | 0.697 | 0.639 | 0.529 | 0.423 | 0.313 | 0.159 |
| Out of scope, flagged | 0.922 | 0.603 | 0.389 | 0.211 | 0.127 | 0.064 | 0.019 |

No cut does both jobs: 0.6 loses a quarter of the reachable in-scope matches and still flags a fifth of out-of-scope clauses. A similarity cut is the wrong tool for deciding the type.

**Encoder decides the type, then the nearest family within that type** (RoBERTa-large; train-only families). Demo scope: type right for 0.779 of in-scope spans; right with a family at or above 0.6 for 0.510, at or above 0.5 for 0.699, and with any family of that type for 0.779. All 34 types: 0.809, 0.504, 0.700, 0.805. So the type is right far more often than under the matcher, but only about half of clauses have a close family (0.6) to show statistics for. Once the encoder owns the type decision, the cut only says how typical the wording is; the recommendation is to show the nearest family of the right type with its similarity, and to say "unusual wording" below the cut instead of abstaining on the type. Legal-BERT is within about a point on every figure.

Not run: the reranker arm, and a cut chosen on held-out train contracts.

**Jev's five flaw questions on the 253 real CUAD Change Of Control clauses** (`flaws-cuad-coc-jev.json`; no gold labels). Share flagged: free discretion 17.8%, low trigger 4.3%, no reorganisation carve-out 94.1%, no notice or cure 87.7%, no refund or transition 100.0%; all five 0.8%. CUAD spans are fragments (median 304 characters), and ten read by hand were mostly silent on refunds, carve-outs and notice, several not termination rights at all (an assumption covenant, a definition, an anti-assignment sentence). The two questions about what the clause says behave plausibly. The three about what it lacks fire on nearly everything, because a fragment that is silent "lacks" the term. Those checks need the whole clause with its definitions and the related termination and fees sections, plus a first question asking whether the text grants a termination right at all. 253 Jev requests, 140,346 input tokens.

