# Verification in progress

Base: e86aa05e387a86900403f740a230c0623a9446b6, isolated codex/contract-benchmark worktree.

## Software verification

131 Python tests passed. Includes actual FastAPI routing with injected typed responses, multi-paragraph context, clean/insufficient/unsupported/error states, strict score joins and malformed outputs, cache reuse without gold access, holdout dispatch gate, persistent budget stops, and the heading/fallback fixes. These deterministic checks do not establish model accuracy.

The existing self-test entry point successfully invokes the corpus validator. Final corpus acceptance remains pending authoring/review.

## Live HTTP verification

Six approved tuning inputs were sent to a real localhost uvicorn server at POST /defects, using the existing direct Jev client. All six requests completed. IDs: A-0004, A-0016, A-0019, B-0002, B-0011, B-0020.

Against the independent gold: 3 of 3 positive defect identities found, 3 extra findings, 2 of 3 positives with matching evidence, no false alarm on the one clean control, correct abstention on both insufficient-context controls. Exact-case score is 4/6 under the documented combined identity/evidence/state criterion. This small purposive sample is engineering verification, not corpus-wide accuracy. No thresholds were swept, models retrained, or scheduled/autonomous refinement cycle run. Initial implementation verification included correcting missing family-scope instructions before the six-case HTTP check. No holdout inference was performed. The corpus reviewer and authors did not receive detector outputs.

An earlier one-case transport probe plus the six-case HTTP verification made 19 requests. Provider-reported input tokens: 98,411. Estimated direct inference charge: $0.004133262; conservative pre-dispatch reservations: $1.542383304 against the authorized $5 cap. This is an estimate, not an invoice. Price source: https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost (checked 2026-12-03; $0.042 per million input tokens, output free).

Ignored local evidence: .cache/contract-eval/http-predictions.jsonl, http-score.json, smoke-first.jsonl, smoke-first-manifest.json, budget.sqlite and budget-responses/. The verification server was stopped afterward. The source/rule fingerprint is recorded in every prediction.

## Remaining

Complete 1,560-case corpus, sole-reviewer acceptance, final quota/source/offset/split/duplicate checks, legal-case live smoke and final delivery. No publication or production deployment performed.
