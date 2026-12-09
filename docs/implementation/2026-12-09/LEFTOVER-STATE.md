# Leftover local state recovered 2026-12-09

This directory archives local state that was sitting uncommitted in the owner checkouts. Nothing here is current: it is kept for provenance so the work is not lost, and nothing in it should override the handoff in [`task-state.md`](../../../task-state.md).

## Sources

| Source | Location | Timestamp | Base commit |
|---|---|---|---|
| Uncommitted working-tree edit | `M:\Coding_Projects\quantify-base\task-state.md` | 2026-12-03 14:43 -0500 | `0f796df` (Add Vercel Web Analytics to React app) |
| Stash entry | `M:\Coding_Projects\quantify-base` `stash@{0}` — "On codex/review-prs-3-4: PR review task state in isolated worktree" | 2026-12-03 21:23 -0500 | `0f796df` |
| Local staging tree | `M:\Coding_Projects\quantify\.skillopt-sleep\` | 2026-12-04 → 2026-12-07 | untracked in that checkout |

Both `task-state.md` snapshots were 33 insertions / 22 deletions against commit `7d63e6b`, which is old history.

## Archived snapshots

- [`task-state-uncommitted-quantify-base.md`](task-state-uncommitted-quantify-base.md) — verbatim copy of the uncommitted edit ("PR 1 review and Vercel deployment", plus the concurrent contract litigation research notes and the milestone/verification addenda).
- [`task-state-stash-0-codex-review-prs-3-4.md`](task-state-stash-0-codex-review-prs-3-4.md) — verbatim content of `stash@{0}` ("Review, fix and merge PRs 3 and 4").

The two snapshots are different branches of work from the same evening, not successive revisions of one file, so both are archived rather than merged into each other.

## Reconciliation with `origin/main`

`origin/main` already carries a newer `task-state.md` — "Quantify substantial improvement — handoff state", last written by `a837e8a` on 2026-12-04, describing the faster-policy / grounded-compatibility delivery on branch `codex/substantial-improvement`. That content is newer than both Dec 3 snapshots and remains the live handoff unchanged. The only edit made to `task-state.md` on this branch is a one-line pointer to this directory, so the recovered material is discoverable without displacing the current state.

## `.skillopt-sleep/` (excluded, not committed)

The `.skillopt-sleep/` tree (117 files, ~1.35 MB, all text: `.json` 63, `.jsonl` 26, `.md` 27, `.latest` 1) is the nightly SkillOpt-Sleep staging output, and every run in it was rejected (`accepted=False`). It is **not** part of this branch: the directory is excluded via a `.skillopt-sleep/` entry in the root `.gitignore` and remains untracked in the owner checkout, where the nightly runs keep rewriting it. Committing it would dirty the working tree on every nightly run.

Provenance notes from the pre-exclusion review scan (kept for the record):

- Scanned for credential shapes (private keys, `sk-`/`ghp_`/GitHub PAT tokens, JWTs, connection strings, `*_API_KEY`/`TOKEN`/`SECRET` assignments, AWS keys) and found none.
- The `evidence.jsonl` files contain harvested session excerpts (heads of user prompts and truncated assistant outputs) from this private repository's agent sessions, plus local machine paths and third-party skill text — another reason the tree stays local-only rather than being archived into the repository.

## Not done

The `quantify-base` checkout was not modified, `stash@{0}` was not dropped, and the original `.skillopt-sleep` directory was left in place (now gitignored rather than committed).
