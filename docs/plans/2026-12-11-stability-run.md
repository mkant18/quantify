# Stability run: is the redesign's −2.7pp val gap noise? (design, 2026-12-11)

Status: **run 2026-12-11, verdict NOISE** (Δ −1.1pp, CI [−4.0, +1.2]pp; $0.3105). Results: `docs/evidence/2026-12-11-phase3-val/README.md` § Stability run.

## Question
On val, the live redesign (`2db8007`) scored 0.590 exact against the baseline's (`b129dbd`) 0.6167, and the gate failed: paired lower bound −5.0pp.
The two disagree in 22 of 300 cases, roughly the size of the noise between two runs of the same code (≈21, inferred from the Phase 3C 3-pass flip rate of 0.105).

The split was 8 exact cases lost against 2 gained. One pass cannot tell:
- **H0 (noise):** the gap is Jev sampling noise. The redesign matches the baseline at 2.09× lower cost.
- **H1 (systematic):** the redesign loses accuracy, most likely because it resamples less (gate: 3 samples on 910 of 9,414 questions, against always 3 in the baseline).

It also measures the redesign's flip rate, which the brief targets below 0.02 and has never been measured live.

## Design
- **Cases:** 50 val ids from the tune split (`stability-ids.json`), chosen with no new spend:
  - **D (22):** every val case where the two codes' present-finding sets differed in the val run. All of the gap lives here.
  - **R (28):** the first 28 of the other 278 val ids, ordered by sha256(id). Deterministic, with no seed to tune.
- **Arms:**
  - **Redesign:** `2db8007`, current tree, 3 fresh passes.
  - **Baseline:** `b129dbd`, from the `/tmp/q-baseline` worktree, 2 fresh passes.
  - The passes alternate R, B, R, B, R, so a budget halt still leaves paired data.
- **Fresh passes only:** `stability.py` calls `DefectDetector.analyze` directly, with no per-case cache.
  - The val-run passes are not used for inference: D was selected on them, so reusing them would bias the result (regression to the mean).
- **Estimator:** each per-case quantity is averaged within its stratum, then weighted D 22/300 and R 278/300 to give a full-val estimate.
  - CI: 10,000-sample paired bootstrap, resampled within each stratum, seed 0.
- **Budget:** one shared ledger for both arms, so there is one hard cap.
  - `pipeline/eval/budget.py`, `systemone.py` and `common.py` are identical in both trees.
  - Cap $1.20 = expected $0.30 + one worst-case pre-call reservation (≈$0.84).
  - Max 2,000 calls. Every call goes through `make_client`.

## Projected spend
Each arm's share of the val-run cost on these 50 cases, weighted by document length × calls:

| Arm | Passes | Expected |
|---|---|---|
| Redesign | 3 | $0.127 |
| Baseline | 2 | $0.177 |
| **Total** | | **≈$0.30** (about $0.11 of the D49 ceiling left afterwards) |

A cheaper variant runs the baseline on D only: about $0.21. Its estimate on R then assumes the baseline's R behaviour from the val pass, which is a weaker test.

## Decision rules (fixed before any data, coded in `analyze_stability.py`)
Let Δ be the stratified mean of per-case exact, redesign minus baseline, over fresh passes.

| Outcome | Rule | Action |
|---|---|---|
| NOISE | 95% CI contains 0 and abs(Δ) ≤ 1.5pp | Accept the redesign as parity at 2.09× cheaper. Next accuracy work goes to the baseline error clusters (noul-no 25 FN, reason 21, gate not_applicable 14; sibling-rule FPs 24/63). |
| SYSTEMATIC LOSS | CI upper bound < 0 | Compare stage flip rates between arms. If the gate flips more, test a larger radius or always resampling the gate offline (cost model) before any more live spend. |
| INCONCLUSIVE | anything else | Report the bound. No more spend under D49. |
| SYSTEMATIC GAIN | CI lower bound > 0 | Re-run the gate on full val under a new budget. |

Flip rate, reported for both arms:
- **Pairwise disagreement:** the probability that two passes differ. It is comparable across arms with different pass counts.
- **Any-flip over all passes.**
- **Per-stage decision flip rate** (redesign only), to show which stage carries the noise.

Target: redesign pairwise disagreement below 0.02. If the baseline flips as much, the floor is Jev's unseeded sampling, not the aggregation code.

## Power (honest limit)
With 50 cases and 3 or 2 passes, the dry-run CI width on the same estimator is about 4pp. This run can separate a systematic loss of 4pp or more from noise. It **cannot** resolve a 1–2pp effect, and the INCONCLUSIVE row exists for that case.

## Verified at $0
- **Replay check:** `stability.py --replay` serves the saved ledger responses by request hash. It reproduced the val-run findings exactly on all 50 cases, for both arms (0 differing cases each).
- **Analyzer self-test:**
  - Identical passes give a flip rate of 0.
  - On the val replays, the stratified estimator recovers the full-val gap exactly (−2.0pp exact-set), which confirms the D/R sampling does not bias the estimate.
- **Halted pass:** it writes a partial file and exits non-zero; the analyzer uses complete passes only.
- **Holdout guard:** checked before and after the run, in both caches.

## Run
`bash stability_live.sh` (scratchpad, copied to `docs/evidence/2026-12-11-phase3-val/stability/` with the results), then append `analysis.json` and the verdict to the evidence README.

Ids: D = A-0014, A-1027, A-2020, A-2026, A-6016, A-6052, A-h07T-002, A-h07T-014, A-h08T-033, A-h09T-019, A-h10T-023, B-0004, B-0205, B-0210, B-0277, B-0302, B-0513, B-0516, B-t07F-004, B-t07F-016, B10-014, B12-016; R = B12-001, A-1021, A-h11T-030, A-1041, A-2032, B-t07F-012, B10-018, B10-044, A-h10T-007, A-h10T-048, B-0300, B-0290, B-t07F-024, B-0236, B12-023, B-0643, A-2033, A-h12T-001, A-6040, A-h12T-005, B-0115, B-0273, B09-020, B10-035, A-h11T-003, A-2021, B-t08F-026, A-4044.
