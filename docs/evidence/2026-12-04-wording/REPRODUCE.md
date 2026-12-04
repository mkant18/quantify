# Reproduce the wording follow-up

Use M:/Coding_Projects/quantify/.worktrees/wording-retrieval with M:/Coding_Projects/quantify/.venv/Scripts/python.exe. The preserved baseline is M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning at 62ec8f9. It is the previous locked candidate, not main. The original main comparison remains historical.

The follow-up uses the installed Qwen3-Embedding-0.6B and full-precision CUAD encoder, unchanged local PostgreSQL index, disabled provider credentials and zero paid cap. `api_eval.isolated_connection` sets permanent transactions read-only and writes logs into connection-local temporary tables. The ignored ONNX bundle used by unit tests was copied byte-for-byte from the baseline; see bundled-model-copy.json. JSON custody hashes require exact bytes; .gitattributes preserves them. No original final inputs are evaluated by the follow-up commands.

```powershell
$py = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
& $py -m pytest -q --basetemp .pytest_cache/review-app
& $py -m pytest -q eval --basetemp .pytest_cache/review-eval
```

Use a new output filename for any exposed development rerun. The paired runner preserves per-arm snapshots, complete responses, JSONL checkpoints and failures. Development repetitions are not fresh tests.

```powershell
& $py -m eval.wording_eval --baseline-root 'M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning' --candidate-root 'M:/Coding_Projects/quantify/.worktrees/wording-retrieval' --queries eval/wording_dev.json --split dev --output '<new-development-result>.json'
& $py -m eval.wording_eval --baseline-root 'M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning' --candidate-root 'M:/Coding_Projects/quantify/.worktrees/wording-retrieval' --extra-dev --output '<new-extra-development-result>.json'
& $py -m eval.wording_regression --source-root 'M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning' --split dev --tag baseline --output '<new-baseline-regression>.json'
& $py -m eval.wording_regression --source-root 'M:/Coding_Projects/quantify/.worktrees/wording-retrieval' --split dev --tag candidate --output '<new-candidate-regression>.json'
```

The regression wrapper permits only dev/val and explicitly checks the previous locked candidate as baseline; it cannot select the consumed original final. Full condition matching and strict evidence scoring remain in the shared evaluator. Use `eval.compare_api` on saved baseline/candidate regression JSON to recompute comparisons without inference. A complete typing pass does not qualify retrieval: compare every returned reference separately, including typing rows.

Reserved evaluation is bound to approved dataset/overlay hashes, source/configuration/model/index/evaluator snapshots and create-once parent/arm markers. Keep the lock and markers. A consumed challenge is never fresh again; do not remove markers or reassign exposed rows. Its wording variations remain dependent constructions within three known source mechanisms, not unseen-agreement gold. The source-label audit excluded eight ambiguous examples without reclaiming their budget. Total charged is 200/200; no further semantic examples are available under this ceiling.

The final report identifies which result versions were selected. Earlier versions and failures are retained deliberately. The generic fallback was rejected for forbidden Kamco and unjudged MetLife retrieval; its results must not be pooled with the bounded candidate.

For a local viewer, launch separate terminals from this worktree and its web directory:

```powershell
$env:QUANTIFY_EVAL_MODE = 'embedding'
& 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe' -m uvicorn eval.local_server:app --host 127.0.0.1 --port 8876
```

```powershell
$env:VITE_API_URL = 'http://127.0.0.1:8876'
npm run dev -- --host 127.0.0.1 --port 5175 --strictPort
```

Open http://127.0.0.1:5175/ on this computer. The previous candidate viewer on 5174/8875 remains separate. `node eval/wording_browser.mjs` exercises real loopback requests using only the four charged old wording probes; preserve the original browser result before any rerun. The viewer is not phone-accessible. Rendered source links do not establish that external source pages loaded successfully.
