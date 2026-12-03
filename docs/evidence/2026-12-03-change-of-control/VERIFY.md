# Review packet: Change Of Control scope fix and unindexed-type guard (2026-12-03)

**4 pass, 0 fail, 1 out of scope.** Base commit `10d8d6c`. Nothing committed.

> **Superseded in part (later the same day):** the guard described here was replaced by the classifier-first decision (decision 39; `docs/evidence/2026-12-03-classifier-first/VERIFY.md`). R3 still holds. R4's "an indexed-but-different encoder label does not abstain" no longer holds: the encoder's type now wins, and the test it cites was rewritten.

## 1. Request

> "Index Change Of Control and add a label-mismatch guard now?" — "Yes, fix scope"

Background: a deliberately bad change-of-control clause was flagged as a Non-Compete (cosine 0.641), because only six clause types had wording families.

- R1. The test clause is flagged as Change Of Control, not Non-Compete.
- R2. Change Of Control can be added without dropping the existing 153 families or their estimates.
- R3. A clause whose type has no wording families abstains, even when its nearest family is above the 0.6 cut.
- R4. Indexed types still flag as before.
- R5. The five drafting flaws are surfaced. **Out of scope**: no code judges drafting quality; this is a new capability.

## 2. Claims

| ID | Claim | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | The clause's headline is "Change Of Control: wording family 1", similarity 0.80, encoder badge Change Of Control 92%, no "Non-Compete" anywhere in the result | asserted in `web/scripts/verify-change-of-control.mjs` | `02-test-clause-flagged-change-of-control.png` | pass |
| R2 | Rebuilding one type keeps the other type's pattern id and members | `pipeline/tests/test_patterns.py::test_build_writes_patterns_members_and_match_finds_them` | n/a | pass |
| R2 | Postgres: ids 1-153 unchanged by type, 13 new families at ids 154-166, every one of the 166 has estimate rows in run `SYNTHETIC-outcomes:2026-12-03` | SQL counts (section 4) | n/a | pass |
| R3 | An anti-assignment clause (nearest family: Change Of Control at 0.807; encoder: Anti-Assignment) returns "No known clause pattern matched" | `api/tests/test_api.py::test_score_through_postgres_patterns_and_estimates` (stub encoder) and script | `03-unindexed-type-abstains.png` | pass |
| R4 | The cap clause still flags as Cap On Liability; an indexed-but-different encoder label does not abstain | same test; script | `04-cap-clause-still-flags.png` | pass |
| R5 | Drafting flaws surfaced | none | none | out of scope (new capability) |

## 3. Screenshots

Taken through the real web app on :5173 against a second API on :8001 running the changed code (the script reroutes the app's :8000 calls). Each was captured after its assertion passed, and each was opened and read.

1. `01-api-health-postgres.png`: `/health` on the tested API reports repo "postgres".
2. `02-test-clause-flagged-change-of-control.png`: the clause, the headline "Flag: Change Of Control: wording family 1 (7 clauses)", cosine 0.80, badge "encoder:legal-bert-base-cuad: Change Of Control (92%)", model run `SYNTHETIC-outcomes:2026-12-03`. The explanation is still only a word-diff: it shows "in its sole discretion" and the 20% wording as added text, with no judgement.
3. `03-unindexed-type-abstains.png`: the anti-assignment clause and "No known clause pattern matched this text closely enough."
4. `04-cap-clause-still-flags.png`: "Flag: Cap On Liability: wording family 31 (10 clauses)", cosine 0.81.

## 4. Fails before, passes after

New assertions against the old `api/repo.py` and `pipeline/link/patterns.py` (stashed), new tests in place:

```
FAILED api/tests/test_api.py::test_score_through_postgres_patterns_and_estimates
FAILED pipeline/tests/test_patterns.py::test_build_writes_patterns_members_and_match_finds_them
2 failed, 100 passed
```

With the change: `102 passed in 24.88s` (`pytest -q -rs`, no skips reported).

Before, on the real system: the same clause returned pattern 84, "Non-Compete: wording family 18 (5 clauses)", 0.641 (orchestrator reproduction on the live server, 2026-12-02; not re-run here because the tables have since been rebuilt).

Postgres after the change:

```
Change Of Control: 253 clauses, 253 embedded
families by type: Cap 1-53, Uncapped 54-59, Termination For Convenience 60-66, Non-Compete 67-93,
                  Exclusivity 94-145, Liquidated Damages 146-153, Change Of Control 154-166
estimate rows: 459 (2026-12-02, 153 families) + 498 (2026-12-03, 166 families); families without a 2026-12-03 row: 0
```

Guard rule, measured on the 1,534 existing family members with Legal-BERT over all 34 labels:

- Strict "encoder label equals family type": 239 disagree (16%). 127 are Cap vs Uncapped Liability. Rejected.
- Shipped "encoder label differs and has no families at all": 85 would abstain (5.5%): Exclusivity 53, Non-Compete 14, Change Of Control 8, Cap On Liability 5, Liquidated Damages 5.
- In-sample, so treat both as floors.

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none; assertions were only added |
| skip, only, xfail, lint disables | none added |
| Fixtures or expected values edited to match | `web/scripts/verify-lawfirm-demo.mjs:71` expects 166 families instead of 153; the count is now 166 (`/overview`) |
| Behaviour stubbed where the real thing could run | the unit test uses a stub encoder so it does not depend on local weights; the screenshots use the real Legal-BERT |
| Error swallowing, silent fallbacks | the guard is a no-op when the encoder weights are missing (same as the badge before) |
| Flags or config diverging from production | none |
| Files changed beyond the request | `web/src/App.tsx` (two hard-coded "153" counts now say 166); `docs/setup/decisions.md` (decision 37) |
| Requirements not implemented | R5 |

## 6. Not verified

- The running demo on :8000 was not restarted. It still has the old code and cached estimates; restart it to pick up the change.
- The synthetic rate and loss of the first 153 families changed, because the estimate job refits everything. Sampler warned that r-hat is above 1.01 for some parameters (2 chains), as documented for this job.
- 200 of the 253 Change Of Control clauses are in clusters smaller than 3 and belong to no family, so a change-of-control clause worded unlike the 13 families can still abstain or land elsewhere.
- The guard costs the new type most: 8 of the 53 Change Of Control family members (15%) read as Anti-Assignment and would abstain. The overall 5.5% is in-sample and uncalibrated. The 0.6 cut is unchanged.
- The specialist panel now runs Legal-BERT over all 34 labels too (one line, `repo.py` `cls_enc`), so its encoder row matches the badge; Jev, ScaleDown and Laya are still offered only the seven indexed types plus "Other". The panel was not re-run (paid calls), so this line is covered by tests passing only. `/analyze` in the browser was not re-run; `/analyze` was checked in-process (1 clause, 1 flagged).
- The 56 lower-case `change_of_control` rows (another source) are not indexed.
- The 0.807 nearest-family figure for the anti-assignment clause comes from an in-process run of `PgRepo` in this session (output not stored in the repo); the script asserts only that it abstains. The Postgres counts in section 4 are likewise pasted from this session.
- Independent read-only review (michael-evidence-reviewer): AC1-AC3 pass on what it could read; AC4 failed on the panel/badge label-set inconsistency, fixed above. It ran no tests, git or SQL.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; .venv/Scripts/python -I -m pytest -q -rs
.venv/Scripts/python -I -m pipeline.link.patterns --version 1 --types "Change Of Control"   # adds a type; to rebuild one that already has estimate rows, delete its estimate rows first (foreign key)
.venv/Scripts/python -I -m pipeline.stats.estimates --version 1                              # refits all families
.venv/Scripts/uvicorn api.main:app --port 8001                                               # API under test
cd web; $env:API_URL='http://localhost:8001'; node scripts/verify-change-of-control.mjs ../docs/evidence/2026-12-03-change-of-control
```
