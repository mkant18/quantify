# Review packet: phase 1 free offline baseline (2026-12-04)

Counts: 4 pass, 1 partial, 0 not run. No code changed; this is a measurement run.

## 1. Request

"Now run the baseline" — phase 1 of `docs/superpowers/specs/2026-12-04-recursive-improvement-plan.md`.

- R1. Run pytest with no provider keys and no `EMBED_API_URL`; record pass, fail, skip.
- R2. Run `verify-package.py`.
- R3. Run `self_test` on Postgres (the in-memory fallback is a failed gate).
- R4. Run `bakeoff_type` if the data directory is present.
- R5. `scorecard.json` exists with the commit, the counts and `"repo": "postgres"`. No paid calls, no holdout, no merges or pushes.

## 2. Claims

| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | 399 passed, 1 failed, 0 errors, 0 skipped | `pytest-tail.txt`; counts read from the junit XML | partial |
| R2 | 143 files hash-checked, 510 contracts, exit 0 | `scorecard.json` → `verify_package` | pass |
| R3 | `repo` is `postgres`; 12 of 12 top-1; 4 of 4 abstentions; every similarity is a number (no keyword fallback) | `self-test.json`; asserted when the scorecard was built | pass |
| R4 | Bake-off ran on 7,227 train and 1,799 test spans | `type-cuad.json`, `type-cuad-summary.txt` | pass |
| R5 | Scorecard has commit `f6beb00`, counts, `"repo": "postgres"`, `paid_calls: 0` | `scorecard.json` | pass |

R1 is partial because one test fails: `test_bundled_model_types_a_liability_cap_clause`. It needs `api/models/legal-bert-cuad-int8/model.onnx`, which is gitignored and has not been exported on this machine (it is missing from the owner checkout too). It is an environment gap, not a regression.

## 3. Screenshots

None. Nothing here has a screen; the evidence is command output saved as files.

## 4. Fails-before / passes-after

Not applicable. No test or code was added or changed.

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none |
| Skips, xfail, lint disables | none |
| Fixtures or expected values edited | none |
| Mocked where the real thing could run | none. Jev cross-check did not run because no key was set, by design |
| Silent fallbacks | none. Scorecard build asserts `repo == "postgres"` and numeric similarities |
| Config diverging from production | Local embedder and full-precision Legal-BERT, not the hosted embedder and int8 ONNX model that production uses |
| Files changed beyond the request | only this folder; committed as d429e8e (6 files, all in this folder) and merged to main by PR 6 (merge commit 0772834) |
| Requirements not done | none |

## 6. Not verified

- The first pytest run had 1 error from a temp-folder permission problem in my shell. I reran with `--basetemp` in a scratch folder; the numbers above are from the rerun.
- The bake-off's classifier arms (Legal-BERT, RoBERTa, Jev, ScaleDown, Laya) reuse predictions saved on 2026-12-02. Only the family and nearest-neighbour arms were recomputed.
- The local database is at migration 0009; the repo has 0010. I did not apply it.
- Production paths (hosted embeddings, ONNX model, Jev cross-check) were not exercised.
- The self-test is 16 hand-written sentences. It is a regression check, not an accuracy figure.
- Nothing here measures the defect detector or the 1,560-case benchmark; neither is on main.

## 7. How to re-run

From the worktree, with the project Python and no `.env`:

```
python -m pytest -q -rs -p no:cacheprovider --basetemp=<scratch>
python -I docs/research/litigation-2026-12-03/verify-package.py
HF_HOME=<data>/hf_cache HF_HUB_OFFLINE=1 QUANTIFY_DATA_DIR=<data> python -m pipeline.link.self_test
HF_HOME=<data>/hf_cache HF_HUB_OFFLINE=1 QUANTIFY_DATA_DIR=<scratch copy> python -m pipeline.models.bakeoff_type
```

The scratch copy holds `raw/cuad/data.zip`, `derived/cls/*.json` and the five `derived/bakeoff/cls-cuad-*-pred.json` files, so the bake-off writes nothing into the owner's data folder.
