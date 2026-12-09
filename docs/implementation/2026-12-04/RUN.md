# Isolated exposed runner

Current viewer: http://127.0.0.1:5176; frozen API: http://127.0.0.1:8877. Runtime manifest `runtime-frozen-fast-rollback-01` binds2681251, an evidence-only descendant of final application0d3c6de. Actual listener102156 and full command are recorded in `runtime/span-relation-ui-01/verification.json`; check live identity before stopping anything. Terra completed two Check inputs, ex_113 and the already-charged natural agreement using headless Playwright only. Frozen rollback returned expected Vernor in10.647seconds. No new policy passed activation gates. See `fast-policy/REPORT.md` for failures, source-fidelity correction and limits. This is a local viewer, not hosted qualification.

Use the isolated implementation worktree as the working directory. Commit the application/evaluator first, including new files. Use a new lowercase run name on every attempt. The first command creates its entire directory exclusively. Verification precedes any model import or endpoint call. A failed attempt retains its marker, log and partial data. Every paired arm runs in its own process; span_relation alone uses its registered GPU while protected embedding/classification components remain CPU-pinned. Each process runs through the real root ASGI entry point, with a loopback-only connection guard and temporary PostgreSQL logging tables. The production database/index is read only. Evidence-only descendant commits can replay the package if the frozen app, evaluator, manifests, dependencies, model, DB and Git-blob checks still match.

```powershell
$py = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
$base = 'docs/implementation/2026-12-04/runs'
Set-Location -LiteralPath 'M:/Coding_Projects/quantify/.worktrees/substantial-improvement'
& $py -B -m eval.preflight --run prepare-fields-replay-01 --split prepare-index
& $py -B -m eval.implementation_regression --manifest "$base/prepare-fields-replay-01/manifest.json"
$idx = "$base/prepare-fields-replay-01/index.npz"
& $py -B -m eval.preflight --run wording-simple-replay-01 --split wording_dev --policy simple --index $idx
& $py -B -m eval.implementation_regression --manifest "$base/wording-simple-replay-01/manifest.json"
```

`prepare-index` uses no evaluation text. `wording_dev` loads only the already exposed wording development file and its named historical overlay. Use `extra_dev` for the separate exposed extra contrasts. `dev` and `val` use the original canonical loader's exposed splits, including the all-required-case rule. Use `--ids ex_113` with `--split dev` for an explicitly bound subset. Supply `--modes embedding,type_only,keyword` for a matched degraded-mode comparison. An omitted policy selects the frozen retrieval policy in the updated application, enabling a dedicated before/after dispatch/family regression against the pinned control.

```powershell
& $py -B -m eval.preflight --run dispatch-dev-replay-01 --split dev --policy frozen --modes embedding,type_only,keyword
& $py -B -m eval.implementation_regression --manifest "$base/dispatch-dev-replay-01/manifest.json"
& $py -B -m eval.preflight --run dispatch-val-replay-01 --split val --policy frozen --modes embedding,type_only,keyword
& $py -B -m eval.implementation_regression --manifest "$base/dispatch-val-replay-01/manifest.json"
```

The manifest includes exact roots and commits, raw app/assets/verifier and Git HEAD blob digests, installed dependencies/weights/tokenizer, database inventory, prepared index receipt, active modes/IDs/group/label digests and output path. `baseline.jsonl` and `candidate.jsonl` retain each raw response, timing, trace and exact-reference score. `paired.json` records exposed group-weighted scores, added safety errors and exact eligible candidate coverage at depth 3/6/12. These data can reject a candidate and justify another bounded development arm. Fresh independent evidence must satisfy the separate preregistration for promotion.

## Viewer and rollback

The current viewer is already running. For another local viewer, select unused ports and a never-used output directory. This command uses the verified final frozen manifest and refuses occupied ports or existing output directories:

```powershell
Set-Location -LiteralPath 'M:/Coding_Projects/quantify/.worktrees/substantial-improvement'
& ./eval/implementation_launch.ps1 `
  -Manifest 'docs/implementation/2026-12-04/runs/runtime-frozen-fast-rollback-01/manifest.json' `
  -OutputDirectory 'docs/implementation/2026-12-04/runtime/viewer-replay-01' `
  -ApiPort 8878 -WebPort 5177
```

Do not launch a second weighted server during another local model run. Keep cap zero and the launcher's loopback-only/credential-removal guards. Do not use the two consumed campaign wrappers. Existing run directories must never be reused or overwritten.

Rollback was exercised by verifying the actual 8877 listener PID and full command line against the owned experimental server, stopping only that process, and starting eval.implementation_server with the frozen manifest. The frontend remained running. Do not stop a process using a stale PID receipt alone. A manifest binds its policy: selecting the frozen manifest, rather than only changing an environment variable, restores frozen retrieval. Start a replacement API with an unused receipt path:

```powershell
& 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe' -B -m eval.implementation_server `
  --manifest 'docs/implementation/2026-12-04/runs/runtime-frozen-fast-rollback-01/manifest.json' `
  --port 8877 --receipt 'docs/implementation/2026-12-04/runtime/frozen-replay-01-receipt.json'
```

Run this only when port 8877 is free; it stays in the terminal until stopped. For a background process use Start-Process with -WindowStyle Hidden and separate stdout/stderr files, as the provided launcher does. Keep all ledger migrations, receipts, source locks and failed evidence. The retention test's disposable PostgreSQL schema remains available in the owned quantify-accounting-20261204-sol container on port 55634; its nonzero costs are simulated, not paid calls. Never print its credentials.

Exact HTTP/runtime commands and immutable helpers are retained under runtime/admission-helpers-01; runtime/source-agreement-v1.txt is the already-charged source agreement. It is authorized only for runtime checks, excluded from semantic accuracy and tuning. The production chunker divides it into two parts and the structural fixture into nine parts. Helpers retain the original contract_id/part/parts metadata and never retry by changing the envelope.

## Grounded continuation replay

The grounded policy failed its gates and is not enabled in the delivered viewer. These commands recreate its explicit isolated experiment on the same exposed inputs. They require the exact cached model and committed unchanged source/configuration; no download or provider fallback exists. Do not run while a weighted viewer or another evaluation is active. Use a fresh run name every time. Both endpoints run, with one65-second physical-request budget and no automatic retries. A valid JSON span attribution is not proof of legal relevance.

```powershell
& $py -B -m eval.preflight --run wording-grounded-replay-01 --split wording_dev --policy grounded `
  --ids wd_001,wd_002,wd_003,wd_004,wd_005,wd_007,wd_009 `
  --index 'docs/implementation/2026-12-04/runs/prepare-fields-01/index.npz'
& $py -B -m eval.implementation_regression `
  --manifest 'docs/implementation/2026-12-04/runs/wording-grounded-replay-01/manifest.json'
```

For the registered two-case contract use a new run name with `--split dev --ids ex_113`. Structural CPU feasibility is reproducible with the committed helper under next-policy/prefill-feasibility-01 and a fresh result filename. Its measured45.490–66.480-second prefill batches already fail the3-second warm Check target before generation. Retain all failed outputs and preserve the original gates.



## Faster-policy replay and stopped registrations

The current viewer intentionally uses frozen retrieval. To repeat the already-exposed span-relation comparison, create fresh manifests with `--policy span_relation`, `--split wording_dev --ids wd_001,wd_002,wd_003,wd_004,wd_005,wd_007,wd_009`, or `--split dev --ids ex_113`, plus the prepared index. Invoke `eval.implementation_regression` with that manifest. Keep the registered CUDA identity, model receipt, original labels and zero-cost guard; no concurrent weighted server. This is an explicit failed-policy experiment, not activation.

The two-row constrained decoder is preserved at08e36f3 and its sealed runs. It failed latency. The direct whole-union configuration0d3c6de stopped on its memory guard before its first forward; its registration explicitly forbids capacity polling, retries, smaller-batch fallback or closing owner applications. Do not rerun it as if its original gate were still open. The application branch requires a passing structural receipt and semantic preflight was intentionally not opened for either failed configuration. No new semantic inputs were consumed by these structural checks.
