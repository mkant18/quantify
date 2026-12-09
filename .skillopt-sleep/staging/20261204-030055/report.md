# SkillOpt-Sleep — night 1 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 1
- tasks mined: 1  (replayed: 1)
- held-out score: 0.000 -> 0.250
- gate: **reject\_unverified** (accepted=False)
- no-regression gate: disabled
- tokens used: 2540
> **Not validated.** The gate's validation slice was not disjoint from the tasks the optimizer saw (an overlapping set), so the comparison above cannot detect overfitting. Mine more tasks so a disjoint validation slice exists. Any edits below are unverified suggestions, not rejections.

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `skill` candidate — accepted (0.000 → 0.250)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_fbc955539a87` | mined:llm | 0.000 | 0.250 | improved |

### `final` candidate — rejected (0.000 → 0.250)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `llm_fbc955539a87` | mined:llm | 0.000 | 0.250 | improved |

## Unverified suggestions (not validated — review before adopting)
- \[skill/add\] For research spanning multiple contract versions and flagged clause defects, track each requested item and report its supporting evidence or unresolved search gap; representative examples do not establish complete coverage.
- \[skill/add\] Distinguish direct litigation from analogous litigation. Verify which agreement, version and clause each case concerns; explain the relevant similarity and material differences when citing an analogy.
- \[skill/add\] Support litigation findings with verified links to primary case documents and docket records where available. Confirm case identity and distinguish allegations, rulings and procedural status; disclose inaccessible or unverified sources.
- \[skill/add\] When no supporting case or docket is located, state the search scope and unresolved gap; do not treat an unsuccessful search as proof that no litigation exists.

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._