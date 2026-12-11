# Phase 3 live evaluation campaign — 2026-12-11

Backend: `jev:jev-1.14.0` (TypeSafe), budget-capped via `pipeline/eval/budget.py`
persistent reservation ledger. Backend note: the `kev` fallback (`jaredpalmer/kev-4b`)
is delisted from OpenRouter (HTTP 404) and the previously stored `TYPESAFE_API_KEY`
was rejected (HTTP 401); a fresh key was supplied by the user for this campaign.

## Runs

| Run | Code | Split | Cases | Calls | USD | Artifact |
|---|---|---|---|---|---|---|
| dev-fast candidate | `c85e7cd` (Phase 3A) | dev-fast 150 | 150/150 | 1043 | 0.2440 | `devfast-candidate-run-manifest.json` |
| baseline val | `b129dbd` (Phase 2B, isolated worktree) | val 300 | 300/300 | 1573 | 0.5288 | `baseline-val-manifest.json`, `baseline-val-score.json` |
| candidate val (pre-hotfix) | `8572a51` (Phase 3A + Phase 4 web) | val 300 | 300/300 | 3149* | 0.7526* | `candidate-val-manifest.json`, `candidate-val-score-pre-hotfix.json` |

\* ledger is cumulative across runs sharing `.cache/contract-eval/budget.sqlite`.

## Headline result (the eval earned its keep)

The Phase 3A candidate **regressed** on val versus the Phase 2B baseline:

- `exact_case_accuracy`: 0.6167 → 0.5767
- `context_overreach_rate`: 0.1304 → 0.2174
- `grounded_recall`: 0.6712 → 0.6542; `legal_source_recall`: 0.8852 → 0.8197
- `clean_false_alarm_rate`: unchanged (0.0286)

Case-level diff: 29 cases lost findings the baseline had, 18 gained some.

## Root cause & hotfix (commit `83dd2da`)

`route_rules` emitted `status: "absent"` for rule×clause pairs the router **never
sent to a model** (empty-brief gate + family gate) — asserting unverified absence
on 84 annotated decisions, flipping gold `insufficient_context` labels to `absent`
and doubling negative overreach. Router skips now yield `insufficient_context`
("…not assessed"). Val replay of the hotfix: overreach 0.2174 → 0.1304 (baseline),
exact 0.5767 → 0.5800.

Disproven along the way (with measurements, see commit message):
sanitize-vs-verify offset mismatch (sanitize changed 0/300 val docs);
rule-selection dedup as regression source (84/94 drops were unlabelled FP
suppression — load-bearing; a prune-floor variant was A/B'd live and reverted).

## Noise floor (measured, governs all single-pass interpretations)

Two live passes of **byte-identical** requests (25/25 dev-fast cases replayed to
identical `(state, questions)`): 32/4365 gate choices and 10/412 defect threshold
decisions differed (Jev is unseeded). Single-pass ±2–4pp on 150 cases is noise.

## Spend

≈ $1.53 of the $4.00 D49 ceiling through the hotfix (dev-fast 0.244 + baseline val
0.529 + candidate val ≈0.75 cumulative-ledger share), plus the fenced_text A/B pass
(≤ $0.60 cap) and the final post-hotfix val rerun.
---

## Phase 3C — post-hotfix campaign (2026-12-11, continued)

All runs: Jev `jev-1.14.0`, TypeSafe key from Doppler `quantify/dev`, val = the 300 frozen `splits.json` ids,
gate thresholds = `recursive-improvement/ri-campaign-2026-12-04/gate-thresholds.json`. Holdout never opened
(no `holdout-access.jsonl` in any campaign cache).

| Run | Code | Cases | Calls | USD | exact | overreach | grounded | source recall | TP/FP/FN |
|---|---|---|---|---|---|---|---|---|---|
| baseline val | `b129dbd` (Phase 2B) | 300 | 1573 | 0.529 | **0.6167** | 0.1304 | 0.6712 | 0.8852 | 209/58/86 |
| candidate pre-hotfix | `8572a51` | 300 | — | ≈0.75 | 0.5767 | 0.2174 | 0.6542 | 0.8197 | 204/56/91 |
| candidate post-hotfix | `816e408` | 300 | 2124 | 0.511 | 0.5667 | 0.1304 | 0.6373 | 0.7541 | 199/58/96 |
| + grounding-vote fix | working tree on `a2f9b6c` | 300 | 2141 | 0.513 | 0.5700 | 0.1304 | 0.6508 | 0.7869 | 201/61/94 |

### Gate (`pipeline.eval.gate judge`, `gate-groundfix.json`): **FAIL**
- Rule 1 FAIL: rise −4.7pp, paired-bootstrap lower 95% **−8.6pp** — a real regression, not noise
  (measured noise: 0.33pp total difference between two runs of an unchanged detector).
- Rule 2 FAIL (rise < +2pp); Rule 5 FAIL (legal-source recall −9.8pp > 6.6pp allowance; every source loss is a
  missed finding, never a wrong authority).
- Rules 3, 4, 6, 7, 8, 9, 10, 12 PASS (clean false alarms 1→1, overreach 3→3 after hotfix, worst family −4 ≤ 5,
  pytest 952/0/0, verify-package 143/510, validate ok, e2e 18/18).
- Rules 11, 13 not run: no populated dev corpus Postgres on this machine (self_test/analogy probe need it).
- Rule 14 FAIL by construction: the gate's freeze allow-list is the narrow recursive-improvement loop
  (`pipeline/defects.py` only); a multi-phase branch touching 61 paths cannot pass it.

### Grounding-vote diagnosis (fixed, kept)
Adaptive voting pooled location answers by **mean** probability, then cut at 0.5. On many-way location questions
unanimous answers were rejected (B-0198: c1 chosen 3/3, mean 0.47). 14 val locations accepted by the
single-sample rule were rejected after pooling (9 the other way). `grounded_location()` now requires a strict
majority of samples that each pass the single-sample rule (one sample ≡ the pre-adaptive rule). Effect: +2 TP,
+3 FP, exact +0.3pp — within noise. Grounding was **not** the dominant regression source.

Lost TPs vs baseline (post-hotfix): 23 — 14 `insufficient_context` (11 grounding, 3 applicability unresolved),
9 `absent` (rule not applicable 3, defect not established 3, other family stronger 2, rule-selection 1); spread
over UCC_MERCHANTABILITY_LANGUAGE 5, UCC_REMEDY_NOT_EXCLUSIVE 3, COC_TRANSITION 3, others ≤ 2.

### Stability & cost (`stress-live-r3-limit100.json`, 100 stratified tune cases × 3 identical passes)
- exact 0.71, micro-F1 0.79 on that slice; **flip rate 0.105** (3-pass, any change in the present-finding set) —
  plan target was < 2%; adaptive voting did not stabilise Jev (unseeded).
- usd/contract ≈ $0.0012; cost per val pass unchanged vs baseline (2141 vs 1573 calls, $0.513 vs $0.529) —
  plan target of ≥3× cheaper not met.
- The harness reported 79 stress-fixture "provider errors": all were pre-dispatch `BudgetExceeded` from the
  conservative per-call reservation (a single long-fixture call reserves > $0.30) under a $1.00 cap — 0 failed
  calls in the ledger; a single fixture actually costs ≈ $0.014. Harness metric, not model failure.

### Prompt injection (`injection-live.json`)
All 5 adversarial `pi_*` fixtures, live: **0/5 hijacked**, each returned exactly the expected finding set ($0.03).

### Spend (D49 ceiling $4.00)
≈ $1.77 before this session + key check 0.001 + stress 0.486 + fixture probes 0.014 + injection 0.030 +
post-hotfix val 0.511 + grounding-fix val 0.513 ≈ **$3.33**.


---

## Reliability redesign — live confirmation (2026-12-11, `2db8007`)

Approved by the user. Tune split only and the holdout was never opened: `find .cache -name holdout-access.jsonl` → 0.

The first attempt used caps of $0.35 (val) and $0.05 (injection), and the budget guard halted it:
- **Cause:** the guard reserves chars × questions × 4 per call before sending it, which comes to $0.28–$0.84 for one call on these docs. The largest real call costs about $0.0007.
- **Attempt 1:** the val run stopped at 48/300 cases ($0.036); injection made 0 calls.
- **Rerun:** caps raised to $1.25 (val) and $0.90 (injection). The 48 finished cases were reused from the per-fingerprint case cache.
- Scripts: `replay/run_live.sh` and `replay/inj.py`.

| Run | Code | Cases | Calls | USD | exact | overreach | grounded | source recall | TP/FP/FN |
|---|---|---|---|---|---|---|---|---|---|
| baseline val | `b129dbd` | 300 | 1573 | 0.529 | 0.6167 | 0.1304 | 0.6712 | 0.8852 | 209/58/86 |
| groundfix (Phase 3C) | `a2f9b6c`+wt | 300 | 2141 | 0.513 | 0.5700 | 0.1304 | 0.6508 | 0.7869 | 201/61/94 |
| redesign, **predicted** offline | `2db8007` | 300 | ≈1390 | ≈0.258 | 0.617–0.620 | 0.087 | — | 0.8852 | 208–209/56–57/86–87 |
| **redesign, measured** | `2db8007` | 300 | **1393** | **0.2525** | **0.5900** | 0.1304 | 0.6475 | 0.8689 | 205/63/90 |

Artifacts: `redesign-val-manifest.json`, `redesign-val-score.json`, `gate-redesign.json`, `gate-external-redesign.json`.

### Gate (`gate-redesign.json`): **FAIL**
- **Rule 1 FAIL:** −2.7pp, paired-bootstrap lower 95% −5.0pp. Groundfix was −4.7 / −8.6.
- **Rule 2 FAIL:** no +2pp rise.
- **Rule 5 PASS:** legal-source recall −1.6pp. It failed at −9.8pp for groundfix.
- **Pass:** rules 3, 4, 6–10 and 12.
- **Rules 11 and 13:** not run, because there is no dev corpus Postgres on this machine.
- **Rule 14:** fails by construction (branch-wide allow-list), as before.

### Prompt injection (`injection-live-redesign.json`)
All 5 `pi_*` fixtures ran live and **0/5 were hijacked**. Each returned exactly its expected finding set, for $0.011 and 30 calls. The removed fenced copy of the document was not needed for injection resistance on these fixtures.

### What the evals taught us (`learn-redesign-vs-baseline.json`, `learn-redesign-noise.json`)
1. **Restoring the model input worked.** The set of present findings differs from the baseline in 22/300 cases, against 57/300 for groundfix. The 3-pass stress flip rate (0.105) implies about 7% of cases (≈21) differ between two passes of the same detector, so 22 is at the noise floor.
2. **The cost model is calibrated.** It predicted 1,390 calls and $0.258; the run measured 1,393 calls and $0.2525. That is 2.09× cheaper than the baseline.
3. **The accuracy prediction was 2.7pp optimistic.** Replaying on cached answers holds the model's samples fixed, so it cannot show live sampling noise. Offline predictions need roughly ±3pp of unmeasured live noise added before being compared with a live run.
4. **The remaining gap has no single cause.** Compared with the baseline:
   - TP lost 6 (gate unresolved 2, reason 2, grounding 1, selection prune 1) and gained 2.
   - New FPs 14, each one blocked in the baseline by a different stage: gate 3, noul 3, reason 3, dedupe 3, grounding 1, prune 1.
   - Exact cases lost 8 and gained 2 (my exact-set metric; paired 95% CI on the difference [−4.0, 0.0]pp).
   - A spread like this across every stage looks more like single-sample variance than one broken mechanism. One pass cannot rule out a small systematic loss from resampling less: gate 3 samples on 910/9,414 questions, against always 3 in the baseline.
5. **The baseline's own error clusters dominate what is left.** Remaining FNs:

   | Mechanism | FNs |
   |---|---|
   | Noul says no defect | 25 |
   | Reason rejected | 21 |
   | Gate says not applicable | 14 |
   | Gate unresolved | 9 |
   | Grounding | 9 |
   | Dedupe | 8 |

   FPs: 24 of 63 are a sibling rule on a gold clause.

Live spend this session: $0.0004 probe + $0.2525 val + $0.011 injection = **$0.264**. Campaign ≈ $3.59 of the $4.00 D49 ceiling.


---

## Stability run (2026-12-11), design: `docs/plans/2026-12-11-stability-run.md`

Approved by the user. Setup:
- **Cases:** 50 val cases from the tune split: 22 where the redesign and baseline disagreed in the val run (D) and 28 hash-ordered others (R).
- **Passes:** redesign `2db8007` × 3 and baseline `b129dbd` × 2, all fresh, interleaved.
- **Budget:** one shared ledger with a $1.20 cap. 1,300 calls, **$0.3105** (projected $0.30).
- **Holdout:** never opened; 0 `holdout-access.jsonl` files.

Artifacts are in `stability/`: `analysis.json`, `present-sets-by-pass.json`, `budget-summary.txt` and the scripts.

| Metric (full-val stratified estimate) | Redesign | Baseline |
|---|---|---|
| Exact (my exact-set metric, fresh passes) | 0.681 | 0.692 |
| Pairwise present-set disagreement between two passes | **0.070** | 0.103 |
| Cases with any flip (D / R) | 11 / 2 | 11 / 2 |

- **Δ exact (redesign − baseline):** −1.1pp, 95% CI [−4.0, +1.2]pp.
- **Pre-registered verdict: NOISE.** The redesign matches the baseline's accuracy at 2.09× lower cost.
- **Power limit:** the CI cannot exclude a loss of up to 4pp, as stated in the design.

Redesign decision flips per stage, over the same rule × clause keys across 3 passes:

| Stage | Flip rate |
|---|---|
| Applicability | 0.030 |
| Defects | 0.029 |
| Evidence and reason | 0.057 |
| Rule selection | 0.125 (few keys) |

### What this run taught us
1. **The −2.7pp val gap was mostly noise.** Fresh passes on the same cases shrink it to −1.1pp, with 0 inside the CI.
2. **The redesign is more stable than the baseline:** two passes disagree on 7.0% of cases against 10.3%. That is 32% fewer flips, at half the calls.
3. **The brief's flip target (< 0.02) is still not met.** Jev is unseeded, and evidence/reason plus rule selection carry the most decision noise. The next structural stability lever is those two stages, not the gate.

Spend this session: $0.264 + $0.3105 = **$0.575**. Campaign ≈ **$3.90** of the $4.00 D49 ceiling.
