# Verify-Plus Packet: ScaleDown Bake-Offs & Specialist Demo

Branch `quantify_scaledown_specialist_demo`, compared with base `4a55c5b` (`main`).

**Claims: 5 pass, 1 partial, 0 fail (6 rows).**

## 1. Request, verbatim

> ScaleDown extract and classify-1 run against the existing bake-offs on the same samples, with results recorded and the demo still working. Done when: (1) ScaleDownExtractor sends a json_schema response_format, maps replies through validate_payload/check, and the full bakeoff_extract --backend scaledown-extract run has written extract-scaledown-extract.json; (2) systemone.choice sends criteria as a record, Jev and Laya still pass their tests, and bakeoff_cls has scaledown-classify rows for ledgar, cuad and cuad-presence; (3) specialist-bakeoff-results.md, decisions.md, the runbook and VERIFY.md are updated with the numbers and any pick changes; (4) pytest -q passes, web and addin build, and web/scripts/verify-specialist-models.mjs passes against the live API (restore the approved row after); (5) a verify-plus packet exists and michael-evidence-reviewer has checked it; (6) everything is on main and pushed, with no worktree left. Keyed code runs under doppler run -p quantify -c dev; total spend under $2. Out of scope, and not blockers: the Word sideload and lawyer review.

| ID | Requirement |
|---|---|
| R1 | `ScaleDownExtractor` sends a `json_schema` `response_format`, maps replies through `validate_payload`/`check`, and full `bakeoff_extract --backend scaledown-extract` writes `extract-scaledown-extract.json` |
| R2 | `systemone.choice` sends `criteria` as a record, Jev and Laya still pass their tests, and `bakeoff_cls` writes `scaledown-classify` rows for `ledgar`, `cuad`, and `cuad-presence` (plus optional `severity` bake-off) |
| R3 | `scaledown/summarize` evaluated against the template explainer; `specialist-bakeoff-results.md`, `decisions.md`, `runbook.md`, and `VERIFY.md` updated |
| R4 | `pytest -q` passes, `web` and `addin` build, and `web/scripts/verify-specialist-models.mjs` passes against the live API (with approved row restored) |
| R5 | Total OpenRouter spend under $2; keyed runs executed via `doppler run -p quantify -c dev --` |
| R6 | `michael-evidence-reviewer` checks this packet; changes fast-forwarded onto `main`, pushed, and worktree removed |

## 2. Claims table

| ID | Claim (observable) | Test (`file::name`) | Screenshot | Status |
|---|---|---|---|---|
| R1 | `ScaleDownExtractor` sends `response_format` `json_schema`, unwraps `structured_result`, checks verbatim via `validate_payload`/`check`; `extract-scaledown-extract.json` (181,606 B) written: CUAD party F1 0.506, date F1 0.610, 0% invalid JSON, 3.02 s/doc; ASBCA 20 amounts (100% verbatim), 62% outcomes, 2.48 s/doc | `pipeline/tests/test_extract_local.py::test_scaledown_extract_checks_every_value_against_source`, `test_scaledown_payload_unwraps_structured_result_and_nulls` | none (CLI bake-off) | pass |
| R2 | `systemone.choice` sends `criteria` as a record; `HttpTransport.post` unwraps dict `state` for `scaledown-classify`; `cls-ledgar.json` (micro-F1 0.717 / macro-F1 0.594), `cls-cuad.json` (0.724 / 0.623), `presence-cuad.json` (AUROC 0.986, acc 0.898, Brier 0.079), `severity-scaledown-classify.json` (28.8% exact, 72.4% within 1 band) | `pipeline/tests/test_systemone.py::test_choice_question_shape_and_labels`, `test_laya_render_options_noul_is_false_then_true`, `test_scaledown_state_unwraps_single_key_dict` | none (CLI bake-offs) | pass |
| R3 | `scaledown/summarize` probed (HTTP 200 in 2.31 s; paraphrases without comparing) and not built; `specialist-bakeoff-results.md`, `decisions.md` (35–36), `runbook.md`, and `2026-12-02-specialist-models/VERIFY.md` (R11b) updated | none (docs) | 02 (template explainer live) | pass |
| R4 | `pytest -q` passes (`100 passed in 18.34s`); `web` and `addin` `npm run build` exit 0; `verify-specialist-models.mjs` captures 5 screenshots against live Postgres API (:8000) & Vite (:5173); `restore_review_row.py 6` restores row 6 to `proposed` | Full `pytest -q` (100 passed) | 01–05 | pass |
| R5 | All keyed runs used `doppler run -p quantify -c dev --`; total ScaleDown input tokens ~9.4M at $0.04/M (~$0.38 total, under $2) | `pipeline/tests/test_systemone.py::test_http_transports_skip_without_key`, `test_extract_local.py::test_scaledown_extract_needs_key` | none | pass |
| R6 | `michael-evidence-reviewer` checks this packet; branch fast-forwarded to `main`, pushed, worktree removed | `git status`, `git worktree list` | none | partial: reviewed (`accept with fixes`; findings 1–4 fixed); fast-forward, push, and worktree removal run immediately after this commit |

## 3. Screenshots of real runs

Script: `web/scripts/verify-specialist-models.mjs` against live API (`uvicorn api.main:app --port 8000`, Postgres `infra-db-1`) and Vite (`npm --prefix web run dev`, `:5173`).

- `01-api-health-postgres.png`: `/health` body reads `{"status":"ok","repo":"postgres"}`.
- `02-clause-matched-real-pattern.png`: "Flag: Cap On Liability: wording family 31 (10 clauses)", `cosine similarity 0.81`, `encoder:legal-bert-base-cuad: Cap On Liability (93%)`, expanded CUAD exemplar, "SYNTHETIC outcomes. The rate and loss below are fitted to simulated disputes, not real ones. The wording family above is real.", Dispute rate `3.3% / contract-yr`, Median loss `$303,462`, `Model run: SYNTHETIC-outcomes:2026-12-02`.
- `03-unrelated-text-abstains.png`: cafeteria sentence returns "No known clause pattern matched this text closely enough."
- `04-review-queue-asbca-proposals.png`: "Review queue (18 pending)", `Proposed (18)`, ASBCA 61932 with "Money at stake: under $100k (model jev:jev-1.14.0, confidence 0.98; unchecked)", highlighted evidence span, Approve / Reject / Edit.
- `05-approve-persists-after-reload.png`: after Approve and reload, "Review queue (17 pending)", `Proposed (17)`, `Approved (1)`, ASBCA 60647 with "Money at stake: uncertain (leans $1M to $10M) (model jev:jev-1.14.0, confidence 0.00; unchecked)". Afterwards `web/scripts/restore_review_row.py 6` printed `attribution 6: was approved in Postgres; restored to proposed`.

## 4. Fails-before / passes-after proof

- **Before** (new/updated tests in `test_extract_local.py` and `test_systemone.py` run against base `4a55c5b` code): `3 failed, 23 passed in 0.28s` (`test_scaledown_extract_checks_every_value_against_source`, `test_scaledown_payload_unwraps_structured_result_and_nulls`, `test_scaledown_state_unwraps_single_key_dict`).
- **After** (with fixes applied): `26 passed in 0.16s` on those two files; full suite `100 passed in 18.34s`.

## 5. Diff audit (`git diff --stat 4a55c5b`: 9 files, +89 / −23)

| Check | Answer with evidence |
|---|---|
| Tests, assertions or checks deleted or loosened | `pipeline/tests/test_extract_local.py:72-84`: updated `test_scaledown_extract_checks_every_value_against_source` mock payload to wrap fields in `structured_result` matching the live ScaleDown envelope, and added `response_format` schema assertions (strengthened, not loosened). |
| `skip`, `only`, `xfail`, `todo`, `--no-verify`, lint disables, `@ts-ignore`, `any` casts | None added. |
| Fixtures, snapshots or expected values edited to match new output | None. |
| Behaviour mocked or stubbed where the real thing could run | Unit tests use `_FakeChat` and `FakeTransport` to stay offline and free; real ScaleDown endpoints ran in all 4 bake-offs and `scaledown/summarize` probe. |
| Catch-all error swallowing, silent fallbacks, defaults that hide failure | None added. |
| Feature flags, env or config switched off or diverging from production | None added. |
| Files changed that the request did not need | `pipeline/models/bakeoff_cls.py:135-136` (fixed `presence-cuad.json` overwriting existing `jev`/`laya` rows); `pipeline/link/severity.py:81` (updated `--backend` help string for optional severity bake-off). |
| Requirements from step 1 that this diff does not implement | None (Word sideload and lawyer review are out of scope). |

## 6. Not verified

- **Word add-in sideload** and **lawyer review of the 18 ASBCA link proposals**: out of scope.
- **OpenRouter spend** (~$0.38) is calculated from logged token counts (~9.4M input tokens at $0.04/M) rather than an OpenRouter billing API query.

## 7. How to re-run

```powershell
.venv/Scripts/python -m pytest -q
cd web; npm run build; cd ../addin; npm run build; cd ..
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_extract --backend scaledown-extract
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_cls --dataset ledgar --backends scaledown-classify
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_cls --dataset cuad --backends scaledown-classify
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_cls --dataset cuad-presence --backends scaledown-classify
cd web; node scripts/verify-specialist-models.mjs ../docs/evidence/2026-12-02-scaledown; cd ..
.venv/Scripts/python -I web/scripts/restore_review_row.py 6
```
