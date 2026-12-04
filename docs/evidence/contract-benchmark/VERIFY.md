# Contract benchmark verification

Base: `e86aa05e387a86900403f740a230c0623a9446b6`. Isolated branch `codex/contract-benchmark`; owner checkout left untouched; its earlier merge is no longer active and it contains independent ongoing work. All1,560 records passed strict acceptance through the existing self-test entry point.

## Corpus acceptance and scoring

The [strict validation report](corpus-validation.json) passes all1,560 records with no errors, warnings or near-duplicate flags. Tuning contains1,000 faulty,150 clean and100 insufficient-context cases; holdout contains250 faulty,36 clean and24 insufficient-context cases. Faulty family and legal-jurisdiction quotas are exact. Scenario counts are767 tuning and191 holdout; interacting-defect counts234/75 and repaired clean-pair counts66/25. These mechanical counts accompany the sole Sol review ledger and two-Luna author workflow; they do not independently prove semantic scenario independence.

The initial final gate rejected B13-023 because its facts were a string. The reviewer preserved the exact factual wording inside an object, refreshed the input/gold/review hashes and documented independent verification; the rerun passed. Initial failure evidence remains local. All final gate outputs use the corrected input.

[Tuning-only scorer fixtures](scoring-fixtures.json) exercised the real CLI. The gold-derived oracle returned1,250/1,250 exact cases and all1,239 positive defect labels. The indiscriminate always-flag fixture returned0/1,250 exact cases,54,036 extra findings,150/150 clean false alarms and100/100 insufficient-context overreaches; precision2.24%,F1 4.38%. These are scorer sanity checks, not detector accuracy. No holdout scoring occurred, including with synthetic predictions.

The corpus uses ordinary UTF-8 JSONL shards of at most50 rows, with separate inputs, gold and accepted reviews. [Corpus statistics](corpus-stats.json) record final counts and storage including retained author/reviewer audit files, below the15MiB target. Runtime loaders use only manifest-listed canonical files. Raw provider results and scorer predictions stay outsideGit.

## Software

154 Python tests passed in 21.15 seconds; [full result](pytest.txt). Actual FastAPI routing is exercised with injected typed responses for multi-clause context, clean/insufficient/unsupported/error states and disabled inference. Regressions cover preserved operative sentences during heading removal and unmatched fallback without borrowed synthetic statistics. Required PostgreSQL failure cannot count as a passing production score.

Scoring tests cover perfect predictions, omissions, extras, duplicate findings, incorrect evidence, malformed probabilities, hash/version/provenance mismatches, unsupported coverage and both positive and negative insufficient-context overreach. Cache tests verify resume without new calls or gold access. Split tests prove tuning run/score does not open holdout input or gold paths. These deterministic tests establish software behavior, not model accuracy.

The offline validator now enforces accepted reviewer/gold label agreement, authority membership and jurisdiction, paragraph-contained gold spans, catalogue version agreement and exact frozen holdout hashes in addition to quotas, identifiers, duplicates and scenario separation. The original Windows default pytest temporary directory denied access; the successful run used an isolated M: project cache directory.

## Legal-source correction and custody

The sole reviewer identified the omitted [10 Del. C. section8106(c)](https://delcode.delaware.gov/title10/c081/) exception. Catalogue v1.1 introduced limits on ordinary Delaware Article2 filing-period labels to facts excluding that exception; the relevant examples explicitly stipulate total written contract value below USD100,000. New York checks do not require this Delaware value fact.

[The corrigendum](../../../benchmarks/contracts/legal-corrigendum.json) records42 corrected existing cases, including15 holdout cases, with old/new input and gold hashes and re-review decisions. Corrections also repair ambiguous controls, stale rationales and evidence locations. The parent independently verified all42 changes against the published `d92299a` checkpoint, plus all21 old and21 new frozen holdout shard hashes: [integrity report](corrigendum-integrity.json). Corrections came from source/review checks, never holdout predictions. Holdout inference and scoring remain unrun.

Catalogue v1.2 adds verified original effective dates, official date sources and date bases, separately recording current applicability as of2026-12-03. Website revision dates are not treated as enactment dates. The parent confirmed that the operative rules, source summaries, applicability and exceptions are unchanged: [metadata check](catalogue-metadata-check.json). The documented Delaware section2-316 archive-link discrepancy does not substitute for primary text; the reviewer traced the operative provisions to the original enactment and current consolidated text. Historical-law coverage beyond this benchmark is not claimed. The latest live check remains a version1.1 result with its original hash and snapshot; no extra paid calls were made for metadata alone.

## Live development verification

All live checks used the real local `POST /defects` endpoint with pinned direct Jev1.14.0, except one initial CLI transport probe. Keep runs separate because prompt, source and input fingerprints differ:

| Check | Measured outcome | Limit |
| --- | --- | --- |
| Initial6 tuning cases |3/3 defect identities,2/3 grounded,3 extras,exact4/6; one clean and two missing-context controls correct|Earlier catalogue; purposive sample|
| Historical4 legal tuning cases on `ed8ad48` |Originally5 positive matches and2 extras|Superseded for B-0182, which lacked a material Delaware value fact; do not cite the aggregate as current legal accuracy|
| Typed-reason follow-up on `a840f75` |Two repeated tuning cases,2 positives grounded,1 authority match,0 extras,exact2/2|Repeated development cases, not independent evaluation|
| Catalogue1.1 Delaware applicability on `a00c7b4` |Amended B-0182:1 positive grounded, required authorities matched,0 extras,exact1/1. Removing its value fact produced `insufficient_context` on the focal rule|One tuning case plus one development probe, not corpus-wide accuracy|

Latest [preflight](de-applicability-preflight.json) reserved a conservative aggregate upper bound of$3.695914026 including prior usage, at most59 total requests, before dispatch. The live check used6 additional requests. [Result](de-applicability-result.json) records the fingerprint and findings. All47 total provider requests reconciled:220,800 reported input tokens, estimated direct charge$0.0092736, within the original$5 cap. The sum of historical pre-dispatch reservations was$3.708920376; unused completed-call reservations were released. No automatic retries or uncertain billing outcomes. The same persistent budget ledger was used throughout.

[Official price](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost) rechecked2026-12-03:$0.042 per million input tokens, output free. Costs are usage-based estimates, not invoices. The server was stopped and port8027 verified closed after the check. No further paid verification is planned.

Raw predictions, provider responses, source snapshots, run manifests and budget ledger remain ignored locally under `.cache/contract-eval/`. Compact historical scorecards are in [live-scorecards.json](live-scorecards.json); the latest result is separate. Detector predictions were not supplied to the corpus authors or reviewer.

## Boundaries

These are source-checked synthetic benchmark labels, not lawyer certification. Legal coverage is four selected NY/DE Article2 rule families for domestic B2B goods sales. Services/licensing cases primarily test drafting and explicit briefs; this does not establish general enforceability accuracy. No holdout inference/scoring, threshold sweep, improvement cycle, retraining, deployment or production database changes occurred. Small live samples must not be presented as corpus-wide detector accuracy.
