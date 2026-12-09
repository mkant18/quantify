# SkillOpt-Sleep — night 1 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 28
- tasks mined: 8  (replayed: 8)
- held-out score: 0.100 -> 0.163
- gate: **accept\_new\_best** (accepted=True)
- no-regression gate: disabled
- tokens used: 8944

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — accepted (0.100 → 0.163)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_916eeb19ca9f` | mined:llm | 0.050 | 0.050 | unchanged |
| `llm_1138e8e29af2` | mined:llm | 0.150 | 0.275 | improved |

### `final` candidate — accepted (0.100 → 0.163)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_916eeb19ca9f` | mined:llm | 0.050 | 0.050 | unchanged |
| `llm_1138e8e29af2` | mined:llm | 0.150 | 0.275 | improved |

## Accepted edits
- \[skill/add\] When local tooling fails, test relevant authorized repository, database, and application connectors before declaring work blocked. Respect access restrictions, continue independent work, and identify only the specific operations that remain unavailable.  
  _why: Prevents a local runtime failure from prematurely ending work available through other channels._
- \[skill/add\] Track every requested acceptance criterion, including quantity, review, integration, verification, and final delivery. Verify current artifacts and complete every remaining authorized stage; historical reports and intermediate milestones do not establish completion.  
  _why: Keeps multi-stage requests focused on the full requested outcome and current evidence._
- \[skill/add\] Recover missing project scope from accessible repository files, issues, pull requests, and connected records before declaring it unavailable. For each identified research item, document primary-source evidence, relevant analogues, and remaining gaps; never invent missing scope.  
  _why: Improves scope recovery and produces inspectable research coverage for every identified item._
- \[skill/add\] For spending audits, retrieve actual charges from the requested tracker and database connector, reconcile their coverage, and compare totals against the authorized cap using the same period and currency. Cite the records; configured limits and estimates cannot establish actual spending.  
  _why: Makes budget conclusions depend on reconciled spending evidence from the required sources._

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._