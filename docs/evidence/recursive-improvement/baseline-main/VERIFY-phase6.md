# Review packet: phase 6 analogy probe (step A) and step 0 check (step B)

2026-12-04. Branch `claude/ri-phase6-analogy-probe`, commit f8cc369 on top of origin/main 8a9e4e5. Local only, not pushed.

**Counts: 6 pass, 0 fail, 1 not run (blocked), 0 partial.**

## 1. Request
"A. Phase 6. Add pipeline/link/analogy_probe.py (about 40 lines) and pipeline/tests/test_analogy_probe.py per section 12. Run it
with no provider keys and no EMBED_API_URL, on Postgres (the in-memory fallback is a failure, not a pass). Record counts only in
docs/evidence/recursive-improvement/baseline-main/analogy-probe.json. B. Check step 0 ... If not, write a short brief ... and stop."

- R1 The probe file and its test exist.
- R2 The probe ran on Postgres with no provider keys and no `EMBED_API_URL`.
- R3 The in-memory fallback is a failure.
- R4 `analogy-probe.json` holds counts only.
- R5 Step 0 checked on a fresh fetch; brief written; stop.
- R6 Hard rules kept: no forbidden file edited, no database writes, nothing pushed.
- R7 Steps C to F.

## 2. Claims
| ID | Claim | Test or command | Screenshot | Status |
|---|---|---|---|---|
| R1 | Probe (51 lines) and test (3 tests) are on the branch | `pipeline/tests/test_analogy_probe.py` : 3 passed | n/a, no UI | pass |
| R2 | Probe printed `"repo": "postgres"`, 0 null similarities; rerun at f8cc369 gave the same counts as recorded | `python -m pipeline.link.analogy_probe`, exit 0, "same as recorded: True" | n/a | pass |
| R3 | With an unreachable database the probe exits 1 with "needs Postgres, got repo='memory (SYNTHETIC seed)'" | `test_memory_fallback_is_a_failure`, plus a real run with a bad `DATABASE_URL` | n/a | pass |
| R4 | JSON has integer counts, commit, environment; no rates, no clause text, no per-link rows | read of `analogy-probe.json` | n/a | pass |
| R5 | origin/main is 8a9e4e5 after re-fetch; `pipeline/eval`, `benchmarks/contracts`, `pipeline/defects.py` absent; `step0-brief.md` written | `git ls-tree origin/main` | n/a | pass |
| R6 | Diff is 6 added files, none in the forbidden list; probe issues `SELECT` only; no push | `git diff --name-status origin/main HEAD` | n/a | pass |
| R7 | Phases 2 to 5 | blocked on step 0, blank caps, and Michael's approvals | n/a | not run |

Probe counts: 20 links; 9 in the matcher's 7 handled types; 7 matched; 7 agree on clause type; 13 abstained.
6 rejected clause ids; 6 texts found; 1 matched; 5 abstained. Self-test in the same shell: postgres, 12 of 12, 4 of 4.

## 3. Screenshots
None. The change is a command-line module with no page; the evidence is command output.

## 4. Fails before, passes after
- Before (probe module absent, as on 8a9e4e5): `1 error in 0.62s` (collection error, module not found).
- After: `3 passed in 0.06s`.
- Full pytest on f8cc369: `1 failed, 402 passed`, 0 skipped. Main's recorded baseline is 399 passed, 1 failed; the 3 extra are the
  new tests. The failure is the tolerated `test_bundled_model_types_a_liability_cap_clause` (missing ONNX model).

## 5. Diff audit
| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none; only files added |
| skip, only, xfail, lint disables | none |
| Fixtures or expected values edited | none |
| Behaviour mocked where the real thing could run | The unit test uses a fake repo so it needs no database; the real matcher was run separately on Postgres (R2) |
| Silent fallbacks | none added; the probe turns the existing fallback into exit 1. A missing rejected-clause text is counted (`rejected_text_found`), not hidden |
| Config diverging from production | Run is offline by design: no keys, so Jev corroboration was unavailable ("BackendUnavailable" on stderr). Same condition as the phase 1 self-test |
| Files the request did not need | `STATE.md` (asked for), `pytest-tail-phase6.txt` (evidence), this packet |
| Requirements not implemented | R7, blocked |

## 6. Not verified
- The probe is 51 lines, not "about 40".
- Which direction is "worse" for the rejected-clause counts in gate rule 13; the plan does not say. One clause id is both a
  published link (one case) and a rejected link (another), so the rejected set is only meaningful per case and clause pair, and
  the matcher output carries no case.
- Links are matched on the research `clause_quote`, not the full stored clause; all 20 quotes were found in the stored text.
- The claim "no provider keys" rests on unsetting the names I know and on none being set in the shell; the worktree has no `.env`.
- The pytest baseline on main itself (8a9e4e5) was not re-run; the 402 figure is this branch.
- Database migration level was not checked. `clause_pattern` is 166, as in phase 1.
- The step 0 brief is built from section 9 of the plan only; the benchmark branch was not opened.
- No independent reviewer has read this packet.

## 7. Re-run
From this checkout, with the owner checkout's `.venv` Python, `HF_HOME=<data>/hf_cache HF_HUB_OFFLINE=1 QUANTIFY_DATA_DIR=<data>`,
provider keys and `EMBED_API_URL` unset:
```
python -m pytest -q -p no:cacheprovider --basetemp=<scratch> pipeline/tests/test_analogy_probe.py
python -m pipeline.link.self_test
python -m pipeline.link.analogy_probe
python -m pytest -q -rs -p no:cacheprovider --basetemp=<scratch>
```
