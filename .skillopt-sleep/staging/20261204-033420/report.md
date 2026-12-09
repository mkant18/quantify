# SkillOpt-Sleep — night 1 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 2
- tasks mined: 2  (replayed: 2)
- held-out score: 0.200 -> 0.275
- gate: **accept\_new\_best** (accepted=True)
- no-regression gate: disabled
- tokens used: 4308

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — accepted (0.200 → 0.275)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_459b2945fde5` | mined:llm | 0.200 | 0.275 | improved |

### `final` candidate — accepted (0.200 → 0.275)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_459b2945fde5` | mined:llm | 0.200 | 0.275 | improved |

## Accepted edits
- \[skill/add\] OVERRIDE: Windows UI initialization must not block non-UI work. If a runtime fails, use an independent authorized read method when available; read-only access still permits inspection. Report blockers only for capabilities actually unavailable.  
  _why: Prevents an automation runtime failure or write restriction from prematurely blocking handoff review._
- \[skill/add\] When resuming interrupted work, read the prepared handoff first and preserve its locked constraints, completed work, retry history, and remaining budget. Do not restart completed stages or infer missing state.  
  _why: Makes continuation depend on recorded progress and limits rather than restarting or guessing._
- \[skill/add\] Use the lowest-cost authorized subagents suitable for bounded subtasks. Before delegating or running evaluations, account for completed and outstanding consumption against the remaining budget; do not launch work whose cost cannot be bounded within it.  
  _why: Turns cost and evaluation limits into checks performed before spending the remaining allowance._

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._