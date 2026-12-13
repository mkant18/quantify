# Phase 4 escalation simulation (offline, zero API calls)

Inputs: recorded defects-2.6 dev-fast (2 passes, 150 cases) and dev-wide (1 pass, 300 cases); tune-split gold only. No val-2/holdout data.
Reproduce: `PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-13-phase4-sim/sim.py` (writes sim.json) and `cost.py`.

Question universe = every recorded first-pass answer key (dev-fast ~5.6k, dev-wide 11.4k). Escalatable = exact decision radius below band
(radius 0.20 == probability band 0.30..0.70). Cap = 5% of questions, closest-to-boundary first. Policies are schema-only
(stage/role + radius). Gold is an oracle for reporting only: "touched" = an escalated question belongs to a wrong key,
"fixable" = it is the stage that decided the wrong outcome (upper bound if the strong model is always right).

| set (pass) | policy (band radius) | uncapped rate | escalated | err keys touched / fixable (of) | correct keys exposed | cases recoverable (ub) |
|---|---|---|---|---|---|---|
| dev-fast 1 | P1 any stage (0.15) | 16.2% | 5.0% | 15 / 4 (48) | 5.7% | 1 / 115 |
| dev-fast 1 | P3 gate+defect (0.15) | 11.4% | 5.0% | 8 / 4 (48) | 6.2% | 2 / 115 |
| dev-fast 1 | P2 defect+location+reason (0.10) | 3.2% | 3.2% | 16 / 12 (48) | 3.3% | 7 / 115 |
| dev-fast 1 | P2 (0.15) | 4.6% | 4.6% | 21 / 16 (48) | 4.3% | 9 / 115 |
| dev-fast 1 | P2 (0.20) | 5.8% | 5.0% | 24 / 19 (48) | 4.5% | 11 / 115 |
| dev-fast 2 | P2 (0.15) | 4.6% | 4.6% | 17 / 13 (45) | 4.4% | 7 / 115 |
| dev-fast 2 | P2 (0.20) | 5.9% | 5.0% | 17 / 13 (45) | 4.7% | 7 / 115 |
| dev-wide 1 | P1 any stage (0.15) | 14.8% | 5.0% | 33 / 21 (116) | 5.7% | 10 / 246 |
| dev-wide 1 | P2 (0.10) | 3.2% | 3.2% | 35 / 28 (116) | 3.1% | 17 / 246 |
| dev-wide 1 | P2 (0.15) | 4.2% | 4.2% | 39 / 33 (116) | 3.9% | 20 / 246 |
| dev-wide 1 | P2 (0.20) | 5.5% | 5.0% | 51 / 45 (116) | 4.4% | 29 / 246 |

Findings
- The plan's literal band (0.30..0.70) over every stage would escalate 15-22% of questions; the locked 5% cap binds. Gate questions
  are ~60% of the near-boundary pool but almost all correct, so a global min-radius ranking (P1) spends the budget on gates and touches
  few errors. Restricting to the defect, location-evidence and reason questions (P2, schema-defined by stage) puts 2-3x more error keys
  in the escalated set at lower exposure of correct keys.
- Recommended default: P2, band radius 0.15, cap 5% (4.2-4.6% actual). Band 0.20 only fills the cap further.
- Upper bounds are optimistic: they assume the strong model is always right and that fixing every wrong key of a case recovers it.
  Exposure is the risk side: ~4% of correct keys are re-decided by the second model, and 1-5 of the 35-54 currently exact cases contain one.
- The live loop caps on a running basis (escalated <= floor(5% x questions asked so far)), so early batches escalate fewer than this
  global-ranking sim; the final ratio is never above 5%.

Added cost (cost.py): P2 at the cap escalates ~19-21% of the first-pass calls' count in separate calls (one per case per escalated
stage), i.e. about +0.03 USD per 150-case pass and +0.05 to 0.06 USD per 300-case pass at Jev's price (0.042 USD per million input tokens),
about +0.11 USD if the second model costs 2x per token. Both are far below the plan's 0.45 USD per pass.
