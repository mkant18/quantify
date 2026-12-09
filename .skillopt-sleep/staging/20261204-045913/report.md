# SkillOpt-Sleep — night 1 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 4
- tasks mined: 3  (replayed: 3)
- held-out score: 0.200 -> 0.200
- gate: **reject** (accepted=False)
- no-regression gate: disabled
- tokens used: 21943

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — rejected (0.200 → 0.200)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_75a16eaeb850` | mined:llm | 0.200 | 0.200 | unchanged |

### `final` candidate — rejected (0.200 → 0.200)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_75a16eaeb850` | mined:llm | 0.200 | 0.200 | unchanged |

## Rejected by gate (kept as negative feedback)
- \[skill/add\] For spending audits, retrieve the established budget and its currency, scope, and reset window from existing authoritative records. Query actual spending through the requested database connector; project or table discovery alone does not satisfy the audit.
- \[skill/add\] Reconcile budget errors against the exact failed attempt: locate its request or run identifier, timestamp, original error, effective limit, and usage counted at failure. Distinguish spending limits, provider quotas, and connector access failures; current totals alone cannot explain a historical rejection.
- \[skill/add\] When a read-only query fails, inspect the returned error and connector capabilities, then pursue a supported correction or another authorized read operation. Use alternative sources only when the task permits; never bypass access controls or treat a failed query as evidence of budget exhaustion.
- \[skill/add\] Compute spending for the budget's matching scope and time window, accounting for duplicate records and separating recorded charges, reservations, and estimates. Report the limit, total, remaining balance or overage, and evidence sources; identify missing coverage and leave unsupported amounts unknown.

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._