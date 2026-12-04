# Quantify: major issues and proposed next plan

Prepared 4 December 2026. Technical assessment and proposed work, not a claim of legal correctness or authorization to deploy. Includes a separate, read-only Luna review of saved evidence and retrieval code.

## Recommendation

Keep the bounded retrieval improvement as the comparison baseline. First make the product's statements consistent with what it checked, resolve incomplete relevance judgments, and improve failure diagnostics. Then compare narrowly defined retrieval alternatives. Do not start with weight fine-tuning, a new provider, or a globally lower similarity threshold: the evidence does not establish that these solve the actual failure modes.

The main obstacle is **trustworthy relevance evidence**, followed by **retrieval that confuses clause type with the mechanism being searched**. More successful API calls alone solve neither problem. A next session can produce an implementation-ready plan from existing artifacts without spending another semantic example.

## Established baseline

Branch: `codex/improve-wording-retrieval`. Completed wording evidence: `ad3e40146f741ebe5d1baed8bcc8b507cc2b94fe`. Frozen application: `e355a47e1e3d955f1c6fba1df1efa2765581ead7`. Publication/planning commits do not alter that application. The prior candidate is `62ec8f9ea22e8cb3372dca76ea9252714443bceb`; unchanged main used for the earlier comparison is `f6beb004bfc341d42141e69137edaac0b8828177`.

Measured gains: original exposed positives **0/3 -> 1/3**, new development positives **0/3 -> 1/3**, reserved constructed positives **0/6 -> 1/6**. Every gain is PPG; both endpoints agree. Three usable challenge negatives remain rejected, but both reserved PPG negatives were quarantined before testing. Wood, JMD and one reserved PPG variation still miss.

431 application tests, 45 evaluator tests, 1,602 selected paired API-route requests, and eight browser requests with 40 checks passed. Those establish their technical scope, not population accuracy. **200/200 examples are charged**. Both final campaigns are consumed. Eight disputed new labels remain quarantined and charged; there is no replacement budget.

Evidence: [wording report](../evidence/2026-12-04-wording/REPORT.md), [independent review](../evidence/2026-12-04-wording/FINAL-REVIEW.md), [earlier continuation report](../evidence/2026-12-04-continuation/REPORT.md), [budget ledger](../evidence/2026-12-04-wording/budget.json).

## Major issues

| Priority | Issue and evidence | Recommended approach | Acceptance condition / tradeoff |
| --- | --- | --- | --- |
| P0 for an improvement claim | Small, dependent evidence; no independent agreement-level gold or scored reserved PPG negatives; eight ambiguous new labels; budget exhausted. | Define relevance and negative-label rules before authoring another set. Arrange independent source adjudication, agreement/case-family grouping and separate custody. Propose a new capped budget only if the owner chooses to extend the ceiling. | More curation before tuning. Without explicit new allocation, use existing inputs only as exposed diagnostics/regressions; do not manufacture fresh validation. |
| P1 | Wood is classified Revenue/Profit Sharing while its expected reference is Exclusivity. JMD has a compatible type but low similarity. | Separate candidate generation from acceptance. Compare a soft type preference or small candidate union against the current strict gate; retain conservative relevance/abstention checks afterward. | More candidates can add wrong cases. The broad fallback already produced forbidden Kamco and unjudged MetLife; recovering these spillovers is unacceptable. |
| P1 | PPG fallback relies on literal license/transfer context, `.60` similarity and `.03` margin. `wc_009` skips the context gate. These are development-selected guards. | Investigate a compact mechanism representation and explicit eligibility policy, changing one decision at a time. Treat the consumed miss as a hypothesis, not a command to add its missing synonym. | Widening language coverage can weaken rejection. Require independently labeled contrasts before a generalization claim; preserve the old failure. |
| P1 | `ex_112` retains an extra unjudged MetLife return in both arms. Earlier `ex_113` retains a two-case/different-type requirement. | Re-adjudicate existing source records through a versioned overlay. Specify all-required-case, exact-reference, relationship/status and extra-result rules. | Unknown is not irrelevant; unchanged is not correct. Do not suppress a case by ID or weaken labels to improve scores. Rejudging old records creates no fresh test evidence. |
| P1 for trust; small change | Summary says no similar real clause is available while displaying PPG. “Nothing flagged” can be mistaken for a safety finding. | Distinguish wording-family outcome, retrieved references and service availability. State no family matched when that is the actual result; acknowledge available references. Keep notes attached to their reviewed clause. | Verify found/no-found/error states with already charged text and structural fixtures. Copy changes must not alter retrieval, classification or risk values. |
| P1 for metered operation | Late work is disclosed as incomplete, but final usage is not recovered into the closed response ledger. Other `/specialists` futures are outside current pending-stage tracking. | Inventory every provider call. Choose bounded completion/cancellation or durable late reconciliation keyed by run/call IDs, according to actual cancellation semantics. | Timeout does not prove cancellation or no billing. Every launched call needs final accounting or a durable explicit unknown state, without double counting. Local zero-spend runs do not qualify live billing. |
| P2 before release | Gain is local-Qwen-only; other embedding providers skip it. Hosted startup, concurrency, outages and provider operation remain unqualified for this candidate. | Identify the intended runtime, exact models/index, resource/startup budgets and actual endpoint/UI journeys. | No automatic provider replacement, paid calls or deployment. Local success is not hosted behavior until measured in that runtime. |
| P2 | Reproduction needs ignored models, byte/EOL-sensitive hashes and several evaluators. A serializer mismatch required a disclosed zero-request resume. | Improve future preflight and provenance conventions; test serialization with structural dummy IDs before consuming data. Specify byte-preserving setup and dependency checks. | Preserve scoring semantics and completed locks. Do not rewrite historical failures into a cleaner story. |

Code pointers: [`api/repo.py`](../../api/repo.py), especially `retrieve_precedents`, `_retrieve_reviewed_mechanisms`, `analyze` and `specialists`; [`api/plain.py`](../../api/plain.py); [`FlagCard.tsx`](../../web/src/components/FlagCard.tsx); [`pipeline/spend.py`](../../pipeline/spend.py); [`api/main.py`](../../api/main.py). Supporting records: [diagnosis](../evidence/2026-12-04-wording/diagnosis.md), [spillovers](../evidence/2026-12-04-wording/retrieval-spillover.json), [selection decision](../evidence/2026-12-04-wording/SELECTION-DECISION.md), [verifier repair](../evidence/2026-12-04-wording/REPAIR.md).

An additional code-level hypothesis deserves investigation: the supplemental retriever ranks all reviewed cases, then checks the winner's type/context eligibility. An ineligible winner can force abstention despite an eligible alternative. That is a conservative interaction with the global margin, not a reproduced new failure in the saved cases. Compare prequalified ranking only while retaining an explicit competing-case/rejection guard; do not silently remove the safety meaning of the global comparison.

Synthetic loss/risk figures and case similarity must remain distinct from empirical probability and legal advice. The reviewed reference collection is small; no hit cannot establish absence of litigation. Earlier browser work checked source-link targets but encountered a source site's access gate, not successful rendering of every citation. Broader coverage and source verification require provenance, not just higher similarity scores.

## Repairs to preserve

Do not restart the audit. Cold raw-pgvector serialization now has a real API-path regression. Strict evidence/status scoring, source/reference qualification, grouping/exposure records, exact-lookup versus new-wording separation, local request accounting and stored-reference presentation were implemented and tested. The ID serializer defect was repaired with preserved history; the final campaign completed. Keep these safeguards. Historical headline numbers remain historical.

## Proposed work plan

This sequence is a concrete starting plan for the follow-up session to examine and refine. It does **not** authorize implementation, deployment, training or exceeding the example cap.

| Stage | Work and deliverable | Completion gate |
| --- | --- | --- |
| 0. Verify baseline | Read current task-state, both reports, budget, locks and review. Verify branch/source hashes and dependencies. Produce an evidence map separating facts, hypotheses and untested claims. | No missing custody artifacts or reclassification of consumed tests as fresh. Record unavailable dependencies; do not replace providers. |
| 1. Specify product states and accounting | Design the minimal summary fix and a state matrix: family matched/not matched, references found/none, unavailable dependencies, pending/incomplete costs. Trace `/score`, `/analyze`, `/specialists` call lifecycles. | Concrete files, structural tests and real UI checks specified. Existing charged inputs suffice. Decide bounded work versus durable reconciliation before coding. |
| 2. Resolve judgment model | Examine `ex_112`/`ex_113`, quarantines, source status and exact/analogous relationships. Write an adjudication rubric and unresolved-label register with reviewer roles. | Each label is supportable, disputed or unknown; no forced negative or retroactive fresh-test claim. New examples remain uncreated without budget authorization. |
| 3. Choose retrieval experiment | Compare strict routing, soft-type candidate generation with conservative acceptance, and reviewed-mechanism eligibility/representation. Use saved ranks/traces first; state falsifiable explanations for misses. | Select the smallest discriminating experiment with expected failure modes, per-mechanism metrics and stop rules. Reject blanket threshold reduction and restored generic fallback absent supporting evidence. |
| 4. Design verification and budget | Write a proposed charged-example ledger, grouped sampling, independent adjudication/custody and frozen request plan. Separate lookup, wording, source/status, API and UI metrics. | Explicitly authorize a new ceiling before any new semantic text. Choose feasible group counts from the needed evidence strength. If the ceiling stays 200, limit claims to correctness and exposed regression evidence. |
| 5. Package implementation | Produce ordered tasks with files/functions, dependencies, meaningful tests, commands, artifacts, effort ranges and rollback. Future code uses a new `codex/` branch/worktree on M:, retaining the locked baseline. | A colleague can execute the first task without redesign. Freeze selected implementation before any newly reserved evaluation. Preserve failures; disclose verifier repairs. |
| 6. Plan runtime qualification | Specify actual host/provider configuration and cold/warm, concurrency, outage, credit, cap and long-request journeys. Retain auth/source/synthetic disclosures. | No release recommendation before required API/UI/accounting evidence exists in that runtime. Deployment, production changes and provider purchases require their own authorization. |

Compare arms under matching models, index, requests, evaluator and configuration. Report per-family positive retrieval and negative rejection separately; require correct reference/source/relationship status and account for extra unjudged results. Preserve known spillover regressions. Repeated endpoints are not independent samples. Report complete cost and cold/warm timing with clear limits.

Prefer copy/state correctness and diagnostics before architecture changes; prefer separating candidate generation and acceptance before training. A reranker becomes worth considering if required references reach the candidate set but simpler acceptance rules cannot separate relevant and irrelevant results. Training requires independently adjudicated data, a stable unsolved problem and explicit budget/authorization.

Stop an experiment if it adds forbidden/irrelevant/unjudged cases, obscures incomplete costs, changes source/relationship meaning, or merely fits consumed examples without usable validation. Save the result. If no safe improvement is established, keep the bounded baseline and say so.

## Publication and follow-up

The user authorized saving the completed work and these documents to the existing private GitHub repository. Push only the review branch; no merge or deployment. Its history includes the original audit, both implementation stages, saved failures/results and locks. Local secrets, ignored model weights, running processes and the live database are not a GitHub backup; reproduction still requires documented local dependencies.

Before pushing, `vercel.json` adds `codex/improve-wording-retrieval: false` alongside existing `main: false`. This is a publication safeguard, not a runtime optimization. Vercel documents that unspecified branches otherwise permit automatic deployments. [Vercel Git configuration](https://vercel.com/docs/project-configuration/git-configuration).

Use the [follow-up prompt](2026-12-04-follow-up-prompt.md). Do not treat old `CONTINUE.md` instructions as permission to rerun a now-consumed final; current task-state, locks and reports supersede historical budget/final instructions.
