# Continuation evaluation

`manifest.json` and the original five result JSON files preserve the interrupted experiment. Original evaluator and split-builder scripts are preserved verbatim as `.py.txt` under `historical/`; their old executable paths now stop with directions to the protected workflow. Do not rebuild the historical split or treat its saved scores as accuracy estimates. Use `api_eval.py` for the repaired evaluation.

`prepare_cohort.py` deterministically derives `cohort.json`, consolidates duplicate observations, qualifies source labels and preserves exposure. All 167 original rows count toward the ceiling. Four constructed new-wording queries and two dependent full-contract compositions bring the budget to 173/200. Final membership never receives an exposed replacement. Eight contaminated original final rows and their exposed siblings are quarantined; 25 original final rows remain eligible. `new_queries.json` retains query provenance; `full_contracts.json` is integration-only.

Run from this worktree with the existing interpreter:

```powershell
$py = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
& $py -m pytest -q --basetemp .pytest_cache/continuation-temp
& $py -m pytest -q eval --basetemp .pytest_cache/evaluator-temp
& $py eval/prepare_cohort.py
& $py eval/api_eval.py --source-root 'M:/Coding_Projects/quantify/.worktrees/continuation-main-baseline' --split dev --tag baseline --output '<new-result-path>.json'
& $py eval/api_eval.py --source-root 'M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning' --split dev --tag candidate --output '<new-result-path>.json'
```

Use `val` only for selection after development. `compare_api.py baseline.json candidate.json output.json` requires identical shared evaluator, model, index and configuration hashes. It reports each lane/mode/endpoint separately, group-weighted paired bootstrap intervals, complete-evidence passes and incomplete relevance judgments. Repeated HTTP calls are not independent samples. All six prescribed combinations are real HTTP requests through FastAPI's TestClient, including `/analyze`; full-contract and browser checks use an actual loopback server.

`api_eval.py` removes provider credentials and sets a zero paid cap. Permanent PostgreSQL tables are read-only; spend and trace writes use connection-local temporary tables with no permanent sequence defaults. Both source trees use the same installed local models. Embedding, deliberately disabled-embedder type-only, and deliberately disabled-encoder keyword modes are distinct. `check_models.py` verifies stored vector compatibility numerically; it does not establish semantic accuracy. GET exact-contract lookups have wall timing and source checks but no model-spend meter; missing instrumentation is not a measured zero.

Before final use, create a lock from selected source provenance with `final_protocol`, the frozen final ID/task plan, model/index/shared-code hashes and all three modes. Final requests require that lock and a create-once marker under `eval/results/`. A final campaign already run in this branch must not be repeated and described as fresh. The evidence report records its outcome and limitations.

For a local browser review, start `python -m uvicorn eval.local_server:app --host 127.0.0.1 --port 8765` and set `VITE_API_URL=http://127.0.0.1:8765` for Vite. `QUANTIFY_EVAL_MODE` may be `embedding`, `type_only`, `keyword`, `failure`, `credit_out` or `spend_cap`. The last three are explicitly controlled dependency fault fixtures with no network provider. `journeys.py` reuses only charged dev inputs/compositions. The loopback viewer is local-computer-only.
