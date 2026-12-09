# Static wording-evaluation review

Read-only review of `eval/wording_eval.py`, `eval/test_wording_eval.py`, `eval/wording_dev.json`, `eval/wording_label_overlay.json`, `docs/evidence/2026-12-04-wording/PROTOCOL.md`, `eval-design.md`, and `AUTHORING-LEDGER.md`. Reserved challenge contents and consumed original-final contents were not opened. No semantic examples or API runs were executed.

## Findings and resolution

- Initial review found challenge parsing occurred before the create-once marker and a direct worker path could bypass the parent lock/snapshot checks. The current working version creates the marker before parsing (`eval/wording_eval.py:516-526`) and requires a matching parent marker, lock, and role snapshot in worker dispatch (`:591-618`).
- Initial review found `hard_negative_safe` counted rows without checking outcome status. The current metric requires `score.passed is True` (`eval/wording_eval.py:430-432`).
- Candidate cleanliness is checked during freeze, and worker provenance is checked against preflight snapshots (`:366-379`, `:224-230`, `:526-530`). This is static evidence only; no full paired run verified behavior.
- Remaining pre-freeze check: challenge freeze currently accepts caller-supplied dataset and overlay paths, so the guard must reject unapproved bytes before parsing. The evaluator author is adding the approved reserved-artifact hash/ID/count check. Recheck it against ledgered dataset SHA-256 `5709E0E5E9370F7897A900C44E49272CFE9FC9E50A3EE87AAA9F8B79DCE33D20` and the authorized overlay fingerprint, while keeping the reserved files unopened until lock. No freeze or challenge run was performed in this review.

## Scope limits

This review does not establish live endpoint behavior, request/spend completeness, or successful zero-provider operation. It does not authorize merge, deployment, paid calls, provider replacement, or permanent database writes.