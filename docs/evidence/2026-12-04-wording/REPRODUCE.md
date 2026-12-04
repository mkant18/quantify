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

Recompute the compact report without any model/API calls:

```powershell
& $py docs/evidence/2026-12-04-wording/summarize_results.py
```

The reserved campaign's first preflight stopped before API inference because the query-ID digest used a different JSON serializer from the authored digest. `REPAIR.md` documents the repair. The application remained at `e355a47`; only the verifier and its structural tests changed. A linked lock recorded evaluator SHA256 `bb85c43d9053e7de32b64a0d6776a1b1123db64eb39638418ef89624bce258c0`. The executed recovery commands below are historical reproduction details, **not instructions to remove markers or obtain another fresh challenge**:

```powershell
& $py -m eval.wording_eval --freeze-challenge --resume-preflight docs/evidence/2026-12-04-wording/challenge-lock.json --baseline-root 'M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning' --candidate-root 'M:/Coding_Projects/quantify/.worktrees/wording-retrieval' --queries docs/evidence/2026-12-04-wording/reserved/queries.json --overlay docs/evidence/2026-12-04-wording/reserved/label_overlay.json --lock docs/evidence/2026-12-04-wording/challenge-lock-repaired.json
& $py -m eval.wording_eval --split challenge --baseline-root 'M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning' --candidate-root 'M:/Coding_Projects/quantify/.worktrees/wording-retrieval' --queries docs/evidence/2026-12-04-wording/reserved/queries.json --overlay docs/evidence/2026-12-04-wording/reserved/label_overlay.json --lock docs/evidence/2026-12-04-wording/challenge-lock-repaired.json --output docs/evidence/2026-12-04-wording/paired-challenge-resumed.json
```

Keep the original lock/marker, linked lock/history, resumed parent marker and both arm markers. The reserved inputs were parsed only after the original application lock. The original failed preflight made no endpoint/model calls; a verifier repair does not reset exposure or establish a fresh campaign. The final evidence commit may advance Git HEAD without changing the application bytes recorded in the lock. Hashes in the locks refer to exact working-tree bytes on this Windows checkout; validate source/dataset fingerprints before comparing a new exposed rerun. CRLF normalization can change a raw hash without changing source semantics and must not be silently ignored.

`artifact-manifest.json` records SHA256 and Git blob IDs for the versioned evidence in this folder, excluding itself. These are hashes of Git blob bytes, read with `git cat-file blob <blob-id>`, rather than a claim that every checkout uses identical line endings. The custody JSON and markers explicitly disable Git text conversion; their raw hashes must match the locks. For a whitespace check that recognizes these preserved CRLF endings, use `git -c core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol diff --check`.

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
