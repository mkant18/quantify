# SkillOpt-Sleep — night 1 report

- project: `M:\\Coding\_Projects\\quantify`
- backend: `codex`  replay: `mock`
- sessions harvested: 1
- tasks mined: 1  (replayed: 1)
- held-out score: 0.000 -> 0.000
- gate: **reject** (accepted=False)
- no-regression gate: disabled
- tokens used: 3468
> **Not validated.** The gate's validation slice was not disjoint from the tasks the optimizer saw (an overlapping set), so the comparison above cannot detect overfitting. Mine more tasks so a disjoint validation slice exists. Any edits below are unverified suggestions, not rejections.

## Held-out task changes
_These are observed score changes under the configured gate metric; they do not establish that a particular edit caused the change._

### `final` candidate — rejected (0.000 → 0.000)

| Task | Tags | Baseline | Candidate | Change |
|---|---|---:|---:|---|
| `task_bd5f79c554b3` | tools:exec+spawn_agent+send_message+js | 0.000 | 0.000 | unchanged |

_Review the staged artifacts, then use the adoption mode printed by the run command (`--skill` / `--all-skills` for fan-out proposals, `--legacy` for the managed skill or memory), or discard this folder._