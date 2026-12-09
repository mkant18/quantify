# Independent final evidence review

## Verdict

The bounded candidate completed its repaired, one-resume challenge campaign at app commit `e355a47e1e3d955f1c6fba1df1efa2765581ead7`, source SHA-256 `db7fb366e30654240e6bc9585b12c59182503818f20c6b55ac123f56e2f40304`. Challenge results support a narrow PPG retrieval gain under the unchanged supplemental gate. They do not establish population accuracy, legal correctness, or generalization beyond these dependent, source-informed examples.

Across six distinct scored positive challenge queries, embedding retrieval moved from 0/6 to 1/6. The sole recovered example is `wc_010`, PPG reference `59913`, similarity `.671`, distinct-case margin `.054`; the same reference appears on `/score` and `/analyze`. `wc_009` remains a miss because the query-context gate records `license_transfer_query_context_unavailable`. Both Wood and both JMD positives remain misses. Type-only and keyword modes remain 0/6. The sole recovered prompt counts once, not twice for its two endpoints.

There were three usable challenge negatives: two Wood and one JMD. All three were rejected in each mode, with zero forbidden, irrelevant, wrong-reference, unjudged, or critical-error returns. Both PPG hard negatives (`wc_011`, `wc_012`) were quarantined before the campaign. Therefore challenge data contains no valid PPG negative; PPG rejection evidence is limited to the three exposed development contrasts. No challenge safety claim for PPG negatives follows.

## Freeze, repair, and custody

The repaired lock and resume history preserve the candidate app commit/hash, configuration, models, index, dataset hash (`5709e0e5…33d20`), label overlay hash (`bf9e0f6f…678b`), and shared request runner. Between original and repaired locks, each arm differs only in evaluator file/hash fields. Resume history records evaluator-only changes in `eval/wording_eval.py` and `eval/test_wording_eval.py`; repaired evaluator hash is `bb85c43d…258c0`. No app or scoring change or retuning followed the original freeze. `.gitattributes` adds byte-preservation rules for custody JSON and markers; it does not change the locked app/evaluator hashes. Post-campaign integrity verification passed all 11 recorded hash/state checks, including app/evaluator hashes, preserved baseline and original lock/marker, unchanged resume history, empty original attempts directory, and completed campaign markers.

The original preflight parsed the reserved set but stopped at the authorized-ID digest comparison before any model or API request; the preserved log shows the compact-versus-spaced JSON hash mismatch. The original lock, marker, and failed log remain preserved. Resume history records zero prior requests and an empty previous attempts directory; the repaired campaign used its separate resume marker once. This review did not read reserved query text or labels. The campaign is now consumed.

## Accounting and regressions

The challenge has 12 authored rows charged, 9 scored and 3 quarantined (still charged), across 3 modes and 2 endpoints. Each arm has 54 requests. All 108 challenge requests returned HTTP 200 with captured traces, complete spend records, zero dollars, zero paid calls and no pending stages. Challenge conditions matched. Final records report 431 application tests, 45 repaired-evaluator tests, and 13 focused resume-guard tests passing. The first focused repair-test failure is preserved as a reconstructed summary, not raw pytest output; the later complete pass logs are retained. This review did not run tests, requests, or application code.

Independent recomputation from the saved selected request files matches `results-summary.json`: 801 requests per arm, 750 with complete trace/spend accounting and 51 exact-lookups marked not applicable; all 801 per arm returned HTTP 200. Paid calls and spend are zero. Summed request timing is 82,253.841 ms baseline and 77,275.197 ms candidate; retrieval timing is 2,993 ms and 3,588 ms. Timing is descriptive: cold initialization and separate processes make these totals unsuitable as a latency claim. The eight real browser requests and one additional visible UI request are outside the 801-per-arm total.

## Browser evidence and UI limitation

The saved loopback browser run records 8 endpoint requests and 40/40 passed checks. Desktop (1440 px) and mobile (375 px) screenshots render the PPG comparison and clause `59913`, the reviewed-mechanism score label, source link, material differences, retrieval-scope note, and explicit notice that stored review notes concern the reference clause and the submitted draft was not separately reviewed. The page states that similarity is not a legal relevance score or litigation-risk estimate. No source web pages were opened.

A copy mismatch remains in both screenshots: the `/score` summary says there is “no similar real clause of that type on file to compare it with” while the same result displays a retrieved PPG reference. The fallback leaves the prior plain summary unchanged. This is a wording inconsistency; it does not imply draft review or a legal finding. The detailed reference panel preserves the submitted-draft boundary. No application change was made after freeze.

## Other limits

The new-development positive gain and challenge gain are both PPG, and the query variations are dependent. Wood/JMD retrieval gaps remain. The full exposed selected pair also retains an unchanged, incomplete judgment for MetLife `60014` on `ex_112` embedding `/analyze` in both arms; no new unjudged return was introduced, but that row remains unresolved. The generic unbounded fallback remains rejected for its forbidden Kamco and unjudged MetLife spillovers. Exposed development remains development evidence; the consumed challenge is no longer fresh. No population-accuracy or legal-correctness claim follows.

## Evidence reviewed

`integrity-verification.json`, `paired-challenge-resumed.json`, `challenge-lock.json`, `challenge-lock-repaired.json`, `challenge-resume-history.json`, `paired-challenge.log`, `challenge.started`, `paired-challenge-resumed.log`, `REPAIR.md`, `REPORT.md`, `results-summary.json`, `pytest-application-final.txt`, `pytest-evaluator-repaired-final.txt`, `resume-tests-initial-failure.txt`, `resume-tests-final.txt`, `browser-wording.json`, both browser screenshots, the selected paired and full-exposure results, and the prior `SELECTION-REVIEW.md`, all under this evidence directory. Raw reserved query/overlay files and original consumed-final inputs/results were not inspected; paired challenge outputs were reviewed after freeze.
