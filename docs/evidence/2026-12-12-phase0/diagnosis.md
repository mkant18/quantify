# Phase 0 dev-fast recall diagnosis (offline, zero API calls)
Source: `diagnose.py` over passes/{main,cand}-devfast-{1,2} (150 tune cases/pass). Numbers = arm means per pass, exact-cases / FP / FN. Unit for causes = (key, cand pass) instance, 2 cand passes.
Replay engine self-check: re-deciding recorded answers at the recorded config reproduces every finding status and evidence span in all 4 passes (600 cases).

| arm | exact | FP | FN |
|---|---|---|---|
| main recorded | 86.5 | 39.5 | 43 |
| cand recorded | 91 | 32.5 | 52.5 |
Case-bootstrap cand-main per pass: FN +9.5 [3, 16.5], FP -7 [-15, 0.5], exact +4.5 [-2, 11] (not scenario-clustered, so optimistic).

## Q3 noise (key flips between passes, TP+FP): main1/main2 17 keys (13 cases); cand1/cand2 16 (12 cases); main vs cand 35-42. FN per pass main 43/43, cand 51/54: the FN rise is outside within-arm spread; FP drop is partly noise-sized.

## Q1 cand misses of keys main found (28 instances = 14/pass)
| stage that demoted | n | rules | fix |
|---|---|---|---|
| dedupe | 9 | WARRANTY_REMEDY 6, REC 2, COC_REORG 1 | 2 (2-cycle collapse) |
| reason unsubstantiated | 6 | COC_TRANSITION 4, TERM_CURE 2 | 1 |
| location (cut ~0.39-0.45, prompt unchanged) | 6 | PAYMENT_DUE 2, TERM_CURE 2, CONF_IP_SURV 1, RESTR_SCOPE 1 | none (noise; p_loc 0.43-0.50) |
| consolidate | 4 | COC_REORG 4 | 3 (contrast) |
| defect cut | 3 | REC 2, COC_REORG 1 | none (noise; P(defect) 0.48-0.49 vs main 0.47-0.54) |
Reverse (main missed, cand found): 6 (prune 4, location 2). Reason cases sit near the cut: P(rule_reason) cand 0.34-0.46 vs main 0.50-0.62 (A-1023, A-h11T-026 COC_TRANSITION; B-0285 TERM_CURE), 5 samples each. Over all defect positives P(rr)<0.5: gold-pos 11% cand vs 8% main; gold-neg 48% vs 37%.
Demotions per pass, gold-pos lost / gold-neg removed: reason main 9.5/66.5, cand 13/85; dedupe 3/8 vs 7.5/16.5; consolidate 2/9.5 vs 4/4.5; select 1/14 vs 1/12.5.

## Q2 FPs
- Removed vs main (38 instances): dedupe 12 (COC_TRIGGER 4, WARRANTY 4, REC 3), reason 11 (REC 10; fix 1), select 5, consolidate 5 (COC_REORG), other 5. REC FP drop is the reason prompt, not the contrast (select removed 1 REC).
- COC_TRIGGER FP 6.5 -> 8.5: A-h07T-003, A-h09T-002, A-h10T-027 (gold COC_REORG/NOTICE) are FP in both cand passes; main demoted them via consolidate (5 of 6) / select (1). Pair COC_REORG@c2 vs COC_TRIGGER@c1: main picks REORG at P 0.74-0.76; cand picks TRIGGER at 0.65-0.70. Consolidate pairs with exactly one gold side: picked gold 7/11 main vs 0/10 cand; select_rules picks a gold rule 21/29 main vs 15/27 cand. Cause = fix 3 (schema_contrast). Same flip loses the COC_REORG TPs above.

## Q4 offline counterfactuals (valid: dedupe variants, reason on recorded P(rr), select/consolidate off or recorded answers)
| variant | exact | FP | FN |
|---|---|---|---|
| cand answers, main dedupe | 87.5 | 39.5 | 47.5 |
| cand answers, shipped dedupe (=recorded) | 91 | 32.5 | 52.5 |
| main answers, shipped dedupe | 89 | 31.5 | 48 |
| main answers, 2-cycle collapse only / margin 0.15 only | 88 / 86.5 | 36 / 39.5 | 48 / 43 |
| cand, 2-cycle winner = later clause | 91 | 33.5 | 48.5 |
| main, 2-cycle winner = later clause | 89 | 32.5 | 43 |
| cand, consolidate off | 91 | 34 | 48.5 |
| cand, main's select/consolidate answers where asked (approx) | 91 | 33 | 50.5 |
| cand, P(rr)>=0.45 strict / optimistic | 91 / 90.5 | 33 / 36.5 | 52 / 52 |
| cand, P(rr)>=0.40 strict / optimistic | 91 / 88.5 | 34 / 40 | 51.5 / 51.5 |
Not replayable: reason/contrast prompt text effects. CUTS["reason"]=0.4/0.45 is a literal no-op: 0 of 1184 recorded reason answers have choice rule_reason below 0.5, so an explicit P(rr) threshold was replayed instead. "Strict" keeps cases whose select/consolidate question set changed as recorded; "optimistic" assumes no demotion. Two-cycle policy: in 1-gold 2-cycles the later clause is gold 12/12 (cand), 13/13 (main); the stronger clause only 4/12, 3/13. Margin 0.15 changes nothing on these passes. Any value chosen here is tuned on dev-fast and must be confirmed on val-2.

## Q5 Recommendation (ranked)
1. Keep dedupe, but make the 2-cycle winner the later clause, not the stronger: same exact (91), FN -4/pass (-5 on main answers), FP +1. Largest single FN source (about 5 of the 9.5 FN rise).
2. Revert fix 3 (schema_contrast) to the main text, then verify live: consolidation picks gold 0/10 under it and it causes the COC_TRIGGER FP rise and 4 COC_REORG losses; the claimed REC benefit did not come from it. Offline estimate only FN -2, FP +0.5, exact flat (approximation).
3. Keep fix 1 (reason prompt): removes ~18.5 FP/pass at a cost of ~3.5 TP/pass (REC FP 13 -> 6.5). Do not lower the cut (no-op; explicit P(rr)>=0.45 adds at most +0 to +1.5 exact and +0.5 to +4 FP). Residual COC_TRANSITION/TERM_CURE losses need a prompt tweak, live-tested.
4. Keep fix 4 (transport only) and margin 0.15 (no effect observed).
Unanswerable offline: prompt wording effects, and 2 passes per arm leave the location/defect-cut losses indistinguishable from noise.
