# 07 Statistics and showing uncertainty

Prepared 2026-12-01. All access dates below are 2026-12-01. Domain numbers: 1 users, 2 demo scope, 3 data sourcing, 4 graph model, 5 extraction/labelling, 6 AI models, 7 statistics/uncertainty, 8 anonymization/ethics, 9 product architecture, 10 business/liability, 11 jurisdiction/practice area.

## Top 3

- **Q7.1**: What number is the flag actually estimating (share of contracts, risk over a time horizon, expected loss, or difference versus another wording)? Everything else depends on it.
- **Q7.4**: Is the denominator ("140 contracts") an honest census of contracts at risk, or a file skewed toward contracts that went wrong?
- **Q7.8**: What minimum evidence must exist before a flag shows at all, and what does the lawyer see below that line?

## What we already know

- The section 5 interval is plausible as a plain binomial interval. 11 of 140 is 7.9%. My own calculation (not from a source) gives a Wilson 95% interval of about 4.4% to 13.5%, matching the "4% to 14%". So section 5 treats the flag as a per-contract proportion with no time axis.
- Wald intervals fail for small n or rare events: they can shrink to zero width ("falsely implying certainty") and leave [0,1]. Wilson is close to nominal coverage for small n and extreme p. Clopper-Pearson never undercovers but is conservative (wider). Jeffreys (Beta(1/2,1/2)) behaves like Wilson and is equal-tailed. With zero events the rule of three gives roughly (0, 3/n). https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval (2026-12-01).
- Brown, Cai and DasGupta (2001) recommend Wilson or Jeffreys for small n, and call Wald coverage "chaotic". https://projecteuclid.org/euclid.ss/1009213286 (2026-12-01; abstract/excerpt only).
- Partial pooling (hierarchical models) pulls small groups hardest toward the overall mean, with the pull set by group size and by how much groups really differ. It avoids extreme estimates near 0 or 1 from tiny groups. https://www.r-bloggers.com/2017/09/partial-pooling-for-lower-variance-variable-encoding/ (2026-12-01).
- Actuarial credibility is the closest analogue to "how much do we trust a thin pattern's own record". Buhlmann credibility weights own experience against the wider population using two variances (expected process variance, variance of hypothetical means). https://en.wikipedia.org/wiki/Credibility_theory (2026-12-01). Classical limited-fluctuation credibility uses a full-credibility standard of about 1,082 expected claims (90% probability of being within 5%), and the confidence level and tolerance are chosen somewhat arbitrarily. https://www.casact.org/sites/default/files/2021-02/pubs_proceed_proceed86_86027.pdf and https://www.soa.org/493455/globalassets/assets/library/newsletters/predictive-analytics-and-futurism/2017/december/2017-predictive-analytics-newsletter-issue-16-kullowatz.pdf (2026-12-01). Lesson: even insurers need very large counts for precise answers; a law firm's data will be orders of magnitude thinner.
- Pharmacovigilance is the closest analogue to "scan thousands of patterns, flag the odd ones". The classic PRR screen (Evans, Waller, Davis 2001) required at least 3 cases, PRR at least 2 and chi-squared at least 4, and is a screen for review, not evidence of causation. https://researchonline.lshtm.ac.uk/id/eprint/18379 (2026-12-01). Small counts make raw ratios unstable, which motivated empirical-Bayes shrinkage (DuMouchel's Gamma Poisson Shrinker, EBGM). https://cloud.r-project.org/web/packages/openEBGM/refman/openEBGM.html (2026-12-01).
- Multiplicity: Benjamini-Hochberg controls the false discovery rate across many tests. One preprint (Soloff, Xiang and Fithian, as reported in a search summary; paper not opened and URL not identified) says the last discovery can be false more than 30% of the time even at 5% overall FDR. Related FDR background: https://web3.arxiv.org/pdf/0808.0572 (2026-12-01; summary only). Gelman, Hill and Tuerlinckx argue multilevel shrinkage handles much of the multiple-comparisons problem without hard testing cutoffs. https://arxiv.org/pdf/0907.2478 (2026-12-01; title seen, not opened).
- Censoring and competing risks: treating other outcomes as censoring in 1-minus-Kaplan-Meier overstates cumulative incidence (about 1.2-fold on average in one simulation study). Aalen-Johansen is the standard fix. Standard methods assume censoring is independent of risk. https://pmc.ncbi.nlm.nih.gov/articles/PMC8244188 and https://arxiv.org/pdf/2008.07881.pdf (2026-12-01; summaries). Still-running contracts are censored, and "settled before dispute" or "terminated" is a competing event.
- Missing not at random: the standard defence is a sensitivity analysis. Shift the missing values by a parameter delta, increase it until the conclusion flips (the tipping point), and let readers judge whether that delta is plausible. https://arxiv.org/pdf/1705.00951 (2026-12-01; summary).
- Confounding: the E-value is the minimum strength of association an unmeasured confounder would need with both wording and outcome to explain the result away. VanderWeele and Ding recommend reporting it for the point estimate and the interval limit nearest the null. It is criticised both as too pessimistic (Greenland) and as sometimes understating bias. https://dash.harvard.edu/bitstream/handle/1/36874927/EValue_FinalSubmission.pdf (2026-12-01).
- Selection of disputes: Priest and Klein's model says litigated cases are a non-random slice of all disputes, so litigated outcomes cannot be read as representative. The strict "50% win rate" prediction has only modest empirical support, but the selection idea survives. https://www.rand.org/pubs/reports/R3032.html and https://www.yalejreg.com/print/the-selection-of-disputes-at-forty/ (2026-12-01; via search summaries).
- Communication: van der Bles, Spiegelhalter and colleagues review how to communicate uncertainty about facts, numbers and science. Communicating it did not necessarily hurt trust; their follow-up studies (n = 5,780) found a small drop in trust in the numbers, mostly for verbal-only uncertainty. https://pmc.ncbi.nlm.nih.gov/articles/PMC6549952 (2026-12-01; abstract-level). Natural frequencies ("11 of 140") improve Bayesian reasoning over probabilities (Gigerenzer and Hoffrage; Gigerenzer et al. 2007). https://pmc.ncbi.nlm.nih.gov/articles/PMC4604268 (2026-12-01). Researchers routinely misread confidence intervals (Hoekstra et al. 2014, contested). https://link.springer.com/article/10.3758/s13423-013-0572-3 (2026-12-01).
- Not found: any published study of clause-level dispute rates with this kind of statistical treatment (unsourced; the landscape session should check).

## Questions

### Q7.1: What does the headline number estimate: share of contracts that ever disputed, risk within a stated horizon, expected loss, or the difference against an alternative wording?
- Why it matters: Section 5 says "11 of 140 (8%)" with no time frame. A 2020 contract and a 2010 contract have had different time to go wrong, so the figure mixes unlike things. The flag could read as "8% chance this draft disputes" when the data cannot support that.
- Decision it unlocks: The estimand, the unit of the denominator, and the sentence on the flag. It fixes what the model must output and what is compared between two wordings.
- Options: A) Crude proportion of contracts with a linked dispute (matches section 5; simple, but ignores time and censoring). B) Cumulative risk by horizon, e.g. "within 5 years of signing" (Kaplan-Meier or Aalen-Johansen; honest about time, needs signing and dispute dates). C) Expected loss per contract (risk times loss given dispute; what a partner wants, but compounds the two thinnest, noisiest inputs). D) Only the relative difference versus an alternative wording (cancels some shared bias, but needs both wordings to be common).
- Recommended default: B for the rate, shown separately from loss (not multiplied) and with A as the fallback label when dates are missing. Expected loss is too fragile for the demo.
- Depends on: Q7.3, Q7.5; domain 4 (what a "wording pattern" is), domain 3 (are signing and dispute dates available).
- Can research answer it first? partly (how analogous tools define their rate; Michael must pick what a lawyer finds decision-useful).
- Evidence: https://pmc.ncbi.nlm.nih.gov/articles/PMC8244188 (2026-12-01).

### Q7.2: How is the interval produced for the demo: Wilson, Jeffreys, Clopper-Pearson, or a Bayesian model?
- Why it matters: A Wald-style interval is wrong at exactly the small, rare-event counts Quantify will have. Choosing a method also fixes whether the product says "confidence interval" (frequentist) or "credible interval" (Bayesian), and lawyers will read either as "95% chance the true rate is in here", which is the Bayesian reading. This lightly challenges the overview's term "confidence interval" (section 7): the approximation-plus-interval-plus-reasoning decision stands, but the label may mislead.
- Decision it unlocks: The interval formula and the wording on the flag; whether the engine needs a Bayesian stack.
- Options: A) Wilson (closed form, good small-n coverage; no way to pool across patterns). B) Clopper-Pearson (never undercovers, safest to defend, but wider and may bury real signal). C) Beta-binomial with an informative prior, credible interval (supports pooling and the natural reading; prior choice must be defended). D) Show A for the demo, build C later.
- Recommended default: D. Wilson or Jeffreys now (cheap, standard, defensible); move to C once Q7.7 pooling is decided. Label as "interval" with a plain-English gloss rather than "95% confidence".
- Depends on: Q7.1, Q7.7.
- Can research answer it first? yes (coverage properties are standard; check whether Jeffreys vs Wilson differs materially at n around 20 to 300 and 0 to 15 events).
- Evidence: https://projecteuclid.org/euclid.ss/1009213286 and https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval (2026-12-01).

### Q7.3: How are contracts still running, expired without dispute, and terminated or settled early treated?
- Why it matters: Treating every non-disputed contract as "no dispute happened" understates risk for young contracts and makes recent wordings look safer than old ones. Treating early settlement or termination as ordinary censoring can overstate risk (competing-risk bias).
- Decision it unlocks: Whether the engine is a simple proportion or a time-to-event model, and which dates the graph must store on Contract and Dispute.
- Options: A) Restrict to contracts old enough (e.g. at least N years since signing) and use a plain proportion (simple; throws away recent data and shrinks n). B) Kaplan-Meier cumulative incidence, censoring at today (uses all data; wrong if termination competes with disputes). C) Aalen-Johansen with competing events (correct; heavier and needs outcome coding for every contract). D) Flag as "immature" any pattern where most contracts are younger than the horizon.
- Recommended default: A plus D for the demo (fixed lookback window, honest "immature" label), B/C only once real firm data with dates exists.
- Depends on: Q7.1; domain 3 (do public contracts carry signing and term dates), domain 4 (date fields on nodes).
- Can research answer it first? yes (method choice); partly (how often public contract datasets carry term and termination dates).
- Evidence: https://arxiv.org/pdf/2008.07881.pdf (2026-12-01).

### Q7.4: Is the denominator an unbiased census of contracts at risk, or a file skewed toward disputes?
- Why it matters: A firm's records of litigation are far better kept than records of contracts that were signed and went fine. Public sources are worse: case law only contains disputes that reached a decision, and public contracts (e.g. filed with regulators) are a different slice. If contracts that never went wrong are under-represented, every rate is inflated by an unknown amount that no interval shows. Section 8 risk 2 names selection but not this denominator problem.
- Decision it unlocks: Whether the demo can show a rate at all, or only a comparison versus an alternative wording drawn from the same source (which cancels some shared sampling bias), and what each dataset is allowed to claim.
- Options: A) Only show rates where the denominator is a defined, complete population (e.g. one firm's full matter file for a period). B) Show rates from any source but print the sampling frame and a "denominator reliability" grade. C) Show only comparisons within one source (wording A vs wording B in the same dataset). D) Case-control framing: compare clause patterns among disputed contracts to a matched sample of undisputed ones, and report odds-type ratios instead of rates.
- Recommended default: C for the public-data demo (never present absolute rates from a convenience sample as exposure), A when real firm data arrives.
- Depends on: Q7.1; domain 3 (what the demo corpus is and whether non-disputed contracts can be sourced), domain 2 (demo claim), domain 1 (does the firm hold full files).
- Can research answer it first? partly (what public contract corpora and dispute sets exist and how they overlap; Priest-Klein style selection is background). Whether the firm's file is complete only Michael or the firm knows.
- Evidence: https://www.rand.org/pubs/reports/R3032.html (2026-12-01).

### Q7.5: How are missing, undisclosed and settled damages handled in the loss figures?
- Why it matters: Section 5 already says "most disputes settled with undisclosed amounts". A median of the disclosed losses is a median of a non-random subset (large public awards are disclosed; quiet settlements are not), which biases the number in a direction nobody can state.
- Decision it unlocks: Whether the flag shows loss amounts at all, and in what form (range, bound, or "unknown").
- Options: A) Show only disclosed amounts, with "n of N disputes had a recorded amount" always visible (honest, simple; still biased). B) Show loss as a bracket category (none, under X, X to Y, over Y, unknown) so partial info is usable. C) Delta-adjusted sensitivity: show how the median moves if undisclosed settlements were a fraction of disclosed ones (tipping-point style). D) Drop loss, show dispute likelihood and reasoning only.
- Recommended default: A plus B for the demo, with the unknown share printed in the headline; C later. Do not impute missing amounts silently.
- Depends on: Q7.1; domains 3 and 5 (how damages are recorded and tagged with a reliability level in the Damages node).
- Can research answer it first? partly (how settlement-amount data is reported in practice; delta methods are standard). Whether Michael wants a loss number at all, only he decides.
- Evidence: https://arxiv.org/pdf/1705.00951 (2026-12-01).

### Q7.6: How far do we adjust for confounders (deal size, jurisdiction, counterparty, industry), and what do we say about the rest?
- Why it matters: The section 5 caveat admits "deal size and counterparty are not yet adjusted for". Large deals may both use "best efforts" more and get litigated more, so the clause looks guilty. With a handful of events per pattern, regression adjustment is unstable and can itself mislead.
- Decision it unlocks: Whether the engine stratifies, regresses, or only labels confounders; and what a flag says about causation.
- Options: A) No adjustment, but compare only within matched strata (e.g. same size band and governing law) and show strata n (transparent; shrinks n sharply). B) Regression with a few pre-chosen confounders (uses data; fragile with few events, risk of overfitting). C) Report unadjusted rate plus an E-value-style statement of how strong a hidden confounder must be. D) Name the confounders on the flag and show the pattern's rate in each context band side by side, with no adjustment claimed.
- Recommended default: D for the demo (it makes confounding visible and keeps the "not a causal verdict" promise from overview section 4), C optional later.
- Depends on: Q7.4, Q7.7; domain 4 (Deal context node attributes), domain 11 (which confounders matter in the chosen practice area).
- Can research answer it first? partly (what confounders legal-empirical studies of contract disputes control for). Which ones lawyers believe matter is a Michael/firm question.
- Evidence: https://dash.harvard.edu/bitstream/handle/1/36874927/EValue_FinalSubmission.pdf (2026-12-01).

### Q7.7: Do patterns borrow strength from each other (partial pooling), or is each pattern estimated alone?
- Why it matters: Most patterns will have 0 to 5 disputes. Alone, a pattern with 0 disputes in 12 contracts looks "safe" and one with 2 of 5 looks "dangerous". Pooling across similar patterns (same clause type) stabilises this but needs a defensible grouping and can hide a genuinely bad wording behind its family average.
- Decision it unlocks: The model family (independent intervals vs hierarchical/empirical Bayes), and whether the pattern hierarchy in the graph (clause type, then pattern, then variant) is part of the statistics.
- Options: A) No pooling (simplest, noisy, honest about sparsity). B) Empirical-Bayes shrinkage toward the clause-type rate (the pharmacovigilance and actuarial route; stable, needs a few dozen patterns per type). C) Full hierarchical Bayes with context effects (most principled; heaviest, needs a statistician to review). D) Pool only to supply a "typical rate for this clause type" reference line, leaving each pattern's own interval unshrunk.
- Recommended default: D for the demo (gives lawyers a benchmark without hidden shrinkage), B as the first real engine once pattern counts exist.
- Depends on: Q7.2; domain 4 (pattern definition and hierarchy, section 8 risk 4).
- Can research answer it first? partly (empirical-Bayes and credibility methods are standard; how many patterns and events are needed for stable shrinkage depends on the real data).
- Evidence: https://en.wikipedia.org/wiki/Credibility_theory and https://cloud.r-project.org/web/packages/openEBGM/refman/openEBGM.html (2026-12-01).

### Q7.8: What is the minimum evidence before a flag appears, and what shows below it?
- Why it matters: With no threshold, one dispute in three contracts yields a flag with an interval of roughly 6% to 79% (my own Wilson calculation), which looks like a warning and is mostly noise. With a threshold that is too strict, nothing ever flags and the demo is empty.
- Decision it unlocks: The gating rule and the "below threshold" state of the interface.
- Options: A) Fixed floors on both counts (e.g. at least 30 contracts and at least 3 disputes; echoes the "3 or more cases" floor in the pharmacovigilance screen but with legal-scale numbers; blunt). B) Interval-width rule: show only when the interval is narrower than some width, or its upper bound excludes a stated "worth acting on" level (ties to decision usefulness; harder to explain). C) Tiered: "Not enough data" below floor A, "Weak signal" in a middle band, "Signal" above; always list the underlying disputes. D) Show anything, rely on the interval.
- Recommended default: C with floors set after seeing real counts in the demo corpus; always show provenance of any dispute even below the floor, because one documented dispute is still a useful anecdote if labelled as such.
- Depends on: Q7.4, Q7.9; domain 2 (what corpus size the demo has), domain 1 (how lawyers want to see low-evidence items).
- Can research answer it first? partly (thresholds used in pharmacovigilance and credibility; legal-scale numbers need the demo data).
- Evidence: https://researchonline.lshtm.ac.uk/id/eprint/18379 (2026-12-01).

### Q7.9: What stops the system from overclaiming when it scans hundreds of patterns and shows the most alarming ones?
- Why it matters: If the tool ranks patterns and surfaces the top ones, the top ones are partly selected by luck (winner's curse; unsourced here). At 500 patterns and a 95% interval, many will look bad by chance. The flag reads "4% to 14%" as if that interval were fresh, when it was picked from a crowd.
- Decision it unlocks: Whether the engine applies multiplicity control or shrinkage before ranking, and whether ranking is shown at all.
- Options: A) No correction; flags are only shown when a draft contains the pattern (so no explicit ranking, but the selection effect still exists in any historical scan). B) Benjamini-Hochberg or a similar false-discovery-rate rule on the scan. C) Shrinkage toward the clause-type rate (Q7.7) so extremes are pulled in before display. D) Pre-register the list of patterns considered for the demo and report how many were examined.
- Recommended default: C plus D, and never present a ranked "worst clauses" list in the demo. State the number of patterns examined in the methods note.
- Depends on: Q7.7, Q7.8.
- Can research answer it first? yes (multiplicity control and empirical-Bayes behaviour are standard; check whether a hierarchical model is sufficient without explicit FDR).
- Evidence: https://arxiv.org/pdf/0907.2478 and https://web3.arxiv.org/pdf/0808.0572 (2026-12-01; see note under "What we already know").

### Q7.10: Does the interval only capture sampling noise, and how do label errors and the "which clause caused the dispute" judgment enter the uncertainty?
- Why it matters: Section 8 risk 5 says a wrong dispute-to-clause link makes every number wrong. A Wilson interval ignores this entirely, so "4% to 14%" is narrower than the true uncertainty. The tool would be most overconfident exactly where it sounds most rigorous. This does not challenge the settled approximation-plus-interval-plus-reasoning decision, but it says a bare sampling interval overstates precision.
- Decision it unlocks: Whether the interval is widened or split into two parts (sampling vs measurement), and whether the triggered-by edge's confidence feeds the maths.
- Options: A) Report sampling interval only and state in words that labelling error is not included (cheap, still honest if the caveat is prominent). B) Propagate the edge confidence by treating each disputed link as soft (Monte Carlo over plausible labels; gives a wider, truer interval, needs calibrated confidences from domain 5). C) Report a range under "strict" (court-attributed causes only) and "broad" (any plausible cause) counting rules. D) Spot-audit a sample of labels and report the error rate beside every flag.
- Recommended default: C for the demo (two counts a lawyer can understand), D as the quality-control habit; B only if domain 5 can produce calibrated confidences.
- Depends on: Q7.2; domain 5 (who judges causation, label confidence, inter-rater agreement), domain 6 (model calibration).
- Can research answer it first? partly (error-propagation methods are standard; actual labelling accuracy needs a pilot).
- Evidence: unsourced for the legal case; method background https://arxiv.org/pdf/1705.00951 (2026-12-01).

### Q7.11: How does the interface show "we don't know", and in what format are numbers presented?
- Why it matters: Lawyers will read "8%, about 4% to 14%" as a prediction for their draft. Intervals are misread even by trained researchers, and verbal-only uncertainty cost more trust than numeric in one study series. If "don't know" is a tiny grey caveat, it will be ignored; if it dominates, the tool seems useless.
- Decision it unlocks: The flag template, including whether the lead sentence is a natural frequency, whether a visual (icon array, interval bar) is used, and how the evidence grade is displayed.
- Options: A) Natural-frequency sentence first ("11 of 140 similar contracts had a dispute naming this clause"), interval second, as in section 5. B) Add an icon array or interval bar next to the sentence. C) Add a one-word evidence grade (e.g. Thin / Moderate / Strong) from Q7.8, shown before the number. D) Show unknown as a first-class field: "Loss amounts: unknown for 8 of 11", "Contracts still maturing: 40 of 140".
- Recommended default: A, C and D together; skip charts in the demo. Never show a bare percentage. Test the wording on two or three lawyers.
- Depends on: Q7.8, Q7.5; domain 1 (how lawyers read numbers and how much space a Word add-in gives), domain 9 (UI constraints).
- Can research answer it first? yes (risk-communication guidance); partly (how lawyers specifically react needs user tests).
- Evidence: https://pmc.ncbi.nlm.nih.gov/articles/PMC6549952, https://pmc.ncbi.nlm.nih.gov/articles/PMC4604268, https://link.springer.com/article/10.3758/s13423-013-0572-3 (2026-12-01).

### Q7.12: When two wordings are compared, what is shown, and what happens if their intervals overlap?
- Why it matters: The core promise is "wording versus alternative". Two overlapping intervals do not mean "no difference", and non-overlap does not guarantee one (unsourced). Reporting each rate separately invites the lawyer to compute a difference in their head.
- Decision it unlocks: The comparison view: a difference or ratio with its own interval, and a rule for "no clear difference".
- Options: A) Two rates side by side (simplest; easy to misread). B) A difference or relative risk with its own interval, plus a "no clear difference" label when it includes zero or one. C) Posterior probability that A is worse than B, in natural-frequency wording. D) Only a descriptive comparison, with no verdict label.
- Recommended default: B, with "no clear difference" as the explicit default outcome; C later if the Bayesian engine (Q7.2) exists.
- Depends on: Q7.1, Q7.2, Q7.6.
- Can research answer it first? yes (standard methods for comparing two proportions; check small-sample choices such as exact or Newcombe intervals).
- Evidence: unsourced; to be sourced by the research session.

### Q7.13: How do we know the numbers mean anything, and what is the demo allowed to claim about accuracy?
- Why it matters: A flag is a prediction, but nothing in the plan tests it. Without back-testing, an interval's stated 95% coverage is a hope, particularly with biased data (Q7.4). On public data, validation may be impossible, and presenting an uncalibrated interval as a measured one is the clearest overclaim.
- Decision it unlocks: Whether the demo includes a back-test (build the graph from contracts up to year Y, check against disputes after Y), and the exact claim language ("illustrative" vs "validated").
- Options: A) No validation; label the demo output "illustrative, not validated". B) Temporal back-test on the demo corpus if dates exist (honest, but small data gives wide error bars on the back-test too). C) Simulation check: generate synthetic contracts with a known rate and bias and show that the engine recovers it or fails visibly. D) Leave-one-out per-pattern predictive check.
- Recommended default: A plus C for the demo (cheap, and C proves the maths works), B when real firm data exists.
- Depends on: Q7.2, Q7.4; domain 2 (what the demo must prove), domain 3 (dates in the corpus), domain 10 (liability for reliance on validated claims).
- Can research answer it first? partly (how similar contract-analytics products describe their validation).
- Evidence: unsourced.

### Q7.14: How are loss amounts summarised given a few huge and many small or unknown disputes?
- Why it matters: Section 5's "ranged from [low] to [high], median [median]" with five or six data points can swing wildly with one outlier. Dollar losses also differ across years and currencies. A median hides the tail a partner actually fears, and a mean is dominated by one case.
- Decision it unlocks: Which loss summary to display and whether amounts are inflation- and deal-size-normalised (e.g. loss as a share of contract value).
- Options: A) Median and range of disclosed amounts, with count (as in section 5; weak with n under about 10). B) Loss as a fraction of deal value (removes scale confounding, but needs deal value for each contract). C) Loss bands (none, under 1x, 1 to 5x, over 5x annual value) with counts. D) Show individual disputes as a list and refrain from summary statistics when fewer than a set number have amounts.
- Recommended default: D below roughly 10 amounts, C above, and B if deal value is recorded; never show a mean.
- Depends on: Q7.5, Q7.8; domains 3 and 4 (are contract values and currencies in the graph).
- Can research answer it first? partly (how losses and settlement values are reported in public data).
- Evidence: unsourced.

### Q7.15: Who owns the numbers, and what review does the statistical method get before a firm sees it?
- Why it matters: Only Michael can say whether a statistician will review the method. A published methods note is what separates a defensible flag from "trust me" (the thing the product replaces). It also affects liability if a lawyer relies on a flag.
- Decision it unlocks: Whether a methods appendix and an external statistical review are part of the demo plan, and who signs off the thresholds in Q7.8.
- Options: A) Michael and Claude set the defaults and document them in a methods note. B) An external statistician or actuary reviews the method before any firm sees it. C) Ship the method as configurable by the firm, with defaults shown. D) Review only after the demo, if a firm shows interest.
- Recommended default: A with B booked before any real client data, because the cost is low relative to the reliance risk.
- Depends on: Q7.8, Q7.9; domain 10 (liability and reliance language), domain 1 (what the firm's risk team expects).
- Can research answer it first? no (a decision about budget and risk appetite).
- Evidence: unsourced.
