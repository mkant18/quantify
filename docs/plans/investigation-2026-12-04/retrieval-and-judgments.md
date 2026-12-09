# Retrieval and relevance judgments investigation — 4 December 2026

## Scope and conclusion

Read-only investigation of the frozen Quantify wording candidate and its saved evidence. No application, evaluation, query, label, provider, model, API, final-campaign, or owner-checkout changes were made. The 200/200 semantic-example ceiling is exhausted and both finals are consumed. This memo proposes saved-artifact analysis only; it does not authorize new semantic text or a fresh evaluation claim.

Use the frozen candidate as the comparison baseline. First resolve existing relevance judgments in an append-only overlay and extract a saved-score decision table. Do not tune from the consumed challenge. The evidence supports separate candidate-generation and acceptance questions, but does not yet establish a winner among policies.

## Facts in the record

- `api/repo.py:596-614` runs strict clause-text retrieval first (`min_sim=0.72`); only an empty result reaches supplemental reviewed-mechanism retrieval.
- `api/repo.py:627-645` requires a predicted Anti-Assignment or Non-Transferable License type, a literal license plus transfer/assign/consent context in the query, and local `qwen3-0.6b`. The context gate is regex-based.
- `api/repo.py:667-745` embeds issue, similarity basis, and reference clause; collapses scores to the best clause per case; then ranks all cases globally. Only after ranking does it check the winner's type and its issue/basis context. `api/repo.py:749-752` then applies the `.60` score and `.03` global distinct-case margin.
- `api/repo.py:777-792` implements the original hard exact-type filter. A query's predicted type can therefore remove a reference before similarity is measured.
- The original exposed miss evidence (`docs/evidence/2026-12-04-wording/diagnosis.md:7-11`) says Wood has predicted Revenue/Profit Sharing versus expected Exclusivity and raw clause scores below `.72`; JMD has matching Liquidated Damages type but raw score `.4336`; PPG has matching Anti-Assignment type, published ref `59913`, and raw score `.5566` below `.72`.
- Composite/query-prompt diagnostics (`diagnosis.md:17-31`) ranked expected Wood, JMD, and PPG cases first, but had overlapping positive and negative scores. In the saved valid development contrasts, minimum positive was `.4775`, maximum forbidden negative `.5596`; no single score cutoff separated them. This is evidence against global threshold lowering, not a calibrated estimate.
- The selected path improves only PPG: exposed original positives 0/3→1/3, new development 0/3→1/3, and consumed reserved positives 0/6→1/6. Wood/JMD remain misses. The challenge has only three scored negatives, none PPG; reserved PPG negatives `wc_011`/`wc_012` were quarantined. (`REPORT.md:7, 47-49`; `FINAL-REVIEW.md:7-9`.) Repeated endpoints/modes are not independent examples.
- `wc_009` misses at the explicit query-context gate (`REPORT.md:49`, `FINAL-REVIEW.md:7`). This locates the branch taken; it does not establish that dropping or broadening the gate is safe.
- The generic broader fallback produced forbidden Kamco `60350` for `ex_122` and unjudged MetLife `60014` for typing row `ex_002`; both spillovers are preserved in `retrieval-spillover.json`. The selected candidate avoids new such returns but retains one historical, unresolved MetLife return on `ex_112` in both arms (`REPORT.md:39`).
- Current `exposed-candidate-dev-v2.json` canonicalizes `ex_113`, `ex_114`, and `ex_124` into one group (`group:ex_011`); expected cases are Cincom clause `60461` and Vernor clause `60460`, plus reviewed forbidden MDI. Embedding `/score` and `/analyze` each return Vernor only and score missing Cincom. `eval/prepare_cohort.py:250-276,390-425` builds those combined labels; `eval/test_scoring.py:57-74` explicitly verifies that all cases are required and partial results fail. This is an observed retrieval miss, not a scoring-rule gap. `api/repo.py:610-612` calls supplemental retrieval only if primary retrieval is empty; since primary returns Vernor, a fallback-only change cannot recover Cincom. The older `eval/results/cand_a_dev.json` pre-canonical row is historical and must not be used to characterize the current candidate.
- Five development rows `wd_006`, `wd_008`, `wd_010`, `wd_011`, `wd_012` and three reserved rows `wc_007`, `wc_011`, `wc_012` were quarantined before scoring. Reasons say the reviewed source metadata does not justify an irrelevant/forbidden judgment. They remain charged. Original query bytes and overlays must remain intact (`eval/wording_label_overlay.json`; `docs/evidence/2026-12-04-wording/reserved/label_overlay.json`; `AUTHORING-LEDGER.md:42-53`).
- Positive mappings are themselves bounded analogies: Wood refs `57478`/`57480` are golfer endorsement clauses, not the same agent marketing agreement; JMD ref `60047` uses amounts outstanding rather than JMD's maximum commitment; PPG ref `59913` is a trademark-license consent-to-assignment clause compared to patent-license rights in a statutory merger. The source review records these differences. The JMD basis wording that calls the CUAD calculation base “maximum commitment” is inaccurate; the authoring ledger says the query bytes were not changed (`AUTHORING-LEDGER.md:42-44`).

## Facts versus hypotheses

**Established facts:** type gate, context regex, global winner-first eligibility order, thresholds, frozen results, and the above misses/spillovers are directly visible in code and preserved records.

**Hypothesis A — hard type gate explains a material part of Wood's miss.** Supported by the label/type mismatch and by the saved composite ranking. It does not prove that relaxing the gate is safe, or that type prediction itself is wrong.

**Hypothesis B — clause wording representation/cutoff explains JMD and PPG.** Both have matching type and below-threshold raw clause scores; composite scores rank them better. JMD remains below the selected `.60` floor. Positive/negative overlap blocks a safe universal cutoff in these small purposive rows.

**Hypothesis C — winner-first eligibility can cause avoidable abstention.** Code ranks every case before requiring eligible winner type/context. An ineligible winner can therefore block an eligible runner-up. No saved result cited here reproduces that exact counterfactual; treat it as an unverified code-path hypothesis.

**Hypothesis D — the `wc_009` gate is over-specific.** Current evidence only shows a regex abstention. Do not infer that it is a false negative without inspecting its already-authored text and saved gate trace against the intended mechanism rubric. Do not add a synonym or paraphrase.

**Fact E — `ex_113` has a group-level two-case expectation and fails retrieval.** Current v2 returns only Vernor; Cincom is missing on both endpoints. Scoring correctly requires both. Primary retrieval nonempty prevents supplemental union. The untested remedy is shadow-only candidate union, with no change to returned results until completeness and extra-result judgments are reviewed.

## Saved-artifact decision matrix and smallest remaining diagnostic

Completed the saved-artifact reconstruction in `saved-retrieval-matrix.md`. It records the numeric ranks and gates that are present and explicitly marks counterfactuals without persisted candidate scores as unidentifiable. No API or model call was needed.

The matrix covers the three original positives and `wc_009`, separates predicted type, reference type, composite score/rank, active eligibility and abstention, and keeps endpoint duplicates within one semantic case.

1. **Hard type filter vs candidate union:** compare strict type-only with candidate generation across all types. This isolates candidate recall for Wood. For PPG/JMD, retain their current eligible types as controls. Do not alter the final acceptance rule in this contrast.
2. **Wood/JMD/PPG representation:** report clause-text and saved composite scores/ranks separately, with each positive's known hard-negative contrasts beside it. Do not select a new score floor from these data. Identify Wood's type mismatch, JMD's below-floor result, and PPG's existing hit as separate outcome causes.
3. **`wc_009` context:** inspect only its existing text and saved trace to record which regex predicate is false. Mark eligibility “unresolved” unless the already-reviewed source basis supports the mechanism. No rewritten query or context-gate experiment.
4. **Global winner/margin ordering:** from saved per-case scores, calculate current global winner/margin and the hypothetical winner/margin among references passing the existing type/context checks. Report both, including whether the removed global runner-up would have supplied the safety margin. This discriminates ordering from candidate availability without weakening the margin silently. If scores are not persisted for all cases, mark the hypothesis unresolved.
5. **Multi-case retrieval:** current v2 has canonicalized `ex_113`/`ex_114`/`ex_124` as a group and expected both Cincom and Vernor; it returns Vernor only. Because primary retrieval is nonempty, supplemental fallback is skipped. No saved counterfactual candidate union result exists. Recommend a shadow-only candidate union that records primary and fallback candidate sets plus exact references; do not change user-visible results pending completeness and extra-result acceptance.

The completed matrix can reject unsupported explanations but cannot establish generalization, authorize changing thresholds, or turn consumed evidence into a fresh test.

### Options rejected

- **Lower `.72` or `.60` globally:** positive/negative overlap, no separating cutoff in the saved purposive development scores, and observed Kamco spillover make this unsupported.
- **Restore generic all-type fallback:** known forbidden Kamco and unresolved MetLife returns remain concrete regression evidence.
- **Case-ID exclusions or relabeling extras irrelevant by default:** hides retrieval behavior and corrupts relevance labels.
- **Tune query text/add synonyms for `wc_009`:** post-challenge fitting, no remaining example budget, and no proof that the gate is the only reason it should match.
- **Train/rerank/new provider:** not the smallest diagnostic; no independently adjudicated agreement-level gold or demonstrated need for a learned model.
- **Treat eight quarantined labels as negatives, discard them from budget, or replace them:** violates preserved custody and 200/200 accounting.

## Relevance rubric and append-only overlay

Keep raw inputs, source records, `eval/manifest.json`, and historical overlays unchanged. Add a new dated overlay file only after source adjudication; never rewrite old labels or score files. Suggested structure:

```json
{
  "schema_version": 1,
  "supersedes": null,
  "adjudication_basis": "source_record_ids_and_reviewed_clause_ids",
  "entries": {
    "ex_112": {
      "label_status": "unresolved",
      "required_cases": ["sommer-v-federal-signal-1992"],
      "case_judgments": {
        "metropolitan-life-v-noble-lowndes-1994": "unknown"
      },
      "reviewers": [],
      "rationale": ""
    }
  }
}
```

Allowed statuses: `supported`, `disputed`, `unresolved`. Case judgments: `relevant`, `irrelevant`, `unknown`; do not equate absent metadata with irrelevant. Preserve original expected keys and record any proposed change as a new overlay entry with prior value, new value, source citations, reviewer identities/roles, date, rationale, and adjudication confidence. For multi-case groups, declare the required case set at group level and retain per-query required references. Keep hard-negative labels scoped to the named mechanism, not to case outcome or general legal relevance.

A positive/relevant judgment requires an explicit source-supported mechanism link and exact published reference ID; record relationship (`same_agreement`, `analogous_different_agreement`, or other existing qualified relationship), material similarities, differences, and source status. A negative/irrelevant judgment requires affirmative source evidence that the candidate does not bear on the defined retrieval mechanism, including the missing or changed subject/role/transfer path/trigger that makes it irrelevant. Mere nonappearance in the source record, different terminology, another clause type, or lack of proof is `unknown`, not irrelevant. Forbidden is reserved for explicit policy/source scope exclusion; it is not a stronger synonym for irrelevant.

For scoring, require every group-level expected case and exact expected clause reference; correct case identity, agreement relationship/status, and stored-reference scope; no wrong references; and complete judgment of every returned case. Any `unknown` extra makes relevance completeness unresolved and blocks a full pass, while still reporting retrieval behavior. A documented irrelevant or forbidden extra is a failure. Report retrieval, relevance completeness, relationship correctness, and UI/API outcomes separately. An abstention is not a positive retrieval; it is not a false negative unless a supported relevant case was eligible under the preregistered scope.

### Unresolved-label register to carry forward

| Item | Current state | Needed to resolve |
| --- | --- | --- |
| `ex_112` / MetLife `60014` | Extra result in both arms; relevance unknown/incomplete. | Independent source review of the exact returned clause against the query's defined mechanism; record status and scope. No ID-based suppression. |
| `ex_113` / `ex_114` / `ex_124`, group `group:ex_011` | Current v2 expects Cincom `60461` and Vernor `60460`; returns Vernor only on both endpoints, missing Cincom. Scorer already enforces all cases. | If later authorized, shadow candidate union must preserve exact refs, relationship, forbidden MDI, and unresolved extras; current saved evidence does not test union behavior. |
| `wd_006`, `wd_008`, `wd_010`, `wd_011`, `wd_012` | Quarantined, still charged; unresolved as negatives. | Independent source adjudication under the rubric; preserve query bytes and quarantine history. |
| `wc_007`, `wc_011`, `wc_012` | Quarantined, still charged; unresolved as negatives. PPG challenge has no scored negative. | Independent source adjudication under the rubric; no claim of PPG challenge rejection. |
| `wc_009` | Positive remains a consumed miss; gate abstention recorded. | Reconcile existing query text with context predicate and source-reviewed scope; do not retest or edit. |
| JMD positive/reference basis | Source analogy exists, but ledger notes inaccurate “maximum commitment” characterization of clause `60047`. | Keep source distinction explicit in adjudication; do not mutate consumed query or retrofit evidence. |

## Acceptance, rollback, and effort

**Accept this investigation stage:** completed. The saved-score table reproduces the cited ranks and traces, separates facts from hypotheses, records unidentifiable counterfactuals, and makes no label/query/application mutation.

**For any later implementation proposal**, require a separately authorized scope and budget; an append-only reviewed overlay; an offline counterfactual showing the intended miss mechanism; exact-reference and group-level scoring; no new forbidden, irrelevant, or unknown extras; and matched-baseline comparisons on data not selected by tuning. Since no new semantic budget exists, later work under the current ceiling may only fix correctness/diagnostics or report exposed regressions; it cannot claim fresh retrieval validation. Keep the old behavior if acceptance fails.

**Rollback:** this memo is additive. If its rubric/reconstruction is challenged, retain all raw records and supersede the memo/overlay with a dated correction; never delete or rewrite historical runs. Any future application change stays on a new worktree/branch with the frozen candidate hash available for direct restoration; revert the change if it adds an unjudged/forbidden/irrelevant result, changes relationship/reference meaning, or cannot be evaluated under authorized conditions.

**Effort:** the saved-artifact matrix is complete. Independent source adjudication remains approximately 0.5–1 reviewer-day plus second review for `ex_112` and the eight quarantined labels; `ex_113` is an observed retrieval miss with existing canonical group labels, not an unresolved scorer judgment. No semantic examples, API/model calls, or application edits are needed. A fresh generalization experiment requires a newly authorized ceiling and independent grouped data; size depends on the desired confidence and review capacity.

## Evidence pointers

- Plan and findings: `docs/plans/2026-12-04-issues-and-plan.md:7-36,52-62`.
- Frozen outcomes and accounting: `docs/evidence/2026-12-04-wording/REPORT.md:7-49`; `FINAL-REVIEW.md:5-31`.
- Retrieval diagnosis/ranks: `docs/evidence/2026-12-04-wording/diagnosis.md:7-35`; spillovers: `retrieval-spillover.json`.
- Selection and preserved boundary: `SELECTION-DECISION.md:1-19`.
- Source analogy distinctions and quarantine accounting: `AUTHORING-LEDGER.md:13-53`; `eval/wording_label_overlay.json`; `docs/evidence/2026-12-04-wording/reserved/label_overlay.json`.
- Retrieval implementation: `api/repo.py:596-614,616-752,777-792`.
- Current canonical group result and label construction: `docs/evidence/2026-12-04-wording/exposed-candidate-dev-v2.json` entries `ex_113`; `eval/prepare_cohort.py:250-276,390-425`; all-case scoring `eval/test_scoring.py:57-74`.
