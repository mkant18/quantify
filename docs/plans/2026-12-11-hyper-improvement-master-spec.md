# Quantify Master Architectural & Execution Specification (Post-PR #29 / `0cc899c`)

---

## 0. Ground-Truth Audit (Live Repo `0cc899c` vs. Draft `implementation_plan.md`)

Every claim, file path, metric, and failure mode in `implementation_plan.md` was audited directly against `mkant18/quantify` at commit `0cc899c`. **Ten material discrepancies** were found and are corrected in this specification:

| # | Draft Plan Claim | Ground-Truth Reality at `0cc899c` | Architectural Impact |
|---|---|---|---|
| 1 | References `--baseline-predictions docs/evidence/2026-12-11-phase3-val/redesign-val-preds.jsonl` | **File does not exist.** Only `redesign-val-score.json` and `redesign-val-manifest.json` are committed in `docs/evidence/2026-12-11-phase3-val/`. | Gate commands in Phases 2–5 must materialize or reference an existing baseline `.jsonl` artifact; never hardcode a missing path. |
| 2 | `replay.py` reads per-stage `p50/p95/p99` from `noise-calibration.json` | `docs/evidence/2026-12-11-phase3-val/noise-calibration.json` has **only applicability-stage** stats (`n=82950`, `p90=0.04`, `p99=0.1`, `p999=0.16`, `max=0.31`)—no `p50`, no `p95`, no per-stage table. Per-stage flip rates live in `stability/analysis.json`. | Phase 1 must build a proper multi-stage `StageNoiseProfile` schema derived from both `noise-calibration.json` and `stability/` pass traces. |
| 3 | `budget.py` fix caps `bound = min(262144, max(8192, (raw_bytes + 4096 + q_count * 512) * 2))` | `pipeline/eval/budget.py:56` over-reserves (`max(262144, (len+4096)*q*4)`), and `pipeline/eval/budget.py:76` hard-halts if `used > bound`. Capping `bound` at `262144` via `min()` risks false `RuntimeError` on dense 60KB contracts × 64 questions. Also `pipeline/eval/budget.py:33` caps `limit_usd <= 5` per ledger. | Remove the dangerous upper `min(262144, ...)` clamp; compute a provable byte-to-token upper bound with empirical headroom tested across worst-case 60KB inputs. |
| 4 | Modifying `CUTS["reason"]` / `CUTS["location"]` in detector PRs | `pipeline/tests/test_reliability_redesign.py:103-105` enforces `assert set(CUTS.values()) == {0.5}` because `ask_voted` hardcodes `cut=0.5`. Meanwhile `pipeline/eval/gate.py:134-135` forbids editing existing tests in detector PRs! | Phase 1 (infra PR) MUST generalize `decision_radius` and `ask_voted` to pass per-stage cut/predicate functions and update that test to check stage-cut parity *before* any detector PR. |
| 5 | `symbolic_verifiers.py` is described as passive hints | `pipeline/symbolic_verifiers.py:3-5` has a stale docstring claiming `extract_symbolic_facts` feeds `state["symbolic_checks"]`. In reality, PR #29 removed it from `pipeline/defects.py:244-248` and **`extract_symbolic_facts` is currently dead code** (0 call sites in `defects.py`). | Re-architect `symbolic_verifiers.py` into a load-bearing, out-of-band Proof & Constraint Engine (`ClauseGraph` + deterministic verifiers). |
| 6 | Claims `RESTRICTION_EXCEPTION` vs `SCOPE`: 18 and `COC_TRIGGER` vs `REORG`: 17 within "24 of 63 FPs" | `docs/evidence/2026-12-11-phase3-val/learn-redesign-vs-baseline.json` confirms 90 FNs (`defect_noul:25, reason:21, gate_na:14, gate_unres:9, grounding:9, dedupe:8, select_prune:2, select_pick:1, router_family:1`) and 63 FPs (`sibling_rule_same_clause:24, other:39`). `18 + 17 = 35 > 24`—the draft plan conflated pre-selection or multi-pass totals with the 24 post-selection sibling FPs. | Ban rule-pair hardcoding; compute exact post-selection confusion matrices in `forensics.py` and fix sibling disambiguation via schema-derived contrastive prompts. |
| 7 | `test_model_sees_only_the_baseline_context` implied in `test_reliability_redesign.py` | Actually lives in `pipeline/tests/test_reliability_failbefore.py:59`. | Pin both test files in `mutate.py` and CI. |
| 8 | Naive synthetic Postgres seed for Rules 11 & 13 | `pipeline/link/self_test.py:48` requires non-empty `estimate` rows + 1024-dim `clause_pattern` vectors (`pipeline/db/migrations/0001_init.sql:55,66`). `pipeline/link/analogy_probe.py:15-20,49` queries frozen `docs/research/litigation-2026-12-03/analogous/*.json` and fetches specific `clause_instance.id` rows for rejected links. | `scripts/seed-dev-corpus.py` must seed all relational + `pgvector` tables (`source`, `contract`, `clause_instance`, `clause_pattern`, `clause_pattern_member`, `dispute`, `attribution`, `outcome`, `estimate`) and rejected IDs with `null_similarity == 0`. |
| 9 | `export_regressions.py` converts Workbench review rows into Gate Rule 7 `regressions.jsonl` | `pipeline/db/migrations/0001_init.sql:98-111` `attribution` table stores **dispute↔clause links**, NOT `DefectDetector` findings. Meanwhile `pipeline/eval/gate.py:111-113` checks `regressions.jsonl` IDs exclusively against `dev-fast` benchmark cases! | Separate the two feedback loops: (a) `attribution` reviews update provenance graph grades (`C → B`), (b) a dedicated `defect_feedback` store feeds an independent production regression suite without polluting frozen `dev-fast`. |
| 10 | Modifying `pipeline/eval/budget.py` & `gate.py` while passing Rule 14 | `pipeline/eval/gate.py:24` puts `"pipeline/eval"` in `FROZEN_TREES`. | Phase 1 MUST land as a standalone Infrastructure PR (new baseline commit), so Phases 2–4 touch ONLY `pipeline/defects.py`, `pipeline/symbolic_verifiers.py` (when allowed by profile), and new tests—passing strict 14/14 Gate Rules. |

---

## 1. First-Principles Redesign vs. Draft Plan

| Dimension | Draft `implementation_plan.md` | Master Architecture (This Spec) | Disposition & First-Principles Rationale |
|---|---|---|---|
| **Rule-Specific Guidance (`RULE_GUIDANCE`)** | Hand-coded prompt patches for `INDEMNITY_CONTROL_CONFLICT`, `COC_REORG`, `LIAB_CAP_MISMATCH`, `TERM_NOTICE_MISMATCH` | **KILLED.** Replaced by **Basis-Driven Prompt Compilation** derived strictly from rule schema (`basis`, `applicability`, `context_requirements`, `reason`). | **Zero Overfitting:** Hand-coding rules for `val 300` FN hotspots memorizes the benchmark and fails on unseen rules/contracts. Schema-driven compilation generalizes to any rule added to `rules.json`. |
| **Sibling Disambiguation (`SIBLING_BOUNDARIES`)** | Hardcoded `frozenset` cues for `{RESTRICTION_EXCEPTION, SCOPE}` and `{COC_TRIGGER, REORG}` | **KILLED.** Replaced by **Dynamic Schema-Derived Contrastive Framing** + cross-clause sibling consolidation using each surviving rule's own `(title, applicability, reason)`. | Eliminates pair-specific hacks; works for arbitrary N-way sibling collisions in any rule family. |
| **Symbolic Verification (`symbolic_verifiers.py`)** | Passive escalation trigger only (`symbolic_disagrees` adds extra LLM samples) | **RADICALLY UPGRADED** to a **Hybrid Proof-Carrying Architecture**: `ClauseGraph` (definitions, cross-refs, precedence) + deterministic math/statutory verifiers emitting `ProofCertificate`s, driving (1) Stage-0.5 graph-closed routing, (2) conflict escalation, and (3) fail-closed consistency checks—all strictly outside `model_state()`. | Verification becomes the runtime spine rather than a passive hint, while preserving 100% SHA-256 `model_state()` parity (Context-Shift Law). |
| **Grounding Threshold (`accepted_location`)** | Curve-fit linear formula `0.50 - 0.015 * (len - 4)` | **RADICALLY UPGRADED** to **Information-Theoretic Excess-Probability Acceptance**: `p >= max(1/K + Δ_excess, p_floor)` AND `p - p_ungrounded >= margin`, with exact L∞ `decision_radius` covering all active boundaries. | Justified by K-way simplex dilution (`1/K` uniform baseline), not magic slopes fit to 300 cases. |
| **Stage-Adaptive Kernel (`STAGE_CONFIG`)** | Asymmetric `(radius, max_samples)` per stage, single-batch duplicate keys | **KEPT & HARDENED.** Add exact per-stage predicate radius (`decision_radius_for`), Hypothesis property-based fuzzing, and 10,000-world state-chart oracle. | Soundness proof must hold for arbitrary cuts and margins, not just `0.5`. |
| **Budget Guard (`budget.py`)** | Cap `bound` at `min(262144, ...)` | **UPGRADED.** Calibrated linear byte+question bound with 2× safety factor + per-question allowance and NO unsafe upper clamp; proven `used <= bound` across all historical + synthetic 60KB fixtures. | Eliminates 1,000× over-reservation without risking `RuntimeError: exceeds reservation` on long contracts. |
| **Offline Replay (`pipeline/improve/replay.py`)** | Perturb cached probabilities using `noise-calibration.json` | **UPGRADED.** Multi-stage empirical noise calibration (`StageNoiseProfile`) from real stability traces + paired bootstrap prediction intervals. | Fixes the `+2.7pp` offline optimism gap using real per-stage variance rather than missing JSON fields. |
| **Mutation Testing (`pipeline/improve/mutate.py`)** | 20+ mutants run manually | **UPGRADED.** 24 targeted AST/source mutants across `defects.py`, `symbolic_verifiers.py`, and `budget.py`, **CI-enforced** in `.github/workflows/ci.yml` (`0 survived` gate). | Prevents downstream coding models from silently weakening tests or bypassing invariants. |
| **Pillar 5: Provenance Graph & Governance** | Seed Postgres to check CI boxes (Rules 11 & 13) + naive Workbench export | **RADICALLY UPGRADED.** Post-detection `ProvenanceEnricher` links grounded defect spans to `pgvector` `clause_pattern` → verified `dispute`/`outcome` records with explicit **Evidence Grades (`A/B/C/D`)**, plus dual closed-loop review (attribution graph + separate `defect_feedback` store). | Re-anchors Quantify to its true purpose: a self-verifying legal intelligence engine & causal provenance graph. |
| **Backend Modernization (`systemone.py`)** | Flag delisted `kev-4b` + optional `CascadeTransport` | **KEPT & SCOPED.** Fail fast with actionable error on delisted `kev`; `CascadeTransport` strictly gated on identical `model_state()` + `BudgetTransport` accounting. | Prevents opaque HTTP 404s and unbilled cascade leaks. |

---

## 2. Target Architecture & Invariant Laws

### 2.1 End-to-End 5-Pillar Data Flow

```mermaid
flowchart TD
    IN["DefectInput\n(text, brief, jurisdiction, facts)"] --> SAN["sanitize_untrusted_text()\n+ clauses(text) -> parts\n(Original offsets preserved)"]
    SAN --> MS["model_state()\nCRYPTOGRAPHICALLY PINNED\n(document, sanitized clauses, authorities)"]
    SAN --> SYM["Out-of-Band Proof Engine\n(pipeline/symbolic_verifiers.py)\nClauseGraph + Math/Statutory Verifiers"]

    subgraph P4["Pillar 4: Graph-Closed Hierarchical Routing"]
        R0["Stage 0: Jurisdiction, Brief, Family Router"]
        R05["Stage 0.5: ClauseGraph Scope Closure\n(For len(parts)>=6: family hits ∪ defs ∪ cross-refs ∪ precedence)"]
        R0 --> R05
    end

    IN --> R0
    SYM -->|"Cross-Ref & Precedence Edges"| R05
    R05 -->|"Skipped pairs -> insufficient_context"| MERGE

    subgraph P2P3["Pillars 2 & 3: Stage-Adaptive Kernel + Schema-Driven Prompts"]
        S1["Stage 1: Applicability\nSTAGE_CONFIG['applicability']"]
        S2["Stage 2: Defect Noul\nBasis-Compiled Prompt\nSTAGE_CONFIG['defects']"]
        S3["Stage 3: Evidence & Reason\nInfo-Theoretic Grounding\nSTAGE_CONFIG['evidence_and_reason']"]
        S4["Stage 4: Schema-Contrastive Selection\n& Strength-Aware Dedupe\nSTAGE_CONFIG['rule_selection']"]
        S1 --> S2 --> S3 --> S4
    end

    MS -->|"Byte-Identical State"| S1
    MS -->|"Byte-Identical State"| S2
    MS -->|"Byte-Identical State"| S3
    MS -->|"Byte-Identical State"| S4
    SYM -->|"Conflict Escalation (k=max)\nNEVER enters model_state()"| S2
    SYM -->|"Conflict Escalation (k=max)"| S3
    R05 -->|"Routed pairs"| S1

    S4 --> MERGE["Merge scope_findings + model_findings"]
    MERGE --> SOUND["Fail-Closed Gate:\nassert_sound() + verify_proof_consistency()\n(Zero Silent Lies)"]
    SYM -->|"ProofCertificate"| SOUND

    subgraph P5["Pillar 5: Causal Provenance Graph (Post-Detection)"]
        PG["pgvector clause_pattern Match\n-> dispute / outcome / severity"]
        EG["Evidence Grader\nGrade A (Court) / B (Lawyer) / C (Model) / D (Unverified)"]
        WB["Dual Workbench Flywheel\n1. attribution reviews (C->B)\n2. defect_feedback -> prod regressions"]
        PG --> EG --> WB
    end

    SOUND -->|"Verified Defect Result\n(score.py compatible)"| PG

    subgraph P1["Pillar 1: Self-Verifying Improvement Engine (Offline-First)"]
        REP["replay.py\nNoise-Aware Monte Carlo ($0)"]
        FOR["forensics.py\nFN/FP Attribution & Confusion Matrix"]
        STB["stability.py\nStratified D/R Multi-Pass"]
        MUT["mutate.py\n24+ CI-Enforced Mutants"]
        BUD["budget.py\nCalibrated Reservation Ledger"]
    end

    SOUND -.->|"Cached traces"| REP
    REP -->|"Passes 95% Noise CI"| STB
    BUD -->|"Pre-dispatch guard"| STB
    MUT -->|"0/24 Survived"| G14["pipeline.eval.gate judge\n14/14 Rules PASS"]
    STB --> G14
    PG -->|"Rules 11 & 13"| G14
```

### 2.2 Hard Invariants Table (Non-Negotiable Laws)

Every invariant below is **load-bearing**. Any PR that violates or weakens one MUST fail CI immediately.

| ID | Invariant Law | Exact Specification | Automated Enforcement Test |
|---|---|---|---|
| **INV-1** | **Context-Shift Law (`model_state()` Pin)** | `model_state(document, parts, authorities)` MUST contain ONLY `document` keys (with sanitized `text`), sanitized `clauses`, and `authorities`. Zero extra keys (no `symbolic_checks`, no `fenced_text`, no provenance hints). | `pipeline/tests/test_reliability_failbefore.py::test_model_sees_only_the_baseline_context` + Mutant `state_extra_key` |
| **INV-2** | **Defect Threshold Law (`score.py` Parity)** | `THRESHOLD == 0.5` and `CUTS["defect"] == 0.5`. Every `present` finding MUST have `probability >= 0.5`; every `absent` finding MUST have `probability is None or probability < 0.5`. | `pipeline/eval/score.py:53,66-69` + `pipeline/tests/test_stage_adaptive_kernel.py::test_defect_threshold_pinned_at_half` + Mutant `defect_cut_lowered` |
| **INV-3** | **Zero Silent Lies (Fail-Closed Soundness)** | Every `(rule_id, clause_id)` appears exactly once. `present`/`absent` ONLY if a model was asked about that pair. Router skips yield ONLY `insufficient_context` (or `unsupported` for jurisdiction mismatch). Any exception discards partial model verdicts and yields `status="error"`. | `pipeline/defects.py::assert_sound` + `pipeline/tests/test_reliability_redesign.py::test_state_chart_exhaustively` + `test_router_never_asserts_a_verdict` + Mutants `no_soundness_check`, `router_emits_absent` |
| **INV-4** | **Order-Invariant, Conservative Pooling** | `pool(samples, decide, conservative)` depends strictly on the multiset of samples (via `math.fsum` + deterministic label tie-break). Any top-probability tie whose tied labels disagree yields `conservative`. | `pipeline/tests/test_reliability_redesign.py::test_pool_is_a_function_of_the_sample_multiset` + `test_tied_gate_means_are_never_a_verdict` + Mutants `tie_not_conservative`, `mean_not_order_invariant` |
| **INV-5** | **Decision-Radius Soundness** | For EVERY stage `s` and its actual decision predicate `decide_s`, any L∞ probability perturbation strictly inside `decision_radius_for(answer, s)` MUST leave `decide_s(answer)` unchanged. | `pipeline/tests/test_stage_adaptive_kernel.py::test_radius_sound_for_all_stage_predicates` (10,000 seeded/Hypothesis trials) + Mutants `radius_ignores_margin`, `radius_ignores_ungrounded_gap` |
| **INV-6** | **Original-Text Offset Grounding** | All evidence spans `{start, end}` MUST index non-blank substrings of `payload.text` (original, unsanitized text) contained within a single `clauses(payload.text)` paragraph. | `pipeline/symbolic_verifiers.py::verify_evidence_offsets` + `pipeline/eval/score.py:70-73` + Mutant `offset_verify_bypassed` |
| **INV-7** | **Holdout Cryptographic Isolation** | `benchmarks/contracts/` and `holdout-access.jsonl` are NEVER read or written during development/tuning. `find .cache -name holdout-access.jsonl` MUST return empty. | `pipeline/tests/test_reliability_redesign.py::test_no_cache_ever_recorded_holdout_access` + `test_tune_runs_cannot_write_holdout_access` + `gate.py` Rule 14 |
| **INV-8** | **Budget Reservation Soundness** | For every live API call in `budget.py`, `0 <= used_tokens <= bound_tokens` MUST hold, failed/unknown requests halt automatic dispatch, and `charged_or_reserved_usd <= limit_usd`. | `pipeline/tests/test_budget_calibration.py::test_bound_covers_all_historical_and_worst_case_payloads` + `test_uncertain_halts_dispatch` + Mutant `budget_bound_under_reserves` |
| **INV-9** | **No Rule-ID Overfitting** | `pipeline/defects.py` MUST NOT contain hardcoded benchmark rule IDs (e.g., `INDEMNITY_CONTROL_CONFLICT`, `COC_REORG`, `LIAB_CAP_MISMATCH`, `RESTRICTION_EXCEPTION_CONFLICT`, etc.) in prompt templates or disambiguation maps. | `pipeline/tests/test_no_rule_id_overfitting.py::test_defects_py_contains_zero_hardcoded_rule_ids` |
| **INV-10** | **Provenance Honesty (No Fake Grades)** | A defect finding's `provenance` block MUST NEVER emit Grade `A` or `B` unless backed by an actual Postgres `attribution` row with `judge_type IN ('court', 'lawyer')` and `status = 'approved'`. Synthetic/fallback rows MUST be Grade `D` with explicit `synthetic=True`. | `pipeline/tests/test_provenance_bridge.py::test_evidence_grade_honesty_fail_closed` |

---

## 3. Model-Agnostic Implementation Contracts (Per Phase)

> **Execution Rule:** Every phase is a discrete, self-contained PR/milestone. **Phase 1 is the Infrastructure PR** that establishes the new `--baseline-commit` for Phases 2–5 so detector PRs pass strict `gate.py` Rule 14.

---

### Phase 1 — Self-Verifying Improvement Engine, Calibrated Budget Guard & CI Mutation Spine

**Objective:** Build the `$0` offline verification/replay/forensics/mutation infrastructure, fix the 1,000× `budget.py` over-reservation bug, generalize `ask_voted` + `decision_radius` for stage-adaptive predicates, add `--profile` to `gate.py`, and close Gate Rules 11 & 13 locally and in CI.

#### Exact Files to Create / Modify / Delete
- **CREATE** `pipeline/improve/__init__.py`: Export `replay`, `forensics`, `stability`, `mutate`.
- **CREATE** `pipeline/improve/replay.py`:
  - Pydantic models:
    - `StageNoiseProfile(stage: str, p50: float, p90: float, p99: float, flip_rate: float, n: int)`
    - `ReplaySummary(cases: int, exact_mean: float, exact_ci95: tuple[float, float], predicted_usd: float, predicted_calls: int, flips_est: float)`
  - Classes & functions:
    - `class ReplayIndex`: `from_ledger_dir(ledger_dir: Path) -> ReplayIndex`, `from_predictions_jsonl(path: Path) -> ReplayIndex`, `lookup(state: dict, question: dict) -> list[dict] | None` (keyed by `(digest(state), digest(question))`).
    - `class ReplayClient`: drop-in `SystemOne` client with `ask(state, questions) -> dict`, calibrated token/cost accounting (`2149 + 207 * len(questions)` tokens @ `$0.042/M`), and optional `rng` + `noise_profile: dict[str, StageNoiseProfile]` perturbation (clipped to `[0, 1]`, renormalized, preserving `selected()` invariants).
    - `run_replay(detector_cls, cases, gold, index: ReplayIndex, *, noise_trials: int = 0, noise_profile: dict[str, StageNoiseProfile] | None = None, seed: int = 0) -> ReplaySummary`
    - CLI: `python -m pipeline.improve.replay --predictions <jsonl> [--noise-trials 50] [--noise-profile <json>] [--output <json>]`
- **CREATE** `pipeline/improve/forensics.py`:
  - `classify_fn_stage(pred_row: dict, rule_id: str, clause_id: str) -> Literal["router_family","gate_not_applicable","gate_unresolved","defect_noul","reason","grounding","select_prune","select_pick","dedupe","other"]`
  - `build_attribution(cases, gold, base_preds, cand_preds) -> dict` (emits `fn_by_stage`, `fp_by_stage`, `sibling_confusion_matrix: dict[str, dict[str, int]]`, `margin_histograms`).
  - CLI: `python -m pipeline.improve.forensics --baseline <jsonl> --candidate <jsonl> --split tune --ids-file <splits.json:val> --output <json>`
- **CREATE** `pipeline/improve/stability.py`:
  - `select_stratified_ids(base_preds, cand_preds, all_ids: list[str], target_n: int = 50) -> tuple[list[str], list[str]]` (returns `(D_ids, R_ids)` deterministically).
  - `run_stability(detector_cand, detector_base, cases, *, passes_cand: int = 3, passes_base: int = 2, mode: Literal["replay","live"] = "replay") -> dict` (interleaved `C, B, C, B, C`, computes stratified paired-bootstrap 95% CI, pairwise disagreement, per-stage flip rates, verdict ∈ `{"NOISE","SYSTEMATIC_LOSS","SYSTEMATIC_GAIN","INCONCLUSIVE"}`).
  - CLI: `python -m pipeline.improve.stability --mode {replay,live} --budget-usd <float> --passes-cand 3 --passes-base 2 --output <json>`
- **CREATE** `pipeline/improve/mutate.py`:
  - `MUTANTS: dict[str, tuple[str, str, str]]` mapping `mutant_id -> (relative_file_path, target_snippet, replacement_snippet)` with **≥ 24 mutants** across `pipeline/defects.py`, `pipeline/symbolic_verifiers.py`, and `pipeline/eval/budget.py` (including all 10 PR #29 mutants + `defect_cut_lowered`, `router_emits_absent`, `offset_verify_bypassed`, `budget_bound_under_reserves`, `budget_uncertain_ignored`, `dedupe_cycle_drops`, `holdout_guard_bypassed`, `stage_config_radius_bypassed`, `symbolic_mutates_state`, etc.).
  - Must restore every file in a `finally:` block and support `--strict` (exit non-zero if `survived > 0`).
  - CLI: `python -m pipeline.improve.mutate --strict`
- **MODIFY** `pipeline/eval/budget.py`:
  - Replace line 56 with:
    ```python
    raw_bytes = len(canonical(body))
    q_count = max(1, len(body.get("questions", {})))
    # UTF-8 bytes >= tokens on English prose; 2x safety factor + 512 tok/question + 8192 protocol floor.
    # No artificial upper clamp so 60KB x 64-question payloads never fail used <= bound.
    bound = max(8192, (raw_bytes + 4096) * 2 + q_count * 512)
    ```
- **MODIFY** `pipeline/eval/gate.py`:
  - Add `--profile` (`choices=["narrow", "system"]`, default `"narrow"`).
  - `narrow`: exact current behavior (`ALLOWED = ("pipeline/defects.py",)`, `FROZEN_TREES` untouched, existing tests untouched).
  - `system`: permits `pipeline/improve/`, `pipeline/eval/budget.py`, `pipeline/eval/gate.py`, `pipeline/symbolic_verifiers.py`, `pipeline/link/`, `scripts/`, `.github/workflows/ci.yml`, `api/`, and tests, while keeping `benchmarks/contracts`, `docs/research/litigation-2026-12-03`, `dev-fast-gold.jsonl`, and `holdout-access.jsonl` **100% cryptographically frozen**.
- **CREATE** `scripts/seed-dev-corpus.py`:
  - Deterministic, zero-network seeder for Postgres (`DATABASE_URL`) that populates `source`, `contract`, `clause_instance` (1024-dim deterministic normalized embeddings for all `GOLDEN_POSITIVE` types + `analogy_probe` curated/rejected clauses), `clause_pattern`, `clause_pattern_member`, `dispute`, `dispute_contract`, `attribution`, `outcome`, `dispute_severity`, and `estimate` rows.
  - Must be idempotent (`--reset` flag to truncate/reseed test schema).
- **MODIFY** `scripts/test-postgres.sh` & `.github/workflows/ci.yml`:
  - In `python-unit`: add `python -m pipeline.improve.mutate --strict` as a mandatory CI step.
  - In `python-postgres` and `scripts/test-postgres.sh`: seed an isolated test DB with `scripts/seed-dev-corpus.py` and run `python -m pipeline.link.self_test --require-backend postgres` (Rule 11) and `python -m pipeline.link.analogy_probe` (Rule 13), asserting `null_similarity == 0` and `graph_dangling_edges == 0`.
- **MODIFY** `pipeline/tests/test_reliability_redesign.py`:
  - Update `test_resampling_uses_the_cut_every_stage_decides_at` to assert that every stage's `ask_voted` radius cut matches that stage's decider cut (instead of hardcoding `{0.5}` across non-defect stages), while adding `test_defect_threshold_pinned_at_half` asserting `THRESHOLD == 0.5 and CUTS["defect"] == 0.5`.
- **CREATE** Tests:
  - `pipeline/tests/test_improve_replay.py`
  - `pipeline/tests/test_improve_forensics.py`
  - `pipeline/tests/test_budget_calibration.py`
  - `pipeline/tests/test_no_rule_id_overfitting.py`

#### Fail-Before / Pass-After Proofs
- **Fail-Before (must fail on `0cc899c` before edits):**
  ```bash
  python -m pipeline.improve.mutate --strict                      # ModuleNotFoundError
  python -m pipeline.link.self_test --require-backend postgres    # RuntimeError (no estimates / no postgres)
  pytest -q pipeline/tests/test_budget_calibration.py             # File not found / old bound reserves >$0.28 for 10KB payload
  ```
- **Pass-After (all must exit 0 with 0 skips):**
  ```bash
  ./scripts/test-all.sh --tier unit
  python -m pipeline.improve.mutate --strict                      # >= 24/24 CAUGHT, 0 MISSED
  ./scripts/test-postgres.sh                                      # includes seeded Rule 11 & Rule 13 assertions
  ./scripts/test-all.sh --tier offline
  ```

#### Forbidden Shortcuts (Anti-Cheating Guardrails)
1. **NEVER** edit any file under `benchmarks/contracts/` or `docs/research/litigation-2026-12-03/`.
2. **NEVER** add `@pytest.mark.skip` or `xfail` to any test.
3. **NEVER** make a live HTTP/API call during Phase 1 (unit tests must strip provider keys).
4. **NEVER** use `min(262144, ...)` to cap `budget.py` `bound` below actual payload size.
5. **NEVER** allow `self_test` or `analogy_probe` to fall back to `MemoryRepo` or keyword matching (`null_similarity` MUST be `0`).

#### Budget & Promotion Gate
- **Live Spend Allowed:** `$0.00` (strictly offline).
- **Exit Criteria:** Merge Phase 1 as standalone Infrastructure PR; record its merge SHA as `BASE_P1` for Phase 2.

---

### Phase 2 — Hybrid Proof-Carrying Symbolic Engine & Stage-Adaptive Kernel

**Objective:** Upgrade `symbolic_verifiers.py` into a deterministic `ClauseGraph` + math/statutory proof engine (outside `model_state()`), implement `STAGE_CONFIG` asymmetric resampling in `pipeline/defects.py`, and drive pairwise flip rate from `7.0%` → `< 2.0%` (stretch `< 1.0%`).

#### Exact Files to Create / Modify / Delete
- **MODIFY** `pipeline/symbolic_verifiers.py`:
  - Remove stale docstring claiming `symbolic_checks` enters `model_state()`.
  - Add typed Pydantic models:
    - `class ClauseEdge(BaseModel)`: `source_id: str`, `target_id: str`, `kind: Literal["cross_ref","definition","precedence"]`, `matched_text: str`
    - `class ClauseGraph(BaseModel)`: `clause_ids: list[str]`, `definition_clauses: set[str]`, `precedence_clauses: set[str]`, `edges: list[ClauseEdge]`, method `closure(seed_ids: set[str]) -> set[str]` (returns `seed_ids` ∪ all transitively referenced clauses ∪ all `definition_clauses` ∪ all `precedence_clauses`).
    - `class ProofCertificate(BaseModel)`: `verifier: str`, `clause_id: str`, `claim: str`, `outcome: Literal["supports_defect","contradicts_defect","indeterminate"]`, `evidence_values: dict`
  - Functions:
    - `build_clause_graph(parts: list[dict]) -> ClauseGraph` (deterministic parser for section numbers, `"Defined Term" means/shall mean`, `Section X / Clause Y / Article Z` references, and `_PRECEDENCE` markers).
    - `verify_deterministic_claims(document: dict, parts: list[dict], rule: dict, part: dict) -> list[ProofCertificate]` (checks notice-day arithmetic including calendar vs business days, cap-multiplier/fee-period arithmetic, payment clocks, cure+immediate coexistence, statutory literal-text markers like merchantability/as-is/exclusivity, and precedence resolution existence—keyed strictly by rule `basis` + `families`, NEVER by hardcoded rule IDs).
    - `symbolic_disagrees(certs: list[ProofCertificate], first_answer: dict, stage: str) -> bool` (returns `True` iff a high-precision `ProofCertificate` has `outcome == "supports_defect"` while `first_answer` predicts negative, or `outcome == "contradicts_defect"` while `first_answer` predicts positive).
- **MODIFY** `pipeline/defects.py`:
  - Replace flat `RESAMPLE_RADIUS`/`MAX_SAMPLES` with:
    ```python
    STAGE_CONFIG: dict[str, dict[str, float | int]] = {
        "applicability":       {"radius": 0.10, "max_samples": 3, "cut": 0.50},
        "defects":             {"radius": 0.15, "max_samples": 5, "cut": 0.50},
        "evidence_and_reason": {"radius": 0.22, "max_samples": 5, "cut": 0.50},
        "rule_selection":      {"radius": 0.25, "max_samples": 7, "cut": 0.50},
    }
    ```
  - Update `Pooled.samples_used` bound to `le=max(int(c["max_samples"]) for c in STAGE_CONFIG.values())`.
  - Update `DefectDetector.fingerprint` to include `STAGE_CONFIG`.
  - Add `decision_radius_for(answer: dict, *, cut: float = 0.5, reject_label: str | None = None, reject_margin: float = 0.0) -> float` computing exact L∞ distance to all active boundaries: `abs(p_top - cut)`, `(p_top - p_second) / 2`, and `(p_top - p_reject - reject_margin) / 2` (when `reject_label` is specified and `reject_margin > 0`).
  - Update `ask_voted(self, state, questions, deciders, stage, *, radius_fns=None, escalate_keys=frozenset())` to read `(radius, max_samples, cut)` from `STAGE_CONFIG[stage]`, compute exact radius per key via `radius_fns[k](first[k])`, union with `escalate_keys` (from `symbolic_disagrees` computed strictly outside `model_state()`), and batch all `max_samples - 1` duplicate keys into **one** HTTP call.
  - Attach `verification_proofs` (list of serialized `ProofCertificate` dicts) to `raw` trace entries without violating `score.py` schema.
  - **INV-1 Check:** `model_state()` remains byte-for-byte identical to `0cc899c`.
- **CREATE** `pipeline/tests/test_stage_adaptive_kernel.py`:
  - Seeded/Hypothesis property-based fuzzing (10,000 trials) proving `decision_radius_for` soundness across arbitrary cuts, K-way labels, and reject margins.
  - 10,000-world exhaustive state chart covering `STAGE_CONFIG` escalation + `ProofCertificate` conflicts.
  - `test_symbolic_escalation_never_mutates_model_state` (asserts `digest(model_state)` before/after symbolic extraction is identical).
  - `test_clause_graph_transitive_closure` (definitions, forward/backward cross-refs, precedence clauses).

#### Fail-Before / Pass-After Proofs
- **Fail-Before:**
  ```bash
  pytest -q pipeline/tests/test_stage_adaptive_kernel.py          # Fails: STAGE_CONFIG / ClauseGraph / decision_radius_for absent
  ```
- **Pass-After:**
  ```bash
  ./scripts/test-all.sh --tier unit
  python -m pipeline.improve.mutate --strict
  python -m pipeline.improve.replay --predictions <base-val-preds.jsonl> --noise-trials 50 --output phase2-replay.json
  ```

#### Forbidden Shortcuts (Anti-Cheating Guardrails)
1. **NEVER** pass `ClauseGraph` or `ProofCertificate` into `model_state()` or `state`.
2. **NEVER** let `ProofCertificate` directly emit `status="present"` or `status="absent"` without a model answer (`assert_sound` must still require `key in asked`).
3. **NEVER** lower `CUTS["defect"]` or `STAGE_CONFIG["defects"]["cut"]` below `0.50`.
4. **NEVER** issue `max_samples - 1` sequential HTTP calls; duplicate keys `k#1..k#(m-1)` MUST be sent in a single `self.ask(state, batch)` call.
5. **NEVER** add hardcoded rule IDs inside `symbolic_verifiers.py` or `defects.py`.

#### Budget & Promotion Gate
- **$0 Offline Exit Criteria:** Unit + 24/24 mutation tests green; `replay.py` 50-trial noise-aware CI shows `predicted_exact >= baseline` and `flips_est < 0.025` at `predicted_usd <= 0.27`.
- **Live Verification Cap (`--budget-usd 0.40`):**
  ```bash
  doppler --no-check-version run -p quantify -c dev --only-secrets TYPESAFE_API_KEY -- \
    python -m pipeline.improve.stability --mode live --budget-usd 0.40 --passes-cand 3 --passes-base 2 --output phase2-stability.json
  ```
  - **Pass Bar:** Stratified pairwise flip rate `< 2.0%` (stretch `< 1.0%`), Δ exact CI lower bound `>= -0.01`, `0` holdout-access files.

---

### Phase 3 — Generalizable, Schema-Driven Error-Cluster Architecture

**Objective:** Attack all 4 dominant error clusters (`defect_noul`: 25 FNs, `reason`: 21 FNs, `sibling_fp`: 24 FPs, `grounding + dedupe`: 17 FNs) using **100% general, rule-schema-driven mechanisms**—zero hardcoded rule IDs. Drive `val 300` exact-case accuracy from `0.5900` → `≥ 0.75`.

#### Exact Files to Create / Modify / Delete
- **MODIFY** `pipeline/defects.py`:
  1. **Basis-Driven Prompt Compilation (Attacks `defect_noul` 25 FNs + `gate` 23 FNs without rule IDs):**
     - Add `compile_defect_prompt(rule: dict, part: dict) -> str` switching strictly on `rule["basis"]`:
       - `"brief"`: instructs the model to compare the brief's quantitative/qualitative guardrail against the operative effect of `part["id"]` read with all exceptions/definitions; distinguishes explicit breach from benign silence.
       - `"drafting"`: instructs the model to identify whether two operative provisions reach the same trigger/obligation with conflicting results AND check whether an express precedence/carve-out resolves priority.
       - `"legal"`: instructs the model to test the statutory/common-law prerequisite in `authorities` against the literal wording of `part["id"]` and related clauses.
     - Injects ONLY `rule["question"]`, `rule["applicability"]`, `rule["context_requirements"]`—zero rule-ID lookup tables.
  2. **Anti-Double-Penalty Reason Verification (Attacks `reason` 21 FNs):**
     - Rewrite `_reason` question to test **consistency & mechanism match** ("Does the operative text support `rule['reason']` as the mechanism for this defect, or does the text contradict/fail to establish it?") rather than re-litigating applicability from scratch.
     - Tune `CUTS["reason"]` ONLY via `$0` `replay.py` on `dev-fast` (with `STAGE_CONFIG["evidence_and_reason"]["cut"]` synchronized to `CUTS["reason"]` so INV-5 stays exact).
  3. **Schema-Derived Contrastive Sibling Disambiguation & Cross-Clause Consolidation (Attacks 24 Sibling FPs):**
     - In `select_rules`, format each candidate option `r` with its full schema contrast: `f"{r['title']} ({r['basis']}): applies when {r['applicability']}; defect mechanism: {r['reason']}"`.
     - Add **Document-Level Same-Family Consolidation** (`consolidate_doc_siblings`): when two distinct rules `R1, R2` sharing a family are `present` on different clauses `c1 != c2`, AND `R1`'s primary or support evidence references `c2` (or vice versa), pose one comparative choice `[R1, R2, SEVERAL]` using the same schema-derived contrast.
  4. **Information-Theoretic Multi-Clause Grounding (`accepted_location`) & Strength-Aware Dedupe (Attacks 17 FNs):**
     - Replace flat `CUTS["location"]` with:
       ```python
       def accepted_location(answer: dict, labels: set[str], *, excess: float = 0.25, floor: float = 0.35, ungrounded_margin: float = 0.15) -> str | None:
           label, p = selected(answer, labels)
           if label == "ungrounded":
               return None
           k = len(labels)
           # K-way uniform baseline is 1/K; require excess mass above uniform (capped at 0.50 for small K)
           effective_cut = min(0.50, max(floor, (1.0 / k) + excess))
           p_ungrounded = probability(answer["probabilities"]["ungrounded"])
           return label if p >= effective_cut and (p - p_ungrounded) >= ungrounded_margin else None
       ```
     - Pass exact `radius_fn = lambda a: decision_radius_for(a, cut=effective_cut, reject_label="ungrounded", reject_margin=ungrounded_margin)` to `ask_voted` (INV-5 exact!).
     - In `DefectDetector.dedupe(findings, raw, located, strength)`: when `A -> B` and `B -> B` for the same rule `R`, drop `A` ONLY if `strength[(R, B)] >= strength[(R, A)]` (preventing a weaker secondary clause from absorbing a stronger primary finding).
- **CREATE** `pipeline/tests/test_generalizable_error_clusters.py`:
  - Tests Basis-Driven Prompt Compilation on synthetic **unseen** rules (`SYNTH_BRIEF_1`, `SYNTH_DRAFTING_1`, `SYNTH_LEGAL_1`).
  - Tests `accepted_location` + `decision_radius_for` soundness for `K ∈ {3, 4, 6, 10, 25, 50}`.
  - Tests `consolidate_doc_siblings` and strength-aware `dedupe` (including cycle preservation and stronger-holder retention).

#### Fail-Before / Pass-After Proofs
- **Fail-Before:**
  ```bash
  pytest -q pipeline/tests/test_generalizable_error_clusters.py   # Fails: functions/behaviors absent
  ```
- **Pass-After:**
  ```bash
  ./scripts/test-all.sh --tier unit                               # Includes test_no_rule_id_overfitting.py
  python -m pipeline.improve.mutate --strict                      # >= 24/24 CAUGHT
  python -m pipeline.improve.replay --predictions <devfast-preds.jsonl> --noise-trials 50
  ```

#### Forbidden Shortcuts (Anti-Cheating Guardrails)
1. **NEVER** add any benchmark rule ID string (`COC_REORG`, `INDEMNITY_CONTROL_CONFLICT`, `LIAB_CAP_MISMATCH`, `RESTRICTION_EXCEPTION_CONFLICT`, etc.) anywhere in `pipeline/defects.py` or `pipeline/symbolic_verifiers.py` (enforced by `INV-9`).
2. **NEVER** tune parameters directly on `val 300`; all sweeps run on `dev-fast 150` first, and hypotheses are evaluated one at a time.
3. **NEVER** lower `CUTS["defect"]` below `0.50` (INV-2).
4. **NEVER** modify `benchmarks/contracts/` or existing test files (strict `gate.py --profile narrow` Rule 14).

#### Budget & Promotion Gate
- **$0 Offline Exit Criteria:** `replay.py` on `dev-fast` shows net positive Δ exact with 95% noise CI lower bound `> 0`; `test_no_rule_id_overfitting.py` passes; `mutate.py --strict` passes.
- **Live Verification Caps:**
  - `dev-fast` A/B screening (up to 5 isolated hypotheses): `--budget-usd 0.30 --max-calls 1200` each (`≤ $1.50` total).
  - Full `val 300` confirmation: `--budget-usd 0.50 --max-calls 2000`.
  - Exact Gate Command (using freshly materialized baseline predictions from `BASE_P1` or archived Phase 2B baseline):
    ```bash
    python -m pipeline.eval.gate judge \
      --baseline-commit <BASE_P1> --candidate-commit HEAD --profile narrow \
      --baseline-predictions .cache/baseline-val/predictions.jsonl \
      --candidate-predictions .cache/improve-val/latest/predictions.jsonl \
      --dev-predictions .cache/improve-devfast/latest/predictions.jsonl \
      --external gate-external.json --cache .cache/improve-val \
      --holdout-access-rows 0 --output gate-phase3.json
    ```
  - **Pass Bar:** **14/14 Gate Rules PASS**, `exact_case_accuracy >= 0.72` (target `≥ 0.75`), `clean_false_alarms <= 1`, `context_overreach <= 3`, `legal_source_recall >= 0.90`.

---

### Phase 4 — Graph-Closed Hierarchical Routing & Backend Modernization

**Objective:** Cut Stage-1 question volume (`80%` of total calls) and drive `val 300` cost from `$0.25` → `≤ $0.12` (stretch `≤ $0.07`) with **0 lost TPs** and **0/5 prompt-injection hijacks**, while removing the delisted `kev-4b` dead path.

#### Exact Files to Create / Modify / Delete
- **MODIFY** `pipeline/defects.py`:
  - **Stage-0.5 Clause-Graph Scope Screener (`route_rules`):**
    - For short contracts (`len(parts) < 6`), keep direct Stage-0 routing (zero overhead).
    - For long contracts (`len(parts) >= 6`), compute `graph = symbolic_verifiers.build_clause_graph(parts)`.
    - For each non-`drafting` rule whose families are all in `FAMILY_PATTERNS`:
      - Find `seed_ids = {p["id"] for p in parts if any(FAMILY_PATTERNS[f].search(p["text"]) for f in rule["families"])}`.
      - Compute `scoped_ids = graph.closure(seed_ids)` (automatically includes every definition clause, precedence clause, and transitively cross-referenced clause!).
      - If `seed_ids` is empty and the document-level brief/facts mention the family, route all `parts` (fail-open for omission rules like `missing_protection`).
      - Otherwise, any `(rule, part)` with `part["id"] not in scoped_ids` emits `status="insufficient_context"` (`reason="Clause outside rule's graph-closed subject-matter scope; not assessed."`)—NEVER `absent` (INV-3).
- **MODIFY** `pipeline/models/systemone.py` & `pipeline/eval/budget.py`:
  - Mark `kev` (`jaredpalmer/kev-4b`) as deprecated/delisted with an explicit `BackendUnavailable("jaredpalmer/kev-4b is delisted on OpenRouter (HTTP 404); use 'jev' or 'kev-local'")` instead of an opaque 404.
  - Add optional `CascadeTransport(fast_transport, strong_transport, escalate_radius: float = 0.20)` that routes high-certainty negatives through `fast_transport` and escalates borderline/positive answers to `strong_transport`, with both transports wrapped in `BudgetTransport` so every token is accounted for.
- **CREATE** `pipeline/tests/test_hierarchical_routing.py`:
  - Offline verification across all 300 `val` documents + all 42 stress fixtures (`lc_*`, `md_*`, `ce_*`) proving **0 gold-present `(rule, clause)` pairs are ever skipped** by Stage-0.5 routing.
  - Cross-reference preservation test: a cap buried in Clause 18 referenced by Clause 2 MUST stay in `scoped_ids`.
  - Delisted `kev` fast-fail test + `CascadeTransport` budget-accounting test.

#### Fail-Before / Pass-After Proofs
- **Fail-Before:**
  ```bash
  pytest -q pipeline/tests/test_hierarchical_routing.py           # Fails: Stage-0.5 routing & kev deprecation absent
  ```
- **Pass-After:**
  ```bash
  ./scripts/test-all.sh --tier unit
  ./scripts/test-all.sh --tier offline
  python -m pipeline.improve.mutate --strict
  ```

#### Forbidden Shortcuts (Anti-Cheating Guardrails)
1. **NEVER** emit `status="absent"` for any Stage-0 or Stage-0.5 skipped pair (INV-3).
2. **NEVER** drop definition clauses, precedence clauses, or cross-referenced clauses in Stage-0.5.
3. **NEVER** drop `missing_protection` omission rules when the brief requires a protection absent from the contract text.
4. **NEVER** bypass `BudgetTransport` inside `CascadeTransport`.

#### Budget & Promotion Gate
- **$0 Offline Exit Criteria:** `test_hierarchical_routing.py` proves `0` skipped gold TPs on `val 300` + stress fixtures; `replay.py` shows `predicted_usd <= 0.12` and `0` accuracy drop vs Phase 3.
- **Live Verification Caps:**
  - Full `val 300`: `--budget-usd 0.40 --max-calls 1500`
  - Prompt injection (`pi_*`): `--budget-usd 0.10` (`python -m pipeline.eval.stress --mode live --filter pi_ --budget-usd 0.10`)
  - **Pass Bar:** `14/14` Gate Rules PASS, `0/5` injection hijacks, `val 300` cost `<= $0.12`, long-contract latency reduced `>= 2x`.

---

### Phase 5 — Causal Provenance Graph Integration, Evidence Grading & Dual Workbench Flywheel

**Objective:** Re-anchor Quantify to its core mission as a **self-verifying legal intelligence engine and causal provenance graph**. Connect verified defect findings to `pgvector` clause-to-dispute provenance with strict **Evidence Grades (`A/B/C/D`)**, and close both Workbench feedback loops without contaminating frozen benchmark splits.

#### Exact Files to Create / Modify / Delete
- **CREATE** `pipeline/db/migrations/0012_defect_feedback.sql`:
  - Creates `defect_feedback` table (`id bigserial PK`, `run_id text`, `clause_instance_id bigint REFERENCES clause_instance(id)`, `rule_id text NOT NULL`, `verdict_before text NOT NULL`, `verdict_after text NOT NULL CHECK (verdict_after IN ('accepted','false_positive','missed_defect','wrong_span'))`, `reviewer text NOT NULL`, `notes text`, `created_at timestamptz DEFAULT now()`).
- **CREATE** `pipeline/link/provenance_bridge.py`:
  - Pydantic models:
    - `class DisputePrecedent(BaseModel)`: `dispute_id: int`, `forum: str`, `docket: str`, `role: str`, `judge_type: str`, `outcome_mode: str | None`, `severity_band: int | None`, `evidence_excerpt: str`
    - `class ProvenanceAttachment(BaseModel)`: `evidence_grade: Literal["A","B","C","D"]`, `grade_rationale: str`, `pattern_id: int | None`, `similarity: float | None`, `verified_disputes: int`, `precedents: list[DisputePrecedent]`, `synthetic: bool`
  - Class `ProvenanceEnricher(repo)`:
    - `enrich_findings(text: str, findings: list[dict]) -> list[dict]`: runs **strictly post-`DefectDetector.analyze()`** (never touches `model_state()` or `score.py` fields!). For each `status == "present"` finding, embeds/matches the grounded clause span against `clause_pattern` in Postgres (`pgvector`), fetches approved `attribution` → `dispute` → `outcome` + `dispute_severity` rows, and assigns:
      - **Grade `A`**: ≥ 1 `judge_type='court'` AND `status='approved'` attribution linked to the matched pattern.
      - **Grade `B`**: ≥ 1 `judge_type='lawyer'` AND `status='approved'` attribution.
      - **Grade `C`**: `judge_type='model'` grounded attribution (`similarity >= MIN_SIM`), unapproved by human.
      - **Grade `D`**: No matched pattern, `MemoryRepo` fallback, or synthetic corpus (`synthetic=True`, fail-closed).
- **MODIFY** `api/review_orchestrator.py` & `api/main.py`:
  - Call `ProvenanceEnricher(repo).enrich_findings(...)` in the `/review` pipeline after defect detection succeeds, surfacing `provenance` on every `present` finding while preserving graceful degradation if Postgres is unavailable (falls back to Grade `D` with explicit `synthetic=True` / `reason="provenance_unavailable"`).
  - Add `POST /api/defect-feedback` endpoint writing validated human overrides to `defect_feedback`.
- **CREATE** `pipeline/improve/export_regressions.py`:
  - Exports `defect_feedback` rows (`false_positive`, `missed_defect`, `wrong_span`) into `docs/evidence/production-regressions/feedback-regressions.jsonl` (strictly separate from frozen `dev-fast` Gate Rule 7 `regressions.jsonl`, with schema validation).
  - CLI: `python -m pipeline.improve.export_regressions --output docs/evidence/production-regressions/feedback-regressions.jsonl`
- **CREATE** `pipeline/tests/test_provenance_bridge.py`:
  - Tests `A/B/C/D` grade assignment against real Postgres (`@pytest.mark.postgres`), fail-closed Grade `D` on synthetic/unverified data (INV-10), and `export_regressions.py` round-trip.

#### Fail-Before / Pass-After Proofs
- **Fail-Before:**
  ```bash
  pytest -q pipeline/tests/test_provenance_bridge.py              # Fails: provenance_bridge & 0012 migration absent
  ```
- **Pass-After:**
  ```bash
  ./scripts/test-all.sh --tier unit
  ./scripts/test-postgres.sh                                      # Runs 0012 migration + provenance bridge + Rules 11 & 13
  ./scripts/test-all.sh --tier frontend
  ./scripts/test-all.sh --tier e2e
  python -m pipeline.improve.mutate --strict
  ```

#### Forbidden Shortcuts (Anti-Cheating Guardrails)
1. **NEVER** emit Grade `A` or `B` from `MemoryRepo` or unapproved `status='proposed'` rows (INV-10).
2. **NEVER** feed `provenance` back into `model_state()` during `DefectDetector.analyze()` (INV-1).
3. **NEVER** mix customer/production `defect_feedback` IDs into `docs/evidence/recursive-improvement/regressions.jsonl` (which is strictly scoped to frozen `dev-fast` for Gate Rule 7).
4. **NEVER** skip Frontend (Tier 3) or Playwright E2E (Tier 4) verification after editing `api/main.py` or `api/review_orchestrator.py`.

#### Budget & Promotion Gate
- **$0 Offline Exit Criteria:** All 5 CI tiers (unit, postgres + Rules 11 & 13, frontend, e2e, offline) + `mutate.py --strict` pass with **0 skips**.
- **Final Confirming Live Run (`--budget-usd 0.80` total: final `val 300` + 3-pass stability):**
  - **Pass Bar:** **14/14 Gate Rules PASS**, `exact_case_accuracy >= 0.75` (stretch `≥ 0.85`), pairwise flip rate `< 1.5%`, cost `≤ $0.12/val`, `0` holdout-access files (`find .cache -name holdout-access.jsonl` empty).

---

## 4. Handoff Prompt Template

```markdown
# QUANTIFY EXECUTION CONTRACT — PHASE [N]

You are implementing **Phase [N]** of the Quantify Master Architectural & Execution Spec on `mkant18/quantify` (post-`0cc899c`).

## Mandatory Pre-Flight Rules
1. **Read Before Writing:** Inspect all files listed in Phase [N] before editing a single line.
2. **Fail-Before First:** Run the Phase [N] Fail-Before command(s) and record the exact failure output before writing implementation code.
3. **Zero Silent Drift (Hard Invariants):**
   - `model_state()` SHA-256 parity MUST NOT change (INV-1).
   - `THRESHOLD == 0.5` and `CUTS["defect"] == 0.5` MUST NOT change (INV-2).
   - Router skips emit ONLY `insufficient_context` (or `unsupported` for jurisdiction)—NEVER `absent` (INV-3).
   - ZERO hardcoded benchmark rule IDs in `pipeline/defects.py` or `pipeline/symbolic_verifiers.py` (INV-9).
   - NEVER touch `benchmarks/contracts/`, `docs/research/litigation-2026-12-03/`, or open the holdout split (INV-7).
   - NEVER add `@pytest.mark.skip`, `xfail`, or weaken any existing assertion.
4. **Zero-Dollar First:** Complete and verify ALL `$0` offline Pass-After proofs (`./scripts/test-all.sh --tier unit`, `python -m pipeline.improve.mutate --strict`, `./scripts/test-postgres.sh`, and `replay.py`) BEFORE requesting user approval for any paid live run.
5. **No Unapproved Live Spend:** Do NOT dispatch any live paid API call without explicit user approval and the exact `--budget-usd` cap specified in Phase [N].

## Required Completion Report
End your turn with:
- Exact git diff file list (confirming compliance with Phase [N] scope)
- Fail-Before vs. Pass-After command outputs (0 failures, 0 skips)
- Mutation test score (`X/X CAUGHT, 0 MISSED`)
- Holdout check output (`find .cache -name holdout-access.jsonl` -> empty)
- Explicit go/no-go recommendation for the Phase [N] live budget gate (if applicable)
```
