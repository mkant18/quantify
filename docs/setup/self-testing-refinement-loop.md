# Quantify Self-Testing & Continuous Accuracy Refinement Loop

> **Purpose:** Keep Quantify continuously testing its own accuracy, catching regressions or model drift early, and feeding human-verified Review Queue decisions back into threshold calibration, clustering, and specialist model weights.

---

## 1. The Closed-Loop Architecture

Quantify has four natural feedback signals already in the codebase:
1. **Golden & Adversarial Clause Suite** (known CUAD clauses + tricky boundary/unrelated clauses).
2. **Cross-Model Agreement** (`Qwen3-Embedding-0.6B` pattern match vs. `legal-bert-base-cuad`, `roberta-large-cuad`, `Jev`, `ScaleDown`, and `Laya`).
3. **Verbatim Grounding Checks** (`in_source` on extracted dollar amounts, `verbatim` on dates/parties).
4. **Human-in-the-Loop Ground Truth** (`attribution` rows in Postgres marked `approved`, `rejected`, or `edited` via the Review Queue).

The loop turns those four signals into a continuous **Test → Measure → Diagnose → Refine → Re-verify** cycle:

```
  [1. Golden + Synthetic + Review-Queue Eval Set]
                        │
                        ▼
  [2. Automated Self-Test Runner (API + E2E + Models)]
       • /score & /analyze accuracy + abstain precision
       • /specialists consensus & verbatim grounding rate
       • /graph & /review integrity + Playwright UI checks
                        │
                        ▼
  [3. Drift & Error Diagnosis]
       • Divergent predictions (Embedding != Legal-BERT/RoBERTa)
       • Low-margin matches (margin < 0.03)
       • False positives rejected in Review Queue
                        │
                        ▼
  [4. Targeted Refinement (Only Promote If Metrics Improve)]
       • Calibrate MATCH_MIN_SIM (currently 0.60) via ROC/F1 sweep
       • Re-cluster wording families (patterns.build threshold)
       • Fine-tune / re-weight encoders on approved/edited pairs
       • Refit PyMC hierarchical estimates on verified attributions
```

---

## 2. What Gets Tested Automatically on Every Loop

### A. Retrieval & Classification Accuracy (`/score`, `/analyze`)
- **Positive Recall & Top-1 Accuracy:** Run a versioned golden set of labeled clauses across all `DEMO_TYPES` (`Cap On Liability`, `Uncapped Liability`, `Termination For Convenience`, `Non-Compete`, `Exclusivity`, `Liquidated Damages`) and assert Top-1 `clause_type` accuracy ≥ target threshold.
- **Honest Abstention (False-Positive Guard):** Run an adversarial set of non-contractual or out-of-scope sentences (e.g., boilerplate headers, unrelated prose) and assert `matched == false` (100% abstention).
- **Cross-Model Agreement Rate:** Track `%` of clauses where `verification.status == "verified"` (i.e., `Qwen3-Embedding-0.6B` and `legal-bert-base-cuad` agree) and log every `divergent` case for inspection.

### B. Specialist Consensus & Verbatim Grounding (`/specialists`)
- **Consensus Rate:** Measure how often the active classifiers (`legal-bert-base-cuad`, `roberta-large-cuad`, `Jev`, `ScaleDown`, `Laya`) reach majority agreement.
- **Zero-Hallucination Extraction:** Assert `amounts_verified == amounts_total` and `dates_verified == dates_total` (every extracted dollar figure and date must appear verbatim in the input text).

### C. Review Queue Feedback Loop (`/review`)
- **Precision of AI-Proposed Links:** Compute `approved / (approved + rejected + edited)` per `created_by` model (`jev:jev-1.14.0`, etc.) and per `clause_type`.
- **Hard-Negative Mining:** Every `rejected` row in `attribution` becomes a permanent negative test case so future linking prompts/models do not repeat the same false positive.
- **Span & Role Refinement:** Every `edited` row updates the gold evidence span and causal role (`primary` / `contributing` / `mentioned` / `none`) used to evaluate linking models.

### D. Full-Stack & UI Regression (`pytest` + `Playwright`)
- **Backend & Pipeline:** `uv run pytest -q` (102+ pipeline & API tests).
- **Frontend Build & Lint:** `npm run build && npm run lint` (0 TypeScript errors, 0 `oxlint` warnings in `web/src`).
- **Live E2E:** Playwright against live Postgres + local weights checking `/`, `/patterns`, `/graph`, `/review`, `/guide`, and 375px mobile responsiveness with 0 console/page errors.

---

## 3. Automated Refinement Actions (And Guardrails)

| Failure Signal | Automated Refinement Action | Promotion Gate (Must Pass Before Merging) |
|---|---|---|
| Too many false flags on unrelated text, or missed valid clauses | Sweep `MATCH_MIN_SIM` (`0.50`–`0.75`) on the golden + Review Queue eval set to maximize F1 / target precision | Abstain accuracy stays ≥ 98% AND positive recall improves or holds |
| Low `margin` (< `0.03`) between top-2 wording families | Re-run `pipeline.link.patterns` clustering with adjusted `distance_threshold` on `clause_instance` embeddings | Silhouette / intra-family coherence improves without creating singleton bloat |
| `Qwen3-Embedding` diverges from `legal-bert-base-cuad` / `roberta-large-cuad` | Queue divergent clauses into an active-learning review batch; fine-tune CUAD encoders on newly verified examples | Holdout macro-F1 on CUAD + lawyer-verified clauses strictly increases |
| `attribution` rejection rate > 20% for a linking model | Add rejected `(dispute, clause)` pairs as negative few-shot examples / hard negatives; recalibrate confidence cutoff | Proposed-link precision on holdout `attribution` rows improves |
| New `approved` / `edited` attributions accumulate | Re-run `pipeline.stats.estimates` (`PyMC`) and bump `PATTERN_VERSION` / `model_run` | Posterior predictive checks pass; old `estimate` rows remain immutable |

---

## 4. Recommended Execution Cadence

1. **On Every Commit / PR (Fast Gate, ~1 min):**
   - `uv run pytest api/tests/test_api.py pipeline/tests/test_patterns.py -q`
   - `cd web && npm run build && npm run lint`
2. **Nightly / Scheduled Loop (via `/schedule` or CI cron):**
   - Run the full golden + adversarial + `attribution` holdout evaluation script against live Postgres + local models.
   - Generate a JSON + Markdown scorecard comparing today's metrics (Top-1 accuracy, abstain rate, cross-model agreement, verbatim rate, Review Queue precision) against the previous baseline.
   - If any metric regresses, open an issue/alert with the exact failing `(clause, expected, predicted)` examples; if a threshold or clustering sweep improves F1 without regressing abstention, propose a PR with the updated parameter and scorecard diff.
3. **Weekly Human Calibration:**
   - Review `divergent` clauses and newly `rejected`/`edited` Review Queue items, then promote verified improvements to the production `PATTERN_VERSION`.


## Contract-defect corpus integration

The separately reviewed synthetic corpus and structured defect endpoint are documented in [contract-benchmark.md](contract-benchmark.md). Validate through the existing entry point with `python -m pipeline.link.self_test --suite drafting validate`; it enforces final counts and review gates. After an explicitly budgeted detector run, use `--suite drafting score --predictions <file>` to score the selected tuning inputs. Classification accuracy, independent defect labels, source grounding, and model agreement remain separate measurements.

The new runner defaults to tuning data, preserves raw results and model/rule fingerprints, supports changed-input subsets and cache reuse, and requires explicit evaluation mode for holdout. Future optimization should compare frozen candidate versions on tuning data; holdout must remain outside the repeated loop. Adding this integration does not enable a schedule, start optimization, retrain a model, or authorize additional inference spending.
