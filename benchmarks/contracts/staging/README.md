# Authoring and review audit workspace

These author drafts, private gold packets, revision history and reviewer scripts were saved to GitHub at the user's checkpoint request. They are excluded from manifest input/gold/review lists and detector runs. Some drafts are rejected, superseded or incomplete; only the canonical manifest identifies accepted records.

The `sole-review/checkpoint` directory preserves historical reviewer state. Its correction scripts predate the applied v1.1 corrigendum, contain placeholders and must not be rerun blindly. The canonical `legal-corrigendum.json` records the completed source correction and re-freeze. Follow the root `task-state.md` for current progress.

Staging is ignored by default. Text/source files intentionally saved in Git remain available for audit; compiled caches, raw provider outputs and credentials remain local. Structural validation of canonical records does not accept staging drafts.
