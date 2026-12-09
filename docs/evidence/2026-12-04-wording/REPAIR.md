# Challenge preflight repair

## Incident state

The first challenge invocation opened the reserved query set during preflight, then stopped at the authorized-ID digest check before issuing any API request. The failure came from a serializer mismatch: the authoring ledger hashes the sorted ID list as compact JSON, while the verifier used `api_eval.digest`, whose default JSON encoding includes spaces.

The original `challenge-lock.json`, `challenge.started` marker and `paired-challenge.log` are preserved. At repair inspection, `paired-challenge-attempts` was empty and neither challenge arm marker existed. No challenge model request, endpoint request or result was recorded. The challenge text is not reproduced here.

## Narrow repair

`wording_eval.py` now hashes sorted IDs with compact JSON, matching the authoring ledger. The existing raw challenge and overlay SHA-256 allowlists remain unchanged. No application, scoring, dataset, label, configuration, model or index code changes are included.

The sole resume path is `--freeze-challenge --resume-preflight challenge-lock.json`. It requires the original marker to match that lock, the original attempts directory to remain empty, both arm markers to remain absent, and all resume artifacts to be new. It rechecks that application source, commit, modules, configuration, permanent index and models match the original lock. It permits evaluator byte changes only in `eval/wording_eval.py` and `eval/test_wording_eval.py`; the shared `api_eval.py` runner must remain identical.

Resume creates `challenge-resume-history.json`, `challenge-lock-repaired.json` and a separate create-once `challenge-resumed.started` marker. The original lock and marker remain untouched. The repaired lock binds the same approved dataset and overlay bytes plus the repaired evaluator fingerprint. The run path validates this history and marker before parsing the challenge set and prevents a second resume after either new arm starts.

The application stays at commit `e355a47e1e3d955f1c6fba1df1efa2765581ead7`, with source SHA-256 `db7fb366e30654240e6bc9585b12c59182503818f20c6b55ac123f56e2f40304`. Root reviewed the diff, ran the full evaluator suite (45 passed), froze the linked lock and completed the campaign: 54 requests per arm, with no application or scoring changes. Repaired evaluator SHA-256: `bb85c43d9053e7de32b64a0d6776a1b1123db64eb39638418ef89624bce258c0`. See `REPORT.md` for results; the campaign is consumed.

The repair's first focused test invocation had two fixture failures (noncanonical test marker path and omitted ID underscores), then all 13 focused tests passed. `resume-tests-initial-failure.txt` is a reconstructed failure summary, not a verbatim pytest log; the initial raw pytest output was not retained. `resume-tests-final.txt` and `pytest-evaluator-repaired-final.txt` contain the passing outputs. No semantic examples were added by these structural tests.

Git attributes protect the custody JSON files and markers from newline conversion because the repaired lock binds their exact byte hashes. The original empty attempts directory remains on this machine; Git does not version empty directories. Its observed empty state is also recorded in the preserved resume history.
