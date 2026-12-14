# Live test: current `main` against the Phase 2B baseline (design, 2026-12-12)

Status: **registered before any model call.** Results go in `docs/evidence/2026-12-12-main-vs-baseline/`.

## Question
Does the detector on `main` (`114b25a`, Phases 1 to 5 on top of the reliability redesign) beat the baseline `b129dbd` on the full val split, and at what cost?

The redesign `2db8007` was measured live (exact 0.590 vs 0.6167, cost 2.09x lower, stability run said NOISE). `main` carries about 500 more lines of `pipeline/defects.py` and a rewritten `pipeline/symbolic_verifiers.py` (graph-closed routing, `accepted_location`, load-bearing symbolic engine, new budget guard). None of that has run live, so `main` HEAD is the arm under test, not `2db8007`.

## Design
- **Cases:** all 300 val ids (`splits.json` `ids.val`), tune split only. Holdout is never opened; a `holdout-access.jsonl` anywhere under `.cache` aborts the run.
- **Arms:** `main` `114b25a` x3 fresh passes, baseline `b129dbd` (isolated worktree) x2 fresh passes, interleaved M B M B M.
- **Fresh passes:** each pass gets its own empty cache directory and ledger, so no case is served from a cache.
- **Backend:** `jev:jev-1.14.0`, key injected for that one command from Doppler `quantify/dev` (`TYPESAFE_API_KEY` only).
- **Scoring:** one scorer for both arms (`pipeline.eval.score` from `main`; unchanged between the two trees). Per-case exact is the scorer's own `exact_cases` for that one case.
- **Estimator:** per-case exact averaged over each arm's passes, then the paired difference main minus baseline over the 300 cases. 95% CI from a 10,000-sample paired bootstrap over cases, seed 0.
- **Noise reference:** pairwise present-finding-set disagreement between two passes of the same arm.

## Decision rules (fixed now, coded in `analyze.py`)
Delta = mean per-case exact, main minus baseline.

| Outcome | Rule |
|---|---|
| GAIN | CI lower bound > 0 |
| LOSS | CI upper bound < 0 |
| PARITY | CI contains 0 and abs(delta) <= 1.5pp |
| INCONCLUSIVE | anything else; report the bound |

Cost is reported as measured calls and USD per pass, not predicted. The claim "x times cheaper" uses measured medians only.

## Budget
- Expected: main about $0.25 to $0.35 per pass (3 passes), baseline $0.529 per pass (2 passes). About $1.8 to $2.1 in total.
- The user approved a stronger test on 2026-12-12 after being told it needs more than the remaining D49 headroom (about $0.10). This run is outside D49 and is recorded as such.
- Per-pass caps: main $0.80, baseline $1.45 (the old guard reserves up to about $0.9 per call). A halted pass resumes from its own cache.
- Pass 1 (main) runs alone first; its measured cost is checked before the rest launch. Stop if cumulative actual spend would exceed $2.40.

## Known limits
- The baseline's older run records are not in this checkout (its worktree was deleted), so the baseline is re-run fresh. The earlier single-pass numbers are context only.
- Jev is unseeded. Two passes of the baseline cannot separate a 1pp effect; the INCONCLUSIVE row exists for that.
- Synthetic, source-backed labels; not lawyer certification.
