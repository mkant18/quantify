# Reliability redesign — Phase 3 autopsy → deterministic decision kernel (2026-12-11)

Branch `feat/reliability-redesign` off `feat/real-product-workbench` @ `2d9216c`. Every number below is either
**MEASURED** (cached live runs, ledger, or a live probe) or **PREDICTED** (exact offline replay of the new code over cached
answers). Artifacts: `docs/evidence/2026-12-11-phase3-val/` (`attribution.json`, `offline-replay.json`,
`noise-calibration.json`, `duplicate-key-probe.json`, `mutation-report.txt`, `failbefore-passafter.txt`, `replay/`).

## 1. Verdict in one paragraph

Phase 3 regressed because it **changed what the model sees**, not because of the router or (mostly) the voting.
`fenced_text` (a second full copy of the document), `document_notice`, `symbolic_checks` and one extra defect-prompt line
shifted Jev's answers systematically: pooled gate choices on identical rule×clause pairs differ **2.86%** (269/9,414) between
baseline and Phase 3 vs **0.73%** identical-request noise, skewed toward `not_applicable`; location probabilities on the
*correct* clause dropped below the 0.5 cut (0.42–0.47 vs 0.52–0.63). 13 of 20 lost TPs are this input shift, 4 are
aggregation, 3 are rule-selection knock-on effects, **0 are the router**. The redesign restores the baseline's
model-visible context byte-for-byte (proved on all 300 val docs), keeps the router, and replaces mean-band adaptive voting
with a radius-triggered decision kernel whose every guarantee is enforced by code and tests.

## 2. Autopsy — attribution (MEASURED, `attribution.json`)

Pairing: baseline `b129dbd` (209/58/86) vs current `2d9216c` groundfix run (201/61/94); TP −20 +12 = −8.
"Shift" = the Phase 3 run's **first single sample** already disagreed with the baseline decision (aggregation could not
have caused it). "Aggregation" = the first sample agreed; resampling/pooling flipped it.

| Mechanism | Lost TP | Example ids |
|---|---|---|
| Input shift → grounding (right clause, p<0.5) | 6 | A-1002, A-2026, A-3010, A-4025, A-h09T-037, A-h11T-010 |
| Input shift → gate (3/3 not_applicable vs baseline 3/3 assessable) | 4 | B-0080, B-t07F-004, B-t07F-012, A-h08T-033 |
| Input shift → defect noul | 2 | B-0112, B-0290 |
| Input shift → reason | 1 | B11-015 |
| Rule selection / prune (strengths moved by shifted answers) | 3 | B-0205, B09-005, A-h10T-022 |
| Aggregation → mean-pooled noul fell under 0.5 | 2 | B-0244, A-h11T-007 |
| Aggregation → grounding vote | 2 | A-3033, B-0302 |
| Router | **0** | — |

New FP 20: reason 7 (B-0004, B-0205, A-6052, A-h08T-033, A-h12T-001/003/012), rule selection 4 (A-1027, B-0315, B09-005,
A-h10T-023), gate 4 (A-0014, B-0277, A-0003, A-h08T-029), defect 2 (A-2020, A-4028), dedupe 2 (B10-031, B12-016),
grounding 1 (B-0247). Removed FP 17 (defect 4, selection 4, reason 2, gate 2, **router 2**: A-6016, B-0516, dedupe 2,
grounding 1). The README's "23 lost" pairs baseline with the earlier post-hotfix run; this table pairs with the latest run.

**Baseline's own error clusters** (the next targets, not fixed here — they need prompt/rule changes that cannot be proven
offline): FN 86 = defect noul says no 26 (often 0.34–0.47), reason rejects 21, gate not_applicable 14, dedupe 9,
grounding 8, gate unresolved 7. By rule: INDEMNITY_CONTROL_CONFLICT 12, COC_REORG 8, LIAB_CAP_MISMATCH 8,
TERM_NOTICE_MISMATCH 8. FP 58 = 57 on *faulty* cases (sibling-rule confusion: RESTRICTION_EXCEPTION vs SCOPE 18,
COC_TRIGGER/REORG 17), 1 clean false alarm.

### Disproven / rejected with measurements
- **Float-sum order dependence** in pooling: Python ≥3.12 `sum()` is compensated; 0/156,849 triples order-dependent. Not a bug (kept `math.fsum` anyway: exact by definition).
- **argmax location (drop the 0.5 cut)**: on baseline answers +8 TP / +13 FP, exact 0.620 → 0.607. Rejected; the cut stays.
- **Majority-of-decisions aggregation**: identical FP/FN to mean on 286 comparable cases, but turns 36 gate pairs `insufficient_context → absent` and makes 14 cases unpredictable offline. Rejected (Zero Silent Lies bias).
- **Symbolic verifiers as deterministic deciders**: case-level recall 33% (notice), 22% (cure), 28% (merchantability); precision 57–100% on 3–7 flags. Too weak to replace a model check; kept as code, removed from the prompt.
- **Pipelining stages to save calls**: ≈ −$0.02/pass for substantial control-flow complexity. Skipped.
- **Response memoization for flip rate**: would make the stress flip metric meaningless (identical passes replay); not done.

## 3. Root cause → permanent deterministic check

| Root cause | Enforcement (fails CI if reintroduced) |
|---|---|
| Model-visible context drifted (fenced copy, hints) | `model_state()` is the only state builder; `test_model_sees_only_the_baseline_context` pins its keys; replay proves byte-equality with baseline state on 300/300 val docs |
| Router could assert unverified `absent` | `assert_sound()` runs on every result: absent/present only for model-asked pairs, else the whole run fails closed (`test_router_absent_fails_closed`, exhaustive state chart) |
| Pooled vs single-sample decision drift (mean location cut, pooled vs grounded) | one decision function per stage (`gate_decision`, `defect_decision`, `accepted`) used for every sample *and* the pooled answer |
| Resample trigger inconsistent (band ±0.15 vs margin/2 = 0.075) | `decision_radius` = exact distance to a decision change; soundness fuzzed for every stage and for random cuts; `RESAMPLE_RADIUS ≥` measured p99 noise pinned to `noise-calibration.json` |
| Tie → silent `absent` (found by the Haiku port) | `pool()` returns the stage's conservative outcome when tied top labels decide differently; `conservative` is a required argument; exhaustive tie grid test |
| Order/arrival dependence | `pool` is a function of the sample multiset (fsum, label-sorted tie-break); permutation fuzz |
| Model `choice` not the top label would break the radius proof | `selected()` rejects it (fail closed); 0/74,594 cached answers violate it |
| Present finding without legal authority | registry guard in `DefectDetector.__init__` + `assert_sound` |
| Extra resample calls | merged into one call with duplicate keys `k#1,k#2`; independence probed live |

## 4. The redesigned detector (state chart)

```mermaid
stateDiagram-v2
    [*] --> Route
    Route --> Unsupported: legal rule, jurisdiction outside registry scope
    Route --> Insufficient: no governing law / no brief for brief rule / no family signal
    Route --> Gate: routed pair
    Gate --> Absent: pooled gate_decision = absent (model said not_applicable ≥ cut)
    Gate --> Insufficient: pooled gate_decision = insufficient_context (incl. ties)
    Gate --> Defect: assessable
    Defect --> Absent: defect_decision false (model p < cut)
    Defect --> Evidence: defect_decision true
    Evidence --> Insufficient: reason not established / location ungrounded or < cut / offsets fail verification
    Evidence --> Present: grounded, verified spans, authority if legal
    Present --> Absent: rule selection or dedupe (model-chosen sibling)
    Unsupported --> Sound
    Insufficient --> Sound
    Absent --> Sound
    Present --> Sound
    Sound --> [*]: assert_sound passes → completed
    Sound --> Error: assert_sound fails → every pair error (fail closed)
```

Every model-answered stage runs the same kernel: ask once → if `decision_radius < 0.10` ask 2 more samples **in one call**
→ `pool` = stage decision on the fsum mean (conservative on ties). One sample ≡ the Phase 2B decision rule.

**Why the radius rule (proof sketch).** A sample's decision depends only on (choice, p_choice) against a cut, and the
choice is the argmax (enforced). A per-label perturbation of max size δ changes the decision only if it moves p_top across
the cut (|p_top − cut| ≤ δ) or swaps the argmax (p_top − p_2nd ≤ 2δ). So `r = min(|p_top − cut|, (p_top − p_2nd)/2)` is
exactly the smallest decision-changing perturbation; resampling is useful iff r is within the noise. The old trigger mixed
radius 0.15 (band) with 0.075 (margin) and ignored the cut on many-way questions. With all cuts at 0.5 the margin term is
provably redundant (above the cut margin/2 ≥ p−0.5; below it every swap still rejects) — a test pins `CUTS == 0.5` because
a cut below 0.5 makes the margin term binding. ε = 0.10 = measured p99 of |p_i − p_j| (82,950 sample pairs).

## 5. Offline replay predictions (PREDICTED, `offline-replay.json`)

Simulator: the real `DefectDetector` against a replay client that serves cached answers per (digest(state), digest(question)).
Self-checks: replaying each run's raw answers through its own code reproduces **300/300** cases byte-for-byte (both runs);
baseline answers with the router disabled reproduce `b129dbd` exactly (0.6167, 209/58/86, 1,573 calls, $0.529).

| | exact | TP/FP/FN | src recall | overreach | calls | $ / val pass |
|---|---|---|---|---|---|---|
| baseline `b129dbd` (MEASURED) | 0.6167 | 209/58/86 | 0.8852 | 0.1304 | 1573 | 0.529 |
| current `2d9216c` (MEASURED) | 0.5700 | 201/61/94 | 0.7869 | 0.1304 | 2141 | 0.513 |
| **redesign**, gate-sample rotation 0/1/2 | **0.620 / 0.617 / 0.620** | 209/56/86 · 208/57/87 · 209/56/86 | **0.8852** | **0.087** | ~1390 | **≈ 0.258** |

- Cost: ledger least-squares fit over 1,573 real responses (2,149 tok/call + 207 tok/question, $0.042/M) → **≈ 2.05× cheaper**. Gate questions 41,475 → ~11,200.
- Exactness: gate decisions exact (3 cached samples). ~1,200 defect/evidence resample questions have no cached second sample; the replay uses the single cached sample there, so live voting can change a few borderline decisions (on Phase 3 answers this kind of voting moved exact by up to ±2pp while removing a 3.6pp sample-choice swing).
- Flip rate: gate component = 1/300 cases (B09-005) across sample rotations. Gate decision disagreement with a full 3-sample pool: single sample 0.92% → radius kernel 0.007% (×130). Defect/evidence components can only be measured live.
- Accuracy target 0.68–0.72: **not supported by offline evidence.** The redesign recovers the regression and ties/edges the baseline; beating it materially requires attacking the baseline clusters in §2 (prompt/rule work), which needs live A/B under a budget this campaign no longer has.
- 3× cost: not reachable without shrinking the model-visible context, which is exactly the change this autopsy shows shifts answers.

## 6. Verification artifacts
- `pipeline/tests/test_reliability_redesign.py` — seeded fuzzers (multiset invariance, radius soundness per stage and for random cuts, single-sample equivalence), exhaustive tie grid, **exhaustive state chart: 2,880 worlds × 6 pairs** checked against an independent oracle, provider faults at every stage, byte-identical determinism, router never asserts a verdict, holdout guards (no `holdout-access.jsonl` in any cache; tune runs cannot create one).
- `pipeline/tests/test_reliability_failbefore.py` — 6 regression proofs; **6/6 fail on `2d9216c`, 6/6 pass now** (`failbefore-passafter.txt`).
- Mutation check (`mutation-report.txt`): **10/10 mutants caught** (radius, gate absent rule, soundness check removed, tie handling, extra state key, argmax check, margin term, cut moved, separate resample calls, order-dependent mean).
- Suites: unit tier 983 passed / 0 failed / 0 skipped; postgres 137/0/0; vitest 20/0/0; Playwright e2e 18/0/0.
- Live probe (MEASURED, $0.0004): duplicate keys in one request are sampled independently (within-call spread 0.01–0.08 ≥ across-call 0.01–0.03).

## 7. Live confirmation plan (needs explicit approval)

Spent so far in D49: ≈ $3.33 + $0.0004. Remaining ≈ $0.67.

| Step | Command (key via Doppler, tune split only) | Projected | Cap |
|---|---|---|---|
| A. val run | `python -m pipeline.eval run --ids <300 val ids> --budget-usd 0.35 --max-calls 2000 --cache .cache/contract-eval-redesign` then `score` + `gate judge` vs baseline | ≈ $0.26 | $0.35 |
| B. injection fixtures | stress live on the 5 `pi_*` fixtures | ≈ $0.03 | $0.05 |
| C. flip (optional) | `python -m pipeline.eval.stress --mode live --repeats 3 --limit 50 --budget-usd 0.15` | ≈ $0.13 | $0.15 |

A+B ≈ $0.29 (caps $0.40); A+B+C ≈ $0.42 (caps $0.55). The ledger reserves a conservative upper bound per call, hence caps above projections.
