# Lane 3: Dispute-to-clause linking and cause grading

Date: 2026-12-01. Read first: `docs/technical/00-lane-brief.md`. Existing research reused: `docs/research/04-labelling-vendors.md` (CUAD labelling cost, QC practice), `docs/research/05b-ai-models.md` (its conclusion: no specialist model exists for dispute-to-clause linking; use a cross-encoder or classifier tuned on lawyer-checked links), `docs/research/00-synthesis.md` (no public dataset links a clause to a dispute).

Access date for every URL below: 2026-12-01.

## 1. Scope

This layer takes a court opinion (or a tribunal decision) and answers four questions. (a) Which contract clause, if any, did the court rely on? (b) Did the court itself say so (grade T1), did a party only plead it (T2), or is it a reviewer or model inference (T3)? (c) Who were the parties, in what roles, and which side lost? (d) How reliable are those answers? A model proposes, one lawyer confirms, and a second labeller re-labels a sample so that disagreement can be measured. It also covers the tools the two labellers (Michael and an attorney, no paid budget) would use, and how to size and stop the double-labelled audit.

A plain-language gloss of the terms used: a *cross-encoder* is a small model that reads two texts together (for example a clause and a court paragraph) and outputs one relevance score. *Weak supervision* means writing rough rules that vote on labels instead of labelling everything by hand. *Active learning* means the system picks the next items it is least sure about for a human to label. *Inter-annotator agreement* (IAA) is how often two labellers give the same answer, corrected for luck.

## 2. Option table

Layers: **L** = linking and grading method, **T** = labelling tool, **S** = agreement statistic. Costs are rough and for one part-time builder; "build time" is my guess [inference].

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| L1 | Frontier LLM reads the opinion, returns verbatim quoted span + role of speaker (court / party / recital) + clause type + prevailing party; own code verifies the span | Mainstream | Medium (extraction works; grading is the new part) | Tokens only; tens of dollars for 100 opinions [inference] | Vendor API terms | Good: swappable if the verifier is own code; zero-retention vendor OK for public opinions | Model quotes loosely or invents a span; mixed outcomes | Secondary (extraction accuracy papers) |
| L2 | Vendor "citations" feature (Anthropic Citations API) for span grounding | Mainstream, vendor-specific | Medium | Slight token increase | Vendor API | Weak: ties flag logic to one vendor, against "models must be swappable" | Sentence-level chunks, not clause-level; lock-in | Primary (vendor docs) |
| L3 | Exact then fuzzy string matching of quoted text against the opinion and the contract (normalise whitespace/quotes, then RapidFuzz or token alignment) | Mainstream | High | Free; days of build [inference] | MIT (RapidFuzz) [unsourced] | Excellent: cheap, boring, explainable | Fails across languages and on paraphrase | Secondary |
| L4 | Retrieve opinion paragraphs that discuss a clause, then rerank with a cross-encoder | Mainstream in search | High as a tool, untested for this task | Free to run on a laptop; training needs gold links | Apache 2.0 for sentence-transformers [unsourced] | OK later; 50 to 100 gold disputes is thin for fine-tuning | No legal-specific model for this exact job | Secondary (`docs/research/05b-ai-models.md`) |
| L5 | Opinion-first: take the clause wording as the court quoted it, classify it, and only optionally match to an EDGAR contract | Unconventional | Low | Same as L1 | n/a | Strong: avoids the clause-to-dispute join that no dataset provides | Quoted clause may be partial or paraphrased; loses the full contract context | Inference from `docs/research/00-synthesis.md` |
| L6 | Weak supervision (Snorkel-style labelling functions) for T1/T2/T3 and side lost | Exotic at this scale | High as a library, overkill here | Free; learning curve | Apache 2.0 (directory listing) | Marginal: useful as a rules checklist, not as a trained model, for 100 disputes | Rule upkeep for little gain; library needs Python 3.11+ | Secondary |
| L7 | Active learning / uncertainty-ranked review queue | Mainstream in research | High | Free if a simple "lowest confidence first" sort | n/a | Good in its cheap form (sort the queue), poor as a retraining loop at this size | Gains need hundreds of labels | Unsourced |
| T1 | Spreadsheet (Sheets or Excel) with a data-validation form, plus a Python script for agreement | Mainstream | High | $0 | n/a | Excellent for non-engineers; no overlap, review or audit trail features | Manual copy of long passages; version drift | Unsourced |
| T2 | Label Studio Community Edition | Mainstream | High | $0; self-host effort | Apache 2.0 (GitHub README) | OK, but no overlap setting, no reviewer assignment, no agreement matrix in this edition | Double-labelling needs workaround (two copies of each task) | Primary (vendor comparison page, repo) |
| T3 | Label Studio Starter Cloud | Mainstream | High | About $99 to $149 a month; sources conflict | Proprietary SaaS | Adds overlap, reviewer, roles; agreement matrix is Enterprise only | Data sits on a third-party cloud (public opinions only: fine) | Secondary (aggregators) |
| T4 | Prodigy (Explosion) | Mainstream among NLP engineers | High | About $390 personal, $490 per seat in packs of 5 (secondary); academic interim licence free for degree-granting institutions | Proprietary, lifetime licence | Built-in agreement metrics (percent, Krippendorff's alpha, Gwet's AC2) and task routers; but recipes are Python code, and the personal licence is one person only | Needs a developer to write and run recipes; licence per person | Primary (docs) + secondary (price) |
| T5 | Argilla (Hugging Face) | Mainstream in LLM feedback | Medium to high | $0 self-host; free hosting on Hugging Face Spaces | Apache 2.0 | Good: review-style forms, `min_submitted` overlap setting; confirm/reject UI fits "model proposes, lawyer confirms" | v2 agreement metrics not confirmed (only v1 docs found) | Primary (docs) + secondary |
| T6 | doccano | Mainstream, older | Medium | $0 | MIT | Weak: no agreement metrics or relations confirmed in what I read | Maintenance signals unclear | Primary (repo) |
| T7 | INCEpTION | Academic, mature | High | $0; needs Java or Docker hosting | Apache 2.0 | Best built-in agreement and curation (adjudication) of the free tools; relation layers; heavier setup and dated look | Learning curve for two non-engineers | Primary (docs, papers) |
| T8 | Own review page inside the demo web app (confirm / reject / pick grade / pick side lost) | Boring custom | n/a | Build time of a few days [inference] | Own | Strong: the web page is being built anyway; flag logic and labels share one database; agreement computed with a library | Builder time; no tool support for disputes between labellers | Inference |
| S1 | Raw percent agreement + Cohen's kappa (two raters) | Mainstream | High | Free (scikit-learn) | n/a | Fine for the pilot | Kappa collapses when one label dominates | Primary (papers) |
| S2 | Gwet's AC1 alongside kappa | Mainstream in medicine | High | Free libraries [unsourced] | n/a | Good: stable when one label is rare or common | Variance formula and thresholds less standardised | Primary (papers) |
| S3 | Krippendorff's alpha (nominal and ordinal) | Mainstream in annotation | High | Free | n/a | Good: handles missing data, ordinal T1/T2/T3, more than two raters later | Small-sample intervals unreliable | Primary + secondary |

## 3. Notes per option

**L1, LLM proposal with verified spans.** Zero-shot extraction of case outcomes has worked well: one study of trial and appellate outcomes reports one error in 100 documents for its best model with domain-specific JSON prompts, and a tribunal-judgment paper reports about 0.98 accuracy on claims and 0.996 on case outcomes (different jurisdictions and tasks, so only a hint). Do not confuse this with *predicting* who should win: a study using the prevailing party as ground truth found models matched the actual US court only about half the time, which is irrelevant to reading who won from the text. Sources: https://arxiv.org/pdf/2403.12936, https://arxiv.org/pdf/2502.05196 (listed in search results; I read only the search summaries, so mark all of these `[unverified]` against the papers). The design that matters: the model must return a verbatim span plus the passage's speaker (court holding, party argument, procedural recital). T1 requires "court holding"; "plaintiff alleges" is T2; anything the model concludes without a sentence to point to is T3. [inference]

**L2, Citations API.** Anthropic's feature chunks supplied documents into sentences and returns passages it used; all active models except Haiku 3 support it; scanned image-only PDFs cannot be cited. Source: https://platform.claude.com/docs/en/build-with-claude/citations. Useful as a convenience, but the verifier should not depend on it.

**L3, quote matching.** Practitioner write-ups and one 2025 paper report that pre-narrowing with RapidFuzz and then an LLM check on a short snippet improved fuzzy quote matching by up to 50 points; token-level alignment after lowercasing and stripping edge punctuation is another approach; a threshold near 90 percent is a common heuristic. Source: https://arxiv.org/abs/2511.11594, https://benwhalley.github.io/soak/explanation/quote-verification-approach.html. None is legal-specific; the threshold has to be set on the pilot's 20 disputes. Rule of thumb [inference]: exact match after normalisation passes; fuzzy match 90 percent or higher goes to the lawyer with the match highlighted; below that, reject the span.

**L4, cross-encoder.** Needed only if opinions are long and clause candidates many. `docs/research/05b-ai-models.md` already concludes no specialist model exists and recommends a classifier tuned on lawyer-checked links; with 50 to 100 gold disputes, fine-tuning is thin, so treat the gold set mainly as a test set. [inference]

**L5, opinion-first.** `docs/research/00-synthesis.md` finds that no public dataset joins contract clauses to disputes. Courts routinely quote the operative clause. Using that quoted text as the clause instance sidesteps the join; matching to an EDGAR exhibit becomes an optional enrichment (for deal context) rather than a requirement. [inference] This touches the Lane on contract sourcing; flag for the chooser.

**L6, weak supervision.** Snorkel is Apache 2.0 and still distributed as a Python library (PyPI 0.10.0, Python 3.11+); I could not confirm recent release activity. Source: https://raw.githubusercontent.com/snorkel-team/snorkel/main/README.md and https://socket.dev/pypi/package/snorkel. For 100 disputes, the useful part is the discipline of writing grading rules down (for example "contains 'we hold' or 'the court finds' and quotes the clause" suggests T1). Run those as plain code checks beside the LLM, not as a Snorkel label model. [inference]

**L7, active learning.** Cheap form: sort the lawyer's queue by lowest model confidence or by disagreement between two models. The retraining loop is not worth it below a few hundred labels. [unsourced]

**T1, spreadsheet.** The honest baseline. One row per proposed link, dropdowns for grade and side lost, a column for each labeller. Agreement then takes a ten-line script. Weakness: reading a 30-page opinion in a cell. [inference]

**T2/T3, Label Studio.** The Community Edition is Apache 2.0 (repo README, https://github.com/HumanSignal/label-studio). The vendor's comparison page shows that multiple annotators per task (overlap), reviewer assignment and roles are not in Community, are in Starter Cloud, and the annotator-agreement matrix is Enterprise only: https://labelstud.io/guide/label_studio_compare. Starter Cloud is reported at $99 a month (several aggregators) or $149 including one user with extra users at $99 (one aggregator last verified April 2026): https://www.costbench.com/software/ai-data-labeling/label-studio/ and https://humansignal.com/pricing. Enterprise pricing is by quote. Relations labelling was not listed on the comparison page; check the docs before relying on it.

**T4, Prodigy.** Metrics page lists percent agreement, Krippendorff's alpha and Gwet's AC2; task routers (v1.12.0) can force a set number of annotations per example; the docs advise annotators work independently. Sources: https://prodi.gy/docs/metrics, https://explosion.ai/blog/prodigy-2023-updates, https://support.prodi.gy/t/how-to-manage-multiple-annotators/6643/2. Price from third-party sites only ($390 personal, $490 per seat in packs of 5); the buy page excerpt showed no dollar figure: https://prodi.gy/buy. The personal licence is non-transferable. Interim free licences exist for researchers at degree-granting institutions (check whether a law-student project qualifies). Best fit for an engineer, poor fit for two non-engineers unless the builder writes the recipe.

**T5, Argilla.** Apache 2.0 per the Hugging Face Spaces documentation; deployable free on Spaces, but data then lives on Hugging Face infrastructure. Overlap is set by `TaskDistribution(min_submitted=2)`. Agreement metrics (`AgreementMetric`, `KrippendorfAlpha`) appear in v1.x docs only; the v2 equivalent is unconfirmed. Sources: https://huggingface.co/docs/hub/main/spaces-sdks-docker-argilla, https://docs.argilla.io/dev/how_to_guides/distribution/, https://docs.argilla.io/en/latest/reference/python/python_annotation_metrics.html. Its record-plus-questions form maps neatly to "confirm this proposed link, pick the grade, pick the side that lost".

**T6, doccano.** MIT licence; collaborative annotation listed; no relations or agreement metrics on the README, no release listing. Source: https://github.com/doccano/doccano. Lowest priority.

**T7, INCEpTION.** Apache 2.0; relation layers defined over span layers; curation merges annotators' work; agreement and adjudication modules inherited from WebAnno. Sources: https://inception-project.github.io/releases/40.0/docs/user-guide.html, https://inception-project.github.io/publications/INCEpTION-20.x-Intro.pdf, https://preview.aclanthology.org/fix_video/D18-2022.pdf. The strongest free option for measuring disagreement and settling it, but built for linguists.

**T8, own review page.** Because a web page is being built for the demo anyway, a small authenticated "review" screen (show opinion passage, proposed clause, grade, side lost; buttons confirm, edit, reject) writes straight into the graph's provenance fields. Agreement is computed offline. [inference] Cost is builder time, not licences.

**S1 to S3, statistics.** Cohen's kappa is dragged down when one category dominates (the "kappa paradox"); Gwet's AC1 was proposed to resist this and stays close to raw agreement when prevalence shifts, though one 2017 paper's view that AC1 is always appropriate is a minority position. Krippendorff argues kappa's chance model is not a proper reliability measure; alpha handles ordinal data and gaps. Sources: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5712640/, https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3643869/, https://www.biomedcentral.com/1471-2288/13/61. Common thresholds: alpha of 0.800 or higher reliable, 0.667 to 0.800 tentative (a rule of thumb, not universal): https://doc.atlasti.com/ManualWin/ICA/ICASampleSizeAndDecisionRules.html, https://pmc.ncbi.nlm.nih.gov/articles/PMC6245899. The usual bootstrap interval for alpha performs poorly in small samples; a jackknife variance is proposed: https://arxiv.org/pdf/2210.13265. Krippendorff's own bootstrap note suggests 20,000 resamples: https://asc.upenn.edu/sites/default/files/2021-03/Algorithm%20for%20Bootstrapping%20a%20Distribution%20of%20Alpha.pdf.

## 4. Designing the double-labelled audit sample

Four things get labelled per proposed link, each with its own statistic: (1) is there a link (the clause the court relied on), nominal; (2) grade T1/T2/T3, ordinal (use weighted kappa or ordinal alpha; confusing T1 with T3 is worse than T1 with T2); (3) side lost, nominal with a "split or mixed" value; (4) clause type. Report raw agreement, kappa and AC1 side by side for every field; two raters means kappa is a pairwise statistic and alpha adds little except for ordinal data and later extra raters. [inference]

**Size.** The settled rule (10 to 20 percent of a 50 to 100 dispute gold set) is 5 to 20 disputes. Raw-agreement intervals at that size are wide. My arithmetic (Wilson 95 percent interval, observed agreement 90 percent): n=30 gives roughly 74 to 97 percent; n=50 about 79 to 95; n=100 about 83 to 95. So a kappa from 10 disputes cannot distinguish "good" from "tentative". Two ways to stay inside the settled constraint: count at the link level (each dispute usually has several candidate links, so 10 to 20 percent of disputes can still yield 30 or more link decisions, although links in one dispute are not independent, so the true precision is worse than the n suggests), and double-label the whole 20-dispute pilot (that is 20 to 40 percent of a 50 to 100 gold set, a pilot not an audit). [inference]

**Sampling.** Do not sample uniformly. (a) Take every T1 link in the double set until agreement on T1 is stable, because headline counts use T1 only. (b) Add a random slice of non-T1 links to check that real T1 links are not being demoted. (c) Add the lowest-confidence model proposals and every case where the model and the first lawyer disagreed. (d) Keep a plain random slice so the estimate is not biased by (b) and (c); weight by sampling fraction when reporting. [inference]

**Blindness.** The workflow shows the lawyer a model proposal and asks for confirmation, and people tend to anchor on it, which inflates agreement. For at least part of the double sample (say a third) the second labeller should see the opinion but not the model's proposal, and the first lawyer's confirmation should be compared with that blind answer. [inference]

**Stopping rules** (thresholds are my proposals, not sourced; fix them before looking at the data):
1. Pilot: all 20 disputes double-labelled; write guideline fixes from every disagreement; re-label the disagreements after the fix.
2. Then audit in batches of about 20 links. After each batch, compute raw agreement, kappa, AC1 and (for grade) weighted kappa or ordinal alpha, with intervals.
3. Stop auditing a field when two consecutive batches meet the target (for example alpha or AC1 at or above 0.80 on T1 versus not-T1 and on side lost) and the lower interval bound clears a floor you set in advance (for example 0.67).
4. If a field stays below target after two rounds of guideline revision, stop pretending it is reliable: the field stays a model suggestion with a "not confirmed" tag and is excluded from any headline T1 count.
5. Drift check: keep a small standing 10 percent random double-label after the target is met, in line with the settled constraint.

## 5. Conflicts with settled constraints

- **Audit size versus statistics.** 10 to 20 percent of 50 to 100 disputes is too small for a trustworthy kappa on its own (Section 4). Not a contradiction if the percentage is read at link level and the pilot is fully double-labelled; the chooser should confirm that reading.
- **"Model proposes, one lawyer confirms" versus anchoring.** Confirmation workflows inflate agreement; the audit design needs a blind subset (Section 4).
- **Swappable models versus vendor citation features.** Anthropic's Citations API (L2) ties span grounding to one vendor; use it only as an optional aid behind the own-code verifier.
- **Swiss slice versus string matching.** Fuzzy and exact quote matching work within one language only. A German or French opinion quoting or paraphrasing an English contract (or the reverse) breaks L3, leaving model-based or embedding-based checks. The Swiss rulings dataset has about 637K Federal Supreme Court cases, roughly 319K German, 246K French, 71K Italian; its licence is stated inconsistently (CC BY 4.0 on the court's terms versus a `cc-by-sa-4.0` header): https://huggingface.co/datasets/rcds/swiss_rulings/blob/main/README.md. Swiss decisions often anonymise parties, which makes "party role" and "which side lost" harder to read [inference, unverified].
- **T1 headline counts versus how courts write.** If courts rarely state that a clause "caused" the dispute, T1 yield will be small and the evidence floor (anecdote, not rate) will bite often. The yield research is in the earlier grill-me phase; I did not re-read it.
- **No paid labelling budget versus tool cost.** Label Studio Starter Cloud, a Prodigy per-seat purchase, or both are recurring or per-person costs; the free options (T1, T2, T5, T7, T8) all fit.
- **Argilla on Hugging Face Spaces** puts the labels on a third-party host; acceptable for public opinions in the demo; production would self-host in the firm's tenancy.

## 6. Leaning (not a recommendation)

- **Linking method:** L5 plus L1 plus L3: take the court's quoted clause text as the clause instance, have a swappable model return a verbatim span with speaker role, and verify with exact-then-fuzzy matching in own code. Reason: cheapest, explainable, and avoids the clause-to-dispute join no dataset supplies. Add L4 only if the pilot shows retrieval is the bottleneck.
- **Grading T1/T2/T3:** model proposes the speaker role of the passage; plain code rules (court-holding phrases, a verified quote) gate T1; the lawyer confirms. No Snorkel label model.
- **Active learning:** only a lowest-confidence-first queue.
- **Labelling tool:** the pilot in a spreadsheet (T1), then either Argilla (T5) or the own review page (T8) for the gold set. INCEpTION (T7) is the fallback if built-in curation matters more than ease. Skip Prodigy and doccano; Label Studio Community lacks overlap.
- **Statistics:** report raw agreement, kappa and AC1 for each field, with weighted kappa or ordinal alpha for the grade; targets fixed before the data is read.
- **Audit:** full double-labelling of the 20-dispute pilot; link-level sampling stratified as in Section 4; a blind subset; drift check at 10 percent afterwards.

## 7. Unverified and open facts (ranked)

1. **T1 yield in real opinions.** How often a US contract opinion contains a court finding that links a quoted clause to the dispute. Decides whether T1 headline counts exist at all. A pilot on 20 opinions settles it.
2. **Argilla v2 agreement metrics and whether long opinions display well.** Decides T5 versus T8.
3. **Label Studio relations tag and whether the Community Edition can be made to overlap via duplicated tasks.** Decides whether T2 is workable.
4. **Current Prodigy price, one-person licence rules, academic eligibility.** Primary page showed no price.
5. **Label Studio Starter Cloud price** ($99 versus $149 plus users).
6. **Extraction accuracy papers read at source.** I used search summaries only for the Zambrano study and the employment tribunal paper.
7. **Swiss decisions:** how often a decision quotes the contract clause, and the correct licence for the rulings dataset.
8. **CourtListener citation-lookup rate limits** after the May 2026 membership change: sources conflict (60 citations a minute versus 5/min, 50/hr, 125/day). Only matters if opinions are cross-checked by citation; the open-source `eyecite` library extracts citations locally.
9. **Snorkel release activity** in 2025 to 2026, not confirmed.

## 8. Sources (all accessed 2026-12-01)

- https://labelstud.io/guide/label_studio_compare - Label Studio edition comparison
- https://github.com/HumanSignal/label-studio - Label Studio repo (Apache 2.0)
- https://www.costbench.com/software/ai-data-labeling/label-studio/ - Label Studio price aggregator
- https://humansignal.com/pricing - HumanSignal pricing (contact sales)
- https://prodi.gy/buy , https://prodi.gy/terms - Prodigy purchase and terms
- https://prodi.gy/docs/metrics - Prodigy annotation metrics
- https://explosion.ai/blog/prodigy-2023-updates - Prodigy task routers
- https://support.prodi.gy/t/how-to-manage-multiple-annotators/6643/2 - Prodigy multi-annotator forum
- https://huggingface.co/docs/hub/main/spaces-sdks-docker-argilla - Argilla on Spaces
- https://docs.argilla.io/dev/how_to_guides/distribution/ - Argilla task distribution
- https://docs.argilla.io/en/latest/reference/python/python_annotation_metrics.html - Argilla v1 metrics
- https://github.com/doccano/doccano - doccano repo (MIT)
- https://inception-project.github.io/releases/40.0/docs/user-guide.html - INCEpTION guide
- https://inception-project.github.io/publications/INCEpTION-20.x-Intro.pdf - INCEpTION intro (Apache 2.0)
- https://preview.aclanthology.org/fix_video/D18-2022.pdf - INCEpTION 2018 paper
- https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5712640/ - kappa paradox
- https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3643869/ - kappa versus AC1
- https://www.biomedcentral.com/1471-2288/13/61 - AC1 paper
- https://doc.atlasti.com/ManualWin/ICA/ICASampleSizeAndDecisionRules.html - alpha sample size and thresholds
- https://pmc.ncbi.nlm.nih.gov/articles/PMC6245899 - alpha rule-of-thumb note
- https://arxiv.org/pdf/2210.13265 - improved inference for Krippendorff's alpha
- https://asc.upenn.edu/sites/default/files/2021-03/Algorithm%20for%20Bootstrapping%20a%20Distribution%20of%20Alpha.pdf - Krippendorff bootstrap note
- https://arxiv.org/abs/2511.11594 - fuzzy quote matching trick (RapidFuzz plus LLM)
- https://benwhalley.github.io/soak/explanation/quote-verification-approach.html - SOAK quote verification
- https://platform.claude.com/docs/en/build-with-claude/citations - Anthropic Citations
- https://raw.githubusercontent.com/snorkel-team/snorkel/main/README.md ; https://socket.dev/pypi/package/snorkel - Snorkel
- https://arxiv.org/pdf/2403.12936 - employment tribunal extraction with LLMs (summary only)
- https://arxiv.org/pdf/2502.05196 - LLMs and legal questions (summary only)
- https://wiki.free.law/c/courtlistener/help/api/rest/v4/citation-lookup ; https://free.law/2026/05/07/api-included-in-memberships/ - CourtListener citation lookup, membership
- https://huggingface.co/datasets/rcds/swiss_rulings/blob/main/README.md - Swiss rulings dataset
