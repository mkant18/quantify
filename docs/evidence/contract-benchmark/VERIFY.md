# Verification in progress

Base: e86aa05e387a86900403f740a230c0623a9446b6, isolated codex/contract-benchmark worktree.

## Software verification

145 Python tests passed (24.25 seconds). Includes actual FastAPI routing with injected typed responses, multi-paragraph context, clean/insufficient/unsupported/error states, strict score joins, required detector/prompt/backend provenance and malformed outputs, cache reuse without gold access, holdout dispatch gate, persistent budget stops, and the heading/fallback fixes. Tuning run/score and HTTP smoke loading now use explicit split-specific shard lists; tests prove they do not open holdout input or gold paths. Insufficient-context scoring counts both positive and negative definitive claims as overreach, with separate error/unsupported decision counts. Typed rule-reason confirmation is now explicit in prompt version defects-1.1; an unsubstantiated reason cannot become a present finding. These deterministic checks do not establish model accuracy.

The existing self-test entry point successfully invokes the corpus validator. Final corpus acceptance remains pending authoring/review. Compact live scorecards are in live-scorecards.json; raw provider outputs remain ignored locally.

## Live HTTP verification

Six approved tuning inputs were sent to a real localhost uvicorn server at POST /defects, using the existing direct Jev client. All six requests completed. IDs: A-0004, A-0016, A-0019, B-0002, B-0011, B-0020.

Against the independent gold: 3 of 3 positive defect identities found, 3 extra findings, 2 of 3 positives with matching evidence, no false alarm on the one clean control, correct abstention on both insufficient-context controls. Exact-case score is 4/6 under the documented combined identity/evidence/state criterion. This small purposive sample is engineering verification, not corpus-wide accuracy. No thresholds were swept, models retrained, or scheduled/autonomous refinement cycle run. Initial implementation verification included correcting missing family-scope instructions before the six-case HTTP check. No holdout inference was performed. The corpus reviewer and authors did not receive detector outputs.

An earlier one-case transport probe plus the six-case HTTP verification made 19 requests. Provider-reported input tokens: 98,411. Estimated direct inference charge: $0.004133262; conservative pre-dispatch reservations: $1.542383304 against the authorized $5 cap. This is an estimate, not an invoice. Price source: https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost (checked 2026-12-03; $0.042 per million input tokens, output free).

Ignored local evidence: .cache/contract-eval/http-predictions.jsonl, http-score.json, smoke-first.jsonl, smoke-first-manifest.json, budget.sqlite and budget-responses/. The verification server was stopped afterward. The source/rule fingerprint is recorded in every prediction.

## Legal HTTP verification on code checkpoint ed8ad48

Historical run, superseded for B-0182 by the Delaware source corrigendum below. Four then-approved tuning inputs exercised all four legal rule families through the real localhost HTTP endpoint: B-0071 (NY remedy exclusivity), A-2036 (DE stipulated damages), A-3031 (NY warranty disclaimer), B-0182 (DE contractual limitation period). All four requests completed. The compound example produced five total gold positives across these cases: all five identities and evidence locations matched; all four expected legal authorities matched. Two extra findings remained. Exact-case correctness was 2/4. No clean legal controls were included in this small engineering check, so it does not establish legal false-alarm performance or general legal accuracy.

This run uses the catalogue with explicit authority jurisdictions and filtered source references. Keep it separate from the initial six-case run, whose earlier catalogue is preserved in .cache/contract-eval/http-snapshot. Raw latest predictions and score: .cache/contract-eval/legal-http-predictions.jsonl and legal-http-score.json.

Total across the initial probe and both HTTP checks: 34 requests, 161,210 reported input tokens, estimated direct charge $0.00677082. Historical pre-dispatch reservation bounds sum to $2.628528504. All 34 requests reconciled successfully; no unknown billing outcomes. The same persistent ledger was used throughout and the server was stopped afterward.

## Remaining

Complete 1,560-case corpus, sole-reviewer acceptance, final quota/source/offset/split/duplicate checks, final delivery. No publication or production deployment performed.

## Typed-reason HTTP verification on checkpoint a840f75

A requirement audit added explicit typed confirmation of the rule-specific reason, alongside typed evidence choices (prompt defects-1.1). Both repeated tuning cases A-0004 and B-0071 completed through the real HTTP endpoint: both gold positives were found and grounded, the required legal authority matched, no extra findings, exact2/2. Returned reason codes were COC_NOTICE and UCC_REMEDY_NOT_EXCLUSIVE. These are purposive repeated development cases, not independent or corpus-wide accuracy evidence. Do not pool them with earlier runs.

Before dispatch, a conservative all-positive bound allowed at most14 additional requests and $3.651413892 aggregate exposure including prior usage, within the original $5/60-request limits. The same persistent ledger made7 additional provider requests without retries. Total41 requests,187393 input tokens,estimated direct Jev charge$0.007870506; historical reservation bounds total$3.08816172. All41 requests reconciled, no unknown billing outcomes. The server was stopped and port8027 verified closed. No holdout inference or improvement cycle occurred.

Preflight: reason-preflight.json in this evidence directory. Raw follow-up responses and score remain ignored locally at.cache/contract-eval/reason-http-predictions.jsonl and reason-http-score.json. No further live verification is needed.

## Delaware source corrigendum in progress

The sole corpus reviewer identified an omitted exception in [10 Del. C. section8106(c)](https://delcode.delaware.gov/title10/c081/). It expressly addresses section2-725 for certain written agreements involving at least$100,000. Affected synthetic cases require explicit applicability facts and renewed review; the source catalogue and holdout freeze will be versioned with retained prior hashes. Related stale h02 rationales and ambiguous controls are under targeted review. No holdout prediction informed these corrections.

The original legal-http run contains affected case B-0182 without the required value fact. Its original aggregate score is historical and superseded for that case, not current legal-accuracy evidence. Pre-correction inputs/gold/rules/reviews for that run and the reason follow-up are preserved in.cache/contract-eval/legal-http-snapshot and reason-http-snapshot. Original freeze metadata is preserved in.cache/contract-eval/pre-DE8106-manifest.json. Raw provider outputs and spend ledger remain unchanged.
