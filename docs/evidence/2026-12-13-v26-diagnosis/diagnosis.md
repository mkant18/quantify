# defects-2.6 diagnosis (offline, dev-fast + dev-wide)

Zero model calls; only tune-split dev-fast (150) and dev-wide (300) cases and gold. Reproduce: `PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-13-v26-diagnosis/diagnose_v26.py`. Replay engine reproduces every recorded finding of all 600 cand case-passes (self-check) and the recorded exact counts (111/111/202).

## 1. Where the gap is

| pass | exact | main arm | cand gained / regressed vs main |
|---|---|---|---|
| devfast 1 | 111/150 (74.0%) | 87 | +26 / -2 |
| devfast 2 | 111/150 (74.0%) | 86 | +27 / -2 |
| devwide | 202/300 (67.3%) | 165 | +46 / -9 |

Post-answer logic over the recorded model answers can move dev-wide by at most about +5 pp (section 4); the 88% target is about 21 pp away, so most of the gap needs model answers to change (prompt/question work, live calls).

## 2. Stage attribution of every non-exact case

Counts are issues (an exact-case failure can carry several). FN = gold-present key not in output, attributed to the first stage that dropped it; FP = extra present key, attributed to its mechanism and weakest stage margin.

| tag | devfast 1 | devfast 2 | devwide |
|---|---|---|---|
| FN:defect_below_cut | 12 | 11 | 17 |
| FP:rule_swap_same_clause | 6 | 5 | 17 |
| FP:anchor_swap | 4 | 4 | 8 |
| FN:consolidate | 2 | 2 | 10 |
| FN:gate_na | 4 | 4 | 7 |
| FP:extra_in_faulty_case | 3 | 4 | 7 |
| WRONG_EVIDENCE:evidence | 2 | 4 | 8 |
| FN:reason_reject | 6 | 4 | 3 |
| FP:sibling_rule_same_clause | 4 | 4 | 5 |
| FN:loc_ungrounded | 0 | 1 | 7 |
| FN:prune_family | 1 | 0 | 5 |
| FN:anchor_swap(dedupe) | 3 | 3 | 3 |
| FN:select_rules | 1 | 1 | 4 |
| FN:gate_probe_ic | 0 | 0 | 5 |
| STATUS:gold_absent_pred_insufficient_context@loc_ungrounded | 0 | 0 | 3 |
| FP:duplicate_same_rule_other_clause | 0 | 0 | 3 |
| FN:gate_abstain_absent | 0 | 0 | 3 |
| FP:context_case_flag | 0 | 0 | 3 |
| FN:router_family_gate | 0 | 0 | 3 |
| FP:clean_case_flag | 1 | 1 | 1 |
| STATUS:gold_absent_pred_insufficient_context@gate_probe_ic | 0 | 1 | 2 |
| STATUS:gold_absent_pred_insufficient_context@router_family_gate | 0 | 0 | 2 |
| FN:anchor_swap(loc_ungrounded) | 0 | 0 | 1 |
| STATUS:gold_insufficient_context_pred_absent@defect_below_cut | 0 | 0 | 1 |
| FN:anchor_swap(select_rules) | 0 | 0 | 1 |
| FN:anchor_swap(gate_probe_ic) | 0 | 0 | 1 |
| FN:anchor_swap(defect_below_cut) | 0 | 0 | 1 |
| FN:anchor_swap(consolidate) | 1 | 1 | 0 |
| FN:anchor_swap(prune_family) | 0 | 0 | 1 |

FN probability at the failing stage (mean over keys, devwide / devfast pass 1): 
- devwide: defect_below_cut n=18 mean miss 0.16 max 0.34; gate_abstain_absent n=3 mean miss 0.09 max 0.14; gate_na n=7 mean miss 0.22 max 0.38; gate_probe_ic n=6 mean miss 0.02 max 0.03; reason_reject n=3 mean miss 0.13 max 0.24
- devfast: defect_below_cut n=12 mean miss 0.15 max 0.38; gate_na n=4 mean miss 0.17 max 0.23; reason_reject n=6 mean miss 0.19 max 0.46

Near-cut FN (within .05 of the cut): A-2009 COC_TRANSITION/defect_below_cut 0.49, A-3002 COC_REORG/defect_below_cut 0.45, A-4029 CONF_IP_RIGHTS_MISMATCH/gate_probe_ic 0.47, A-h08T-032 CONF_IP_SURVIVAL_CONFLICT/gate_probe_ic 0.49, A-h11T-019 COC_DISCRETION/gate_probe_ic 0.48, B-0240 UCC_REMEDY_NOT_EXCLUSIVE/gate_probe_ic 0.48, B-0257 RESTRICTION_EXCEPTION_CONFLICT/defect_below_cut 0.49, B-0285 TERM_CURE_CONFLICT/defect_below_cut 0.48, B-0301 RESTRICTION_SCOPE_MISMATCH/reason_reject 0.50, B-0304 RESTRICTION_EXCEPTION_CONFLICT/defect_below_cut 0.48, B-t07F-009 UCC_REMEDY_NOT_EXCLUSIVE/gate_probe_ic 0.47, B-t08F-028 RESTRICTION_EXCEPTION_CONFLICT/gate_probe_ic 0.47, B09-016 TERM_NOTICE_MISMATCH/defect_below_cut 0.50, B09-024 INDEMNITY_CONTROL_CONFLICT/defect_below_cut 0.48, B12-034 TERM_CURE_CONFLICT/reason_reject 0.50

FP margins: most extra flags are not marginal. Weakest-stage margin <= .05 (reason stage vs the .90 unscreened cut) occurs for:
A-8036 CONF_IP_RIGHTS_MISMATCH location +0.01, A-h12T-018 RESTRICTION_EXCEPTION_CONFLICT reason +0.04, B-0304 RESTRICTION_EXCEPTION_CONFLICT location +0.02, B-0648 DISPUTE_FORUM_MISMATCH reason +0.05, B-t07F-009 UCC_REMEDY_NOT_EXCLUSIVE gate +0.00, B-t07F-032 TERM_NOTICE_MISMATCH reason +0.04, B-t08F-028 RESTRICTION_SCOPE_MISMATCH reason +0.02, B09-014 RESTRICTION_EXCEPTION_CONFLICT location +0.02, B10-028 RESTRICTION_EXCEPTION_CONFLICT reason +0.04, B11-039 LIAB_CARVEOUT_CONFLICT reason +0.01, B11-042 RESTRICTION_EXCEPTION_CONFLICT reason +0.00, B13-007 RESTRICTION_EXCEPTION_CONFLICT reason +0.00, B13-019 RESTRICTION_SCOPE_MISMATCH reason +0.04

## 3. Mechanism clusters (ranked by sole-cause cases, devwide; devfast pass 1 beside)

Sole = cases whose only issue tag is this cluster (fixing it makes the case exact). Class: **a** post-answer replayable, **b** prompt/question change (live calls), **c** gold/convention.

| cluster | class | devwide sole | devwide any | devfast1 sole | devfast1 any |
|---|---|---|---|---|---|
| FN:defect_below_cut | b | 15 | 17 | 7 | 12 |
| FN:consolidate | a | 8 | 10 | 2 | 2 |
| FN:loc_ungrounded | b | 6 | 7 | 0 | 0 |
| WRONG_EVIDENCE:evidence | b (span choice) | 5 | 8 | 2 | 2 |
| FN:gate_na | b | 5 | 7 | 3 | 4 |
| FP:sibling_rule_same_clause | c/b | 5 | 5 | 4 | 4 |
| FP:extra_in_faulty_case | b | 3 | 7 | 2 | 3 |
| FN:router_family_gate | b (router vocabulary + live) | 3 | 3 | 0 | 0 |
| STATUS:gold_absent_pred_insufficient_context@loc_ungrounded | a/b | 3 | 3 | 0 | 0 |
| FP:duplicate_same_rule_other_clause | c | 3 | 3 | 0 | 0 |
| FP:context_case_flag | b | 3 | 3 | 0 | 0 |
| FN:gate_probe_ic | b/a-hybrid | 2 | 5 | 0 | 0 |
| FN:reason_reject | b | 2 | 3 | 6 | 6 |
| STATUS:gold_absent_pred_insufficient_context@router_family_gate | a/b | 2 | 2 | 0 | 0 |
| FN:gate_abstain_absent | b | 1 | 3 | 0 | 0 |
| STATUS:gold_absent_pred_insufficient_context@gate_probe_ic | a/b | 1 | 2 | 0 | 0 |
| STATUS:gold_insufficient_context_pred_absent@defect_below_cut | a/b | 1 | 1 | 0 | 0 |
| FP:rule_swap_same_clause | c/b | 0 | 17 | 0 | 6 |
| FP:anchor_swap | c (anchor convention) | 0 | 8 | 0 | 4 |
| FN:prune_family | a/b | 0 | 5 | 0 | 1 |

Greedy oracle ladder (cumulative cases made exact if the cluster were perfectly fixed, ignoring that most need live answers):
- devwide (98 non-exact): defect_below_cut +15 > consolidate +8 > loc_ungrounded +6 > sibling_rule_same_clause +5 > WRONG_EVIDENCE:evidence +5 > gate_na +6 > extra_in_faulty_case +5 > rule_swap_same_clause +4 > prune_family +5 > gate_probe_ic +5
- devfast pass 1 (39 non-exact): defect_below_cut +7 > reason_reject +6 > rule_swap_same_clause +4 > gate_na +4 > sibling_rule_same_clause +4 > extra_in_faulty_case +3 > consolidate +2 > WRONG_EVIDENCE:evidence +2 > clean_case_flag +1 > prune_family +1

Dominant mechanism: drafting-conflict rules (TERM_CURE_CONFLICT, COC_REORG, RESTRICTION_EXCEPTION, INDEMNITY_CONTROL, UCC_REMEDY_NOT_EXCLUSIVE). The exception clause gets a low defect probability (noul .1-.5) while the gate p_assess is high; 14 of the 17 devwide defect_below_cut FNs are drafting rules that had an unresolved cross-clause candidate pair, i.e. the question is asked with the right pair but the model rates the clause consistent. Second: rule confusion inside one clause (COC_TRIGGER beside COC_DISCRETION/REORG/TRANSITION; RESTRICTION_* over-flag), the biggest FP source (22 devwide).

## 4. Counterfactual replay of post-answer logic (class a)

Strict = exact accuracy when every key the new logic needs was recorded (cases needing an unasked answer keep the recorded outcome); oracle = unasked keys resolved to gold (upper bound). Devfast = mean of 2 passes, devwide = 1 pass (1 case = .33 pp). Gains/losses are cases (avg per pass).

| change | devfast strict (oracle) | gain/loss | devwide strict (oracle) | gain/loss |
|---|---|---|---|---|
| recorded (replay at defaults) | 74.0 (74.0) | +0.0/-0.0 | 67.3 (67.3) | +0.0/-0.0 |
| consolidate off | 74.7 (74.7) | +2.0/-1.0 | 69.7 (69.7) | +8.0/-1.0 |
| reject (loc_ungrounded/reason) -> absent not IC | 74.0 (74.0) | +0.0/-0.0 | 68.0 (68.0) | +3.0/-1.0 |
| router family-gate skip -> absent not IC | 74.0 (74.0) | +0.0/-0.0 | 67.7 (67.7) | +2.0/-1.0 |
| unscreened drafting reason cut .95 | 74.0 (74.0) | +0.0/-0.0 | 68.3 (68.3) | +3.0/-0.0 |
| unscreened drafting reason cut .98 | 74.0 (74.0) | +0.0/-0.0 | 68.7 (68.7) | +4.0/-0.0 |
| probe defect_absent_cut .5 | 74.0 (74.0) | +0.0/-0.0 | 67.7 (67.7) | +1.0/-0.0 |
| defect cut .6 | 73.0 (72.7) | +0.0/-1.5 | 67.3 (67.3) | +5.0/-5.0 |
| reason cut .6 | 73.0 (72.7) | +0.0/-1.5 | 67.0 (67.0) | +3.0/-4.0 |
| dedupe_margin 0 | 73.3 (73.3) | +0.0/-1.0 | 67.3 (67.3) | +0.0/-0.0 |
| dedupe_margin .3 | 74.3 (74.3) | +0.5/-0.0 | 67.0 (67.0) | +0.0/-1.0 |
| pair-mass grounding off | 69.3 (69.3) | +0.0/-7.0 | 65.7 (65.7) | +0.0/-5.0 |
| select_rules off (harmful) | 63.3 (63.7) | +0.0/-16.0 | 56.7 (52.7) | +0.0/-32.0 |
| dedupe policy drafting_only | 71.3 (71.3) | +0.0/-4.0 | 65.0 (65.0) | +0.0/-7.0 |
| dedupe policy earlier | 68.0 (68.0) | +1.0/-10.0 | 59.0 (59.0) | +1.0/-26.0 |
| select_policy strength_all + consolidate off | 75.3 (75.3) | +4.5/-2.5 | 67.0 (67.0) | +10.0/-11.0 |
| STACK: consolidate off + reject->absent + unscreened .95 + probe .5 + router->absent | 74.7 (74.7) | +2.0/-1.0 | 72.0 (72.0) | +17.0/-3.0 |
| STACK without router->absent | 74.7 (74.7) | +2.0/-1.0 | 71.7 (71.7) | +15.0/-2.0 |
| STACK with unscreened .98 | 74.7 (74.7) | +2.0/-1.0 | 72.3 (72.3) | +18.0/-3.0 |

Reading: consolidate-off, reject-to-absent, unscreened cut .95 and router-skip-to-absent each help or are neutral on both disjoint splits; the stack gives +0.7 pp devfast and +4.7 pp devwide. The stack was chosen from a 144-config grid on the same data, so the single-knob lines are the more trustworthy numbers; treat +2 to +4 pp as the honest expectation. Pair-mass grounding, select_rules and the recorded dedupe policy are all load-bearing (turning them off costs 1.6 to 11 pp); they should not be loosened.

## 5. Stage separability (can any threshold do better?)

AUC of the recorded probability for gold-present vs other keys at that stage (higher = a cut alone can separate):

| stage prob | devfast AUC (pos/neg) | devwide AUC (pos/neg) |
|---|---|---|
| p_assess | 0.98 (135/4099) | 0.979 (293/8437) |
| noul | 0.811 (131/370) | 0.827 (283/681) |
| p_reason | 0.631 (119/127) | 0.749 (251/254) |
| loc_ptop | 0.666 (119/158) | 0.725 (259/319) |

The gate (p_assess) separates almost perfectly (AUC .98) so gate-NA FNs are tail cases; defect noul is decent (.81-.83) but 18 of 283 devwide gold keys sit below .5 (36 below .65) and the distribution of non-gold keys overlaps up to .8, so moving the cut trades FN for FP 1:1 (defect cut .6/.7 measured worse). Reason (.63-.75) and location (.67-.73) are weak discriminators: those stages need better questions, not different cuts.

## 6. Gold/convention review and strict-scoring ceiling

Scoring is strict: every gold label (including absent / insufficient_context), evidence overlap >=50% of each gold span, authority ids. Gold has at most 2 labels per case; only 1 gold label has >=3 evidence clauses and 57 have 2, so there is no large structural span ceiling.

| case | class | note |
|---|---|---|
| A-1033 | c | sibling-rule: model co-flags COC_TRIGGER with gold COC_DISCRETION on a single clause |
| A-8020 | c | extra PAYMENT_BASE_MISMATCH beside gold PAYMENT_DUE_CONFLICT on the same clause |
| A-h09T-010 | b | COC_DISCRETION with a rider carve-out in c2: model treats clause as consistent with the brief (noul low) |
| A-h10T-027 | c | extra COC_TRIGGER on the same clause as gold COC_REORG + COC_NOTICE |
| A-h10T-028 | c | model adds COC_DISCRETION on c2 beside gold COC_TRIGGER c1 (stacked definitional/operative clause) |
| B-0502 | b | UCC_REMEDY_NOT_EXCLUSIVE: schedule clause c2 creates a parallel remedy; noul low |
| B-0512 | b | same as B-0502 |
| B-t07F-025 | b | TERM_CURE_CONFLICT on c3 missed; model re-labels c3 as TERM_NOTICE_MISMATCH (rule swap) |
| B09-028 | b | TERM_CURE_CONFLICT: immediate-termination red alarm during the 12h cure, noul .12 |
| A-1003 | b | COC_REORG: exception clause c2 low noul |
| A-1006 | b | drafting-conflict exception clause, noul .16 |
| A-3020 | c | same: TRIGGER co-flag on a clause where gold is DISCRETION only |
| A-4034 | b | CONF_IP_SURVIVAL_CONFLICT: service-order close ends confidentiality; model finds no defect |
| A-6006 | c | same: TRIGGER co-flag, gold DISCRETION |
| A-h10T-040 | c | TRIGGER co-flag beside gold DISCRETION + NOTICE |
| A-h11T-012 | c | same as A-3020 |
| B-0313 | c | RESTRICTION_SCOPE flagged on c1 (gold) and also on c2 (the exception clause); duplicate other clause |
| B-0623 | c | same as B-0313 |
| B-0650 | c | gold insufficient_context, model says present; judgement on whether the brief licenses the restriction |
| B-t07F-023 | b | TERM_CURE_CONFLICT on c3 missed (immediate termination vs 3-day cure) |
| B-t07F-034 | b | TERM_CURE_CONFLICT: 'critical alarm' bypass in c2, noul .16 |
| B13-036 | b | CONF_IP_RIGHTS_MISMATCH: voluntary disclosure vs brief's compelled-only; model finds no defect |

- 125 cases fail identically in every cand and main pass (devfast 36, devwide 89); 22 of them are confident failures (hand-reviewed above).
- Anchor convention: gold anchors COC_TRIGGER on the operative termination clause (c2, evidence c1+c2); the model anchors on the definition (c1) and dedupe drops c2 (A-1025, A-2013 devfast; A-3013, A-3014, A-1026 devwide). Dedupe itself is accurate (keeps the gold holder in 34/37 drops).
- Status strictness: router skips and probe-IC return insufficient_context where gold says absent (B-0325, B-t08F-043 and 7 devwide STATUS cases); reject-to-absent recovers some of these.
- **Ceiling estimate**: if all 22 confident-stable cases were unrecoverable, strict accuracy tops out at 95.1%; if only the 11 hand-judged convention cases are, 97.6%. Neither blocks 88%: no clear gold error was found, and the convention-class cases are 2.4% to 4.9% of 450. The gap to 88% is model-side.

## 7. computed_facts / cross-clause tags on FN keys

- devwide FN keys: 72; on a drafting rule with a candidate pair: 31; screened (candidate pair resolved for the rule): 68; rule has an arithmetic topic: 10; case had computed_facts: 0.
- Misses are not caused by missing candidates: nearly all drafting FNs had a candidate pair, so the candidate generator finds the pair but the defect question answers 'consistent'. Three UCC legal FNs (A-4007, B-0602, B-t08F-013) never reach the model (router family-gate regex).

## 8. Top fix candidates

| # | class | candidate | devfast pp | devwide pp | risk |
|---|---|---|---|---|---|
| 1 | a | consolidate off (let both siblings stand) | +0.7 | +2.4 | Low; both splits positive; drops a 10-case FN cluster on devwide |
| 2 | a | reject (location-ungrounded / reason-reject) outputs absent not IC | +0.0 | +0.7 | Low; fixes gold-absent STATUS cases; confirm IC gold labels are rare after it |
| 3 | a | unscreened drafting reason cut .95 (from .90) | +0.0 | +1.0 | Low-medium; trims RESTRICTION_* FPs sitting 0.002-0.05 over the cut; costs nothing on devfast |
| 4 | a | router family-gate skip returns absent not IC | +0.0 | +0.4 | Low; 2 STATUS cases |
| 5 | a | probe defect_absent_cut .5 | +0.0 | +0.4 | Low; tiny |
| 6 | a | stack of 1-5 | +0.7 | +4.7 | Medium (selected on same data; expect +2 to +4 pp on dev-wide) |
| 7 | b | drafting-conflict defect question: make the model compare the exception clause against the governing clause explicitly (noul .1-.5 on 17 devwide + 12 devfast FNs) | n/a (live) | oracle cap in ladder | Medium; INV-9: must be schema-driven (basis/family fields), not per-rule |
| 8 | b | promote gate_probe_ic (p_assess .47-.49, probe noul .87-.99): ask location/reason when probe noul is high | n/a (live) | oracle cap in ladder | Medium; 5 devwide FNs; needs live location+reason answers |
| 9 | b | router family-gate vocabulary for UCC legal rules (3 devwide FNs); location question for loc_ungrounded (7 devwide) | n/a (live) | oracle cap in ladder | Low-medium; needs live calls for newly routed pairs |
| 10 | b/c | rule-confusion within one clause (COC_TRIGGER vs DISCRETION/REORG, RESTRICTION_* over-flag; 22 devwide FP) via a comparative question across sibling rules sharing a clause | n/a (live) | oracle cap in ladder | Medium-high; part of this is gold convention (class c) |

Also: COC_TRIGGER anchor convention (dedupe keeps the definition clause; 5 cases) is a gold/annotation decision; the dedupe policy variants tested all lost accuracy, so do not change dedupe code without a gold decision.

## Appendix: every non-exact case, devwide (pass 1)


### devwide_1

| case | kind | issues |
|---|---|---|
| A-1003 | faulty | FN COC_REORG/c2 defect_below_cut noul=0.20 cut=0.5 |
| A-1006 | faulty | FN COC_REORG/c2 defect_below_cut noul=0.16 cut=0.5 |
| A-1026 | faulty | FN COC_TRIGGER/c2 loc_ungrounded loc_ptop=0.47 cut=None; FP COC_TRIGGER/c1 anchor_swap weak=gate +0.31 |
| A-1039 | faulty | FP COC_TRIGGER/c1 sibling_rule_same_clause weak=reason +0.25 |
| A-1048 | insufficient_context | STATUS COC_NOTICE gold insufficient_context pred absent @defect_below_cut |
| A-3013 | faulty | FN COC_TRIGGER/c2 dedupe; FP COC_TRIGGER/c1 anchor_swap weak=gate +0.28 |
| A-3014 | faulty | FN COC_TRIGGER/c2 dedupe; FP COC_TRIGGER/c1 anchor_swap weak=gate +0.37 |
| A-3020 | faulty | FP COC_TRIGGER/c1 sibling_rule_same_clause weak=gate +0.22 |
| A-4007 | faulty | FN UCC_UNREASONABLE_LIQUIDATED_DAMAGES/c1 router_family_gate |
| A-4029 | faulty | FN CONF_IP_RIGHTS_MISMATCH/c1 gate_probe_ic p_assess=0.47 cut=0.5 |
| A-4034 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c1 defect_below_cut noul=0.28 cut=0.5 |
| A-4045 | clean | FP RESTRICTION_SCOPE_MISMATCH/c1 clean_case_flag weak=reason +0.13; STATUS CONF_IP_RIGHTS_MISMATCH gold absent pred insufficient_context @gate_probe_ic |
| A-6006 | faulty | FP COC_TRIGGER/c1 sibling_rule_same_clause weak=gate +0.36 |
| A-6013 | faulty | FN UCC_MERCHANTABILITY_LANGUAGE/c1 loc_ungrounded loc_ptop=0.50 cut=None |
| A-6032 | faulty | STATUS COC_TRANSITION gold absent pred insufficient_context @loc_ungrounded |
| A-8032 | faulty | FN CONF_IP_RIGHTS_MISMATCH/c1 consolidate |
| A-8036 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c2 consolidate; FP CONF_IP_RIGHTS_MISMATCH/c2 rule_swap_same_clause weak=location +0.01 |
| A-h07T-026 | faulty | EVID UCC_MERCHANTABILITY_LANGUAGE pred['c3'] gold['c1', 'c2', 'c3'] |
| A-h07T-037 | faulty | EVID WARRANTY_REMEDY_CONFLICT pred['c1'] gold['c2'] |
| A-h07T-040 | faulty | FN WARRANTY_REMEDY_CONFLICT/c2 defect_below_cut noul=0.39 cut=0.5; FP RESTRICTION_SCOPE_MISMATCH/c2 rule_swap_same_clause weak=reason +0.18 |
| A-h08T-032 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c2 gate_probe_ic p_assess=0.49 cut=0.5 |
| A-h08T-036 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c4 loc_ungrounded loc_ptop=0.43 cut=None |
| A-h08T-040 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c2 gate_na p_assess=0.24 cut=0.5; EVID CONF_IP_SURVIVAL_CONFLICT pred['c3'] gold['c3', 'c4'] |
| A-h09T-015 | faulty | FN COC_NOTICE/c1 consolidate |
| A-h10T-040 | faulty | FP COC_TRIGGER/c1 sibling_rule_same_clause weak=reason +0.20 |
| A-h10T-042 | clean | STATUS COC_TRANSITION gold absent pred insufficient_context @gate_probe_ic |
| A-h11T-012 | faulty | FP COC_TRIGGER/c1 sibling_rule_same_clause weak=location +0.36 |
| A-h11T-015 | faulty | FN COC_REORG/c1 gate_abstain_absent p_assess=0.42 cut=0.5; FP COC_TRIGGER/c1 rule_swap_same_clause weak=reason +0.44 |
| A-h11T-019 | faulty | FN COC_DISCRETION/c1 gate_probe_ic p_assess=0.48 cut=0.5; FP COC_TRIGGER/c1 rule_swap_same_clause weak=reason +0.05 |
| A-h12T-018 | faulty | FP RESTRICTION_EXCEPTION_CONFLICT/c1 extra_in_faulty_case weak=reason +0.04; EVID WARRANTY_REMEDY_CONFLICT pred['c1'] gold['c1', 'c2'] |
| B-0196 | faulty | FN DISPUTE_FORUM_MISMATCH/c1 defect_below_cut noul=0.35 cut=0.5 |
| B-0209 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 defect_below_cut noul=0.33 cut=0.5 |
| B-0212 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 loc_ungrounded loc_ptop=0.47 cut=None |
| B-0232 | faulty | FP RESTRICTION_SCOPE_MISMATCH/c2 extra_in_faulty_case weak=reason +0.08 |
| B-0240 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c1 gate_probe_ic p_assess=0.48 cut=0.5; FP RESTRICTION_SCOPE_MISMATCH/c2 extra_in_faulty_case weak=defect +0.20 |
| B-0242 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c1 loc_ungrounded loc_ptop=0.46 cut=None |
| B-0245 | faulty | EVID LIAB_CAP_MISMATCH pred['c1'] gold['c1', 'c2'] |
| B-0248 | faulty | FN LIAB_CARVEOUT_CONFLICT/c2 select_rules; FP LIAB_CAP_MISMATCH/c2 rule_swap_same_clause weak=defect +0.10 |
| B-0254 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 consolidate |
| B-0257 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 defect_below_cut noul=0.49 cut=0.5 |
| B-0261 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 consolidate |
| B-0267 | faulty | EVID RESTRICTION_EXCEPTION_CONFLICT pred['c1'] gold['c2'] |
| B-0283 | faulty | FN TERM_NOTICE_MISMATCH/c1 select_rules; FP TERM_CURE_CONFLICT/c1 rule_swap_same_clause weak=location +0.17 |
| B-0287 | faulty | FN TERM_NOTICE_MISMATCH/c2 reason_reject p_reason=0.37 cut=0.5 |
| B-0301 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 reason_reject p_reason=0.50 cut=0.5; EVID RESTRICTION_EXCEPTION_CONFLICT pred['c1'] gold['c2'] |
| B-0304 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 defect_below_cut noul=0.48 cut=0.5; FN RESTRICTION_SCOPE_MISMATCH/c1 select_rules; FP RESTRICTION_EXCEPTION_CONFLICT/c1 anchor_swap weak=location +0.02 |
| B-0313 | faulty | FP RESTRICTION_SCOPE_MISMATCH/c2 duplicate_same_rule_other_clause weak=reason +0.15 |
| B-0325 | clean | STATUS RESTRICTION_SCOPE_MISMATCH gold absent pred insufficient_context @router_family_gate |
| B-0505 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c2 gate_na p_assess=0.34 cut=0.5 |
| B-0506 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c1 gate_abstain_absent p_assess=0.36 cut=0.5 |
| B-0508 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c2 gate_na p_assess=0.34 cut=0.5 |
| B-0515 | faulty | FN LIAB_CAP_MISMATCH/c2 gate_na p_assess=0.41 cut=0.5 |
| B-0521 | faulty | FN INDEMNITY_SCOPE_MISMATCH/c1 consolidate |
| B-0523 | faulty | FN INDEMNITY_SCOPE_MISMATCH/c1 consolidate |
| B-0526 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 loc_ungrounded loc_ptop=0.40 cut=None |
| B-0527 | faulty | FN INDEMNITY_SCOPE_MISMATCH/c1 consolidate |
| B-0531 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 loc_ungrounded loc_ptop=0.37 cut=None; FP RESTRICTION_SCOPE_MISMATCH/c2 rule_swap_same_clause weak=gate +0.06 |
| B-0548 | insufficient_context | FP LIAB_CAP_MISMATCH/c2 context_case_flag weak=reason +0.09 |
| B-0602 | faulty | FN UCC_LIMITATIONS_PERIOD/c1 router_family_gate |
| B-0623 | faulty | FP RESTRICTION_SCOPE_MISMATCH/c2 duplicate_same_rule_other_clause weak=gate +0.14 |
| B-0624 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 consolidate |
| B-0632 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 defect_below_cut noul=0.33 cut=0.5 |
| B-0635 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 defect_below_cut noul=0.41 cut=0.5 |
| B-0636 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 defect_below_cut noul=0.33 cut=0.5 |
| B-0648 | insufficient_context | FP DISPUTE_FORUM_MISMATCH/c2 context_case_flag weak=reason +0.05 |
| B-0650 | insufficient_context | FP RESTRICTION_SCOPE_MISMATCH/c1 context_case_flag weak=gate +0.36 |
| B-t07F-009 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c2 gate_probe_ic p_assess=0.47 cut=0.5; FP UCC_REMEDY_NOT_EXCLUSIVE/c1 anchor_swap weak=gate +0.00 |
| B-t07F-015 | faulty | FN LIAB_CAP_MISMATCH/c2 select_rules; FP LIAB_CAP_MISMATCH/c1 anchor_swap weak=location +0.11; FP PAYMENT_BASE_MISMATCH/c2 rule_swap_same_clause weak=gate +0.20 |
| B-t07F-020 | faulty | FN LIAB_CAP_MISMATCH/c2 prune_family; FP LIAB_CAP_MISMATCH/c1 anchor_swap weak=defect +0.17; FP PAYMENT_BASE_MISMATCH/c2 rule_swap_same_clause weak=location +0.29 |
| B-t07F-023 | faulty | FN TERM_CURE_CONFLICT/c3 defect_below_cut noul=0.20 cut=0.5 |
| B-t07F-032 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.17 cut=0.5; FP TERM_NOTICE_MISMATCH/c2 rule_swap_same_clause weak=reason +0.04 |
| B-t07F-034 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.16 cut=0.5 |
| B-t07F-035 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.39 cut=0.5 |
| B-t07F-036 | faulty | FN TERM_CURE_CONFLICT/c2 reason_reject p_reason=0.66 cut=0.9 |
| B-t08F-013 | faulty | FN UCC_LIMITATIONS_PERIOD/c1 router_family_gate |
| B-t08F-021 | faulty | EVID RESTRICTION_EXCEPTION_CONFLICT pred['c3'] gold['c2'] |
| B-t08F-024 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 dedupe; FP RESTRICTION_EXCEPTION_CONFLICT/c3 anchor_swap weak=reason +0.32 |
| B-t08F-028 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 gate_probe_ic p_assess=0.47 cut=0.5; FP RESTRICTION_SCOPE_MISMATCH/c2 rule_swap_same_clause weak=reason +0.02 |
| B-t08F-029 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 consolidate; FP RESTRICTION_EXCEPTION_CONFLICT/c2 extra_in_faulty_case weak=location +0.08 |
| B-t08F-043 | clean | STATUS RESTRICTION_SCOPE_MISMATCH gold absent pred insufficient_context @router_family_gate |
| B09-014 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 prune_family; FN INDEMNITY_SCOPE_MISMATCH/c1 gate_na p_assess=0.17 cut=0.5; FP RESTRICTION_EXCEPTION_CONFLICT/c2 rule_swap_same_clause weak=location +0.02 |
| B09-016 | faulty | FN TERM_NOTICE_MISMATCH/c2 defect_below_cut noul=0.50 cut=0.5 |
| B09-021 | faulty | FN INDEMNITY_SCOPE_MISMATCH/c1 prune_family; FP PAYMENT_BASE_MISMATCH/c1 rule_swap_same_clause weak=gate +0.20 |
| B09-024 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 defect_below_cut noul=0.48 cut=0.5 |
| B09-039 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.45 cut=0.5 |
| B09-041 | clean | STATUS TERM_NOTICE_MISMATCH gold absent pred insufficient_context @loc_ungrounded |
| B10-028 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c3 prune_family; FP RESTRICTION_EXCEPTION_CONFLICT/c3 rule_swap_same_clause weak=reason +0.04 |
| B11-022 | faulty | FP UCC_REMEDY_NOT_EXCLUSIVE/c1 duplicate_same_rule_other_clause weak=location +0.07 |
| B11-039 | faulty | FN LIAB_CAP_MISMATCH/c2 select_rules; FP LIAB_CARVEOUT_CONFLICT/c2 rule_swap_same_clause weak=reason +0.01 |
| B11-042 | faulty | FP RESTRICTION_EXCEPTION_CONFLICT/c1 extra_in_faulty_case weak=reason +0.00 |
| B11-044 | clean | STATUS DISPUTE_FORUM_CONFLICT gold absent pred insufficient_context @loc_ungrounded |
| B12-028 | faulty | FN TERM_CURE_CONFLICT/c2 loc_ungrounded loc_ptop=0.45 cut=None |
| B13-007 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 gate_abstain_absent p_assess=0.44 cut=0.5; FP RESTRICTION_EXCEPTION_CONFLICT/c1 extra_in_faulty_case weak=reason +0.00 |
| B13-019 | faulty | FP RESTRICTION_SCOPE_MISMATCH/c1 extra_in_faulty_case weak=reason +0.04 |
| B13-027 | faulty | FN CONF_IP_RIGHTS_MISMATCH/c1 gate_na p_assess=0.35 cut=0.5 |
| B13-031 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c2 prune_family; FP RESTRICTION_EXCEPTION_CONFLICT/c2 rule_swap_same_clause weak=location +0.38 |
| B13-036 | faulty | FN CONF_IP_RIGHTS_MISMATCH/c1 gate_na p_assess=0.12 cut=0.5 |
| B13-038 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c2 prune_family; FP RESTRICTION_EXCEPTION_CONFLICT/c2 rule_swap_same_clause weak=reason +0.07 |

### devfast_1

| case | kind | issues |
|---|---|---|
| A-1004 | faulty | FN COC_REORG/c2 defect_below_cut noul=0.34 cut=0.5; FP COC_TRIGGER/c1 extra_in_faulty_case weak=defect +0.16 |
| A-1025 | faulty | FN COC_TRIGGER/c2 dedupe; FP COC_TRIGGER/c1 anchor_swap weak=gate +0.27 |
| A-1033 | faulty | FP COC_TRIGGER/c1 sibling_rule_same_clause weak=gate +0.23 |
| A-2009 | faulty | FN COC_TRANSITION/c1 defect_below_cut noul=0.49 cut=0.5; FP COC_TRIGGER/c1 rule_swap_same_clause weak=location +0.05 |
| A-2013 | faulty | FN COC_TRIGGER/c2 dedupe; FP COC_TRIGGER/c1 anchor_swap weak=gate +0.25 |
| A-3002 | faulty | FN COC_REORG/c2 defect_below_cut noul=0.45 cut=0.5 |
| A-4043 | clean | FP RESTRICTION_SCOPE_MISMATCH/c1 clean_case_flag weak=reason +0.27 |
| A-6034 | faulty | FP COC_DISCRETION/c1 sibling_rule_same_clause weak=gate +0.04 |
| A-8020 | faulty | FP PAYMENT_BASE_MISMATCH/c1 sibling_rule_same_clause weak=gate +0.31 |
| A-h07T-003 | faulty | FP COC_DISCRETION/c3 extra_in_faulty_case weak=gate +0.07 |
| A-h07T-016 | faulty | FN COC_TRANSITION/c2 reason_reject p_reason=0.04 cut=0.5 |
| A-h09T-002 | faulty | FN COC_REORG/c1 dedupe; FP COC_REORG/c2 anchor_swap weak=location +0.09 |
| A-h09T-010 | faulty | FN COC_DISCRETION/c1 defect_below_cut noul=0.27 cut=0.5 |
| A-h10T-025 | faulty | FN COC_TRANSITION/c2 reason_reject p_reason=0.44 cut=0.5 |
| A-h10T-027 | faulty | FP COC_TRIGGER/c2 sibling_rule_same_clause weak=location +0.35 |
| A-h10T-028 | faulty | FP COC_DISCRETION/c2 extra_in_faulty_case weak=gate +0.13 |
| A-h10T-030 | faulty | FN COC_TRANSITION/c2 reason_reject p_reason=0.04 cut=0.5 |
| A-h11T-004 | faulty | FN COC_REORG/c1 defect_below_cut noul=0.28 cut=0.5; FP COC_TRIGGER/c1 rule_swap_same_clause weak=location +0.06 |
| A-h13T-005 | faulty | EVID WARRANTY_REMEDY_CONFLICT pred['c1'] gold['c1', 'c2'] |
| B-0101 | faulty | FN TERM_NOTICE_MISMATCH/c1 reason_reject p_reason=0.43 cut=0.5 |
| B-0260 | faulty | FN RESTRICTION_EXCEPTION_CONFLICT/c2 defect_below_cut noul=0.39 cut=0.5 |
| B-0281 | faulty | FN TERM_NOTICE_MISMATCH/c1 consolidate; FP TERM_NOTICE_MISMATCH/c2 anchor_swap weak=reason +0.13 |
| B-0285 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.48 cut=0.5; FP TERM_NOTICE_MISMATCH/c2 rule_swap_same_clause weak=reason +0.29 |
| B-0305 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 select_rules |
| B-0316 | faulty | EVID RESTRICTION_EXCEPTION_CONFLICT pred['c1'] gold['c1', 'c2'] |
| B-0502 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c2 gate_na p_assess=0.27 cut=0.5 |
| B-0503 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c2 gate_na p_assess=0.40 cut=0.5 |
| B-0512 | faulty | FN UCC_REMEDY_NOT_EXCLUSIVE/c2 gate_na p_assess=0.28 cut=0.5 |
| B-0524 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 defect_below_cut noul=0.44 cut=0.5 |
| B-0528 | faulty | FN INDEMNITY_SCOPE_MISMATCH/c1 consolidate |
| B-0530 | faulty | FN INDEMNITY_SCOPE_MISMATCH/c1 consolidate |
| B-t07F-025 | faulty | FN TERM_CURE_CONFLICT/c3 defect_below_cut noul=0.18 cut=0.5; FP TERM_NOTICE_MISMATCH/c3 rule_swap_same_clause weak=gate +0.11 |
| B-t08F-032 | faulty | FN RESTRICTION_SCOPE_MISMATCH/c1 reason_reject p_reason=0.43 cut=0.5 |
| B09-010 | faulty | FN TERM_NOTICE_MISMATCH/c2 defect_below_cut noul=0.38 cut=0.5 |
| B09-028 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.12 cut=0.5 |
| B09-038 | faulty | FN TERM_CURE_CONFLICT/c2 defect_below_cut noul=0.35 cut=0.5 |
| B12-034 | faulty | FN TERM_CURE_CONFLICT/c2 reason_reject p_reason=0.50 cut=0.5 |
| B13-014 | faulty | FN INDEMNITY_CONTROL_CONFLICT/c2 gate_na p_assess=0.38 cut=0.5; FP RESTRICTION_EXCEPTION_CONFLICT/c2 rule_swap_same_clause weak=reason +0.05 |
| B13-040 | faulty | FN CONF_IP_SURVIVAL_CONFLICT/c2 prune_family; FP RESTRICTION_EXCEPTION_CONFLICT/c2 rule_swap_same_clause weak=reason +0.02 |
