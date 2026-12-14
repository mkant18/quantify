# Accuracy ceiling investigation (2026-12-12)

Data: 5 fresh live val passes (main 114b25a x3, baseline b129dbd x2), per-case scored with `docs/evidence/2026-12-12-main-vs-baseline/taxonomy.py`.

## Findings
- Exact-right in all 5 passes: 149/300 (49.7%). Wrong in all 5: **102/300 (34.0%)**. Mixed: 49 (16.3%). Right in >=3/5 passes: 56.0%.
  Resampling/voting therefore cannot pass ~56%; the errors are systematic, not sampling noise.
- Of the 102 always-wrong cases: 95 faulty, 5 clean, 2 insufficient_context.
  - 52 persistent recall gap (gold defect missed in every pass)
  - 20 persistent precision gap (extra finding in every pass)
  - 15 no stable key (flip between FN/FP/evidence/authority)
  - 7 same rule, different clause (location); 5 sibling-rule confusion; 3 unrelated
- Most persistent misses by rule: INDEMNITY_CONTROL_CONFLICT 12, TERM_NOTICE_MISMATCH 8, COC_REORG 6, LIAB_CAP_MISMATCH 6, COC_TRANSITION 5, TERM_CURE_CONFLICT 5.
- Persistent extras: COC_TRIGGER 9, RESTRICTION_EXCEPTION_CONFLICT 9, CONF_IP_SURVIVAL_CONFLICT 4.
- Read by hand (A-2001, A-1024, B-0203): the gold defects are real and visible; they are cross-clause contradictions (definition vs carve-out; "may take over the claim" vs "exclusive right to defend that claim"; brief says archive kept, clause says erase). The detector judges clauses in isolation.
- 42-45% of false positives are the same rule as a gold defect in that case, anchored on the other clause of a conflict pair (A-0003, A-1002: detector flags c1 and c2, gold only c2). Convention gap, not a wrong finding. Purely-anchor failures are only 1-3% of case-passes; they usually co-occur with other errors.
- main vs baseline: main adds ~25 FP/pass, concentrated in RESTRICTION_EXCEPTION_CONFLICT (+15) and COC_TRIGGER (+7).
- Faulty-case exact: baseline 0.548, main 0.482. Clean 0.80 / 0.84. Insufficient-context 0.87 / 0.87.

## Not yet known
- True label error rate in the 102 always-wrong cases (only ~6 read). This decides the real ceiling.
- Val has now been read for error analysis: do not tune on it. Iterate on dev-fast/reserve; keep val as the final test.
