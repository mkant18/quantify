# SkillOpt-Sleep — night 2 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 66
- tasks mined: 11  (replayed: 11)
- held-out score: 0.150 -> 0.200
- gate: **accept\_new\_best** (accepted=True)
- no-regression gate: disabled
- tokens used: 12222

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — accepted (0.150 → 0.200)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_76bebea8ba33` | mined:llm | 0.150 | 0.200 | improved |

### `final` candidate — accepted (0.150 → 0.200)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_76bebea8ba33` | mined:llm | 0.150 | 0.200 | improved |

## Accepted edits
- \[skill/add\] Treat tool failures as route-specific. Before declaring a blocker, try another available, authorized access route; respect read-only restrictions and approval denials, and continue independent work that remains possible.  
  _why: Prevents one unavailable interface from prematurely ending the entire task._
- \[skill/add\] Check existing artifacts against the current requirements, complete every authorized workflow phase, and verify the requested final state. Distinguish completed deliverables from partial work and unresolved blockers.  
  _why: Prevents old publications, reviews, or checkpoints from substituting for requested implementation, validation, or delivery._
- \[skill/add\] For spending audits, actually query the live tracker through the requested connector and reconcile recorded charges with the applicable configured budget for the same period. Keep defaults, estimates, and incomplete provider billing distinct from verified totals.  
  _why: Makes budget conclusions depend on current usage and configuration rather than documentation or attempted access._
- \[skill/add\] When a continuation prompt is requested, include verified workspace, branch and checkpoint details; assessment, plan and handoff locations; authorization and constraints; unfinished work; and the next executable action. Identify any unverified checkpoint explicitly.  
  _why: Makes the handoff actionable without requiring the next session to reconstruct prior context._

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._