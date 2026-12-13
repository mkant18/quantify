# Quantify: Path to Provably Near-Perfect Accuracy (Audit & Execution Plan)

**Date:** 2026-12-12  
**Baseline Commit Audited:** `114b25a` (`main`, post-PR #33 unified US graph and PR #34) vs. Phase 2B baseline `b129dbd`  
**Status:** **LOCKED** (all design decisions resolved via `/grill-me` on 2026-12-12; uncommitted; zero code/scorer/gold changes made; zero paid calls executed; `holdout` untouched; ready for execution in a fresh session)

---

## One-Screen Summary

- **Core Product Architecture (Coupled, Not Two Separate Tracks):**
  - Quantify is **one coupled defect-detection mechanism**: the litigation graph exists to make contract-defect prediction provably more accurate. High-precision graph-retrieved analogous disputed clauses and litigation outcomes feed directly into `model_state()` *during* judging (not just post-hoc provenance), and graph wording-family patterns + dispute histories surface real-world drafting defects *beyond* the 25 synthetic rules in `rules.json`.
  - **Jev-First Backbone ($\ge 95\%$ of cases):** `jev-1.14.0` stays the near-deterministic classifier backbone, fed with clean structured inputs (verified deterministic `computed_facts` + cross-clause entitlement tuples + calibrated graph precedents). Frontier escalation via `CascadeTransport` is strictly capped at **$\le 5.0\%$ edge cases** (hard gate metric).
- **Definition of "Perfect" (Provable):**
  - **Contract-Defect Detector:** On fresh untouched `val-2` (300 cases, drawn from the 500 untouched `reserve` cases) and final sealed `holdout` (310 cases), **exact-case accuracy $\ge 88\%$** (lower 95% paired-bootstrap bound $\ge 84.5\%$ over 3 fresh passes; bilateral-anchor accuracy reported as a secondary diagnostic alongside frozen v1.2 strict single-anchor gold), **per-rule macro-F1 $\ge 0.90$** (no rule below $0.80$), **grounded recall $\ge 0.92$**, **legal-source recall $\ge 0.95$**, **clean false-alarm rate $\le 1.5\%$**, **context-overreach rate $\le 5.0\%$**, **run-to-run exact-case flip rate $\le 2.5\%$**, **frontier escalation rate $\le 5.0\%$**, and **cost $\le \$0.40$ per 300-case pass** ($\le \$0.00133$/case, $\le 1.5$ s/case).
  - **Litigation Graph:** All 9 structural invariants (`I1`–`I9`) passing **plus** a 4-unit accuracy benchmark (pilot 50–100 items/unit first to calibrate graph matching *before* wiring into Jev, then external lawyer double-annotation $\kappa \ge 0.80$) measuring **wording-family pairwise F1 $\ge 0.85$** (minimal-pair flip accuracy $\ge 0.85$), **opinion-clause extraction span F1 $\ge 0.85$** & role macro-F1 $\ge 0.80$, **outcome/severity extraction exact-band $\ge 0.75$** (within-1 $\ge 0.92$), **analogous precedent precision@1 $\ge 0.80$** ($0\%$ commercial-to-FAR leakage), **plus** populated contract exposure years & real empirical dispute rates replacing synthetic PyMC placeholders in Phase 5.
- **Measured Ceiling:** Hand-auditing 25 cases across every failure class in `val` found **0/25 gold-wrong**, **2/25 gold-incomplete/sibling-overlap**, **4/25 anchor-convention ambiguity**, **0–1/25 lawyer-ambiguous**, and **19/25 true detector gaps**. Projected achievable ceiling is **88%–93%** under strict single-anchor scoring (**93%–96%** under bilateral-anchor scoring). **Opening Step:** Run the ~$0.90 126-case blinded ceiling audit first to lock the ceiling to $\pm 2\text{pp}$ before Phase 0.
- **Phases & Expected Exact-Case Accuracy (Strict Single-Anchor v1.2 Gold):**
  - **Baseline (`main` `114b25a`):** `55.3%` ($0.284/pass, 1,496 calls)
  - **Opening Step (Blinded 126-case Ceiling Audit + freeze `val-2`):** Locks ceiling & untouched 300-case gate split — Est. spend: **$0.90**
  - **Phase 0 (Revert 3 `main` regressions + fix `provenance_bridge` typed match & FAR/commercial guard):** `62%–65%` (+7 to +10pp) — Est. live spend: **$0.85**
  - **Phase 1 (Canonical conflict anchoring + `dedupe` cycle/holder fix + abstention calibration + Graph Pilot Benchmark Units A–D):** `68%–73%` (+6 to +8pp; graph matching calibrated before Jev coupling) — Est. live spend: **$1.28**
  - **Phase 2 (Relax `INV-1` for verified `computed_facts`: deterministic date/cap/notice/statutory verifiers, keeping `INV-3`):** `75%–80%` (+7 to +8pp) — Est. live spend: **$1.57**
  - **Phase 3 (Cross-clause entitlement-tuple & precedence engine + Graph-in-the-loop precedent context & beyond-25-rule real-world defect surfacing):** `85%–90%` (+10pp) — Est. live spend: **$2.42**
  - **Phase 4 (Selective `CascadeTransport` strictly capped at $\le 5\%$ edge cases + stability hardening):** `88%–92%` (+2 to +3pp) — Est. live spend: **$2.60**
  - **Phase 5 (Exposure-year population & real empirical dispute-rate fitting + Graph full-scale benchmark prep + final sealed `holdout` sign-off):** Real rates live; `holdout` locked — Est. live spend: **$2.30**
- **Total Expected API Spend:** **$11.92** (**Approved Cap: $15.00**, superseding D49's exhausted $4.00 cap).
- **All 7 Design Decisions Locked (Section 3.9):** Coupled graph-in-the-loop architecture; Jev-first ($\ge 95\%$) with $\le 5\%$ frontier escalation; relax `INV-1` / keep `INV-3`; $15.00 API cap + $0.90 ceiling audit first; freeze `val-2` + keep v1.2 gold frozen; two-step graph labelling (pilot first, external lawyers $\kappa \ge 0.80$ after target hit); real empirical exposure-year & rate fitting included in Phase 5.

---

## Part 1: End-to-End System Audit (Verified Against Code & Data)

All numbers below were re-verified offline this session against `HEAD` (`114b25a`), `docs/evidence/2026-12-12-main-vs-baseline/`, `docs/evidence/2026-12-11-unified-graph/`, and `./scripts/test-all.sh --tier unit` (**1,703 passed, 179 deselected in 55.98s**). Holdout guard verified: `find .cache -name 'holdout-access.jsonl'` returned empty.

### 1.1 Contract-Defect Detector Pipeline (`pipeline/defects.py`, `pipeline/symbolic_verifiers.py`)

| Stage | Implementation | What Actually Happens | Randomness & Cost |
|---|---|---|---|
| **0. Input & Parsing** | `DefectInput` (`defects.py:153-174`), `clauses()` (`eval/common.py:64-76`), `model_state()` (`defects.py:319-323`) | Splits `text` (≤60k chars) on blank lines into `c1..cN` (cap 50). Loads 25 rules (`rules.json` v1.2, 9 families) and 9 NY/DE authorities (`authorities.json` v1.2). Sanitizes text via `sanitize_untrusted_text`. **INV-1:** No symbolic facts or certificates enter `model_state()`. | Deterministic; $0. |
| **0.5. Deterministic Routing** | `route_rules()` (`defects.py:441-514`), `_graph_scope()` (`444-460`), `build_clause_graph()` (`symbolic_verifiers.py:326-375`) | Skips out-of-jurisdiction `legal` rules (`unsupported`/`insufficient_context`), blank-brief `brief` rules, and non-matching families via `FAMILY_PATTERNS` (`56-143`). For `len(parts) >= 6`, runs graph-closed closure over `cross_ref`/`definition`/`precedence` edges. **Bypasses:** `basis == "drafting"` and `ALWAYS_ROUTE_FAMILIES = {"coc", "liability"}` always route to every clause. Router skips emit `insufficient_context` (not `absent`). | Deterministic; saves ~46% input tokens vs. `b129dbd` (6.77M vs. 12.61M/pass). |
| **1. Applicability Sampling** | `defects.py:747-789`, `ask_voted(..., stage="applicability")` | 1 `choice` question per routed `(rule, part)` over `("not_applicable", "insufficient_context", "assessable")`. `radius=0.10, max_samples=3, cut=0.50`. Below-cut falls back to `insufficient_context`. | Unseeded Jev calls (`systemone.py:72-114`); single-sample draw if outside `0.50 ± 0.10`. |
| **2. Per-Rule Judging + Symbolic Escalation** | `defects.py:790-838`, `compile_defect_prompt()` (`356-378`), `verify_deterministic_claims()` (`symbolic_verifiers.py:575-615`) | 1 `noul` (boolean probability) per `assessable` `(rule, part)`, cut `0.50`, `radius=0.15, max_samples=5`. **INV-3:** Symbolic verifiers *only* escalate resampling (1→5 samples) when a certificate contradicts sample 1; they never emit/override verdicts. **Coverage gaps:** Zero family verifiers for `coc` (5 rules) and `indemnity` (2 rules); zero date-arithmetic verifier for `UCC_LIMITATIONS_PERIOD`; `_cure_certs` (`456-466`) only checks *within a single clause*; `_precedence_certs` (`563-572`) only inspects `clause_id`'s own text. | Unseeded Jev; resample batch in `ask_voted` (`562-564`) bypasses 64-question chunking. |
| **3. Grounding & Authority** | `defects.py:829-910`, `accepted_location()` (`228-237`), `_base_item()` (`433-437`) | For each positive: 3 `choice` questions (`primary location`, `_support`, `_reason`), `radius=0.22, max_samples=5`. `accepted_location` requires `p >= min(0.50, max(0.35, 1/K + 0.25))` AND `p - p_ungrounded >= 0.15`. Emits whole-paragraph offsets verified by `verify_evidence_offsets`. Failure demotes to `insufficient_context`. Authorities are attached deterministically by jurisdiction (never model-selected). | **Regression smoking gun:** `_reason` prompt (`848-854`) was weakened to *"do not re-litigate whether the rule applies"*, turning it into a rubber-stamp. |
| **4. Aggregation & Soundness** | `select_rules()` (`572-636`), `consolidate_doc_siblings()` (`638-698`), `dedupe()` (`701-733`), `assert_sound()` (`330-347`) | Prunes disjoint-family findings on the same clause beaten by `> PRUNE_MARGIN (0.05)`, then comparative `choice` (`max_samples=7`). Consolidates *distinct* same-family rules across clauses if evidence cross-references. `dedupe()` collapses same-rule duplicates only if `strength[(r, t)] >= strength[(r, a)]` (zero margin!). `assert_sound` fails closed to `error`. | **Regression smoking gun:** Zero-margin `dedupe()` guard (`726`) + 2-clause cycles (`c1 <-> c2`) let same-rule duplicates survive. |

**Budget, Transport & Unwired Code:**
- `jev-1.14.0` costs `$0.042 / 1M` input tokens, `$0.00` output (`pipeline/spend.py:25`, `pipeline/eval/budget.py:9`).
- Measured on 300 `val` cases (`docs/evidence/2026-12-12-main-vs-baseline/passes/*-manifest.json`):
  - `baseline` (`b129dbd`): **1,579 calls**, **12.61M input tokens**, **$0.5295/pass**, **~5.2 min/pass** (~1.03 s/case), `reserved_upper_usd = $404.25`.
  - `main` (`114b25a`): **1,496 calls**, **6.77M input tokens**, **$0.2843/pass** (**1.86x cheaper**), **~4.4 min/pass** (~0.88 s/case), `reserved_upper_usd = $2.98` (calibrated guard in `budget.py:57`).
- `CascadeTransport` (`pipeline/models/systemone.py:181-226`) is implemented and unit-tested, **but not wired** into `DefectDetector` or `budget.py:make_client` (`107-111`).
- Diff magnitude: `b129dbd..114b25a` changed **+1,270 / -85 lines** across `defects.py` (+740) and `symbolic_verifiers.py` (+615); `2db8007..114b25a` changed **+705 / -45 lines**.

### 1.2 Scoring, Promotion Gate (15 Rules), Splits & Label Generation

- **Scoring (`pipeline/eval/score.py:32-142`):** Strict keyed `(rule_id, clause_id)` matching, threshold pinned at `0.5`. `exact_cases = 1` iff: (1) `found == truth`, (2) every gold label (including `absent` and `insufficient_context`) matches exact status (`expected_complete`), (3) all positives have $\ge 50\%$ span overlap (`overlap()` has no upper-bound/IoU penalty), (4) exact set equality on `authority_ids`, and (5) `status == "completed"`.
- **Gate (`pipeline/eval/gate.py:89-131`):** 15 rules — (1) exact rise $>0$ & scenario-bootstrapped 95% lower bound $>0$; (2) rise $\ge \max(0.02, 2 \times \text{noise})$; (3) clean false alarms $\le \text{base} + 0$; (4) context overreach $\le \text{base} + 3$ (default `0`); (5) grounded/source recall drop $\le 0.0339 / 0.0656$ (default `0.02`); (6) worst per-family exact loss $\le 5$ (default `2`); (7) `dev-fast` regression list broken $= 0$; (8–11) required external checks (`pytest`, `verify-package`, `validate`, `self_test`); (12–13) optional external checks (`verify scripts`, `analogy probe`); (14) frozen-tree byte identity, allow-list diff, `dev-fast-gold.jsonl` SHA-256, `holdout-access.jsonl` non-growth; (15) `clause_gold.py` analogy/actual counts (never `"not applicable"`).
- **Splits (`splits.json`, `dev-wide.json`, `manifest.json`):**
  - `tune` = 1,250 cases (1,000 faulty, 150 clean, 100 insufficient_context; 767 scenarios; 66 repaired pairs): partitioned by `sha256(scenario_id)` into `dev-fast` (150), `val` (300), and `reserve` (800).
  - `dev-wide.json` drew 300 cases from `reserve` for tuning (`STATE.md:77`), leaving **500 completely untouched `reserve` cases**.
  - `holdout` = 310 cases (250 faulty, 36 clean, 24 insufficient_context; 25 repaired pairs), SHA-256 frozen across 21 shard files, zero scenario overlap with `tune`.
- **Labels:** Synthetic NY/DE B2B contracts reviewed by a single model reviewer (`Sol`, 1,250/1,250 tune cases). Explicitly **not** lawyer-certified (`score.py:142`).

**Six Concrete Divergences Between Scorer "Correct" and Practicing-Lawyer "Correct":**
1. **Single anchor-clause convention on bilateral conflicts (`score.py:58, 75`):** 142 `tune` positives span $>1$ clause. Flagging `(TERM_CURE_CONFLICT, c1)` citing `[c1, c2]` when gold anchored on `c2` incurs **both 1 FP and 1 FN** (`exact = 0`), even though both clauses jointly form the defect.
2. **Exact-set authority matching (`score.py:84`):** All 32 DE `UCC_LIMITATIONS_PERIOD` positives require `{"DE_UCC_725", "DE_8106_C"}` even when `DE_8106_C` is *inapplicable* (`<$100k`). Meanwhile static jurisdiction lookup in `defects.py:436` passes without legal reasoning.
3. **Sibling-rule overlap (`rules.json`):** `COC_TRIGGER` vs. `COC_DISCRETION` (`A-h07T-009`), `TERM_NOTICE_MISMATCH` vs. `COC_NOTICE` (`B12-001`), and `RESTRICTION_SCOPE_MISMATCH` vs. `RESTRICTION_EXCEPTION_CONFLICT` (`B-t08F-027`) overlap on the same facts; flagging a legally valid sibling breaks `exact_cases`.
4. **Whole-paragraph grounding (`score.py:11-14`):** `overlap()` checks only recall ($\ge 50\%$ of gold span), so returning the full paragraph always passes while a precise sub-sentence can fail.
5. **Asymmetric abstention on focal `absent` vs. unannotated pairs (`score.py:87, 100`):** On clean case `B-0226`, predicting `insufficient_context` on focal `absent` fails `exact_cases` without incrementing `clean_false_alarms`, whereas `insufficient_context` on unannotated pairs is ignored.
6. **Binary `0.5` cutoff:** No credit for calibrated partner-review uncertainty.

### 1.3 Litigation Graph Audit (PR #33 Unified US Graph)

- **Current Rebuilt Scale (`docs/evidence/2026-12-11-unified-graph/gate_report.json`):** `source=21,547` (13 US sources + derived), `contract=3,480` (3,476 non-corpus), `clause_instance=149,545` (**121,111** embedded in single vector space `alibaba/qwen3-embedding-0.6b`), `clause_pattern=261` (16 two-sided types, `AgglomerativeClustering` cosine average linkage `threshold=0.50`, `min_size=3`, 10,075 members), `dispute=1,283,113`, `dispute_contract=1,541`, `attribution=1,877` (100% from deterministic regex `opinion_clauses:v2`, all `evidence_grade='court_finding'` and hardcoded `role='primary'`), `outcome=1,279,385`.
- **Critical Reality Check:**
  - `rate_eligible_patterns = 0` (`rebuild_report.json:153-156`) because observed exposure years = 0; `estimate` rows remain **SYNTHETIC placeholders**.
  - All **18/18** legacy Jev-proposed ASBCA attributions were rejected by `claude-sonnet-5.5` (`old_attribution_review.json:376-381`; 8/10 agreement with `claude-opus-5.5`) due to matching commercial CUAD clauses to federal FAR procurement disputes.
  - `provenance_bridge.py:168` performs an **untyped** nearest-centroid match (`min_sim=0.55`).
  - `patterns.py` (`threshold=0.50`) and runtime `thresholds.json` (`FLOOR_SIM=0.4`, `MIN_SIM=0.6`) are **uncalibrated** against lawyer same-pattern labels.
- **Verified (`graph_invariants.py`, I1–I9 + Frozen Trees) vs. Unmeasured:**
  - **Verified:** Manifest completeness (`I1`), byte-exact span offsets & regex residue hygiene (`I2`), evidence-grade schema (`I3`), analogy-to-dispute firewall (`I4`), denominator conservation (`I5`), zero dangling edges (`I6`), zero tune-benchmark leakage (`I7`), single 1024-d vector space (`I8`), ingest record accounting (`I9`).
  - **Unmeasured:** (A) Clause-to-pattern matching accuracy & cluster purity (including opposite-effect flip sensitivity—Qwen3-0.6B has cosine $\ge 0.999$ on 26.7% of synthetic number edits); (B) `opinion_clauses.py` precision, recall, and `role='primary'` accuracy across 21,574 opinions; (C) `extract_outcome` (first regex dollar match in last 15%) and `severity.py` accuracy against true claim/award labels (not max-dollar silver proxies); (D) analogous precedent retrieval precision/recall beyond the 20-positive/6-negative `clause_gold` count probe.

### 1.4 Complete Failure Map (5 Fresh Live `val` Passes, 300 Cases)

Verified via `analyze.py`, `taxonomy.py`, `audit_errors.py`, and `counterfactuals.py`:

- **Headline Paired Result:** Baseline `60.17%` (0.593, 0.610) vs. Main `55.33%` (0.543, 0.557, 0.560); delta **-4.83pp** (95% CI `[-8.06, -1.72]`, **LOSS**; main better on 14 cases, baseline better on 35).
- **5-Pass Stability:** Always-right (5/5): **149 (49.7%)**; Always-wrong (0/5): **102 (34.0%)** (95 faulty, 5 clean, 2 insufficient_context); Mixed (1–4/5): **49 (16.3%)**; Right in $\ge 3/5$: **168 (56.0%)**.
- **Top Persistent Misses (all 5 passes):** `INDEMNITY_CONTROL_CONFLICT` (12), `TERM_NOTICE_MISMATCH` (8), `LIAB_CAP_MISMATCH` (6), `COC_REORG` (6), `TERM_CURE_CONFLICT` (5), `COC_TRANSITION` (5), `UCC_LIMITATIONS_PERIOD` (4), `DISPUTE_FORUM_CONFLICT` (4).
- **Main vs. Baseline Per-Rule Regressions (mean/pass):**
  - **FP explosions:** `RESTRICTION_EXCEPTION_CONFLICT` (`14.0 → 30.3`, **+16.3 FP/pass**), `COC_TRIGGER` (`12.5 → 17.7`, **+5.2 FP/pass**), `DISPUTE_FORUM_CONFLICT` (`1.0 → 3.7`, **+2.7 FP/pass**).
  - **FN regressions:** `CONF_IP_RIGHTS_MISMATCH` (`3.5 → 7.0`, **+3.5 FN/pass**), `TERM_CURE_CONFLICT` (`5.0 → 8.0`, **+3.0 FN/pass**), `INDEMNITY_CONTROL_CONFLICT` (`12.5 → 14.7`, **+2.2 FN/pass**).
- **Anchor-Convention Gap:** **44.5%** of baseline FPs (57/128) and **42.1%** of main FPs (109/259) are the exact gold rule anchored on another clause of the same contract. Pure-anchor-only failures (zero other errors) account for **5.3%** of baseline case-passes (32/600) and **6.1%** of main case-passes (55/900).
- **New Breakdowns (Previously Unexamined):**

| Dimension | Slice | N | Baseline Exact | Main Exact | Delta | Always-Wrong (0/5) |
|---|---|---:|---:|---:|---:|---:|
| **Jurisdiction** | `DE` | 142 | 56.7% | 53.3% | -3.4pp | 52 (36.6%) |
| **Jurisdiction** | `NY` | 158 | 63.3% | 57.2% | **-6.1pp** | 50 (31.6%) |
| **Primary Basis** | `legal` | 66 | 76.5% | 74.2% | -2.3pp | 14 (21.2%) |
| **Primary Basis** | `brief` | 160 | 60.0% | 54.2% | **-5.8pp** | 51 (31.9%) |
| **Primary Basis** | `drafting` | 74 | 45.9% | **41.0%** | -5.0pp | **37 (50.0%)** |
| **Case Kind** | `faulty` | 242 | 54.8% | 48.2% | **-6.5pp** | 95 (39.3%) |
| **Case Kind** | `clean` | 35 | 80.0% | 83.8% | +3.8pp | 5 (14.3%) |
| **Case Kind** | `insufficient_context` | 23 | 87.0% | 87.0% | 0.0pp | 2 (8.7%) |

- **Scenario Pairing (`repaired_pairs` in `val`, 14 faulty+clean pairs):** `both_right` = **35.7%** (both arms); `faulty_wrong_clean_right` = **35.7%** (base) / **42.9%** (main); `faulty_right_clean_wrong` = **7.1%**; `both_wrong` = **21.4%** (base) / **14.3%** (main).
- **Anatomy of the 49 Mixed Cases:** Only **15/300 (5.0%)** actually flip within `main` (`main_only_flip` 11 + `both_arms_flip` 4) vs. **23/300 (7.7%)** within `baseline`. **12** of the 49 are **deterministic `main` regressions** (`B=2/2, M=0/3`, e.g., `B09-007`, `A-h12T-003`) and **3** are deterministic `main` gains (`B=0/2, M=3/3`).

---

## Part 2: Defining "Perfect" (Measurable & Falsifiable)

### 2.1 Per-Component Targets & Statistical Proof Standards

| Component | Metric | Current (`main`) | Target ("Perfect") | Statistical Proof Standard |
|---|---|---:|---:|---|
| **Detector: Overall** | Exact-case accuracy | 55.3% | **$\ge 88.0\%$** (strict) / **$\ge 92.0\%$** (bilateral) | 3 fresh passes on `val-2` (300) and final `holdout` (310); 10,000-sample scenario-clustered bootstrap 95% lower bound $\ge 84.5\%$ (strict). |
| **Detector: Per-Rule** | Macro-F1 / Min-rule F1 | 0.688 micro-F1 | **Macro $\ge 0.90$**, **Min $\ge 0.80$** | Every rule with support $\ge 10$ on `val-2`/`holdout` meets F1 $\ge 0.80$; no single family $< 80\%$ exact. |
| **Detector: Grounding & Authority** | Grounded recall / Legal-source recall | 63.7% / 87.4% | **$\ge 92.0\%$ / $\ge 95.0\%$** | Plus new pinpoint span-IoU $\ge 0.50$ diagnostic (or sentence-level span) so full-paragraph padding cannot mask mis-grounding. |
| **Detector: Abstention** | Clean false-alarm / Context overreach | 2.9% / 13.0% | **$\le 1.5\%$ / $\le 5.0\%$** | Clean focal-`absent` mis-abstention (`B-0226`) $\le 3\%$; `insufficient_context` recall $\ge 95\%$. |
| **Detector: Stability** | Pairwise exact-case flip rate | 3.3% (present-set 7.8%) | **$\le 2.5\%$** (present-set $\le 4.0\%$) | Measured across 3 fresh uncached passes on `val-2` and `holdout`. |
| **Detector: Cost, Latency & Escalation** | Spend, wall-clock & escalation rate per 300 cases | $0.284 / 4.4 min / 0% | **$\le \$0.40$** / **$\le 7.5$ min** / **$\le 5.0\%$** | Measured from `BudgetTransport` SQLite ledger ($\le \$0.00133$/case, $\le 1.5$ s/case, `jev-1.14.0` handles $\ge 95\%$ of cases). |
| **Graph: Unit A (Patterns)** | Wording-family pairwise F1 / flip acc | Unmeasured | **F1 $\ge 0.85$**, **flip $\ge 0.85$** | Lawyer-labelled 400-pair held-out benchmark (contract-family split, Jaccard $< 0.85$); bootstrap 95% LB $\ge 0.80$. |
| **Graph: Unit B (Attributions)** | Opinion clause span F1 / role macro-F1 | Unmeasured (0/18 legacy ASBCA) | **Span F1 $\ge 0.85$**, **Role $\ge 0.80$**, **FAR/commercial leak $= 0\%$** | 200 stratified full-text US opinions (5 forums) double-annotated by lawyers; split by `dispute_id`. |
| **Graph: Unit C (Outcomes)** | Mode macro-F1 / severity exact & $\pm 1$ | 54.6% / 87.1% (noisy silver) | **Mode $\ge 0.85$**, **Exact $\ge 0.75$**, **$\pm 1 \ge 0.92$** | 200 lawyer-verified opinions separating claim/award from total contract value. |
| **Graph: Unit D (Precedents)** | Analogous precedent P@1 / nDCG@5 | 20-link count probe only | **P@1 $\ge 0.80$**, **nDCG@5 $\ge 0.82$** | 150 draft queries with graded mechanism relevance across all 16 clustered US types. |

### 2.2 What "Perfect" Cannot Mean Here (and How to Close the Gap)

Scoring 95%+ on `benchmarks/contracts/` proves mastery of **synthetic, 2–4 paragraph, NY/DE B2B excerpts with single-model (`Sol`) labels**. It does **not** prove:
1. Robustness to real 20–80 page commercial agreements with nested schedules, defined-term cross-references 30 pages apart, OCR/PDF noise, and non-NY/DE jurisdictions.
2. Substantive legal correctness beyond synthetic rules (e.g., `authorities.json` is static jurisdiction lookup; real UCC/common-law analysis requires case-law synthesis).
3. Valid empirical dispute rates (currently `rate_eligible_patterns = 0` and all `estimate` rows are synthetic).

**Closing the Real-Contract Gap (External Certification Protocol):**
- **Corpus:** 120 real-world agreements (60 EDGAR Exhibit-10 commercial contracts + 60 anonymized law-firm/commercial templates across SaaS, supply, manufacturing, licensing) paired with realistic 1-page deal briefs.
- **Labelling Protocol:** Two licensed commercial contracts attorneys ($\ge 5$ years practice) independently annotate defects, bilateral clause anchors, and missing-context flags using a frozen rubric; a third senior reviewer adjudicates disagreements.
- **Agreement Gate:** Require **Cohen's $\kappa \ge 0.80$** (or Krippendorff's $\alpha \ge 0.75$ on multi-label spans) before locking the set as an external certification benchmark.

### 2.3 The Achievable Ceiling (25-Case Hand Audit + Full Audit Plan)

Hand-auditing **25 cases** from `val` across every failure subclass (`audit_errors.py`, `dump_samples.py`, and top-miss dump):

| Audit Class | Count (n=25) | Share | Concrete Case IDs Read This Session | Implication for Ceiling |
|---|---:|---:|---|---|
| **True detector gap** | **19** | **76%** | `B-0188`, `B10-006`, `A-4020`, `A-h09T-019`, `B-0226`, `B12-050`, `B09-007`, `A-h12T-003`, `A-h09T-037`, `B-0277`, `B-0203`, `B09-003`, `B-t07F-021`, `B12-001`, `B-t07F-016`, `B-t07F-018`, `A-h07T-004`, `A-h10T-024`, `A-3004` | **Recoverable** via detector architecture, symbolic math/conflict engine, and regression fixes. |
| **Convention / anchor ambiguity** | **4** | **16%** | `A-1002`, `B-0315`, `A-1027`, `A-2014` | **Partially recoverable** (+4–6pp) via deterministic operative-clause anchoring; 100% recoverable under bilateral scoring. |
| **Gold-incomplete / sibling overlap** | **2** | **8%** | `B-t08F-027`, `A-h07T-009` | Caps strict ceiling by ~2–4pp unless rubric disambiguates sibling boundaries. |
| **Gold-wrong** | **0** | **0%** | None found in 25 cases | Synthetic gold quality is high; do not blame labels for the 55% score. |
| **Ambiguous even to a lawyer** | **0** | **0%** | None found (upper bound ~2–3% across 300 cases) | Irreducible noise floor ~2–4%. |

- **Projected Achievable Ceiling on `val`/`val-2`/`holdout`:** **88%–93%** under strict single-anchor scoring; **93%–96%** under canonical bilateral-anchor scoring.
- **Full 151-Case Ceiling Audit (Before Phase 2, Quote-First):** Audit the remaining 126 of 151 always-wrong + mixed `val` cases using two independent frontier reviewers (e.g., `claude-sonnet` + `gpt-5` or `gemini-pro`, blinded to predictions, calibrated against our 25 hand-audited examples), human-adjudicating only disagreements (~15–20 cases). **Estimated cost:** ~$0.90 total (~300k input + 60k output tokens across both models). *Not run in this session per no-paid-calls rule.*

### 2.4 Falsifiable Definition of Done

"Perfect" is achieved when this single verification command exits `0` with `"overall_pass": true` on both `val-2` (300 cases, 3 fresh passes) and final sealed `holdout` (310 cases, 3 fresh passes, single look):

```bash
./scripts/test-all.sh --tier unit && \
uv run python -m pipeline.eval.gate \
  --baseline <prev-val2-3pass> --candidate <final-val2-3pass> \
  --dev-predictions <dev-fast-preds> --clause-counts <clause-gold-json> \
  --min-exact 0.88 --min-bootstrap-lb 0.845 --max-flip 0.025 \
  --max-escalation-rate 0.05 --max-clean-fa 0.015 --max-context-overreach 0.05 --max-usd-per-case 0.00133 && \
uv run python -m pipeline.verify.graph_gate --include-accuracy-benchmark \
  --min-unit-a-f1 0.85 --min-unit-b-span-f1 0.85 --min-unit-c-mode-f1 0.85 --min-unit-d-p1 0.80 \
  --require-rate-eligible-patterns
```

*(Note: `--min-exact`, `--max-flip`, and `--include-accuracy-benchmark` are small CLI extensions to `gate.py` and `graph_gate.py` specified in Phases 4–5.)*

---

## Part 3: Executable Plan to Reach Provably Near-Perfect Accuracy

### 3.1 Root Causes Ranked by Recoverable Accuracy Points

| Rank | Root Cause | Category | Evidence (`val`, 300 cases) | Est. Recoverable Gain |
|---:|---|---|---|---:|
| **1** | **Cross-clause & intra-clause contradiction blindness** (`INDEMNITY_CONTROL`, `TERM_CURE`, `COC_REORG`, `PAYMENT_DUE`, `DISPUTE_FORUM`, `RESTRICTION_EXCEPTION`, `CONF_IP_SURVIVAL`) | Detector reasoning gap | 50.0% of `drafting` cases always wrong (37/74); 195/900 `main` case-passes have cross-clause FN (`B-0203`, `B09-003`, `A-4020`, `B09-007`, `A-3004`). | **+12 to +16pp** |
| **2** | **`main`'s 3 self-inflicted regressions** (weakened `_reason` prompt, zero-margin `dedupe()` guard, `select_rules` contrast) | Regression in `main` | -4.83pp vs. `b129dbd`; +16.3 FP/pass `RESTRICTION_EXCEPTION_CONFLICT` (`A-h12T-003`), +5.2 FP/pass `COC_TRIGGER`, +3.0 FN `TERM_CURE_CONFLICT` (`B09-007`), +3.5 FN `CONF_IP_RIGHTS_MISMATCH`. | **+7 to +10pp** |
| **3** | **Arithmetic, date & statutory calculation blindness** (`UCC_LIMITATIONS_PERIOD`, `LIAB_CAP_MISMATCH`, `TERM_NOTICE_MISMATCH`) | Detector reasoning gap | 23/900 `main` case-passes miss UCC rules (`B-0188`, `B10-006`); 8 FN/pass `TERM_NOTICE_MISMATCH` (`B-t07F-021`); 8 FN/pass `LIAB_CAP_MISMATCH` (`B-t07F-018`, `B-t07F-016`). | **+6 to +8pp** |
| **4** | **Bilateral conflict anchor-clause convention & duplicate cycles** | Convention / dedupe gap | 42.1% of `main` FPs are same-rule on another clause; 55/900 (6.1%) are pure-anchor-only failures (`A-1002`, `B-0315`, `A-1027`, `A-2014`). | **+5 to +7pp** |
| **5** | **Residual semantic nuance & post-termination obligations** (`COC_TRANSITION`, sibling disambiguation `COC_TRIGGER` vs `COC_DISCRETION`) | Model capacity / prompt gap | 5 persistent `COC_TRANSITION` misses (`A-h07T-004`, `A-h10T-024`); sibling confusion (`A-h07T-009`, `B12-001`). | **+3 to +5pp** |
| **6** | **Abstention calibration** (`clean` focal-`absent` -> `IC`; `missing_record` -> `absent`) | Calibration gap | 14/900 `main` case-passes fail clean due to `IC` on focal `absent` (`B-0226`); 9/900 `IC` overreach (`B12-050`, `B-0277`). | **+2 to +3pp** |
| **7** | **Unseeded sampling noise near `0.50` cliffs** | Sampling noise | 15/300 (5.0%) `main` cases flip between passes (`A-h09T-037`, `B-0277`). | **+1 to +2pp** |

### 3.2 Mechanisms (Options Compared & Recommended Pick per Cause)

1. **Repairing `main`'s 3 Regressions (Existing code: `pipeline/defects.py:350-353, 726, 848-854`)**
   - *Options:* (A) Full revert to `b129dbd` (loses 1.86x cost win and calibrated budget guard); (B) Surgical fix keeping Stage-0 routing + calibrated budget guard while restoring independent `_reason` verification (`848-854`), removing the zero-margin `dedupe()` strength guard (`726`) in favor of canonical operative-clause selection, and reverting the `select_rules` `schema_contrast` regression.
   - *Recommended:* **Option B.** Preserves the $0.284/pass cost structure while recovering the entire -4.83pp loss plus ~2–5pp of baseline's own duplicate FPs.

2. **Cross-Clause Conflict Detection (Existing code: `pipeline/symbolic_verifiers.py:326-375, 456-466, 563-572`)**
   - *Options:* (A) Prompt-only whole-document judging (still relies on small Jev model to hold 2–5 clauses in working memory; already failed on 50% of `drafting` cases); (B) **Structured per-clause entitlement/obligation tuple extraction + deterministic pairwise contradiction & precedence checker**, passing verified conflict-pair summaries into a pairwise Stage-2 judge; (C) Frontier LLM on every contract (10–20x over budget).
   - *Recommended:* **Option B.** Extend `symbolic_verifiers.py` to extract typed clause tuples `(actor, modality ∈ {exclusive_right, permission, prohibition, obligation}, action_object, duration/threshold, condition, precedence_marker)` per clause and compare all clause pairs `(c_i, c_j)` + `ClauseGraph` document-level precedence edges. Specifically add cross-clause checkers for:
     - `INDEMNITY_CONTROL_CONFLICT`: two actors granted incompatible control/exclusive/independent rights over defense, settlement, or appeal of the same claim.
     - `TERM_CURE_CONFLICT`: cross-clause cure window paired with immediate termination on the same breach without a precedence clause.
     - `PAYMENT_DUE_CONFLICT`, `COC_REORG`, `DISPUTE_FORUM_CONFLICT`, `WARRANTY_REMEDY_CONFLICT`, `CONF_IP_SURVIVAL_CONFLICT`, `RESTRICTION_EXCEPTION_CONFLICT`: explicit pair-level conflict prompts receiving `(c_i, c_j, precedence_status)` instead of evaluating `c_i` in isolation.

3. **Deterministic Arithmetic, Date & Statutory Verifiers (Existing code: `pipeline/symbolic_verifiers.py:426-560`)**
   - *Options:* (A) Keep `INV-1`/`INV-3` strict (symbolic certificates only trigger 5x resampling on Jev—already proven ineffective because Jev still gets `3 years after 2023-01-31 = 5 years after 2021-01-31` wrong 5/5 times); (B) **Compute deterministic arithmetic/date facts** (elapsed days/years between ISO dates in `facts` and clause windows, cap multipliers like `3 × $80,000 = $240,000 vs. $120,000`, pro-rata deductions, UCC 2-725 1–4 year bounds & DE § 8106(c) `<$100k` exclusion) and inject them as a verified `computed_facts` block into `model_state()` (controlled relaxation of `INV-1`, while keeping `INV-3` for ambiguous text).
   - *Recommended:* **Option B.** Pure Python date/dollar arithmetic cannot hallucinate, has 100% unit-test coverage, and directly solves `B-0188`, `B10-006`, `B-t07F-018`, `B-t07F-016`, `B-t07F-021`.

4. **Canonical Anchoring of Bilateral Conflicts (Existing code: `pipeline/defects.py:701-733`)**
   - *Options:* (A) Change `score.py` to accept either clause of a conflict pair (moves the goalpost during tuning—violates anti-overfitting); (B) **Deterministic operative-clause anchor selection in `dedupe()`**: when the same rule fires on `c_i` and `c_j` (including 2-clause cycles `c1 <-> c2`), deterministically anchor on the **operative/exception/override clause** (e.g., termination/exit clause over definition clause for `COC_TRIGGER`/`COC_REORG`; later/exception/override clause over general rule for `*_CONFLICT`), while attaching the partner clause as `_support` evidence.
   - *Recommended:* **Option B** for strict benchmark compliance, plus reporting a secondary diagnostic metric `bilateral_anchor_exact` in `analyze.py` (never replacing `exact_cases` in `gate.py`).

5. **Calibrated Abstention (Existing code: `pipeline/defects.py:199-203, 488-514`)**
   - *Recommended:* Add a deterministic `missing_document` / `missing_record` detector over `facts` + `brief` (catches `B12-050`, `B-0277`) that routes affected rules to an explicit missing-context check; and fix Stage-1's fallback on clean contracts (`B-0226`) so that when a clause is explicitly assessable and `P(defect) < 0.25` with no missing-document signal, it resolves to `absent` rather than `insufficient_context`.

6. **Graph-in-the-Loop Defect Prediction & Beyond-25-Rule Surfacing (Coupled Architecture):**
   - *Locked Design:* Once Phase 1's pilot 4-unit graph benchmark calibrates typed matching (`provenance_bridge.py` + commercial/FAR domain guard + calibrated `FLOOR_SIM`/`MIN_SIM`), retrieve high-precision analogous disputed clauses and litigation outcomes *before* Stage-2 and inject them as structured `graph_precedents` into `model_state()` (under relaxed `INV-1`, keeping `INV-3`). Simultaneously emit a separate `graph_risk_signals` output channel for wording-family matches to litigated failure mechanisms outside `rules.json` (never polluting v1.2 benchmark scoring, while surfacing real-world defects in production `/review`).

7. **Selective Stronger-Model Escalation Strictly Capped at $\le 5\%$ (`pipeline/models/systemone.py:181-226`):**
   - *Locked Design:* Wire the already-built `CascadeTransport` into `make_client()` / `DefectDetector` so `jev-1.14.0` handles **$\ge 95\%$ of cases** (powered by deterministic `computed_facts`, cross-clause tuples, and calibrated graph precedents). Only the hardest **$\le 5\%$ true edge cases** (narrow `escalate_radius` around `0.50`, unresolved symbolic-vs-Jev contradictions, or tied sibling choices) escalate to a stronger hosted model via OpenRouter, enforced by a hard `--max-escalation-rate 0.05` gate.

### 3.3 Phased Execution Plan (Ordered by Gain per Dollar & Day)

| Phase | Goal & Exact Deliverables | Free Offline Pre-Checks | Live Experiment (Split, Passes, Decision Rule, Spend) | Kill Criterion | Gate (Command + Expected Output) |
|---|---|---|---|---|---|
| **Phase 0** *(Days 1–2)* | **Stop the bleeding (fix `main`'s 3 regressions).** Restore independent `_reason` prompt (`defects.py:848-854`), fix `dedupe()` strength guard & 2-clause cycles (`701-733`), restore `select_rules` contrast (`350-353`). Also run the 126-case blinded ceiling audit on `val` (if approved). | Unit tests + offline replay on cached `main1-3` predictions simulating `_reason` & `dedupe` changes; verify `RESTRICTION_EXCEPTION_CONFLICT` FP drops by $\ge 12$/pass. | `dev-fast` (150) x2 ($0.28) $\to$ `val-2` (300) x2 ($0.57). **Rule:** `val-2` exact $\ge 62\%$, delta vs `main` 95% LB $> +4\text{pp}$, clean FA $\le 3\%$. **Spend: $0.85** (+$0.90 optional ceiling audit). | If `dev-fast` gain $< +4\text{pp}$ or `RESTRICTION_EXCEPTION_CONFLICT` FP does not drop $\ge 40\%$, inspect `_reason` logits before touching `val-2`. | `./scripts/test-all.sh --tier unit` (1703+ pass) & `gate.py` PASS on `val-2` vs `main` (`overall: pass`, exact $\ge 0.62$). |
| **Phase 1** *(Days 3–5)* | **Canonical conflict anchoring + abstention calibration.** Operative-clause anchor tie-breaker in `dedupe()`, `missing_record`/`missing_document` detector, clean focal-`absent` calibration, and fix `ask_voted` unchunked resample bug (`562-564`). | Offline unit tests on 20 synthetic anchor/cycle/missing-doc fixtures + counterfactual check on existing `val` predictions proving $\ge +4\text{pp}$ anchor recovery. | `dev-fast` (150) x2 ($0.28) $\to$ `dev-wide` (300) x1 ($0.28) $\to$ `val-2` (300) x2 ($0.57) + `val` sanity x1 ($0.28, optional). **Rule:** `val-2` exact $\ge 68\%$, context overreach $\le 8\%$, clean FA $\le 2\%$. **Spend: $1.28**. | If `context_overreach` rises $> +1$ case on `dev-fast`, revert abstention threshold change before `val-2`. | `gate.py` PASS on `val-2` (`exact >= 0.68`, `context_overreach <= 0.08`, `clean_fa <= 0.02`, Rule 7 broken $= 0$). |
| **Phase 2** *(Days 6–9)* | **Deterministic arithmetic, date & statutory verifiers.** Add date-interval (`UCC_LIMITATIONS_PERIOD`), cap-multiplier/pro-rata (`LIAB_CAP_MISMATCH`), notice-window (`TERM_NOTICE_MISMATCH`), and DE § 8106(c) `<$100k` evaluators in `symbolic_verifiers.py`; inject verified `computed_facts` into `model_state()`. | 100% offline unit tests covering all date/cap/notice patterns from `dev-fast` + `dev-wide` (zero `val`/`holdout` peeking); verify 0 false triggers on clean controls. | `dev-fast` (150) x2 ($0.28) $\to$ `dev-wide` (300) x2 ($0.57) $\to$ `val-2` (300) x2 ($0.57). **Rule:** `val-2` exact $\ge 75\%$, `UCC_LIMITATIONS_PERIOD` / `LIAB_CAP_MISMATCH` / `TERM_NOTICE_MISMATCH` recall $\ge 85\%$. **Spend: $1.57**. | If clean FA increases on `dev-fast` or arithmetic parser mis-parses $> 2\%$ of `dev-wide` clauses, tighten parser fail-closed rules before `val-2`. | `gate.py` PASS on `val-2` (`exact >= 0.75`, `legal_source_recall >= 0.93`, 0 new clean FA). |
| **Phase 3** *(Days 10–15)* | **Cross-clause entitlement-tuple & pairwise conflict engine.** Extend `ClauseGraph` + `symbolic_verifiers.py` with pairwise conflict extraction (`INDEMNITY_CONTROL`, `TERM_CURE`, `COC_REORG`, `PAYMENT_DUE`, `DISPUTE_FORUM`, `WARRANTY_REMEDY`, `CONF_IP_SURVIVAL`, `RESTRICTION_EXCEPTION`) and document-level precedence resolution; add pairwise Stage-2 prompting. | Offline unit suite of 40+ cross-clause conflict & precedence-override pairs from `dev-fast`/`dev-wide`; verify `drafting` candidate recall $\ge 90\%$ with low false-candidate rate. | `dev-fast` (150) x2 ($0.36) $\to$ `dev-wide` (300) x2 ($0.72) $\to$ `val-2` (300) x3 ($1.08). **Rule:** `val-2` exact $\ge 84\%$, `drafting` exact $\ge 78\%$ (up from 41%), 95% LB $> +6\text{pp}$ vs Phase 2. **Spend: $2.42**. | If `drafting` exact on `dev-fast` stays $< 70\%$ or FP rate on clean pairs rises $> 3\%$, stop and diagnose tuple extraction before `dev-wide`. | `gate.py` PASS on `val-2` (3x3 means rule: `exact >= 0.84`, `drafting >= 0.78`, `repaired_pairs >= 0.75`). |
| **Phase 4** *(Days 16–19)* | **Selective `CascadeTransport` escalation + stability hardening.** Wire `CascadeTransport` (`systemone.py:181-226`) for borderline (`0.30..0.70`), symbolically-disputed, and multi-rule sibling questions; add margin guards to `dedupe()`/`select_rules()`. | Offline escalation-rate simulation on Phase 3 logs proving $\le 15\%$ of questions escalate and cost stays $\le \$0.45$/300 cases. | `dev-fast` (150) x3 ($0.65) $\to$ `val-2` (300) x3 ($1.35) + `val` (300) x2 regression check ($0.90). **Rule:** `val-2` exact $\ge 88\%$ (95% LB $\ge 84.5\%$), flip rate $\le 2.5\%$, cost $\le \$0.45$/pass. **Spend: $3.10**. | If escalated cost $> \$0.55$/300 cases or gain over Phase 3 $< +2\text{pp}$ on `dev-fast`, narrow escalation radius from `0.20` to `0.12`. | `gate.py` PASS on `val-2` (`exact >= 0.88`, `lb95 >= 0.845`, `flip <= 0.025`, `usd <= 0.45/pass`). |
| **Phase 5** *(Days 20–26)* | **Litigation Graph 4-unit benchmark + `provenance_bridge` typed fix + Final `holdout` sign-off.** Fix untyped match in `provenance_bridge.py:168`; build & freeze Graph Units A–D; run single final `holdout` (310) x3 pass. | `graph_invariants.py` (I1–I9) + `I7` leakage check confirming 0 overlap between Graph benchmark and `clause_pattern_member`/CUAD/`benchmarks/contracts`. | Graph benchmark eval (~$1.00 Jev/reranker) + **final sealed `holdout` (310) x3** ($1.30). **Rule:** Meet all Part 2.1 targets on `holdout` + Graph Units A–D. **Spend: $2.30**. | Do NOT run `holdout` unless Phase 4 passes every single Part 2.1 target on `val-2`. | Falsifiable DoD command (Section 2.4) exits `0` with `overall_pass: true`. |

### 3.4 Anti-Overfitting Design

1. **Strict Split Firewall & Look Budgets:**
   - `dev-fast` (150): unlimited fast iteration & debugging.
   - `dev-wide` (300, drawn from `reserve`): mid-phase generalization checks (max 2 looks per phase).
   - **`val-2` (300, newly drawn from the 500 untouched `reserve` cases, whole-scenario stratified, SHA-256 frozen in `docs/evidence/2026-12-12-val2-split.json`):** primary promotion gate for Phases 0–4 (**max 1 judging per phase, 5 looks total**).
   - `val` (300, already read for error analysis): **never tuned on**; used once at Phase 4 as a regression-only sanity check.
   - `holdout` (310): **sealed until Phase 5 final sign-off — 1 look (3 fresh passes) total.**
2. **Label-Fix vs. Detector-Tuning Separation:**
   - All detector phases (0–4) are judged strictly against **frozen v1.2 gold** (`benchmarks/contracts/` remains in `gate.py` Rule 14 frozen trees).
   - Any gold/rubric clarifications discovered in the ceiling audit (e.g., `B-t08F-027` dual defect, bilateral anchor metadata) are logged separately as a **proposed v1.3 addendum**, never applied mid-tuning, and only evaluated *after* Phase 4 locks the detector.

### 3.5 Regression Guards (Permanent Code & Gate Protections)

| Failure Class Fixed | File & Test / Gate Assertion |
|---|---|
| Weakened `_reason` rubber-stamp (`RESTRICTION_EXCEPTION_CONFLICT` FP) | `pipeline/tests/test_defects_regressions.py`: assert `_reason` prompt requires independent establishment of rule reason and rejects unsubstantiated positives on `A-h12T-003`-style IP-license fixtures; per-rule FP ceiling in `gate.py`. |
| `dedupe()` zero-margin guard & 2-clause cycles (`COC_TRIGGER`, `COC_REORG`) | `pipeline/tests/test_defects_dedupe.py`: assert 2-clause cycle (`c1 <-> c2`) and `strength[c2] = strength[c1] + 0.01` collapse to a single canonical operative clause (`c2`), emitting `c1` as support span only. |
| `ask_voted` unchunked resample overflow (`defects.py:562-564`) | `pipeline/tests/test_defects_chunking.py`: assert every `client.ask` call in `ask_voted` respects `max_questions <= 64`. |
| Date/cap/notice arithmetic blindness | `pipeline/tests/test_symbolic_arithmetic.py`: deterministic unit tests for installment accrual (`B-0188`), reconciliation extension (`B10-006`), cap multiplier (`B-t07F-018`), pro-rata allocation (`B-t07F-016`), and DE § 8106(c) `<$100k` exclusion. |
| Cross-clause contradiction & document-level precedence | `pipeline/tests/test_cross_clause_conflicts.py`: unit tests for cross-clause cure vs. immediate termination (`B09-007`), dual defense/appeal control (`B-0203`, `B09-003`), due-date conflict (`A-4020`), and precedence-clause override suppression. |
| Clean focal-`absent` abstention & missing-document overreach | `pipeline/tests/test_abstention_calibration.py`: assert `missing_record`/`missing_document` in `facts` triggers `insufficient_context` (`B12-050`), while clean repaired clauses with `P(defect) < 0.25` resolve to `absent` (`B-0226`). |
| Graph untyped centroid match & FAR/commercial leakage | `pipeline/tests/test_provenance_bridge.py`: assert `provenance_bridge.py` filters `patterns.match` by `clause_type` and rejects cross-domain FAR vs. commercial matches; `graph_gate.py` enforces Units A–D floors. |

### 3.6 Litigation Graph Accuracy Plan

1. **Fix Immediate Known Bugs (Week 1, $0):**
   - Fix `pipeline/link/provenance_bridge.py:168` to pass `clause_type` into `patterns.match` (eliminating untyped centroid bleed).
   - Add domain/forum compatibility guard (commercial vs. federal FAR/DFARS procurement) to `propose.py` and `provenance_bridge.py` so the 0/18 ASBCA failure mode cannot recur.
2. **Build & Freeze the 4-Unit Graph Accuracy Benchmark (Weeks 2–4):**
   - **Unit A (400 clause pairs, 16 types):** Stratified pairs including 120 minimal-pair operative flips (cap/carve-out, notice/cure/threshold flips) to calibrate `patterns.py` cut (`0.50`) and runtime `FLOOR_SIM` (`0.4`) / `MIN_SIM` (`0.6`). Split by contract family + 5-gram Jaccard $< 0.85$ dedupe.
   - **Unit B (200 US opinions across ASBCA, CBCA, CourtListener, Cold Cases, EDGAR Litigation):** Byte-exact gold clause spans, `clause_type`, and causal `role` (`primary`/`contributing`/`mentioned`/`none`) — measuring `opinion_clauses.py` precision, recall, and breaking the hardcoded `role='primary'` blind spot.
   - **Unit C (200 US opinions with monetary/non-monetary outcomes):** Human-verified `(mode, amount_claimed, amount_awarded, severity_band)` separating claim/award from total contract value — measuring `extract_outcome` and `severity.py`.
   - **Unit D (150 draft-clause queries):** Graded relevance over `analogous_litigation_evidence` + pattern precedents, replacing the 20-link count probe with honest P@1 / nDCG@5.
3. **Keeping It Honest:** Extend `I7` (`graph_invariants.py`) to verify zero SHA-256 or 5-gram Jaccard ($\ge 0.85$) overlap between the Graph benchmark and `clause_pattern_member`, `tune_only_corpus.jsonl`, Legal-BERT training data, and `benchmarks/contracts/`. Wire all 4 units into `pipeline/verify/graph_gate.py` with cluster-bootstrapped 95% CIs.
4. **Unlocking Real Empirical Rates (Post-Benchmark):** Populate `observation_start`/`observation_end`/`term_months` on the 3,476 non-corpus contracts so `rate_eligible_patterns` rises from `0` and real empirical rates can replace synthetic placeholders.

### 3.7 Budget & Timeline Table

**Measured Unit Costs (from `docs/evidence/2026-12-12-main-vs-baseline/passes/*-manifest.json`):**
- `main` (`jev-1.14.0`): `$0.2843 / 300 cases` = **`$0.000948 / case`** (`1,496 calls`, `6.77M input tokens`, `~4.4 min/300 cases`).
- `dev-fast` (150): **`~$0.142 / pass`** | `dev-wide` / `val-2` (300): **`~$0.284 / pass`** | `holdout` (310): **`~$0.294 / pass`**.
- Phase 3 pairwise conflict adds ~25% Jev tokens (`~$0.36 / 300 cases`); Phase 4 `CascadeTransport` (12% borderline escalation to stronger model) adds `~$0.15 / 300 cases` (`~$0.45 / 300 cases`).

| Phase | Timeline | Planned Live Runs | Expected Spend | Cumulative |
|---|---|---|---:|---:|
| Optional: 126-case Ceiling Audit | Day 1 | 2 frontier models on 126 `val` cases | $0.90 | $0.90 |
| **Phase 0:** Regression Fixes | Days 1–2 | `dev-fast` x2 + `val-2` x2 | $0.85 | $1.75 |
| **Phase 1:** Anchoring + Abstention | Days 3–5 | `dev-fast` x2 + `dev-wide` x1 + `val-2` x2 | $1.28 | $3.03 |
| **Phase 2:** Arithmetic/Date Verifiers | Days 6–9 | `dev-fast` x2 + `dev-wide` x2 + `val-2` x2 | $1.57 | $4.60 |
| **Phase 3:** Cross-Clause Conflict Engine | Days 10–15 | `dev-fast` x2 + `dev-wide` x2 + `val-2` x3 | $2.42 | $7.02 |
| **Phase 4:** `CascadeTransport` + Stability | Days 16–19 | `dev-fast` x3 + `val-2` x3 + `val` x2 | $3.10 | $10.12 |
| **Phase 5:** Graph Benchmark + Final `holdout` | Days 20–26 | Graph eval + `holdout` (310) x3 | $2.30 | **$12.42** |
| **Hard Cap (with 20% contingency)** | **~4 weeks** | Enforced via `BudgetTransport` SQLite ledger | — | **$15.00** |

> **D49 Budget Flag:** Decision 49 (`docs/setup/decisions.md:55`) capped Phase 3 live spend at **$4.00**, which had ~$0.10 remaining before the $1.91 live test on 2026-12-12. Executing Phases 0–5 requires explicit authorization of a new **$15.00** API cap (external lawyer annotation for the Graph benchmark & real-contract certification is budgeted separately from API spend).

### 3.8 Risks & Unknowns (and Cheapest Resolution Experiment)

| Risk / Unknown | Impact | Cheapest Experiment to Resolve |
|---|---|---|
| True label/ambiguity floor across all 102 always-wrong + 49 mixed `val` cases | Could shift strict ceiling from 90% down to ~83% | Run the 126-case dual-model blinded audit calibrated on our 25 hand-audited cases (**$0.90**, 15 min). |
| Whether `computed_facts` in `model_state()` causes Jev to over-trust noisy regex parses on clean cases | Clean false-alarm spike | Run deterministic parser over all 150 `dev-fast` + 300 `dev-wide` clean & faulty cases offline (**$0**, 2 min); require 0 false-positive arithmetic triggers on clean controls before any live run. |
| `CascadeTransport` escalation rate & latency on real multi-page contracts | Cost/latency overrun above $0.45/pass | Offline log replay of Phase 3 Stage-2/Stage-3 probability distributions (**$0**, 5 min) to tune `escalate_radius` before wiring live calls. |
| `opinion_clauses.py` recall on the 21,574 US opinions (currently only 1,527 yield quotes = 7.1%) | Graph attribution coverage may be severely under-counted | Hand-read 50 randomly sampled zero-yield opinions offline (**$0**, 1 hr) to measure false-negative quote extraction rate. |
| Qwen3-0.6B's insensitivity to numeric/negation flips (26.7% cosine $\ge 0.999$) | Pattern clusters merge opposite-effect clauses | Evaluate Unit A's 120 minimal-pair flips offline on cached 0.6B embeddings vs. a reranker/symbolic-feature hybrid (**$0** local / **<$0.10** hosted). |

### 3.9 Locked Design Decisions (Resolved via `/grill-me` on 2026-12-12)

1. **Coupled Architecture:** The litigation graph and defect detector are **one coupled defect-detection mechanism**. Graph-retrieved analogous disputed clauses and outcomes feed into `model_state()` *during* judging (once calibrated via the pilot benchmark), and graph wording-family patterns + dispute histories surface real-world drafting defects beyond the 25 synthetic rules in `rules.json`.
2. **Jev-First Policy ($\le 5\%$ Escalation Cap):** Build a near-perfect `jev-1.14.0` classifier backbone ($\ge 95\%$ of cases) via deterministic `computed_facts`, cross-clause tuples, and calibrated graph precedents; cap `CascadeTransport` frontier escalation strictly at **$\le 5.0\%$ edge cases**.
3. **Invariants (`INV-1` / `INV-3`):** **Relax `INV-1`** to inject verified deterministic `computed_facts` and high-confidence graph precedents into `model_state()`; **keep `INV-3`** (models make final verdicts on ambiguous text; no silent symbolic overrides).
4. **API Budget & Opening Step:** **$15.00 API cap approved** (superseding D49's exhausted $4.00 cap). **First action in execution session:** run the **~$0.90 126-case blinded ceiling audit** on `val` before Phase 0.
5. **Validation Split & Scoring Convention:** Freeze a fresh **300-case `val-2`** from the **500 untouched `reserve` cases**; keep **v1.2 strict single-anchor gold frozen** for all promotion gates while reporting bilateral-anchor accuracy as a secondary diagnostic; keep `holdout` (310) sealed until final Phase 5 sign-off.
6. **Graph & Real-Contract Ground Truth:** **Two-step labelling** — build a pilot 4-unit graph benchmark first (50–100 items/unit, internal/model-assisted + user adjudication) to calibrate graph matching *before* wiring into Jev, then commission external commercial-attorney double-annotation ($\kappa \ge 0.80$) once the coupled system hits target.
7. **Empirical Litigation Rates in Scope:** **Included in Phase 5** — populate `observation_start`/`observation_end`/`term_months` on the 3,476 non-corpus contracts so `rate_eligible_patterns` rises from `0` and real empirical frequency/severity rates replace synthetic PyMC placeholders alongside defect detection.
8. **Execution Handoff:** Plan is locked and finalized here; execution kicks off in a fresh session starting with the $0.90 ceiling audit and `val-2` freeze.
