# Prompt for a fresh session: define "perfect" and plan the path to it

Paste everything below the line into a new session opened in `/home/micha/dev/quantify`.

---

You are auditing Quantify and designing the plan to make it as close to perfect as it can provably get. Do not implement the fixes. Your deliverable is a fully fleshed-out plan, backed by evidence you generated yourself.

## What Quantify is

A Python/FastAPI/Postgres+pgvector system with two parts:
1. A **contract-defect detector** (`pipeline/defects.py`, `DefectDetector`, backend `jev:jev-1.14.0`, unseeded so it has sampling noise). It reads a contract plus a brief and facts, and reports which of the rules in `rules.json` are violated, on which clause, with evidence spans and authority ids.
2. A **litigation graph** (unified US graph, PR #33): sources, contracts, clause instances, clause patterns, disputes, attributions, outcomes. Counts and integrity are verified by `pipeline/verify/graph_invariants.py`. Clause-level matching accuracy there is **not measured**. It is the user's bigger worry.

Read `README.md`, `AGENTS.md`, `docs/setup/decisions.md` first. Unit tests: `./scripts/test-all.sh --tier unit` (1703 pass on main as of 2026-12-12).

## What is already established (verify, do not trust)

Live test on 2026-12-12: all 300 val cases, `main` 114b25a x3 fresh passes vs baseline b129dbd x2. Evidence: `docs/evidence/2026-12-12-main-vs-baseline/` (`analysis.json`, per-pass predictions and manifests, `analyze.py`, `taxonomy.py`), pre-registration `docs/plans/2026-12-12-main-vs-baseline-live-test.md`, and the investigation `docs/plans/2026-12-12-accuracy-ceiling-investigation.md`.
- Exact-case accuracy: baseline 60.2%, main 55.3%. Paired delta -4.8pp, 95% CI [-8.1, -1.7], so the pre-registered verdict was LOSS. main is 1.86x cheaper ($0.284 vs $0.530 per pass) and flips less between passes.
- 102/300 cases are wrong in all 5 passes (systematic). Only 56% are right in at least 3/5 passes, so voting or resampling cannot get near perfect.
- Dominant cause: cross-clause contradictions the detector misses because it judges clauses largely in isolation (52 persistent recall-gap cases). Worst rules: INDEMNITY_CONTROL_CONFLICT, TERM_NOTICE_MISMATCH, COC_REORG, LIAB_CAP_MISMATCH, COC_TRANSITION, TERM_CURE_CONFLICT.
- About 45% of false positives are the right rule on the other clause of a conflict pair (anchor-convention gap). main also over-flags RESTRICTION_EXCEPTION_CONFLICT (+15/pass) and COC_TRIGGER (+7/pass).
- Only about 6 of the 102 always-wrong cases were read by hand. The true label-error rate, and so the real ceiling, is unknown.
- main HEAD differs from the earlier evaluated redesign (2db8007) by about 500 diff lines in `pipeline/defects.py`: Stage-0.5 graph-closed routing, `accepted_location`, load-bearing `symbolic_verifiers.py`, `STAGE_CONFIG`, CascadeTransport, kev-4b deprecation, a new calibrated budget guard, and gate rule 15. None of it had been measured live before today.

Treat these as claims to re-verify against the files and by re-running the offline scripts.

## Hard constraints

- **Holdout is sacred.** Never open the holdout split. If any `holdout-access.jsonl` exists under `.cache`, stop and report.
- **Val has been read for error analysis.** Do not propose tuning on val. Iteration uses `dev-fast` (150) or `reserve` (800) from `docs/evidence/recursive-improvement/splits.json`. Val is the final test only.
- **No paid live runs in this session** unless you first show the exact command, the expected spend and the reason, and get a one-word go. Offline work on the existing predictions and cache is free and expected. If you need model calls (for example a label audit), quote the cost first.
- **Secrets** live in Doppler (project `quantify`, config `dev`). Inject one secret per command (`VAR="$(doppler secrets get VAR --plain -p quantify -c dev)" cmd` or `doppler run --only-secrets X --`). Never print secret values and never edit `.env` files.
- Do not commit, push, or change detector/scorer/gold code. The only file you create is the plan (and scratch under the session scratchpad). Do not open PRs.
- Prove it works: any number you cite must come from a command you ran this session. Say which command.

## Part 1: Audit how the system actually works

Produce an accurate end-to-end picture, from reading code and running things, not from docs alone:
- The detector pipeline stage by stage: inputs, routing, applicability sampling, per-rule judging, symbolic verifiers, evidence and authority grounding, aggregation, abstention (`insufficient_context`), where randomness enters, and where cost accrues.
- How scoring defines correct (`pipeline/eval/score.py`: exact-case, grounding, authority match, clean false-alarm, context overreach), how the gate works (`pipeline/eval/gate.py`, 15 rules), how splits are built, and how labels were produced (`gold`, `rules.json`, `authorities.json`). Find where the scorer's definition of correct may differ from what a lawyer would call correct.
- The graph side: how clause instances, patterns, attributions and outcomes are produced, what is verified (invariants) versus unmeasured (matching accuracy), and what an accuracy benchmark for it would need.
- A map of every known failure class with counts, from the 5 passes (`taxonomy.py`) and any older evidence under `docs/evidence/`. Add what I have not looked at: per-jurisdiction, per primary_basis, per scenario pairing (`repaired_pairs`), and the 49 flipping cases.

## Part 2: Define "perfect"

"Perfect" must be a measurable statement, not a feeling. Propose and defend:
1. **Per-component definitions** (detector exact-case, per-rule precision and recall, grounding and authority correctness, abstention behavior, graph clause-matching accuracy, cost and latency, run-to-run stability), each with a numeric target and the statistical standard that proves it (for example the lower 95% bound of a paired bootstrap above a threshold on a held-out split with N cases).
2. **What perfect cannot mean here.** The labels are synthetic and not lawyer-certified. State what 100% on this benchmark does and does not prove about real contracts, and what evidence would close the gap (for example a lawyer-labelled set of real contracts: size, sourcing, labelling protocol, inter-annotator agreement).
3. **The ceiling.** Plan and, where it is free, run the label audit that measures it: for the 102 always-wrong and 49 flipping cases, classify as gold-wrong, convention/anchor ambiguity, ambiguous-even-to-a-lawyer, or true detector gap. Use the 2-3 cases per class that you read yourself to calibrate any model reviewer. Report the achievable ceiling with a range.
4. A definition of done that is falsifiable: the single command and output that would show "perfect" achieved.

If a target is unreachable or unmeasurable with the current data, say so and propose the smallest change that makes it measurable.

## Part 3: The plan to get there

A complete plan that someone else can execute without asking you questions:
- **Root causes ranked by recoverable accuracy points**, each tied to evidence (case ids, counts). Separate label problems, convention problems, detector reasoning gaps, regression in main, and noise.
- **Mechanisms**, with options compared and one recommended per cause. Start with cross-clause conflict detection (for example extracting per-clause normalized entitlement tuples and comparing pairs deterministically, building on `symbolic_verifiers.py`), canonical anchoring of conflicts, repairing main's over-flagging, calibrated abstention, stronger-model escalation for residual cases only, and any better idea your audit supports. Say what you checked in code for each, including what already exists.
- **Phases**, each with: goal, exact deliverable, offline pre-checks that cost nothing, the live experiment (split, passes, pre-registered decision rule, expected spend), a kill criterion, and the gate (command plus expected output). Order by expected gain per dollar and per day, regressions first.
- **Anti-overfitting design**: which split is used for what, how many looks each split gets, how the final val and holdout evaluations are protected, and how label-fixing is kept separate from detector-tuning so we do not move the target to fit the detector.
- **Regression guards**: deterministic checks, tests and gate rules that make each fixed failure class impossible to reintroduce (name the file and the assertion).
- **Graph-side plan**: a benchmark for clause-level matching accuracy, how to label it, its target, and how it is kept honest.
- **Budget and timeline table** with measured unit costs (cite the manifests), total expected spend, and the cap. Flag anything that exceeds the D49 budget in `docs/setup/decisions.md`.
- **Risks and unknowns**, each with the cheapest experiment that would resolve it.
- **Decisions I must make**, at most 5, each with your recommended default.

## Process

- Start with a 6-line framing: the axis where the current goal is too timid, the 10x version, 1-3 invariants, and the gate for this planning session.
- Read first, then run offline scripts to verify the numbers above before building on them. Use parallel read-only subagents for independent audits if useful; give each a narrow brief and the evidence paths.
- If scope is ambiguous, ask at most 3 questions, each with a recommended default, then proceed on the defaults.

## Deliverable

Write the plan to `docs/plans/2026-12-12-path-to-perfect.md` (uncommitted). It must start with a one-screen summary: the definition of perfect, the measured ceiling (or exactly how it will be measured), the phases with expected accuracy after each, total cost, and the decisions needed. Finish your reply with the gate output for this session: the commands you ran to verify the key numbers and what they printed, followed by 1-2 lines on anything you skipped.
