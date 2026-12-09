# Supplemental wording evaluation design

## Purpose and limits

This supplemental lane measures whether a new candidate improves retrieval of reviewed precedents for constructed clause wording while retaining safe rejection of reviewed hard negatives. It compares the preserved application at locked commit `62ec8f9ea22e8cb3372dca76ea9252714443bceb` with a separately identified candidate. The locked application is the baseline for this comparison; it is not mislabeled as immutable main.

The charged corpus is capped at 200 semantic examples. The historical campaign consumed 173. This lane allocates 24 constructed queries: 12 exposed development queries and 12 reserved challenge queries. A separate optional development run uses the final 3 examples for source-informed PPG-family hard negatives. Quarantined labels remain charged. A wording example is one query text; repeated endpoints and local runtime modes are paired observations, not additional semantic examples.

Every query is derived from reviewed source comparisons and a named mechanism. These dependent constructions can test sensitivity to wording and the specified contrasts. They are not independent agreement-level gold, do not establish performance on new agreements, and do not support legal conclusions.

## Dataset contract

Development and challenge records live in separate files, as do their ID-only label-quarantine overlays. The development command opens only the development dataset and development overlay. Challenge content and its overlay stay in dataset-author custody until the source and evaluator are frozen. Before parsing either challenge file, the challenge-freeze command checks their raw bytes against the authorized reserved fingerprints and captures both source trees, evaluator, fixed configuration, local model files and permanent index fingerprint. It writes a create-once lock. Evaluation requires an exact lock match and creates its own exclusive start marker before parsing queries or issuing requests. The challenge subprocess independently checks its lock, parent marker, byte hashes and source snapshot before parsing a query; each arm has a create-once marker.

Each query records a stable ID, family group ID, mechanism, polarity (`positive` or `hard_negative`), split, anchor, clause type, text, reviewed expected reference-clause IDs, forbidden and irrelevant case keys, source URL and review basis. Positive queries require all mapped case/reference pairs. Hard negatives require no mapped positive case and identify only source-reviewed exclusions. Any unresolved label is listed in that split's overlay; the example remains charged but is omitted from API requests and scored neither as a positive nor a negative. Unknown returned cases, missing expected cases, unsupported references or sources, and malformed responses fail the full-evidence pass. No-hit is not evidence of no litigation.

The runner converts each record into the existing `precedent_retrieval` scoring contract and delegates to `eval.scoring.score_example`; it does not create a weaker wording-specific pass rule. `--extra-dev` runs the separately budgeted three PPG-family hard negatives under the same two arms, model/index/configuration checks, modes, endpoints and output capture. It opens only its development dataset and overlay.

## Paired execution

The runner starts one worker process per source tree. Both workers receive the same fixed local configuration, query file, split, request ordering and modes (`embedding`, `type_only`, `keyword`). Each submits each wording query through `/score` and `/analyze`. API request capture records the full response, HTTP status, elapsed milliseconds, retrieval timing, trace correlation, spend response, spend ledger and spend-completeness status.

Workers remove provider credentials, enforce a zero paid-call cap, use the installed local encoder and embedder, write traces and spend only to temporary PostgreSQL tables, and set permanent transactions read-only. The runner compares source-independent configuration, evaluator fingerprint, model fingerprints and permanent index hashes across arms, and confirms the index is unchanged after each arm. Separate processes prevent imported application modules from crossing arms.

The paired report separates positive exact-reference hits from hard-negative safety, then reports full conservative evidence passes, unjudged returns, missing references, wrong references, forbidden/irrelevant returns, status/errors, timing and spend. Query rows are grouped by source mechanism. It also reports paired candidate-minus-baseline changes. Repeated endpoint/mode rows remain clustered within each query family.

## Exposure and stopping rules

Development rows may be inspected and rerun while the candidate is being tuned. Challenge rows may be evaluated only after source and evaluator code lock. The challenge marker is created once before the first request; an interrupted run is consumed and cannot be restarted as fresh. Any candidate or evaluator change after challenge exposure requires a separately approved new design and remaining budget. The challenge comparison is not substituted for, or represented as a rerun of, the consumed historical final campaign.

The original four exposed wording probes remain integration regressions. `eval/wording_regression.py` runs the existing evaluator against the locked 62ec8f9 candidate on exposed development or validation only; the protected final split is unreachable. Review its returned case/reference pairs separately from typing scores. The old final candidate, its consumed final outputs, historical evaluator, ledger and markers remain historical records. This supplemental runner writes only its own new files and does not mutate those artifacts.
