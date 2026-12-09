# Quantify follow-up session prompt

Copy this prompt into a new session. It requests investigation and an implementation-ready plan, not implementation.

```text
Examine Quantify's remaining issues and produce a concrete, evidence-backed plan to solve the most important ones. Challenge the proposed approaches rather than restating the previous report. Use cheap Luna subagents for bounded independent diagnosis/review, with the coordinating agent integrating their conclusions.

Repository: https://github.com/mkant18/quantify
Branch: codex/improve-wording-retrieval
Prepared workspace: M:/Coding_Projects/quantify/.worktrees/wording-retrieval
Keep all work under the existing M:/Coding_Projects/quantify project. Preserve owner checkouts, original Antigravity sessions and frozen candidates. Read C:/Users/micha/.codex/harness-tools.md and applicable AGENTS.md instructions first. Verify local branch/GitHub state instead of assuming it is unchanged.

Read in order:
1. task-state.md
2. docs/plans/2026-12-04-issues-and-plan.md
3. docs/evidence/2026-12-04-wording/REPORT.md and FINAL-REVIEW.md
4. docs/evidence/2026-12-04-wording/budget.json, AUTHORING-LEDGER.md, SELECTION-DECISION.md and REPAIR.md
5. docs/evidence/2026-12-04-wording/challenge-lock-repaired.json, challenge-resume-history.json, integrity-verification.json and REPRODUCE.md
6. docs/evidence/2026-12-04-continuation/REPORT.md for earlier repairs and remaining asynchronous-cost/runtime limits.
Use rg for targeted source/evaluation inspection. Read saved results/traces before considering another run. Distinguish selected final artifacts from historical/rejected versions. Do not execute obsolete instructions in old handoffs.

Baseline identities:
- Completed wording evidence commit: ad3e40146f741ebe5d1baed8bcc8b507cc2b94fe.
- Frozen application commit: e355a47e1e3d955f1c6fba1df1efa2765581ead7.
- Application SHA256: db7fb366e30654240e6bc9585b12c59182503818f20c6b55ac123f56e2f40304.
- Repaired evaluator SHA256: bb85c43d9053e7de32b64a0d6776a1b1123db64eb39638418ef89624bce258c0.
- Prior preserved candidate: 62ec8f9ea22e8cb3372dca76ea9252714443bceb in audit-antigravity-tuning.
- Later commits add publication/planning material; verify hashes rather than treating branch HEAD as the application freeze.

Current result: original wording positives 0/3 to 1/3; new development positives 0/3 to 1/3; reserved constructed positives 0/6 to 1/6. Every gain is PPG. Three scored challenge negatives remain rejected, but both reserved PPG negatives were quarantined before testing. Wood/JMD and one PPG variation still miss. This is not a population accuracy estimate.

Hard boundaries:
- 200/200 semantic examples are charged. No allocation remains. Both original final and supplemental challenge are consumed. Do not add examples, paraphrases, replacements or compositions, or reshuffle exposed failures into a fresh test. Structural fixtures/existing-input analysis do not establish new semantic validity.
- Preserve frozen application/evaluator/data/custody artifacts, all markers and historical failures. A new budget may be proposed but needs explicit authorization before new examples are authored. Do not assume an increase to the 200 ceiling.
- Planning and read-only technical investigation are authorized now. Do not modify application behavior, deploy, merge, mutate production, run paid providers, train weights or automatically replace providers. Do not run another final campaign or overwrite results/locks.
- Keep stored source commentary distinct from a new draft analysis, similarity distinct from legal relevance, synthetic estimates visibly synthetic and incomplete costs visibly incomplete.
- Prior GitHub publication authorization is not merge/deployment authorization. Preserve the branch's deployment safeguard. Future approved implementation needs a new codex/ branch/worktree on M: and an intact frozen comparison baseline.

Investigate and prioritize:
1. Evidence quality: independent agreement/case-family grouping, relevance adjudication, ambiguous negatives, no reserved PPG negatives and exhausted budget. Which conclusions are supportable?
2. Retrieval: hard CUAD type filtering, candidate representation, literal context gate, global winner/margin versus eligibility, and multi-case/different-type requirements. Separate reproduced failures from code hypotheses. Explain the broad fallback's forbidden Kamco and unjudged MetLife returns.
3. Incomplete judgments: ex_112's extra MetLife and ex_113's required cases. Preserve uncertainty; never change labels just to make a candidate pass.
4. Product meaning: no-similar-clause summary alongside a retrieved reference; no-match/no-evidence/not-checked/unavailable states; stored-reference and synthetic-risk disclosures.
5. Full accounting: late asynchronous work, /specialists coverage, durable final usage or explicit unknown states, timeout/cancellation semantics and cold/warm behavior.
6. Reproducibility/runtime: model/index compatibility, byte-hash setup, preflight, local-Qwen-only capability, intended hosted runtime and source-access limits.

Compare the smallest sufficient options. Do not default to lower thresholds, a larger model, a new framework or weight fine-tuning. Explain why the recommendation is preferable, what it may break and what evidence could falsify it. Specify stop rules and rollback.

Save docs/plans/quantify-implementation-plan.md with:
- Ranked issues, exact code/artifact pointers, and observed versus hypothesized status.
- Chosen approaches and rejected alternatives.
- Ordered tasks, concrete files/functions, dependencies, owner roles and bounded effort estimates.
- Meaningful regression/API/UI checks, expected artifacts and acceptance gates. Separate technical correctness, semantic relevance and runtime qualification.
- Example/cost authorization ledger: work possible with the exhausted cohort versus work requiring new approval. Specify sampling/adjudication/custody before authoring text.
- Candidate freeze, matched comparisons, uncertainty reporting, failure retention and rollback.
- The smallest actionable first implementation slice and decisions genuinely needing owner input.

Keep task-state.md current. Complete investigation and write the plan; do not stop with an offer to create it. This session ends with a reviewable plan, not unrequested implementation. Do not automatically create another Codex chat.
```
