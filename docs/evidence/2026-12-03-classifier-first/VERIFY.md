# Review packet: classifier-first clause type in scoring (2026-12-03)

**5 pass, 1 partial, 0 fail.** Base commit `10d8d6c`; nothing committed. Builds on the two earlier packets of the same day (`2026-12-03-change-of-control`, `2026-12-03-accuracy-bakeoff`).

## 1. Request

> "Build the classifier-first type decision into the app now?" — "Yes, build it"

- R1. In `/score` and `/analyze`, the fine-tuned encoder decides the clause type; the wording family is the nearest one of that type.
- R2. A clause whose type has no families abstains.
- R3. A clause of the right type with no close family is still flagged, and marked as unusual wording.
- R4. Text that is not a contract clause still abstains.
- R5. Without encoder weights the old behaviour remains.
- R6. The change improves accuracy in the running app, not only offline.

## 2. Claims

| ID | Claim | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | The test clause is flagged "Change Of Control: wording family 1", 0.80, encoder 92%; a cap clause is flagged Cap On Liability; a clause the encoder reads as another type is never shown the Cap family | `api/tests/test_api.py::test_score_through_postgres_patterns_and_estimates` | `02-…`, `04-…` | pass |
| R2 | An anti-assignment clause abstains | same test (stub label with no families); script | `03-unindexed-type-abstains.png` | pass |
| R3 | "Should a third party take over the Vendor, the Client is free to bring this contract to an end." is flagged Change Of Control at 0.53 with an UNUSUAL WORDING badge and the sentence "unlike any known family of its type, so the figures below may not apply" | same test (similarity between 0.4 and 0.6 gives `unusual_wording: true`; below 0.4 abstains); script | `05-unusual-wording-marked.png` | pass |
| R4 | The cafeteria sentence abstains | script | `06-unrelated-text-abstains.png` | pass |
| R5 | With the encoder set to absent, the cap clause matches above 0.6 and the 0.57 clause does not | same test, last three assertions | n/a | pass |
| R6 | Offline, on held-out CUAD clauses: right type shown for 75% of in-scope clauses at the 0.4 floor, against 49% before | bake-off simulation with train-only families and saved Legal-BERT predictions (`bakeoff_type.py` data; floor row from a session script, not stored) | n/a | partial: simulated, not measured through the deployed Postgres families |

## 3. Screenshots

Real web app on :5173 against a second API on :8001 running the changed code; each captured after its assertion; 02, 05 and 06 opened and read (01, 03 and 04 are the same steps as in the first packet, retaken).

- `02-test-clause-flagged-change-of-control.png`: headline "Flag: Change Of Control: wording family 1 (7 clauses)", cosine 0.80, encoder badge Change Of Control (92%), no unusual-wording badge.
- `05-unusual-wording-marked.png`: headline "Flag: Change Of Control: wording family 9 (6 clauses)", cosine 0.53, encoder badge Change Of Control (35%), UNUSUAL WORDING badge, and the sentence about the figures.
- `06-unrelated-text-abstains.png`: the cafeteria sentence and "No known clause pattern matched this text closely enough."

## 4. Fails before, passes after

Current tests against the base `api/repo.py` and `pipeline/link/patterns.py` (stashed): `2 failed, 102 passed` (`test_score_through_postgres_patterns_and_estimates`, `test_build_writes_patterns_members_and_match_finds_them`). With the change: `104 passed` (`pytest -q -rs`, no skips reported). Web app builds.

Floor of 0.4, from held-out CUAD clauses (demo scope, Legal-BERT type, train-only families):

| Floor | In scope: right type and shown | Out of scope: flagged | In scope: wrong type shown |
|---|---|---|---|
| 0.30 | 0.770 | 0.059 | 0.090 |
| 0.40 | 0.752 | 0.058 | 0.087 |
| 0.50 | 0.694 | 0.048 | 0.078 |
| 0.60 | 0.513 | 0.021 | 0.055 |

Seven non-clause sentences (cafeteria, pangram, code, meeting minutes, counterparts, notices, governing law) all abstained in-process, each because the encoder gave a type with no families.

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | `test_api.py`: yesterday's assertion "an indexed type that differs still flags the Cap family" was replaced, because that behaviour is deliberately reversed: the encoder's type now wins. Six assertions added |
| skip, only, xfail, lint disables | none |
| Fixtures or expected values edited to match | none beyond the line above. `pipeline/tests/test_patterns.py` and `pipeline/tests/test_models.py` only gained assertions and tests earlier today (rebuild-one-type; the two bake-off tests); the base-code failure in section 4 comes from those added assertions |
| Behaviour mocked where the real thing could run | unit test uses a stub encoder and hash embedder; screenshots use the real Legal-BERT and Qwen3 |
| Error swallowing, silent fallbacks | without encoder weights scoring silently falls back to the old matcher (R5); `/health` does not report which path is active |
| Flags or config diverging | `MATCH_MIN_SIM` now means "typical wording" when the encoder is present; the 0.4 floor is a constant |
| Files beyond the request | `web/scripts/verify-change-of-control.mjs` gained two steps; `docs/setup/runbook.md` line on encoders updated; `addin/src/App.tsx` shows the unusual-wording sentence; the Overview row "Abstain threshold" is reworded because 0.6 is no longer the abstain point |
| Requirements not implemented | none; R6 is partial |

## 6. Not verified

- The running demo on :8000 was not restarted and still runs the old code.
- The trade-off: out-of-scope clauses wrongly flagged rise from about 2% (guarded matcher) to about 6%, and about 9% of in-scope clauses are shown under a wrong type when the encoder errs (Cap against Uncapped Liability is the usual case). These are simulated figures.
- Plain-language clauses can be missed: "If more than half of Supplier's shares come to be held by a new owner, Customer can walk away…" was read as a right of first refusal (52%) and abstained. The encoder was trained on EDGAR contracts; pasted contracts in other styles are untested.
- Legal-BERT was kept, not RoBERTa-large: the bake-off gap is about one point, inside the ±1.8 noise, and Legal-BERT is already loaded.
- Statistics shown under UNUSUAL WORDING come from a family the clause only loosely resembles; the badge says so, but the numbers are still displayed.
- The 0.4 floor comes from a sweep on the test set and is not calibrated on non-clause text.
- The specialist panel, `/analyze` in the browser and the Word add-in were not re-run.
- Drafting-flaw detection is still not built.
- The classifier's own confidence is not gated: in screenshot 05 it named the type at 35% and the family was still shown.
- Under UNUSUAL WORDING the "Differs from the baseline" text compares the clause with an exemplar it does not resemble, and the heading still says "Closest wording family".
- The figures 0.53 and 35% in R3, and the seven non-clause sentences, are from the screenshot and a session script; the committed script asserts only the headline, badge and sentence, and one cafeteria sentence.
- R1's "never shown the Cap family" and R5's no-encoder path are tested with a stub and `_encoder = False`, not with real missing weights. `patterns.match` with a type filter is tested only through the API test.
- If `MATCH_MIN_SIM` is set below 0.4, nothing is ever marked unusual. If the nearest family of the type has no estimate rows the clause abstains even when another family of that type has them.
- The Word add-in change (one sentence) compiles (`npm run build`) but was not run in Word.
- Independent read-only review (michael-evidence-reviewer): code matches the packet (pass); evidence and diff audit partial; completeness failed on the add-in, the Overview threshold text, the ungated confidence and stale wording in earlier documents. Those are fixed or listed above. It ran no code.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; .venv/Scripts/python -I -m pytest -q -rs
.venv/Scripts/uvicorn api.main:app --port 8001
cd web; $env:API_URL='http://localhost:8001'; node scripts/verify-change-of-control.mjs ../docs/evidence/2026-12-03-classifier-first
```
