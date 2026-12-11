# Session prompt: investigate the Phase 3 regression and design reliability improvements

Paste everything below the line into a new Claude Code session opened in `/home/micha/dev/quantify`.

---

You are picking up Quantify on branch `feat/real-product-workbench` (pushed, head `2d9216c` or later). Quantify reviews a contract against a client brief and flags defects (`pipeline/defects.py`, `DefectDetector`), each grounded in a clause location and a legal source. The Phase 3 work in that branch was meant to make the detector more reliable and cheaper. **The measurements show it is neither, and the user has decided not to revert it.** Your job is to find out why and design improvements that beat the Phase 2B baseline. Do not just roll the code back.

## Read first (in this order)
1. `docs/evidence/2026-12-11-phase3-val/README.md` covers every run, the gate result, the root-cause hunt and the spend. Treat it as ground truth for the numbers below.
2. `docs/plans/2026-12-10-real-product-workbench-plan.md`, Phase 3 section, for what was intended: the Stage-0 router, margin-triggered adaptive voting, symbolic verifiers, and the targets (flip rate under 2%, at least 3× cheaper).
3. `pipeline/defects.py` holds `route_rules`, `ask_adaptive`, `pooled`, `CUTS`, `grounded_location`, and the evidence and location gates.
4. Eval tooling:
   - `pipeline/eval/__main__.py` (`run|score|validate`, cache keyed by detector fingerprint)
   - `pipeline/eval/gate.py` (14 rules)
   - `pipeline/eval/stress.py`
   - `pipeline/eval/budget.py`, a persistent ledger that reserves `max(262144, (len+4096)*questions*4)` tokens × $0.042/M per call. Long requests reserve more than $0.30 but settle far lower.
5. `docs/setup/decisions.md`, Decisions 47–50.

## Where things stand (val = the 300 frozen tune ids in `splits.json`)

| Code | exact | overreach | source recall | TP/FP/FN | calls / $ |
|---|---|---|---|---|---|
| `b129dbd` Phase 2B baseline | **0.6167** | 0.1304 | 0.8852 | 209/58/86 | 1573 / 0.529 |
| current (Phase 3A + router hotfix + grounding-vote fix) | 0.5700 | 0.1304 | 0.7869 | 201/61/94 | 2141 / 0.513 |

- Gate FAIL. Rule 1: the paired-bootstrap lower 95% bound is −8.6pp, so this is a real regression. Rule 2 also fails. Rule 5: source recall is down 9.8pp, and every lost source is a missed finding, never a wrong authority.
- Stability: across 100 cases × 3 identical passes, the flip rate is **0.105** (target was under 0.02). Jev (`jev-1.14.0`, TypeSafe) is unseeded. In a byte-identical replay, 32 of 4365 gate choices differed.
- Lost TPs vs the baseline: 23.
  - 14 come back `insufficient_context`: 11 from grounding, 3 because applicability went unresolved.
  - 9 come back `absent`: rule not applicable 3, defect not established 3, another family stronger 2, rule selection 1.
  - By family: UCC_MERCHANTABILITY_LANGUAGE 5, UCC_REMEDY_NOT_EXCLUSIVE 3, COC_TRANSITION 3.
- Already fixed and kept:
  - Router skips now yield `insufficient_context`, not `absent`.
  - Location grounding is now a strict majority of single-sample passes (`grounded_location`).
  - The injection fencing holds (0/5 hijacked live).
- Already disproven as causes: the sanitize/verify offset mismatch and rule-selection dedup. Details are in the README.

## What to do
1. **Diagnose offline first.** You spend nothing by diffing cached predictions. Run both detectors' cached val outputs through `python -m pipeline.eval score`, then diff them case by case and stage by stage. Attribute each of the 23 lost TPs and each new FP to one mechanism: router gate, adaptive pooling, the `CUTS` thresholds, rule selection, or prompt change. Make a table of mechanism → count → example ids. Test hypotheses by replaying cached answers through alternative pooling or cut rules where you can. Pooling by mean vs majority vote vs max-margin can all be simulated from samples you already have.
2. **Design improvements** that target, in priority order:
   - (a) exact case accuracy at or above the baseline, with no loss of source recall
   - (b) flip rate under 0.02
   - (c) cost per val pass at or below the baseline
   
   Candidate directions to evaluate, not to assume:
   - Per-stage, which decisions actually benefit from re-sampling?
   - Is the [0.35, 0.65] / margin 0.15 trigger right for many-way questions?
   - Does deterministic tie-breaking or caching of stable answers remove flips?
   - Should the router stop gating clauses whose family the baseline used to catch?
   - Do the symbolic verifiers rescue `defect not established` cases?
   - Is there a cheaper single-pass path that equals the baseline?
   
   Write the design to `docs/plans/2026-12-11-reliability-redesign.md` with a predicted effect per change, based on the offline replay.
3. **Only then run live**, and as little as possible.

## Hard constraints
- **Budget.** About $0.67 is left under the D49 $4.00 Phase 3 ceiling, and one val pass costs about $0.51. Plan for at most one confirming val run, and get the user's explicit yes before any live spend above $0.05. Pass `--budget-usd` on every live call.
- **Never open `benchmarks/contracts/` holdout data.** Use the default split (`tune`) only. Never pass `--evaluation-mode`. The cache must never contain a `holdout-access.jsonl`.
- **Zero Silent Lies.** Never emit `absent` for anything that no model or verifier checked. When in doubt, use `insufficient_context`.
- Keep existing API routes backward compatible.
- Single-pass changes of ±2–4pp are noise. Use the gate's paired bootstrap (`python -m pipeline.eval.gate judge`) before claiming a gain.
- **Secrets.** The TypeSafe key is available only through `doppler --no-check-version run -p quantify -c dev --only-secrets TYPESAFE_API_KEY -- <cmd>`. Never print a key.
- Never commit `t3.json`. End commits with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Work on a new branch off `feat/real-product-workbench`.
- If you use subagents, use only Haiku.
- **Tests must stay green.**
  - Unit tier, 0 skips: `pytest -m "not postgres and not accounting and not legacy_local and not live"`.
  - `scripts/test-postgres.sh`, the web vitest suite, and the Playwright e2e suite (`cd web && npm run test:e2e`).

## Deliverables
1. An attribution table of the regression, with ids.
2. The redesign doc, with offline-replay predictions.
3. Implemented changes behind tests.
4. If the user approves, one live val run plus the gate JSON, appended to `docs/evidence/2026-12-11-phase3-val/README.md`.
5. A short report back.

Report what you measured, separately from what you predict.
