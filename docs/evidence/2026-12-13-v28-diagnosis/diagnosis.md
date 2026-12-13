# defects-2.8 stage attribution and the defects-2.9 change (offline, zero model calls)

Data: passes cand-devfast-v28-{1,2}, cand-devwide-v28-1 (tune split only; no val-2, no holdout). Tooling here: run_attrib.py (attribution.json), stable_flip.py, wrong_evidence.py, gold_evidence_conv.py, reason_sep.py, gate_na.py, defect_fn.py, run_cf.py (counterfactuals.json), residual29.py, stable29.py. The replay (replay27.py) reproduces every finding of 600 case-passes at the recorded config.

Recorded exact: dev-fast 115/150 (76.7%) and 113/150 (75.3%); dev-wide 225/300 (75.0%).

## Stable vs flipping (dev-fast, 2.8)
35 failures in pass 1, 37 in pass 2; 34 fail in both passes (28 with an identical issue signature, 6 same case but a different stage), only 4 flip (A-8020, B-0305, B-0308, B-0524). 89-94% of the residual is stable, so it is a property of the recorded answers, not sampling noise. Stable clusters (both passes): wrong evidence 5 (A-1004, A-3002, A-h13T-005, B-0260, B-0316), FN reason_reject 5 (COC_TRANSITION x3, TERM_NOTICE_MISMATCH B-0101, RESTRICTION_SCOPE_MISMATCH B-t08F-032), FN gate_na 4 (UCC_REMEDY_NOT_EXCLUSIVE x3, INDEMNITY_CONTROL_CONFLICT), FN defect_below_cut 4, FP sibling/extra in a faulty case about 9, anchor swap through dedupe 3 (A-1025, A-2013, A-h09T-002), clean-case flag 1, select_rules 1.

## Model-answer limits vs convention
- Wrong evidence is pure convention and is the only cluster with a schema fix. In every one of 433 gold present labels on dev-fast + dev-wide the gold evidence includes the keyed clause. In all 19 wrong-evidence findings (6 + 6 dev-fast, 7 dev-wide) the finding was keyed to c2 while the model located the mechanism on c1, so evidence held only c1.
- Anchor swap (gold on the operative clause, ours on the definition clause): gold is c2 in A-1025 / A-2013 (COC_TRIGGER, exit-right clause) but c1 in A-h09T-002 (COC_REORG). No rule field (basis, families, question) separates the two, and replayed dedupe variants lose 11 (dev-fast) / 29 (dev-wide) cases (earlier holds) or change nothing (pair_first). No schema-level anchor preference found; rejected.
- reason_reject: reason AUC .69 overall (brief .74, drafting .58). The reason question is binary, so a cut below .5 cannot change a choice (cuts .35/.40/.45: 0 gain, 0 loss). The prompt already names target/location/support clauses and the whole document is in the state, so extra clause text is not what is missing. Rejected gold keys are near ties (.45-.50) in 9 of 17 cases and confident no (.03-.07) in the COC_TRANSITION omission cases: model limit.
- gate_na: UCC_REMEDY_NOT_EXCLUSIVE c2 gets a confident single-sample NA (.61-.66 vs assessable .22-.27) on the schedule clause; gold anchors there. Model limit / anchor convention; a question change cannot be validated offline, not attempted.
- defect_below_cut: noul .10-.45; the 2.7/2.8 pair question already ran (pair_p .14-.39). Model limit.

## 2.9 change
Present findings always cite their keyed clause (D.evidence_spans, EVIDENCE_KEYED_CLAUSE; spans = located clause, support clause, keyed clause). Post-answer, schema-structural, no rule IDs (INV-9), verdict untouched (INV-3), no added questions (INV-5 unaffected). Caveat: the scorer's evidence check is recall-only, so a superset is never penalised there; the change is justified by the gold convention above, not by the scorer.

Replay on both splits (exact %, mean of passes; gained/lost cases per pass): dev-fast 76.0 -> 78.7 (+4.0 / -0), dev-wide 75.0 -> 76.3 (+4.0 / -0). Not tuned: no data-chosen constant. Remaining wrong evidence: 0 dev-fast, 2 dev-wide (omission scope over the whole document, B-0245 and A-h07T-026).

After 2.9 (replay): dev-fast fails 31 / 33, 30 in both passes; dev-wide 71 of 300.

## Single-knob checks on 2.8 (replay, gained/lost per pass: fast, wide)
reason cut .35/.40/.45: 0/0, 0/0; dedupe pair_first: 0/0; dedupe margin 0: 0/-1.5, 0/0; select laggard off: 0/-1, +1/-5 (laggard demotion kept); dedupe earlier: -11, -29.

## Ceiling with Jev-only answers
Evidence fix puts dev-fast near 78-79%. Of the ~30 stable fast failures, about 6-8 sit within .05 of a binary cut or are anchor-convention cases; recovering them needs new model answers (resampling or a different question), and each is a coin flip, so a realistic ceiling is about 80-82% dev-fast and 77-78% dev-wide. Above that the failures are confident model answers (reason .03-.07, gate NA .6+, defect noul .10-.25, sibling-rule picks at +.3 margin). 90% would need better answers (a stronger model or in-context examples), not post-answer logic.
