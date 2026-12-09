# Quantify wording retrieval follow-up — 4 December 2026

Status: frozen candidate evaluated; local evidence and independent final review complete. No application changes followed challenge access. [FINAL-REVIEW.md](FINAL-REVIEW.md) confirms the narrow PPG gain, remaining misses, custody repair and presentation limitation.

## Result and remaining gap

The selected local retrieval fallback recovers the PPG license-transfer example from the original three exposed misses: **0/3 to 1/3** on both `/score` and `/analyze`. It also recovers one of three new development positives. The reserved constructed challenge improves **0/6 to 1/6** positives, again PPG; **3/3** scored negatives remain rejected. Wood, JMD and one of the two reserved PPG positives remain misses. This is a narrow improvement within the tested license-transfer mechanism, not a general retrieval accuracy estimate or proof of a globally optimal configuration.

The comparison baseline is the **previous locked candidate**, commit `62ec8f9ea22e8cb3372dca76ea9252714443bceb`, in `audit-antigravity-tuning`. That worktree remains preserved. The prior comparison with unchanged main and the consumed original final remain historical evidence; neither is relabeled as a new follow-up test.

## What changed and why

The original typed clause-text search and its `.72` cutoff remain first. After it abstains, the installed local Qwen model may search a composite of the existing reviewed issue, similarity basis and reference clause. This supplemental route requires a predicted Anti-Assignment or Non-Transferable License type, explicit license-transfer language in the query and reviewed issue/basis, a score of at least `.60`, and a margin of at least `.03` over the next distinct case. It ranks across published references before checking the winning reference's contextual type compatibility. It returns one reviewed reference and retains its sources, limitations, stored comparison scope and `draft_analysis=false`.

The fallback is limited to local `qwen3-0.6b`; it adds no remote-provider calls or stored embeddings. It reuses the existing query vector and caches in-memory reference vectors. Clause classification and risk estimates are unchanged. The UI names the supplemental score “reviewed-mechanism similarity”; it does not call the stored notes an analysis of the submitted draft.

The three original misses had different causes. Wood was filtered by the predicted Revenue/Profit Sharing type and had low raw similarity. JMD had the expected type but low similarity. PPG had the expected type and a published reference, but its raw similarity was below cutoff; its missing stored vector was already embedded on demand. Composite reference representation improves ranking, but positive and negative scores overlap. A broader version was rejected after it newly retrieved forbidden Kamco for `ex_122` and unjudged MetLife for typing row `ex_002`. The selected capability restriction removes those observed spillovers without case-ID exclusions. See [diagnosis.md](diagnosis.md), [retrieval-spillover.json](retrieval-spillover.json) and [SELECTION-DECISION.md](SELECTION-DECISION.md). The diagnostic document describes earlier stages; the frozen code and this report specify the final selected scope.

## Budget, labels and independence

The ceiling is fully used: **200/200** = 167 historical manifest rows + 4 old wording probes + 2 historical contract compositions + 27 new wording examples. The new allocation is 12 development, 12 reserved and 3 additional development negatives. A source-label review quarantined five development and three reserved examples before experiments because their negative labels were not defensible. Their texts remain unchanged and all eight still count; no examples were replaced or reclaimed. The final three examples cover PPG-adjacent development negatives because the original PPG negatives were among the ambiguous labels.

The author was separated from application implementation and saw reviewed sources, not application outputs. This is procedural custody, not cryptographic blinding. New variations are dependent, source-informed constructions within three known mechanisms. They are not independent unseen-agreement evidence or lawyer-validated relevance gold. The consumed original final was not queried, and exposed failures were not reshuffled into the new reserved challenge. See [AUTHORING-LEDGER.md](AUTHORING-LEDGER.md), [budget.json](budget.json), [PROTOCOL.md](PROTOCOL.md) and the immutable label overlays.

## Selected development and regression evidence

| Lane, embedding mode | Previous candidate | Selected candidate | Qualification |
| --- | --- | --- | --- |
| Original exposed wording positives | 0/3 | 1/3 | PPG only; both endpoints |
| New development positives | 0/3 | 1/3 | PPG only; both endpoints |
| Original wording negative | 1/1 rejected | 1/1 rejected | Both endpoints |
| New scored development negatives | 4/4 rejected | 4/4 rejected | Five other authored rows quarantined |
| Additional development negatives | 3/3 rejected | 3/3 rejected | PPG-adjacent contrasts |

The two endpoints and three fallback modes repeat the same examples; they do not multiply the semantic sample size. Type-only and keyword fallback modes recover no wording positives and retain the same negative rejections. The combined exposed positives are 0/6 versus 2/6, both gains in the same PPG mechanism; this dependence precludes treating the gains as six independent accuracy trials.

Selected new-development artifacts are `paired-dev-v4.json` and `paired-extra-v3.json`. Full exposed regression pairs contain 531 development and 156 validation requests per arm. `exposed-baseline-{dev,val}.json` are compared with `exposed-candidate-{dev,val}-v2.json`; the resulting comparisons are `comparison-exposed-{dev,val}-v2.json`. Comparing every returned reference, including typing rows, finds no development change and only the expected PPG reference `59913` for `nw_004` in validation. Typing, indexed-precedent and exact indexed-clause lookup pass counts are unchanged. Exact lookup is kept separate from new-wording retrieval.

There is **no new** forbidden or unjudged retrieval in the selected exposed pairs. An existing unjudged MetLife `60014` return for `ex_112` in embedding `/analyze` remains in both arms. That row still lacks a complete relevance judgment; unchanged typing pass counts do not resolve it. Complete source/status/reference checks have zero critical errors in the selected pairs. [SELECTION-REVIEW.md](SELECTION-REVIEW.md) records the independent prechallenge verdict.

## Freeze and reserved campaign

Application commit: `e355a47e1e3d955f1c6fba1df1efa2765581ead7`. Application SHA256: `db7fb366e30654240e6bc9585b12c59182503818f20c6b55ac123f56e2f40304`. The initial `challenge-lock.json` binds application, evaluator, models, configuration, index, dataset and overlay before developer challenge access. Reserved query bytes SHA256: `5709e0e5e9370f7897a900c44e49272cfe9fc9e50a3ee87aaa9f8b79dce33d20`.

The initial campaign parsed the reserved set but stopped before any API/model request because a redundant ID-set check compared compact-JSON and spaced-JSON hashes. Reserved file and overlay hashes matched the lock. The original lock, marker, failed log and empty local attempts directory remain preserved. [REPAIR.md](REPAIR.md) records the verifier-only repair. `challenge-lock-repaired.json` and `challenge-resume-history.json` bind repaired evaluator SHA256 `bb85c43d9053e7de32b64a0d6776a1b1123db64eb39638418ef89624bce258c0` to the same application, query, label, model, configuration and index hashes. Semantic scoring did not change. The original campaign resumed once with separate create-once parent/arm markers; its exposure was not reset and it is now consumed.

`paired-challenge-resumed.json` contains **54 requests per arm**: nine scored examples, three modes and two endpoints. All 108 requests returned HTTP 200, with captured correlated traces, complete spend and zero paid calls. Conditions matched. Both embedding endpoints improve from zero to one of six positive exact-reference hits, with three of three negative rejections; conservative complete passes are 3/9 versus 4/9. Type-only and keyword retain 0/6 positives and 3/3 negative rejections. There are zero critical errors, wrong-reference, forbidden, irrelevant or unjudged case returns in this challenge.

The sole recovered reserved query is `wc_010`, PPG reference `59913` (similarity `.671`, distinct-case margin `.054`). `wc_009` still misses because the explicit license-transfer query-context gate skips it. No attempt was made to relax that gate after observing the result. Per mechanism, embedding hits are Wood 0/2 -> 0/2, JMD 0/2 -> 0/2, PPG 0/2 -> 1/2. **Neither reserved PPG negative has a valid scored label**: both were quarantined before testing. The three scored challenge negatives cover Wood (two) and JMD (one); the PPG rejection boundary is supported only by exposed development contrasts. This limits the strength of the observed improvement.

## Actual journeys and checks

The frozen application passed **431 application tests** and frontend build/lint. The repaired evaluator passed **45 tests**, recorded in `pytest-evaluator-repaired-final.txt`; its 13 focused guards also passed. The initial repair-test fixture accidentally omitted underscores from the IDs and used the old marker-path expectation; `resume-tests-initial-failure.txt` records a reconstructed failure summary, not retained raw pytest output. This continuation includes the prior cold raw-pgvector route regression and additional focused supplemental-retrieval tests. Unit tests reuse charged semantic text or structural vectors; they add no uncounted semantic variations.

`browser-wording.json` records eight real loopback requests through the web UI: all four already exposed wording probes through both `/score` and `/analyze`. All **40 checks passed**, covering HTTP status, complete zero provider spend, precedent arrays, reference scope, visible case and reference text, preserved source hrefs, limitation text, the mechanism-score label and desktop/mobile overflow. Screenshots are `browser-wording-1440.png` and `browser-wording-375.png`. External source pages were not opened; href preservation is not source-page availability proof. A further visible browser request reused `nw_004` and opened its reference notes in the delivered local viewer.

One UI limitation remains: the unchanged plain summary says “we have no similar real clause of that type on file to compare it with” above a displayed retrieved reference. It describes the preceding wording-family abstention imprecisely. The detailed reference panel is correctly scoped, but the summary should be clarified in a later change. The frozen application was not silently edited after challenge access to remove this contradiction.

## Accounting, preservation and reproduction

All selected requests capture whole-request timing, retrieval timing, response status, trace correlation and spend-ledger status, including embedding/type-only/keyword modes and both endpoints. Cold initialization is included. Exact contract lookup marks inapplicable retrieval accounting explicitly. Zero provider cost means zero paid model calls in the credential-disabled local configuration; local hardware/electricity costs are not priced. Timing is descriptive, not a latency improvement claim. Separate processes, cache warm-up and cold starts limit timing comparisons. Final compact numbers are generated only from saved selected outputs by `summarize_results.py`.

| Selected saved requests, including reserved challenge | Previous candidate | Selected candidate |
| --- | ---: | ---: |
| HTTP 200 requests | 801/801 | 801/801 |
| Captured trace and complete spend | 750 | 750 |
| Exact lookup: trace/spend not applicable | 51 | 51 |
| Summed complete-request milliseconds | 82,253.841 | 77,275.197 |
| Summed retrieval milliseconds, 750 measured requests | 2,993 | 3,588 |
| Paid calls / USD | 0 / $0 | 0 / $0 |

These **1,602** saved TestClient requests exclude the eight real browser HTTP requests and the additional visible UI request. They also exclude earlier diagnostic/rejected development attempts, which remain separately preserved. The test harness invokes actual ASGI API routes with real local models and PostgreSQL retrieval; the separate browser run proves the loopback server/UI path. Credential-disabled runs do not qualify live remote providers or production operation.

No model training, provider replacement, permanent index changes, merge, push or deployment occurred. Query embeddings and logs remain in memory or connection-local temporary tables under the read-only evaluator. Earlier rejected attempts, checkout byte repair, copied ignored ONNX test bundle, fixture failures and verifier failures are retained or explicitly documented; they are not pooled into selected results. The previous candidate, original owner checkout and Antigravity session were left untouched.

[REPRODUCE.md](REPRODUCE.md) contains local commands and campaign custody restrictions. Recompute comparisons and summaries from saved artifacts without inference. Exposed reruns remain development repetitions; the reserved campaign is not fresh after use. No semantic budget remains. The local viewer is [http://127.0.0.1:5175/](http://127.0.0.1:5175/) on this computer; it is not phone-accessible.

`integrity-verification.json` records 11 passed final preservation/freeze checks. `artifact-manifest.json` binds the versioned evidence to Git blob IDs and SHA256 hashes; the locks separately bind exact source, data and custody bytes.
