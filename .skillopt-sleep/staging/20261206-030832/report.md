# SkillOpt-Sleep — night 3 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 42
- tasks mined: 3  (replayed: 3)
- held-out score: 0.350 -> 0.350
- gate: **reject** (accepted=False)
- no-regression gate: disabled
- tokens used: 7658

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — rejected (0.350 → 0.275)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_0f3741b280e6` | mined:llm | 0.350 | 0.275 | regressed |

### `final` candidate — rejected (0.350 → 0.350)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_0f3741b280e6` | mined:llm | 0.350 | 0.350 | unchanged |

## Rejected by gate (kept as negative feedback)
- \[skill/add\] Make implementation handoffs self-contained: include verified findings, evidence locations, affected components, ordered changes, hard constraints, observable acceptance checks, and completion criteria. Mark unknowns explicitly; never replace the investigation with a generic instruction to fix important issues.
- \[skill/add\] Prioritize changes by demonstrated user impact. Compare proposed alternatives against the existing system using task-relevant quality, speed, and cost measures; distinguish expected improvements from measured results.
- \[skill/add\] Carry every explicit budget, workspace-isolation requirement, prohibited action, and protected-state constraint into implementation, handoffs, and recovery attempts. Treat these as acceptance conditions that remain binding when tools fail.
- \[skill/add\] When execution infrastructure fails, try independent permitted capabilities and continue unaffected work; do not repeat identical failing calls or bypass restrictions. If execution remains unavailable, identify the exact unfinished work and provide an evidence-backed continuation within the requested output format.

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._