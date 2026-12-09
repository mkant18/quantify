# Rollback retention bootstrap failure

The first helper invocation exited before inserting either receipt or running a policy probe. It had created schema `policy_retention_c1660684a7044b808360b0a7f2d8580f` and applied migrations 0008, 0009, and 0011; the `spend_event`, `run_trace`, and `spend_attempt` tables each contained zero rows when checked. The schema remains on the disposable PostgreSQL container for review.

- Error: `ModuleNotFoundError: No module named 'pipeline'` while importing `pipeline.spend`.
- Cause: running a script by file path put its `docs/.../accounting` directory on Python's import path but omitted the worktree root.
- Correction: the retained helper adds the resolved worktree root to `sys.path` before importing project modules.
- Persisted error log: none. The traceback is in the first helper invocation's execution transcript; it was not written to a file.
- Follow-up proof: `policy-rollback-retention.json` records the later successful run under a different retained schema.
