# Paused authoring and review workspace

Saved to GitHub at the user's explicit pause/checkpoint request. These are author drafts, private gold packets, revision history, reviewer scripts and unapplied corrections. They are not the accepted corpus and are excluded from manifest input/gold/review lists and detector runs. Some drafts are rejected or stale.

The sole-review/checkpoint directory preserves formerly ephemeral reviewer state. Its correction scripts are UNAPPLIED and contain placeholders requiring the pending h02 author packet and reviewed verdicts. Do not execute them blindly. Follow the root task-state.md and resume only after the user asks.

Normal author staging remains ignored; this checkpoint deliberately tracks its text/source files. Compiled Python caches and raw provider outputs remain local. Canonical validation passing structurally does not approve these drafts or resolve the known source correction.
