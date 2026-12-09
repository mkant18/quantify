# New wording retrieval diagnosis

Read-only diagnosis of the three positive `new_wording_retrieval` misses, followed by a local representation comparison on the 12 newly authored development rows. All source query text was already charged or already in the authorized development set; no additional semantic examples were created. Similarities used the installed local Qwen model and all 20 published analogous references. Eleven missing reference vectors were regenerated in memory through the same local embedder path used by retrieval. PostgreSQL reported `transaction_read_only=on`; no permanent data changed.

## Findings

| Probe | Saved type prediction | Correct reference and current clause score | Diagnosis |
| --- | --- | --- | --- |
| `nw_001` | Revenue/Profit Sharing (`0.965`) | Wood clauses `57478`/`57480`, Exclusivity, `0.4979`/`0.4820` | Strict type filtering disagrees with the expected Exclusivity label, so Wood is outside the current candidate set. Even with the expected type, both raw clause similarities are below the `.72` retrieval cutoff. |
| `nw_003` | Liquidated Damages (`0.323`) | JMD clause `60047`, `0.4336` | Type matches. JMD ranks first among same-type references, but the score is below `.72`; no type correction explains the miss. |
| `nw_004` | Anti-Assignment (`0.411`) | PPG clause `59913`, Anti-Assignment, `0.5566` | Type and published reference are correct. Clause `59913` is published but has no stored vector; the runtime embeds it on demand. Its score remains below `.72`. Clause `59914` is a distinct Change Of Control reference, not a replacement for `59913`. |

The saved generic `no_compatible_reference_above_threshold` trace reason does not distinguish a type-filter exclusion from a low score. `nw_001` has both problems; `nw_003` and `nw_004` are chiefly cutoff misses. `api/repo.py` filters on exact `clause_type` and defaults precedent retrieval to `.72` (`retrieve_precedents` / `_retrieve_precedents`, lines 564–685). The saved traces show the encoder labels and empty results in `docs/evidence/2026-12-04-continuation/candidate-dev-v2.json` and `candidate-val.json`.

## First challenger to evaluate

The local embedder ships a Qwen `query` prompt, but current retrieval calls `Local.embed` in document mode for the query. I compared the current clause text with a generic, published-reference document assembled from its existing reviewed `issue`, `similarity_basis`, and `clause_quote`; reference documents used document mode and queries used the shipped query prompt. This ranked the expected case first for all three positives:

- `nw_001`: Wood `57480` at `0.5742`; next case `bloor-v-falstaff-1979` at `0.3119`. The existing classifier still predicts the incompatible type.
- `nw_003`: JMD `60047` at `0.4947`; next Liquidated Damages case at `0.3722`.
- `nw_004`: PPG `59913` at `0.6153`; next case `cincom-novelis-software-license-merger` at `0.5624`.

This is the best case ranking among the compared representations, but the lowest positive is still below `.72`. The one rejection probe also argues against broad threshold lowering: forbidden Kamco clause `60350` scores `0.5017` against its clause, `0.5030` against basis-only text, and `0.3867` against the composite document with a prompted query. On that composite, unrelated Landsman/Warranty Duration ranks above Kamco at `0.4173`. These four purposive probes do not calibrate a threshold or prove generalization.

## Development comparison and selected candidate

The 12-row development set has three positive rows and nine nominal hard negatives. The label overlay quarantines five disputed negatives, leaving six positive rows and five usable negatives after adding the original four probes. All 16 rows and all 20 published-reference scores are preserved in [dev-matrix.json](dev-matrix.json); only the five quarantined rows are excluded from separation summaries.

The selected first candidate uses the composite reference document with the current document-mode query vector. It ranks each of the six expected positive cases first, but also ranks a forbidden case first on four of the five valid negatives. Scores overlap: minimum positive `0.4775`, maximum valid-negative forbidden score `0.5596`. There is no cutoff that retrieves every positive while rejecting every valid negative. A selective `.60` score floor plus `.03` global distinct-case margin yields two of six positive hits (`nw_004` and `wd_009`, both PPG) and zero of five valid-negative hits. The two passing PPG margins are `.0573` and `.0335`. Other positive cases abstain.

Implementation keeps the original `.72` type-compatible clause search first. Only when that returns no precedent does a local Qwen 0.6B lane rank composite reviewed documents across all types; it returns the global winner only when its type still matches the current CUAD label, its score is at least `.60`, and its global margin is at least `.03`. This recovers the two PPG positives. It still abstains on Wood (`nw_001`) because CUAD predicts Revenue/Profit Sharing, and JMD (`nw_003`) because the composite score is below `.60`. These parameters are a selective development candidate, not validated thresholds or a retrieval-accuracy claim. The added three-query development set and paired API evaluation are left to the root agent; this diagnosis did not run them.

The focused API test file passed 11 tests; the successful output is [pytest-precedent-api.txt](pytest-precedent-api.txt). Two earlier targeted runs failed and were corrected: the first multi-reference fixture reused a unique source key; the later API-path fixture omitted the deterministic encoder, so the host model selected another type. The fixture now gives each row a unique source key and injects the test encoder. Those intermediate outputs were not saved; the final passing output is preserved.

The full score and rank matrix, including all 20 references, reference-vector provenance, PPG publication/type checks, and both query modes, is in [retrieval-diagnostic.json](retrieval-diagnostic.json). The embedding implementation and shipped prompt are in `pipeline/models/embed.py`; no model/provider replacement was tried. No application or evaluator files changed during this diagnosis.
