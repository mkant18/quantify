# Review packet: accuracy bake-offs (2026-12-03)

**1 pass, 3 partial, 1 not run.** Base commit `10d8d6c`; nothing committed. No application behaviour changed in this step, so there are no screenshots: the evidence is the scripts' output and their saved JSON.

> **Note:** "current app" in this packet means the app as it was when the bake-off ran (family matcher with the guard). Decision 39 replaced it later the same day.

## 1. Request

> "I want to see how to get the maximum accuracy, so we may need to try a variety of different methods" — and, to "Run the accuracy bake-off here, including the paid Jev and ScaleDown arms?": "Yes, with paid arms"

- R1. Compare several methods for deciding the clause type or abstaining, on held-out data without leakage.
- R2. Include the paid Jev and ScaleDown arms.
- R3. Test whether the intended drafting flaws can be found at all, and by which method.
- R4. Say which method to use.
- R5. Build the winning method into the app. Not requested yet; not done.

## 2. Claims

| ID | Claim | Evidence | Status |
|---|---|---|---|
| R1 | 13 methods, a cut sweep and the encoder-then-family arm scored on 1,799 CUAD held-out spans in two scopes; families and kNN index built from the 7,227 train spans only | `pipeline/models/bakeoff_type.py`; `data/derived/bakeoff/type-cuad.json`; scoring rule tested in `pipeline/tests/test_models.py::test_bakeoff_type_score_counts_abstain_as_right_only_out_of_scope` | partial: the reranker arm I had listed was not run; the cut sweep is tuned on test |
| R2 | Jev and ScaleDown are in both bake-offs | Type: their saved per-item predictions from 2026-12-02 on the same frozen items (no new spend). Flaws: live calls, usage recorded in `flaws-synthetic.json` | pass |
| R3 | Jev answers 85 of 85 synthetic flaw decisions and finds 5 of 5 flaws in the test clause; regex 0.871; ScaleDown 0.847; Laya 0.612 | `pipeline/models/bakeoff_flaws.py`; `flaws-synthetic.json`, `flaws-synthetic-run1.json`; question inversion tested in `test_bakeoff_flaws_inverts_protective_questions_and_labels_are_well_formed` | partial: synthetic set written by the model, one question reworded after run 1 |
| R4 | Recommendation recorded: encoder decides the type, family match within that type; Jev yes/no checklist for flaws | decision 38; `docs/setup/specialist-bakeoff-results.md` (two new sections) | partial: the type recommendation is supported; the flaw checklist is supported only on the synthetic set, and three of its five questions are unusable on real fragments as they stand |
| R5 | Winning method built into `/score` | none | not run |

## 3. Results

Type or abstain, share of spans handled correctly:

| Method | All 34 types | Demo scope (7 types) |
|---|---|---|
| RoBERTa-large, fine-tuned | 0.809 | 0.906 |
| Legal-BERT, fine-tuned | 0.798 | 0.900 |
| Jev, zero-shot | 0.772 | 0.897 |
| ScaleDown classify-1 | 0.724 | 0.879 |
| kNN, 10 nearest train clauses | 0.702 | 0.856 |
| Family matcher, cut 0.6 + guard (current app) | 0.473 | 0.861 |
| Family matcher, cut 0.6 (app before decision 37) | 0.473 | 0.726 |
| Best vote (five models / roberta + kNN + Jev) | 0.811 | 0.911 |

A 95% interval is about ±1.8 points, so the votes are not separable from RoBERTa-large alone. The demo-scope column is dominated by out-of-scope abstains (only 435 of 1,799 spans are in scope): in scope, RoBERTa-large is right on 0.779 and the current matcher on 0.494; out of scope they wrongly flag 0.054 and 0.022.

Recommended arm (encoder type, then family within type; RoBERTa-large, demo scope): type right 0.779; right with a family at 0.6 or closer 0.510; right with any family 0.779. Full tables, including in-scope and out-of-scope rates, are in `docs/setup/specialist-bakeoff-results.md`.

Flaw checks: see R3. Run 1 before the rewording: Jev 1.000, ScaleDown 0.776.

Same five questions, Jev, on the 253 real CUAD Change Of Control spans (no gold): flagged 17.8% / 4.3% / 94.1% / 87.7% / 100.0%. The three absence questions fire on nearly every fragment, so they are not usable on spans as they stand.

## 4. Fails before, passes after

The two new tests cover new modules that do not exist at the base commit, so they cannot run there. Full suite now: `104 passed` (`pytest -q -rs`, no skips reported). The first run of the flaws test failed on my own wrong expectation (I expected the regex baseline to catch "without refund"; it reads it as a refund). I corrected the expectation to the real behaviour and noted it in the test.

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none; two tests added. One expected value in a new test was corrected before it ever passed (section 4) |
| skip, only, xfail, lint disables | none |
| Fixtures or expected values edited to match | none in existing tests |
| Behaviour mocked where the real thing could run | unit tests use a stub client; the bake-off itself used the real Jev, ScaleDown and Laya |
| Error swallowing, silent fallbacks | `bakeoff_flaws.main` reports a failed backend as skipped and does not score it |
| Flags or config diverging | none |
| Files beyond the request | none: two scripts, their tests, results doc, decision 38 |
| Requirements not implemented | R5 |

## 6. Not verified

- The flaw test set is synthetic, small (17 clauses) and written by the same model that wrote the questions. A perfect score there says the approach can work, not how often it will on real contracts. No lawyer has checked the labels.
- The refund question was reworded after run 1. Jev was 85 of 85 both times; ScaleDown's 0.847 is after the fix.
- The flaw questions cover change-of-control termination clauses only.
- Type bake-off: the classifier predictions were read from yesterday's files, not re-run. Encoder timings and costs were not re-measured. No significance test beyond the binomial interval.
- The reranker arm was not run. The cut sweep is tuned on the test set. The encoder-then-family arm was scored offline; it is not built into the app.
- The Jev charge for 287 requests (about 159,000 input tokens) was not looked up. ScaleDown used about 53,000 input tokens.
- The real-clause run has no gold labels; ten clauses were read by hand, not all 253.
- Generalisation: CUAD is all EDGAR contracts and the encoders were fine-tuned on the same distribution as the test set. Accuracy on pasted contracts in other styles is untested.
- The split is by contract; boilerplate repeated across train and test contracts could inflate every arm. No near-duplicate check was run.
- `encoder_cls.py` shows no validation split, so whether any encoder training choice was made on the test set is not established here.
- The saved predictions are loaded without a length or hash check against the frozen test order. Their scores reproduce the 2 December table exactly, which is the only alignment evidence. The embedding cache is keyed on length only.
- The "current app" row is a simulation with train-only families and saved Legal-BERT predictions, not the deployed Postgres families.
- RoBERTa-large and Legal-BERT are not separable (about one point against ±1.8).
- The flaw questions were asked five to a request with a 0.5 threshold; neither choice was varied.
- Independent read-only review (michael-evidence-reviewer): numbers, leak-freeness and flaw labels passed (it found three labels arguable, none wrong); the conclusions criterion was partial, and the points above are its findings. It ran no code.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; .venv/Scripts/python -I -m pytest -q -rs
.venv/Scripts/python -I -m pipeline.models.bakeoff_type
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_flaws --backends jev,scaledown-classify,laya
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_flaws --real jev
```
