# defects-2.7 stage attribution and the defects-2.8 change (offline, zero model calls)

Data: passes cand-devfast-v27-{1,2}, cand-devwide-v27-1 (tune split only; no val-2, no holdout). Tooling: replay27.py (v26 replay extended for defects_pair, probe promotion, absent statuses; self_check reproduces every recorded finding of 600 case-passes with select laggards off), run_attrib.py -> attribution.json, run_cf.py -> counterfactuals.json, run_sev.py (laggard ratio), select_members.py, selfpair_stats.py, new27_stats.py.

Recorded exact: dev-fast 115/150 (76.7%) and 113/150 (75.3%); dev-wide 215/300 (71.7%).

## Largest clusters (cases tagged; dev-wide / dev-fast pass1 / pass2)
| cluster | wide | fast1 | fast2 |
|---|---|---|---|
| FP rule swap, same clause | 13 | 5 | 8 |
| FN defect below cut | 13 | 5 | 5 |
| FP extra in faulty case | 8 | 5 | 4 |
| FN reason reject | 8 | 4 | 4 |
| FN gate NA | 7 | 4 | 4 |
| wrong evidence | 7 | 5 | 5 |
| FP anchor swap | 7 | 5 | 4 |
| FN location ungrounded | 6 | 2 | 3 |
| FP sibling rule, same clause | 5 | 7 | 7 |
| FN select_rules | 4 | 0 | 1 |

## Why select_rules does not resolve the swap/sibling FPs
The recorded select answers for these groups pick no option: several_distinct takes .40-.67 or nothing clears the .5 cut, and the sibling keeps a small but nonzero own mass (A-3020 TRIGGER .05 vs DISCRETION .32; A-4009 .03/.33; B-0283 .15/.44; A-8020 .24/.42). The briefs state an extra condition (a discretion-type requirement), not the exit trigger, so the contrast text does separate them; the model just hedges to several_distinct. With no pick, 2.7 keeps every candidate. Gold-both cases (A-6034 and similar) have equal or tiny masses, so an absolute mass threshold cannot separate gold from false (NOTICE .06 gold vs TRIGGER .05 false); a relative one can.

## 2.8 changes
1. select laggards: with no option picked, a rule whose select mass is under SELECT_LAGGARD_RATIO (.5) of the leading rule (leader mass >= SELECT_LAGGARD_FLOOR .20) is demoted to absent. Post-answer, schema-driven (compares only the listed candidates), 0 added questions. Replay (exact %): dev-wide 71.7 -> 73.3 (+5 cases, -0); dev-fast 76.0 -> 76.3 (+0.5 avg, -0). Ratio .2/.3/.4 gave 72.7/73.0/73.3 wide, so the gain is a plateau; floor .1/.3 at ratio .4 gave 73.3/73.0. The ratio .5 was chosen a priori ("under half the leader") and then checked against that single-knob sweep on the same data: report as TUNED/in-sample. The only gold key dropped is A-6034 NOTICE (ratio .18), a case that already failed.
2. pairwise conflict question (2.7) now also covers an unresolved intra-clause pair on the target. Live-answer change, not replayable. Offline candidate count: 4 dev-wide and 1 dev-fast sub-cut keys, all gold (5/5), and no non-gold key qualified. Estimated added questions: about 4 per 300 cases (5-8 with resamples). The earlier-clause extension was rejected (0/4 gold wide, 1/3-1/4 fast).

## Rejected (no safe schema-only fix)
- Pooling location mass over target + missing_protection for ungrounded locations: dev-wide 37 newly grounded keys, 5 gold; dev-fast 19/2, 21/2.
- Overriding an ungrounded location or reason reject: INV-3.
- Gate-NA promotion band [.25,.5): 233 keys on dev-wide, 4 gold. Too noisy.
- loc_ungrounded / reason_reject near-cut keys are mostly an omission split between target clause and missing_protection, with reason .47-.50.
- Single-knob 2.7 replays (counterfactuals.json): pair-mass off -6.7/-2.7pp, select off -10.7/-16.4pp, cuts/dedupe/support/consolidate all within +-0.4pp. Nothing else to gain post-answer.

## 2.7 mechanism performance
Pair question: wide 18 asked, 7 promoted, 4 gold present; fast 7/6/5 and 6/5/4. Worth +1.0 fast / +0.4 wide. Probe promotion: wide 103 probes, 10 promoted, 1 gold final present; worth +0.3 / 0.0 (marginal).
