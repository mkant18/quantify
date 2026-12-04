# Contract defect benchmark

Run from a source checkout with the project's Python dependencies installed. The corpus is ordinary Git-tracked UTF-8 JSONL under `benchmarks/contracts/`; it requires no database, model download, archive extraction, or external dataset fetch to validate or score. Repository attributes pin JSONL to LF so frozen shard hashes survive Windows and Unix checkouts.

## Offline validation and scoring

```powershell
python -m pipeline.eval validate
python -m pipeline.link.self_test --suite drafting validate
python -m pipeline.eval score --ids A-0004 --predictions path/to/predictions.jsonl --output scorecard.json
```

Validation checks input/gold/review identity, original-text offsets, rules and authorities, quotas, scenario isolation, duplicates and size. `--partial` is for authoring only: a partial pass is not a completed corpus. Semantic quality and independent review are recorded separately in the review ledger.

Predictions must contain exactly the selected IDs and input hashes, a consistent detector fingerprint/backend/prompt version, rule version/hash, threshold 0.5, execution status, and findings. Findings carry a rule ID, clause ID, status, probability when assessed, evidence offsets, and reason. Duplicate findings, stale rules, malformed probabilities and invalid offsets are rejected. Unknown rule findings count as extra findings; they cannot match known gold.

Clause IDs `c1`, `c2`, ... follow blank-line-separated paragraphs. Offsets are zero-based Unicode character positions in the unchanged original text, with exclusive ends. Each evidence span lies within one paragraph. A cross-clause finding can cite multiple paragraphs. Omissions cite the affected clause scope rather than invented words.

Scores separate defect identity from evidence grounding. Localization requires a predicted span to cover at least half of each required gold span; touching one character is insufficient. A supported missed positive, error, or abstention remains a miss. Unsupported positives lower full-corpus recall and are also reported as capability gaps. Exact-case correctness requires all annotated states, no extra findings, grounded positives, matching required authorities and completed execution. Clean false alarms and insufficient-context overreach have separate denominators. On insufficient-context controls, both a positive defect claim and a definitive absence claim count as overreach; negative overreach is also reported separately. Error and unsupported decision counts are reported independently of execution errors and unsupported positive coverage. Classification agreement is never defect accuracy.

Legal-rule results are available by rule ID and primary basis, separately from classification and grounding. Authority references are attached from the shared registry, so an authority match measures source consistency; it does not establish independent legal research or validate every sentence of a free-form legal explanation. The scorer judges the catalogued rule/clause decision and required evidence against reviewed synthetic labels.

## Capped live runs and reuse

```powershell
doppler run -p quantify -c dev -- python -m pipeline.eval run --ids A-0004 --budget-usd 5
```

`run` sends only text, client side, brief, jurisdiction and facts to the detector. It never loads gold or review records. Default selection is `tune`. Split-specific `split_files` entries in the manifest ensure tuning run/score commands open only tuning input/gold shards; missing or overlapping mappings fail before shard access. Offline `validate` intentionally checks the structural integrity of both splits without invoking a detector. Use `--families coc,liability`, `--limit 6`, or `--changed-since previous-run-manifest.json` for smaller runs. Changes are compared by model-visible input hash.

Complete predictions are cached by input plus detector source, input normalization source, client source, model ID, rule/authority catalogue, prompt version and threshold. Repeating an unchanged selection reuses them. Per-run manifests and rule snapshots are retained in `.cache/contract-eval/runs/`; the root `run-manifest.json` points to the latest run. Raw provider responses and budget reservations remain in the ignored cache. A failed result is not cached as success.

`--changed-since` selects changed model-visible inputs only. After changing shared rules, authorities, prompts, detector code or model, select the relevant tuning cases again without this filter; their changed detector fingerprint prevents stale cache reuse. A gold-only correction requires rescoring saved predictions against the corrected gold, provided their input and rule hashes still match.

The direct Jev transport reserves a conservative upper bound before every request in a persistent SQLite ledger, including at least the documented maximum request context. Only the price-qualified pinned Jev 1.13 and 1.14 model IDs are accepted. It limits the run to at most $5 and 60 calls by default, makes no automatic retries, and stops dispatch if billing/usage is uncertain. A completed, reconciled call consumes its reported input cost; pending or uncertain calls retain their full reservation. `reserved_upper_usd` is cumulative historical preflight bounds, while `charged_or_reserved_usd` is the enforced current exposure. Changing the cache directory creates a different ledger: preserve the original ledger when resuming a budgeted task. Price provenance is recorded with each budget summary; the verified direct-provider rate is dated 2026-12-03 and must be checked again for later use.

For a subsequently authorized full tuning evaluation, raise `--max-calls` explicitly (for example to 10000); the dollar ceiling still applies. The small verification in this delivery uses the default call limit. This harness evaluates a fixed detector; it does not run the improvement cycle.

Holdout selection requires `--split holdout --evaluation-mode` and writes an access record before loading the selected records. This is procedural protection, not secret storage. Do not point the improvement loop at holdout. No holdout inference was authorized for this implementation.

## HTTP integration

`POST /defects` accepts:

```json
{"text":"1. Termination. Customer may terminate immediately.","client_side":"Supplier","brief":"Require at least 30 days of prior written notice.","jurisdiction":"NY","facts":{"contract_kind":"services"}}
```

The endpoint is separate from `/score` and `/analyze`; ordinary classification requests do not trigger defect inference. Configure `DEFECT_BUDGET_USD` (greater than zero and at most 5), `DEFECT_BUDGET_LEDGER` and the existing `TYPESAFE_API_KEY` before starting the server. Requests cannot select arbitrary models or pass gold metadata. Without configured inference, the endpoint returns 503; malformed input returns 422. Provider/model failures return an explicit `status: error` assessment, never a clean document. Existing demo authentication limitations remain unchanged.

```powershell
$env:DEFECT_BUDGET_USD = '5'
$env:DEFECT_BUDGET_LEDGER = '.cache/contract-eval/budget.sqlite'
doppler run -p quantify -c dev -- python -m uvicorn api.main:app --host 127.0.0.1 --port 8027
# In another terminal; at most six tuning cases:
python -m pipeline.eval.smoke_http --ids A-0004,A-0016,A-0019
```

The detector first resolves applicability and context per rule/clause, then decides defect presence, then confirms a typed rule-specific reason and selects typed evidence locations. A positive probability alone cannot bypass reason confirmation; an unsubstantiated reason produces an explicit abstention. Present findings include a stable reason_code. Every stage receives full supplied document context. Legal checks use the shared source catalogue and supplied facts, not hidden case answers. Results are bounded synthetic-rule assessments, not general enforceability opinions or dispute-risk estimates.

## Integration limits

The existing classification self-test remains available. `--require-backend postgres` fails when the database or required estimates fall back to synthetic memory. Its reports identify the actual backend and describe model agreement without claiming independent verification.

This change does not invoke or schedule the refinement loop, retrain models, modify production databases, deploy, or turn synthetic data into litigation evidence. The corpus and code must be reviewed together when the rule catalogue changes. This delivery retains author/reviewer staging text sources as audit history under the user's save request. Superseded and rejected drafts there are excluded from manifest corpus loading. Model outputs, keys and local caches remain outsideGit.
