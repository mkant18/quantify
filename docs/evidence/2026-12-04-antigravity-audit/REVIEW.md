# Interrupted Antigravity tuning run: independent audit

Inspected 4 December 2026, America/New_York. Scope: inspect progress, assess evidence and prepare another agent's continuation. Original session/code preserved; no fixes, provider inference, merge, deployment or production writes performed.

## Verdict

Useful implementation and evaluation groundwork exists. This is unfinished application integration and heuristic tuning, not weight fine-tuning and not a demonstrated general accuracy improvement. Continue the work; do not merge the current snapshot.

## What actually exists

- Antigravity conversation: **Improve Quantify Litigations Analysis**, ID `5a6209af-59a6-4afd-ae96-2470c9ef2131`. Read directly through Computer Use. The UI reports 209 messages, 4/6 plan steps and an individual quota error. Current model selector displayed Gemini 4 Hydrogen Medium; this does not establish the model used for every earlier action. No message submitted or run restarted.
- Original worktree: `C:/Users/micha/.gemini/antigravity/worktrees/quantify/quantify_litigation_integration`, branch `quantify_litigation_integration`, HEAD `f6beb004bfc341d42141e69137edaac0b8828177`. Antigravity created its worktree on C: despite the requested M: location. Original left untouched.
- Six modified application files: `api/litigation.py`, `api/main.py`, `api/plain.py`, `api/repo.py`, `web/src/api.ts`, `web/src/components/FlagCard.tsx`: 305 insertions and 9 deletions. Two new evaluator scripts plus a manifest and five saved result files in untracked `eval/`. No new commits. Remote main independently checked at the same base SHA. No candidate merge/deployment evidence found.
- Exact source snapshot copied to `M:/Coding_Projects/quantify/.worktrees/audit-antigravity-tuning`, branch `codex/audit-antigravity-tuning`. `source-hashes.json` confirms all six application files, both scripts and the manifest match the original at end of audit.
- Manifest: 167 records, 87 declared groups; 100 development, 34 validation, 33 final-test records. Tasks: 120 clause typing/matching, 25 precedent retrieval, 22 contract evidence distinctions. The declared groups are not fully independent; see findings.
- Saved runs: baseline development/validation, Candidate A development, Candidate B development/validation. No final-test result file. The audit did not execute final-test examples or emit their expected answers. This is evidence of no saved final-test result, not a forensic guarantee that no person/process ever examined those answers.
- Candidate A adds retrieval of published analogous comparisons and an exact-contract status method. Candidate B adds confidence/boilerplate guards and tighter precedent eligibility. Subsequent edits wire these into scoring/analyzing, plain language and FlagCard UI. There is no model-training job or new trained checkpoint in the inspected artifacts.
- Original `task-state.md` is inherited, stale PR-review state. The prepared M: worktree has a current audit state file.

## What saved results say

| Measurement | Baseline dev | Candidate B dev | Baseline validation | Candidate B validation |
|---|---:|---:|---:|---:|
| Correct demo clause type and flag | 21/28 | 21/28 | 12/19 | 12/19 |
| Correct pure abstention | 23/26 | 26/26 | 2/3 | 2/3 |
| Published query with any expected case returned | 0/10 | 10/10 | 0/5 | 5/5 |
| Specifically forbidden case returned on rejection checks | 0/5 | 0/5 | 0/1 | 0/1 |
| Exact relationship check | 0/5 | 4/5 | 0/3 | 3/3 |
| Broad nonverified check | 0/8 | 8/8 | 0/2 | 2/2 |

Candidate A returned one specifically forbidden case on development; B removed it. Baseline's zero retrieval/status scores reflect absent features, not failure of an existing retrieval model. Clause typing did not improve on either split. Development false flags fell by three; validation's false flag persisted. Validation retrieval has only five rows and fewer independent cases; e.g. two rows refer to the same PPG case. Do not interpret 5/5 as a reliable estimate of broad legal relevance accuracy.

Saved results report zero spend. The harness excludes dedicated retrieval outside the spend/timing context, so these logs do not establish complete end-to-end costs or latency. The audit itself made no provider inference calls.

## Findings requiring repair

### 1. Reproduced vector serialization defect hidden by evaluator

`api/litigation.py:100` selects `ci.embedding` directly. `api/repo.py:578` converts the returned value with `np.asarray(..., dtype=np.float32)`. The API connection factory (`api/repo.py:1350`) does not initially register pgvector; the evaluator's `pipeline.db.connect()` does. Existing pattern queries register the adapter, but paths that abstain before that query can reach precedent retrieval first.

On a local read-only connection, the 20 published comparisons returned nine string embeddings and eleven nulls. Calling retrieval with a supplied vector and disabled embedder raised `ValueError`; registering pgvector and repeating completed. This is a boundary/serialization reproduction, not a semantic model test. It can affect a cold API request that reaches retrieval before pattern matching registers vectors. Evidence: `audit_runtime.py`, `runtime.json`. Fix consistently and add an API-path regression.

### 2. Retrieval measurement largely tests lookup of already indexed clauses

Published examples use the full stored `clause_instance` text. The candidate indexes those same linked clause instances and even embeds missing references on demand. Retrieving their attached cases demonstrates integration/lookup, not generalization to an unseen agreement or an unseen wording mechanism. Original grouping partitions the query records but does not remove their answer-bearing clause-to-case records from the retrieval index. Do not remove authoritative cases indiscriminately; define which reference material is legitimate for each claim and evaluate new queries separately.

### 3. Scorer can overstate correctness

`eval/run_eval.py:225-239` accepts any expected case hit and only checks named forbidden cases for rejection rows. It does not score extra irrelevant results or require all expected cases. `different_agreement` missing defaults to true. `eval/run_eval.py:248-253` counts a nonverified answer correct without requiring the expected status.

Concrete development contradiction: contract 367 is represented as both `ex_135` expecting `withheld_or_unverified` and `ex_143` expecting `candidate_unverified`. Candidate B returned `candidate_unverified` for both; both counted correct. Resolve the status taxonomy and reference labels from provenance rather than changing the test to match the candidate.

### 4. Cohort grouping and deduplication incomplete

No declared `group_id` spans partitions, but actual contract 7 does: three clause examples in development use `cuad_contract:7`, while one validation evidence example uses `exact_contract:7`. Constructed sibling examples have separate group IDs rather than mechanism/template groups. Broader amendment/case-family/near-duplicate grouping is not established.

Five duplicate source-hash groups exist, including three retrieval records with identical text and two contradictory status records for the same contract. Some repeated text across different tasks is intentional; it still must not be treated as independent evidence. Preserve historical results and report corrected denominators. `metadata.json` gives IDs and split metadata without final-test answer content.

### 5. Harness does not execute the full API journey

It calls `repo.match` and dedicated helper methods rather than POST `/score` or `/analyze`. The dedicated retrieval call occurs after the recorded timing/spend/trace context. Candidate runs disable fallback evaluation; historical baseline has fallback numbers but B has none. No full-contract evaluation is present. Final API/plain/UI edits have file modification times later than `cand_b_val.json`; no result provenance locks that final source tree.

### 6. Evidence presentation can misattribute a stored comparison to a new draft

The retriever copies `similarity_basis` and `material_differences` from an existing reviewed CUAD-clause comparison, then returns them for arbitrary similar draft inputs. FlagCard labels the copied text “Material differences” without showing which stored clause it was written about. A new draft can differ. Anchor these statements to the reviewed reference clause; do not imply a new draft-specific legal review. The card also omits returned source links and limitations. Type compatibility can be overridden at similarity 0.85 without demonstrated calibration. Review these behaviors before release.

### 7. One saved exact-reference failure needs diagnosis, not a blind code change

Development contract 266 expects `private_settlement` plus `successor_agreement_litigation`, while the endpoint returns only the exact agreement's settlement. A successor relationship should not automatically become exact-contract litigation. Check the original source semantics and decide what belongs in the endpoint versus surrounding context.

## Independent checks on exact copied application source

- Full existing Python suite: **399 passed, 1 failed** because the fresh audit worktree lacked the ignored bundled ONNX model. After linking the already available reviewed model directory, that exact failed canary passed (**1 passed**). All 400 collected tests therefore passed across the full run and setup retry, not one clean full run. Zero skips. Logs: `pytest.txt`, `pytest-model-retry.txt`.
- Frontend production build: passed using existing reviewed dependencies. Initial attempt against the older root checkout's node_modules lacked `@vercel/analytics/react`; switching the audit-only dependency link resolved it. Logs preserve both attempts: `build.txt`, `build-ready-deps.txt`.
- Frontend lint: passed (`lint.txt`). Source diff whitespace check passed.
- No new semantic accuracy run, paid provider call, live browser journey or production mutation performed. No extra semantic tuning examples added. The new probe is a serialization boundary check.
- No new regression tests were added by the interrupted run. Passing existing tests does not cover the new retrieval feature or prove its legal correctness.

## Recommended next action

Resume the prepared M: snapshot with a different agent. Repair runtime/evaluation validity first, retain historical results, then rerun baseline versus candidate through actual API paths with matching model/configuration and all fallback modes. Freeze the candidate before using the 33 final-test rows. Do not shuffle exposed examples into a supposedly fresh final test. Only claim measured gains and limitations. Keep the total selected semantic cohort at or below 200, including any new contrasts. No merge/deploy until separately requested.

Continuation prompt: `CONTINUE.md` in this directory.
