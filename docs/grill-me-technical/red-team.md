# Red team of the technical design

Written 2026-12-01 by an independent read-only reviewer (`michael-evidence-reviewer`) that did not write the questions. It read `ask-first.md`, `00-synthesis.md` and `docs/grill-me/answers.md` only, not the lane files, so lane citations are second-hand. Nothing was executed. `[P]` = stated in the files; `[I]` = reviewer's inference. The orchestrator applied the proposed edits as "Red-team amendment" lines in `ask-first.md` (see the note at its top) and replaced TQ10 and TQ25.

## High

1. **The demo accepts client text but the default said there was no confidentiality issue.** Settled items 14 and 15 say users paste a clause or upload a draft; the first draft of TQ23 said public documents only, and TQ3 and TQ17 send text to cloud readers and vendor models. An associate pasting a client clause would likely count as disclosure under Art. 321 StGB and would fail a security questionnaire [I]. Change applied: TQ23 default warns and refuses non-public text, and the audit log never stores input text.
2. **TQ14 contradicts settled item 19 and depends on error rates that exist only after the pilot.** Item 19 says floors are set after real counts. Change applied: flagged as a challenge; the simulation uses placeholder error rates, the rule is frozen before the full gold set is scored, and it is re-run once with pilot rates.
3. **Errors compound, and the statistic compares unlike inputs.** Extraction F1 about 0.64 on a related benchmark; quote verification checks the quote exists, not that the court applied that clause; the disputed set is extracted from short court-quoted fragments while the EDGAR reference set comes from whole clauses, so carve-outs look different on each side and could drive the lift on their own [I]; "zero tier inflation" cannot be shown with 50 to 100 items (zero errors in 30 only bounds the rate near 10 percent) [I]. Changes applied: TQ2 requires matching extraction; TQ24 replaces "zero" with a bound plus a release-blocking rule; TQ17 requires a different vendor family for grading.

## Medium

4. **Pooled scale breaks the thresholded-counts design.** Per-firm model choices make features incomparable; thresholds per firm do not stop differencing across successive exports; double-counted disputes and public cases already in the pool are unaddressed; per-firm deployments strain one part-time builder [I]. Changes applied to TQ19, TQ20, TQ21: extractor version as a pooled label, fixed grid with a query limit, deduplication, and a stated number of firm systems the builder can run.
5. **TQ2 and TQ23 contradicted each other on the Stanford corpus.** Resolved: Stanford stays out of anything shown to firms.
6. **Swiss and US data diverge and the design assumed they did not.** The Swiss slice has no reference set, so the relative statistic would exist for the US demo only; the T1 rule keyed on English phrasing; 30 clauses per language cannot detect a language effect; governing law as a covariate cannot be estimated across two slices; one minimum group size ignores that Swiss and US duties differ [I]. Changes applied to TQ13 (Swiss is descriptive only) and TQ20 (a number per jurisdiction). Open: TQ6's rule needs a second rule set per language or "Swiss tier 1 is always lawyer-graded"; the interviewer should offer that if Michael asks.
7. **Security-review path unaddressed.** No question covered a questionnaire, a subprocessor list, SSO or SOC 2. Change applied: new TQ25.
8. **Decisions the synthesis says need Michael had no question** (post-signing events versus budget; both-sides view; licence segregation; which drill-down is hidden). Change applied: new TQ10 (staging items 16 and 17); drill-down folded into TQ20. Licence segregation stays a builder rule (EDGAR-only builds; Swiss data kept separate).
9. **TQ15 and TQ16 could mislead on screen.** An "either side" figure under a pattern-alert label is a different figure; an interval behind an audit click is the exception to item 4. Changes applied as amendments.

## Low

10. **Bundled questions and jargon.** TQ7, TQ19, TQ11, TQ14, TQ17 and TQ24 bundle several decisions; RLS, F1, kappa, FastAPI and similar terms were not glossed. Applied: TQ7 and TQ19 split guidance in amendments; database, web stack and buying moved to a "builder decisions" list at the end of `ask-first.md`. Not fully applied: TQ11, TQ17 and TQ24 still carry more than one decision; the interviewer should ask the main choice first and offer the rest only if Michael wants.

## Where this red team is thin

It did not read the lane files, files 13 to 15, or check any vendor or licence claim. It did not test whether Michael finds the questions plain enough; that is the first test in the interview itself ("plainer" re-asks).
