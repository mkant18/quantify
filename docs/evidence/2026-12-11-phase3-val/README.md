# Phase 3 live evaluation campaign — 2026-12-11

Backend: `jev:jev-1.14.0` (TypeSafe), budget-capped via `pipeline/eval/budget.py`
persistent reservation ledger. Backend note: the `kev` fallback (`jaredpalmer/kev-4b`)
is delisted from OpenRouter (HTTP 404) and the previously stored `TYPESAFE_API_KEY`
was rejected (HTTP 401); a fresh key was supplied by the user for this campaign.

## Runs

| Run | Code | Split | Cases | Calls | USD | Artifact |
|---|---|---|---|---|---|---|
| dev-fast candidate | `c85e7cd` (Phase 3A) | dev-fast 150 | 150/150 | 1043 | 0.2440 | `devfast-candidate-run-manifest.json` |
| baseline val | `b129dbd` (Phase 2B, isolated worktree) | val 300 | 300/300 | 1573 | 0.5288 | `baseline-val-manifest.json`, `baseline-val-score.json` |
| candidate val (pre-hotfix) | `8572a51` (Phase 3A + Phase 4 web) | val 300 | 300/300 | 3149* | 0.7526* | `candidate-val-manifest.json`, `candidate-val-score-pre-hotfix.json` |

\* ledger is cumulative across runs sharing `.cache/contract-eval/budget.sqlite`.

## Headline result (the eval earned its keep)

The Phase 3A candidate **regressed** on val versus the Phase 2B baseline:

- `exact_case_accuracy`: 0.6167 → 0.5767
- `context_overreach_rate`: 0.1304 → 0.2174
- `grounded_recall`: 0.6712 → 0.6542; `legal_source_recall`: 0.8852 → 0.8197
- `clean_false_alarm_rate`: unchanged (0.0286)

Case-level diff: 29 cases lost findings the baseline had, 18 gained some.

## Root cause & hotfix (commit `83dd2da`)

`route_rules` emitted `status: "absent"` for rule×clause pairs the router **never
sent to a model** (empty-brief gate + family gate) — asserting unverified absence
on 84 annotated decisions, flipping gold `insufficient_context` labels to `absent`
and doubling negative overreach. Router skips now yield `insufficient_context`
("…not assessed"). Val replay of the hotfix: overreach 0.2174 → 0.1304 (baseline),
exact 0.5767 → 0.5800.

Disproven along the way (with measurements, see commit message):
sanitize-vs-verify offset mismatch (sanitize changed 0/300 val docs);
rule-selection dedup as regression source (84/94 drops were unlabelled FP
suppression — load-bearing; a prune-floor variant was A/B'd live and reverted).

## Noise floor (measured, governs all single-pass interpretations)

Two live passes of **byte-identical** requests (25/25 dev-fast cases replayed to
identical `(state, questions)`): 32/4365 gate choices and 10/412 defect threshold
decisions differed (Jev is unseeded). Single-pass ±2–4pp on 150 cases is noise.

## Spend

≈ $1.53 of the $4.00 D49 ceiling through the hotfix (dev-fast 0.244 + baseline val
0.529 + candidate val ≈0.75 cumulative-ledger share), plus the fenced_text A/B pass
(≤ $0.60 cap) and the final post-hotfix val rerun.