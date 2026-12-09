# SkillOpt-Sleep — night 2 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 8
- tasks mined: 2  (replayed: 2)
- held-out score: 0.000 -> 0.200
- gate: **accept\_new\_best** (accepted=True)
- no-regression gate: disabled
- tokens used: 3892

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — accepted (0.000 → 0.200)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_2f7c913d1104` | mined:llm | 0.000 | 0.200 | improved |

### `final` candidate — accepted (0.000 → 0.200)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_2f7c913d1104` | mined:llm | 0.000 | 0.200 | improved |

## Accepted edits
- \[skill/add\] OVERRIDE: Fulfill the requested deliverable and output contract first. Apply the type-system instructions above only when relevant to typed code, signatures, or schemas.  
  _why: Keeps unrelated type-system guidance from displacing the requested domain analysis._
- \[skill/add\] In evidence-based reviews across document versions, connect every flagged defect to relevant primary authorities, citing each source and explaining which versions it supports; explicitly mark unsupported defects.  
  _why: Makes coverage traceable by defect and version rather than presenting disconnected findings and sources._
- \[skill/add\] After researching direct authority, search for materially analogous cases. Explain the shared mechanism, consequential differences, and limits of each analogy.  
  _why: Deepens coverage while distinguishing direct support from analogous reasoning._
- \[skill/add\] Document unresolved research with the issue, sources and search approaches tried, results, and remaining gap. Treat an unsuccessful search as incomplete evidence, not proof that no authority exists.  
  _why: Makes research gaps visible and supports targeted follow-up without overstating completeness._

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._