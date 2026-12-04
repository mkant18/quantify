# Brief for the benchmark owner's session: step 0, option B (subset PR)

From: recursive-improvement session, 2026-12-04. Decided by Michael: option B of section 9 in
`docs/superpowers/specs/2026-12-04-recursive-improvement-plan.md` (on main). You are the only writer; this session will not
touch `origin/codex/contract-benchmark`.

## Why
Phase 2 of the plan (splits, the promotion gate) needs the benchmark, the scorer and the detector on main. As of origin/main
8a9e4e5, `pipeline/eval/`, `benchmarks/contracts/` and `pipeline/defects.py` are not there.

## What the PR should contain (base: current origin/main)
1. The 101 canonical files under `benchmarks/contracts/` (everything except `staging/`).
2. `pipeline/eval/` (scorer, validator, budget code, CLI).
3. `pipeline/defects.py`.
4. The branch's `.gitattributes` line for JSONL line endings (the frozen shard hashes fail without it).
5. The benchmark docs.
6. The benchmark's tests, trimmed of their API imports.
7. `benchmarks/` added to `.vercelignore`.

## What it must leave out
- `benchmarks/contracts/staging/` (591 audit files, including 51 holdout gold drafts). It stays on the branch as the archive.
- The `/defects` route and `self_test --suite drafting`, and any change to `api/main.py`, `api/repo.py`,
  `pipeline/link/self_test.py` or `task-state.md`. Those wait for a second PR.

## Done-check
- On a clean checkout of the PR head, with no provider keys: `python -m pipeline.eval validate` reports `ok: true`
  (21 frozen holdout shard hashes included).
- pytest on the PR head: nothing fails that passes on main. Main's baseline on this machine is 399 passed, 1 failed
  (`test_bundled_model_types_a_liability_cap_clause`, missing ONNX model), 0 skipped. Report the new counts.
- `python -I docs/research/litigation-2026-12-03/verify-package.py` still exits 0 (143 files, 510 contracts).
- No paid calls. No database writes or migrations.
- Michael reviews and merges; nobody else does.

## Known consequences (from the plan, not re-checked here)
- The detector fingerprint changes on main (it hashes `systemone.py`, which differs), so cached predictions from the branch
  do not carry over.
- Holdout shards will be on main in plain text; protection is by procedure.

## Please report back to Michael
- The PR number and head commit, the `validate` output summary, and the pytest counts.
- Whether you confirm hand-off of `pipeline/defects.py` to the improvement loop once the PR is merged (decision 3a).
