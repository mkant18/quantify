# Lane 11: Evaluation and quality

Date: 2026-12-01. Read `docs/technical/00-lane-brief.md` first for the settled constraints. Existing research used: `docs/research/05b-ai-models.md` (model roles), and the grill-me domain notes `docs/grill-me/domains/05-extraction-labelling.md` (CUAD cost and agreement figures). Terms are glossed on first use.

## 1. Scope

This layer answers one question: how does Quantify know a flag is right, and how does it keep knowing after a model or prompt changes? It covers (a) a measurement plan for each stage (ingestion, clause extraction, feature extraction, dispute-clause linking, evidence grading, pattern assignment) and for the whole flag; (b) how to build and protect the 50 to 100 dispute gold set (the lawyer-checked answer key); (c) the metrics, including the ones CUAD uses; (d) whether the three evidence tiers are honest (calibration: do the labels mean what they claim); (e) a regression suite (a set of automatic checks that re-run whenever a model or prompt changes); (f) what to do when something breaks on demo day; and (g) what a sceptical partner will ask to see, given what the published legal-AI hallucination studies found.

Two facts shape everything. The gold set is small, so every number needs an uncertainty band and will be wide. And the strongest published criticism of legal AI is about answers that look sourced but are not supported by the source ("misgrounded"), so source-checking is the first-class test, not an extra.

## 2. Option table

"Mainstream" means widely used in LLM or NLP teams. Costs are rough; "time" means builder hours, since the budget has no paid labelling. Licence entries marked `[unverified]` were not stated on the page I read.

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| 1 | Plain scripts: gold set in CSV or JSON in git, pytest-style checks, a results table | Mainstream | Very high | Free; a few days to write / same | n/a | Best fit with "cheap and boring"; model-agnostic, so swappable; no data leaves the machine | Builder must write the metric code; easy to skip discipline | Unsourced (standard practice) |
| 2 | promptfoo (command-line tool that runs the same test cases across prompts and models and shows a grid) | Mainstream | High | Free to use; model API calls only / same | Open source; licence not named on page `[unverified]` | Good: compares vendor and open models side by side, runs in CI (automatic checks on each code change), caches calls | Company-owned open-source project; adds a dependency; learning curve for a non-engineer | Primary (docs page) |
| 3 | DeepEval (pytest-style LLM test framework) | Mainstream | High | Free; API calls for model-judged metrics / same | Apache 2.0 | OK: runs as pytest, works with any model; ready-made hallucination and faithfulness metrics | Its built-in metrics use a model as the judge, which itself needs checking against the lawyer; optional hosted platform (Confident AI) is a separate product to avoid for client data | Primary (GitHub README) |
| 4 | Inspect (UK AI Security Institute framework with tasks, scorers, a log viewer) | Mainstream in AI safety research | High | Free / same | Licence not named on page `[unverified]` | Good for audit trail: each run produces a log you can open and show; model-graded scorers available | Research-oriented; heavier than needed for a part-time builder | Primary (docs page) |
| 5 | Ragas (toolkit for scoring retrieval-augmented apps) | Mainstream for RAG | High | Free / same | Apache 2.0 | Partial: meant for question-answer over retrieved text; Quantify's links are structured, not chat answers | Metrics may not map to clause linking; collects anonymised usage data unless opted out (`RAGAS_DO_NOT_TRACK`) | Primary (GitHub README); metric list not read |
| 6 | lm-evaluation-harness (EleutherAI; benchmark runner for language models) | Mainstream for model benchmarking | Very high | Free / same | MIT | Poor-to-partial: built to score models on benchmarks, not a multi-step pipeline; useful only for the swappable-model question ("does the replacement model still extract clauses as well?") via custom tasks | Wrong tool for flag-level testing | Primary (GitHub README) |
| 7 | CUAD's own scoring approach (AUPR, precision at fixed recall, span overlap) reused for clause extraction | Mainstream for contract AI | High (NeurIPS 2021) | Free; time to adapt / same | CUAD data is reported CC BY 4.0 (`docs/grill-me/domains/03-data-sourcing.md`) | Good for stage 2 only; gives a public reference point | Measures clause finding, not disputes; CUAD is M&A-leaning and lacks some supply and services clause types | Primary (paper) |
| 8 | Model as judge (a second model grades the first model's output) | Mainstream, contested | Medium | Cheap per run | n/a | Acceptable only as a triage filter that routes items to the lawyer; never as the headline measure | Shares blind spots with the model being judged; the Stanford studies found models cannot reliably tell when they hallucinate | Primary for the risk (Dahl et al.); judge reliability on this task unsourced |
| 9 | Automatic source-grounding checks (quoted text must appear verbatim in the source; case IDs must resolve) | Mainstream in spirit, bespoke in code | High (it is a string match) | Free; about a day / same | n/a | Excellent: directly targets "misgrounded" answers; zero labelling cost; runs on every output | Catches fabricated quotes, not wrong readings of real quotes | Inference from the Stanford definition `[inference]` |
| 10 | Locked test set plus leave-one-dispute-out back-test (hide one known dispute, give the system the contract as if it were a new draft, see if it flags the troublesome clause) | Exotic as a product habit, standard in ML | High | Free; time | n/a | Very good: measures the real product behaviour end to end on real history | Only tests disputes that exist; says nothing about unknown risks | Inference `[inference]` |
| 11 | Pre-registered evaluation plus published error report (Stanford style: write the questions and scoring rules before looking at results) | Exotic outside academia | High in research | Free; discipline and a short write-up | n/a | Good for credibility with a sceptical partner at no cost | Takes restraint; small n | Primary (Magesh et al.) |
| 12 | Independent blind lawyer review (a third lawyer grades a sample without seeing who or what produced it) | Mainstream in law, exotic in startups | High | Needs a favour from a lawyer; time | n/a | Fits "Michael and an attorney label"; a third reviewer is a stretch with no budget | Availability | Unsourced |
| 13 | Public third-party benchmarking (Vals-style, vendors submit to an outside benchmark) | Exotic for a demo | Medium | Not applicable at demo scale | n/a | Out of reach now; relevant as the later credibility route | No benchmark exists for dispute-linked clause flags `[inference]` | Secondary (news and report summaries) |
| 14 | Cached golden replay (store the exact outputs of a good run and replay them on demand) | Mainstream (snapshot testing) | Very high | Free | n/a | Serves both regression testing and demo-day fallback with one mechanism | Replay hides live failures if not clearly labelled | Unsourced (standard practice) |

## 3. Notes per option

**1. Plain scripts.** A folder with the gold set (one file per dispute), a script that runs the pipeline over it, and a script that prints a table of precision, recall and counts per stage. For a part-time non-engineer this is the lowest-risk start, and every other option can be added on top later. The thing it cannot give you for free is a nice grid of side-by-side prompts, which is what option 2 provides.

**2. promptfoo.** Described as an open-source command-line tool and library for evaluating and red-teaming (deliberately attacking) LLM apps, with side-by-side prompt and model comparison, caching, and a GitHub Action for CI. Source: https://www.promptfoo.dev/docs/intro/ (accessed 2026-12-01). I could not confirm its licence or assertion types from that page. It is the most natural fit for the question "did swapping the model or editing the prompt change results?".

**3. DeepEval.** Apache 2.0, "similar to Pytest but specialized for unit testing LLM apps", with ready-made metrics including a custom-criteria judge (G-Eval), faithfulness and hallucination. Confident AI is a separate hosted platform that is not required; avoid `deepeval login` for anything beyond public documents. Source: https://github.com/confident-ai/deepeval (accessed 2026-12-01). Telemetry behaviour not stated on the page `[unverified]`.

**4. Inspect.** Open-source framework from the UK AI Security Institute and Meridian Labs with tasks, datasets, solvers, scorers, a web log viewer (`inspect view`) and a model-graded scorer. Source: https://inspect.aisi.org.uk/ (accessed 2026-12-01). Useful if Michael wants a clean, inspectable record of every run to show a partner; otherwise heavier than needed.

**5. Ragas.** Apache 2.0 toolkit that scores LLM app outputs and can generate test sets; it collects anonymised usage data unless `RAGAS_DO_NOT_TRACK=true`. Source: https://github.com/explodinggradients/ragas (accessed 2026-12-01). I did not confirm its retrieval metrics (context precision, recall) from the page. Quantify's retrieval step (find prior disputes similar to a clause) could use ordinary recall at k (see section 4) without it.

**6. lm-evaluation-harness.** MIT-licensed, 60-plus academic benchmarks, supports custom tasks in YAML and hosted APIs. Framed around scoring models, not pipelines. Source: https://github.com/EleutherAI/lm-evaluation-harness (accessed 2026-12-01). Its one sensible use here is a "model swap" check at the clause-extraction stage, and plain scripts do that as easily.

**7. CUAD-style scoring.** CUAD (Contract Understanding Atticus Dataset: 510 contracts, 13,000-plus expert labels, 41 clause types) scores a predicted passage as correct when its Jaccard overlap (shared words divided by combined words) with the expert's passage is at least 0.5, and reports AUPR (area under the precision-recall curve, a single number that summarises precision across all confidence cut-offs), plus precision at 80 percent and at 90 percent recall. The best baseline in the paper, DeBERTa-xlarge, scored AUPR 47.8 percent, precision at 80 percent recall 44.0 percent and at 90 percent recall 17.8 percent. Labelled clauses are about 10 percent of each contract, so each label covers about 0.25 percent of the text on average, which is why plain accuracy is meaningless here. Contracts were split at random 80 and 20. The paper says its test set had no examples of Price Restrictions, so that type was excluded. Source: https://ar5iv.labs.arxiv.org/html/2103.06268 (accessed 2026-12-01), read through an HTML mirror of arXiv 2103.06268 (https://arxiv.org/abs/2103.06268). The arXiv abstract page and the Atticus page do not themselves state the metrics. Annotation protocol, with 70 to 100 hours of student training and three extra verifiers per label, is in the same paper and in `docs/grill-me/domains/05-extraction-labelling.md`. A recent open benchmark of 4 closed and 15 open models on CUAD (ContractEval) found open models often say "no related clause" when one exists, so recall is the weak side. Source: https://arxiv.org/abs/2508.03080 (accessed 2026-12-01); the abstract gives no recall numbers `[unverified]`.

**8. Model as judge.** Cheap and tempting, but the evidence is against trusting it for law: "models cannot always predict, or know, when they are producing hallucinations" (Dahl et al., https://arxiv.org/abs/2401.01301, accessed 2026-12-01). Use it only to sort outputs into "probably fine" and "send to the lawyer", and measure how often it is wrong against the gold set before using it at all.

**9. Automatic source-grounding checks.** Stanford defines a hallucination as a response that is incorrect or misgrounded, meaning it makes a false statement or says a source supports something it does not (https://arxiv.org/html/2405.20362, accessed 2026-12-01). Two cheap checks cover the mechanical half. First, every quoted contract or court passage must appear word for word in the stored source text. Second, every case or document ID must exist in the corpus. These do not prove the reading is right, so they sit under, not in place of, lawyer review. This option is my inference from that definition.

**10. Locked test set and back-test.** Dev set (the 20-dispute pilot plus any examples used to write prompts) versus a locked test set that nobody looks at until a version is frozen. The back-test is the closest thing to an honest end-to-end measure: pick a past dispute, treat its original contract as a fresh draft, remove that dispute from the graph, and ask whether the flag appears. This is `[inference]`, standard ML practice applied to this product.

**11. Pre-registration.** Magesh et al. described their study as the first preregistered evaluation of legal AI research tools. Source: https://law.stanford.edu/publications/hallucination-free/ (accessed 2026-12-01). For Quantify it means: write the metric definitions, pass thresholds and the "what counts as a wrong flag" rules into a dated file before the locked test run.

**12. Blind lawyer review.** The double-labelled audit sample (10 to 20 percent, unsourced, from the settled constraints) already gives a second opinion. Blinding means the second lawyer does not see the model's proposal or the first lawyer's label, otherwise agreement is inflated by anchoring `[inference]`.

**13. Third-party benchmarking.** Vals ran a Legal AI Report in February 2025 and a legal research follow-up in October 2025. In the first, the lawyer baseline beat the AI tools on EDGAR research (70.1 percent) and redlining (79.7 percent); in the second, the AI products beat the lawyer baseline on average, with caveats (lawyers barred from generative AI, one major vendor withdrew its results). Sources: https://www.lawnext.com/2025/10/vals-ais-latest-benchmark-finds-legal-and-general-ai-now-outperform-lawyers-in-legal-research-accuracy.html and https://www.vals.ai/industry-reports/vlair-10-14-25 (accessed 2026-12-01), via search summary; pages not read in full `[unverified]`. Useful mainly as an example of how a sceptic reads a vendor-participating benchmark.

**14. Cached golden replay.** Store, per prompt version, the full output (flags, sources, reasoning, tier) for each gold item. A regression run compares new output to the stored output and reports differences for a human to read. The same cache is the demo-day fallback (section 7).

## 4. Measurement plan per stage

General rules first. Report a count with every rate ("38 of 45"), because rates from 50 to 100 items hide how little data stands behind them. Give a 95 percent confidence interval (the range the true value plausibly sits in). For a proportion, use the Wilson interval, a standard small-sample method; my arithmetic: 40 of 50 correct (80 percent) gives about 67 to 89 percent, and 80 of 100 gives about 71 to 87 percent. Zero errors in 50 still allows a true error rate up to about 7 percent (Wilson upper bound, my arithmetic). Never compare two prompt versions on a 50-item set and call a 3-point difference real.

| Stage | What "correct" means | Metrics | Suggested bar (a proposal, not sourced) | Cheap automatic check |
|---|---|---|---|---|
| 1. Ingestion (get text and structure out of EDGAR exhibits, opinions, PDFs) | Full text captured, in the right order, clause boundaries right, language identified | Character coverage vs source on 20 sampled documents; share of documents needing manual fix; clause-boundary agreement with lawyer on a sample; language-ID accuracy (Swiss DE/FR/IT) | No silent truncation; every failure visible | Length and page-count sanity checks; refuse to proceed on empty or garbled text |
| 2. Clause extraction (find the clause and its type) | Passage matches a lawyer-marked clause of the right type | Precision, recall, F1 (the single number combining them) per clause type; span overlap (Jaccard at or above 0.5, as CUAD); AUPR if the model emits a confidence score; always show per-type counts | Recall matters most for the types the demo flags, because a missed clause is a missing flag | Predicted passage is a substring of the source |
| 3. Feature extraction (efforts standard, cap basis, carve-outs, etc.) | Each feature value equals the lawyer's value | Exact-match accuracy per feature; confusion table; a required "not stated / unclear" value, scored separately; evidence quote present | Report "unclear" rate; wrong-but-confident is worse than unclear | Quote must be a substring; value must be in the allowed list |
| 4. Dispute-clause linking (which clause did the dispute turn on) | Lawyer confirms the clause, and that it is linked to the dispute for the stated reason | Two parts. (a) Candidate recall: share of true clauses that appear among the model's top k candidates (before any judging). (b) Link precision: share of proposed links the lawyer accepts; also the accept / edit / reject rates. Report by evidence tier and by dispute type. Courts often cite several clauses, so score as many-to-many | Candidate recall at k first; if it is low, no downstream step can fix it | Cited passage exists in the opinion; case ID resolves |
| 5. Evidence grading (T1 court finding, T2 pleaded, T3 inference) | Tier equals the lawyer's tier | Confusion matrix of model tier vs lawyer tier. Track one error above all: tier inflation (a T2 or T3 link graded T1), because headline counts use T1 only. Also side-lost and party-role accuracy | Tier-inflation count on the locked set should be zero, and any one is a bug to explain | T1 requires a quoted court passage that is found in the opinion text |
| 6. Pattern assignment (clause to wording pattern within a type) | Lawyer agrees two clauses belong to the same pattern; groups are stable | Lawyer agreement on a sample of pairs (same pattern / different); stability of groups when the model or embedding is swapped (do the same clauses still group together) | Groups a lawyer would not recognise are dropped, not shown | Unit tests on the over-representation arithmetic using hand-worked fixtures |
| Whole flag | A user pastes a clause; the flag, tier, sources and wording are right and useful | See next two paragraphs | | Output schema test: forbid "low risk" wording; require tier and at least one source on any alert |

**Whole-flag measures.** (1) Alert precision: of the pattern alerts shown on the test drafts, the share a lawyer judges to be a genuine resemblance to a clause that went wrong, supported by the cited sources. (2) Citation support rate: of the sources attached to flags, the share that actually support the claim next to them (the "misgrounded" test). (3) Tier correctness: the share of alerts whose tier the lawyer agrees with. (4) Miss check: back-test (option 10). Count how often a known-problem clause comes back as "no evidence", because that is false reassurance. (5) Language rule: automated check that nothing implies safety from absence of evidence. (6) Side-awareness: with a fixed clause, flipping the chosen side changes the flag in the direction the labelled "which side lost" data implies.

**Failure is a fourth state.** The three tiers (pattern alert, anecdote, no evidence) are all legitimate outputs. A timeout, parse error or empty retrieval must produce a distinct "could not assess" state, never "no evidence". This is a design implication of the settled "never show low risk for absence of evidence" rule `[inference]`.

## 5. Gold set design

**Size and what it can support.** 50 to 100 disputes after a 20-dispute pilot (settled). My arithmetic: with that many items you can tell a 90 percent method from a 60 percent one, but not an 85 from an 80. Per-clause-type or per-dispute-type breakdowns will often have fewer than 10 items; report them as counts and descriptions, not rates, in line with the evidence floor.

**Splits.** The pilot disputes are the development set: used to write prompts, choose features, set the tier rules. Of the 50 to 100 that follow, hold back a locked test set that is scored once per frozen version. A reasonable shape (proposal, no source): pilot 20 as dev; the next 50 to 100 labelled as locked test, with a rule that any dispute used to improve a prompt moves permanently into dev. If hours allow, add a small separate set of clean contracts with no known dispute to check false alerts, noting that "no known dispute" is not proof the clause is fine.

**Stratify.** Spread the set across: dispute type; which side lost; clause type; court or tribunal level; year; evidence tier available (so T2 and T3 are tested too, not only easy T1 cases); and for the Swiss slice, language (German, French, Italian) and canton or federal. Include hard negatives: disputes where the opinion discusses a clause that looks similar to, but is not, the one that mattered. Sample with a recorded random seed so the selection can be audited.

**Leakage (test information reaching the builder or the model).** Sources I would worry about, all `[inference]` unless noted:
- Prompt tuning on the test set. Fix with the locked set and the rule above.
- Few-shot examples (sample answers pasted into the prompt) drawn from test disputes.
- Same-contract leakage: one contract with several disputes, or near-identical templates from one law firm, landing in both dev and test. Split by contract family and by party, not by dispute.
- Same-opinion duplicates across CAP and CourtListener (both US court-opinion sources). Deduplicate before splitting.
- Model memory: widely published EDGAR contracts and US opinions may be in a vendor model's training data, which flatters scores on US items. Test a few items by asking the model to complete or identify them. For Swiss items the risk differs and is unknown.
- The graph itself: in the back-test, the held-out dispute must also be removed from pattern statistics, not just from the link list.

**Agreement.** Michael and the attorney double-label a 10 to 20 percent sample (unsourced, settled), which is only about 5 to 20 disputes. That is too few for a stable kappa (a chance-corrected agreement score). When one label dominates, Cohen's kappa can come out low even with high raw agreement, so report raw percent agreement, the label counts, and list each disagreement with its reason; add Gwet's AC1 as a second number if wanted, but the literature is split on whether AC1 is a fix or just a different quantity. Sources: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5712640/ and https://pmc.ncbi.nlm.nih.gov/articles/PMC4236536 (accessed 2026-12-01), via search summary `[unverified]`. Disagreements are the useful output: they show which labelling rules are vague. For scale, CUAD's protocol used three additional verifiers per label after 70 to 100 hours of training per annotator (https://ar5iv.labs.arxiv.org/html/2103.06268, accessed 2026-12-01); a two-person setup is much weaker and should be described that way.

**Anchoring.** The settled workflow has the model propose each link and one lawyer confirm. That can bias the lawyer toward accepting. For the double-labelled audit sample, show the second lawyer the dispute and the contract without the model's proposal, then compare to the confirmed link `[inference]`.

## 6. Calibration of the evidence tiers

**What can and cannot be calibrated.** The tiers are categories with rules, not probabilities. Calibration (does "T1" or "pattern alert" mean what it claims, as often as it claims) therefore means two separate things.

1. Tier reliability table. For each tier, take the alerts the system labelled with it and ask the lawyer whether the claim was right. Show count and Wilson interval per tier. The tiers are calibrated if the ordering holds (T1 links are right more often than T2, T2 more than T3) and if T1 is right close to always. This is a table, not a smooth curve, and with 50 to 100 items it is the honest format.
2. Reliability diagram and ECE (Expected Calibration Error: group predictions by stated confidence, then average the gap between stated confidence and actual hit rate, weighted by group size) for any model confidence number that feeds T3 or ranks candidates. A reliability diagram plots hit rate against predicted probability by bin, and a histogram of bin counts should sit beneath it because sparse bins mislead; Brier score (mean squared error of the probabilities) is a companion but mixes calibration with discrimination. Source: https://scikit-learn.org/stable/modules/calibration.html (accessed 2026-12-01). ECE is not defined on that page, so the definition above is my gloss `[unsourced]`.

**Small-sample warning.** With under a few hundred scored items, use 3 to 5 bins (or none), and if a recalibration step is needed prefer the sigmoid (Platt, a two-parameter correction) over isotonic (a flexible step function), which scikit-learn says performs well mainly above roughly 1,000 samples and overfits with few. Same source. Temperature scaling, a one-parameter version of the same idea, is reported as surprisingly effective for neural networks: https://arxiv.org/abs/1706.04599 (accessed 2026-12-01). Modern networks are often poorly calibrated, so do not trust raw model self-reported confidence; verbalised "I am 90 percent sure" numbers from chat models need checking against the gold set the same way `[inference]`.

**The evidence floor.** The settled rule (below the floor, show "anecdote" not a rate) is itself a calibration device. Test it: on the gold set, check that no flag showing a rate has fewer supporting T1 cases than the floor.

## 7. Regression tests for model and prompt changes

**Why it matters here.** Production models must be swappable (settled), vendor models get retired, and a new model changes outputs. Anthropic's lifecycle page says it gives at least 60 days' notice before retiring a publicly released model, retired models return a 404 error, and it recommends testing newer models well before the retirement date. It also lists API version `2026-10-21` removing `temperature`, `top_p` and `top_k`, so on newer models you cannot force repeatable output by setting temperature to zero. Source: https://platform.claude.com/docs/en/about-claude/model-deprecations (accessed 2026-12-01). Other vendors have their own policies, not read here `[unverified]`.

**Minimum viable harness (option 1, with 2 or 14 added if useful):**
1. Pin. Every run records: exact model ID (the dated snapshot where the vendor offers one, not an alias that can move), prompt file hash from git, taxonomy version, gold-set version, embedding model and version, code commit, date. Store it next to the results.
2. Prompts live in git as files, one per stage, never edited in a console.
3. Frozen run on the dev set for every prompt edit; the locked test set only for a release candidate.
4. Acceptance rule written in advance: no stage metric drops by more than its confidence interval, tier inflation stays at zero, citation support rate does not fall, and every changed output on the golden replay is read by a human.
5. Repeat runs: because outputs can vary, run each frozen configuration at least 3 times and report the spread. A difference smaller than the run-to-run spread is not a difference `[inference]`.
6. Model-swap protocol: same harness, new model ID, the same gold set; compare per stage, not just overall.
7. Calendar entry: check vendor retirement pages monthly and before every demo.

**Cost.** A full gold-set run is on the order of hundreds of model calls `[inference]`, so likely modest at current vendor prices; confirm at the time against the vendor price page `[unverified]`.

## 8. Demo-day failure handling

Principles: the demo must never show a silent wrong answer, and a clearly labelled fallback is better than a live failure. All of this is `[inference]` from standard practice unless cited.

1. Cached golden examples. For each demo (US and Swiss), three to five prepared inputs whose full outputs are stored (option 14). A visible "Replay of a saved run" tag appears whenever the cache serves a result. A pasted clause that matches a cached input can be served from it if live calls fail.
2. Degradation ladder, in order: (a) live full pipeline; (b) live retrieval and tiering without the model's written reasoning, showing matched precedents, sources and the tier only; (c) cached replay with the tag; (d) a static screen-recorded walkthrough made in advance. Each step is labelled. No step may output "no evidence" or "low risk" as a stand-in for "could not run".
3. Time limits. Cap each model call (for example 20 to 30 seconds) with one retry and a swap to a second pinned model or provider, since the vendor is a single point of failure.
4. Rehearsal. Run the full golden set on the exact demo machine and network the day before and the morning of; check the vendor status page and the model retirement list; keep the API key and a spare internet route (phone hotspot).
5. Zero-retention and public-only data (settled). Cached examples must also be public-document only.
6. Synthetic layer. Keep it visibly tagged and off the live path so a fallback cannot blend it into a headline figure (settled constraint).
7. Say it out loud. Tell the audience if a replay is running. A sceptical room punishes concealment much harder than a visible outage.

## 9. Legal-AI hallucination evidence and what a sceptical partner will ask

**What the studies found.**
- Magesh, Surani, Dahl, Suzgun, Manning and Ho, "Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools" (Journal of Empirical Legal Studies, vol. 22, pp. 216 to 242, 2025; DOI 10.1111/jels.12413). Preregistered, 202 queries in four groups (general legal research 80; jurisdiction or time specific 70; false premise 22; factual recall 30). Hallucination means incorrect or misgrounded; refusals and ungrounded answers count as "incomplete", not hallucinated. Reported accuracy: Lexis+ AI 65 percent, Westlaw AI-Assisted Research 41 percent (the introduction says 42), Ask Practical Law AI 19 percent (a footnote revises to 20). Incomplete: 18, 25 and 62 percent. Sources: https://arxiv.org/html/2405.20362 and https://law.stanford.edu/publications/hallucination-free/ (accessed 2026-12-01). I read only the first 100,000 of about 169,000 characters of the HTML, so the GPT-4 comparison figures were not read `[unverified]`.
- Hallucination rates: the abstract says the three tools hallucinate between 17 percent and 33 percent of the time; the Stanford HAI news item says Lexis+ AI and Ask Practical Law AI more than 17 percent and Westlaw more than 34 percent. The two summaries disagree by about a point on Westlaw, so quote the paper's abstract, not either summary. HAI page: https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries (accessed 2026-12-01).
- Dahl, Magesh, Suzgun and Ho, "Large Legal Fictions" (Journal of Legal Analysis 16(1), 2024): general-purpose models hallucinated on 58 percent (ChatGPT 4) to 88 percent (Llama 2) of verifiable questions about federal cases; models often fail to correct a user's false premise; models cannot always tell when they are hallucinating. https://arxiv.org/abs/2401.01301 (accessed 2026-12-01).
- Court record: Damien Charlotin's database tracks court decisions that address AI-hallucinated material. Counts in search summaries run from more than 1,300 (April 2026) to 1,667 (mid-2026, from a study citing the database); treat any number as a point in time and check the live page before quoting. https://www.damiencharlotin.com/hallucinations/ (accessed 2026-12-01; page not read, `[unverified]`).
- Benchmarks cut both ways: in Vals's February 2025 round lawyers beat the AI tools on EDGAR research and redlining, while in October 2025 the AI products beat the lawyer baseline on legal research accuracy, with the caveats noted above (option 13).

**Why this matters for Quantify.** The Stanford finding that retrieval-grounded tools still hallucinate is the closest analogue to a tool that "retrieves a past dispute and explains the resemblance". Quantify's stages 4 and 5 produce exactly the kind of claim they audited: a statement plus a source said to support it. The partner will assume the flag could be wrong in the same way.

**What a sceptical partner will ask to see** (each is a deliverable the evaluation should be able to produce):
1. How many disputes in the gold set, who labelled them, and how often did the two labellers disagree and about what?
2. Show me the wrong flags. A page of real false alerts and misses, with an honest account of why, is worth more than any average.
3. Are the sources real and do they say what you claim? Citation support rate and a count of fabricated or misread quotes.
4. How do you know the T1 count is T1? Tier inflation, with the audit list.
5. What does "no evidence" mean, and have you checked how often it hides a real problem? The back-test miss count.
6. Was the test set ever touched while you tuned? Dated lock record and split rules.
7. What happens when the model is changed or retired? Pinned IDs, regression results, swap protocol.
8. Does it work on a contract that is not in your data? Out-of-sample results and an honest account of limits (clause types, jurisdictions, languages).
9. Is any part of this just the model remembering famous cases? The memorisation check.
10. Does the Swiss slice have its own measurement, not borrowed US numbers? Per-language results.
11. Who is accountable when a flag is wrong, and what does the tool say about its own limits? The lawyer-confirmed record on each link plus the wording on the page.
12. Can I see a run live and the failure behaviour? Demo plus the labelled fallback.

## 10. Conflicts with settled constraints

- **Small gold set versus statistical claims.** 50 to 100 disputes cannot support per-clause or per-language rates. The evidence floor already points the right way; the evaluation must also publish counts and intervals instead of single percentages.
- **One lawyer confirms plus model proposes.** Anchoring bias can overstate accuracy; a blind double label on the audit sample is needed, and 10 to 20 percent of 50 to 100 is only 5 to 20 items.
- **Swappable models versus fixed baselines.** Every swap resets the baseline; the harness must rerun the gold set each time, and the locked set is spent a little on each use (a small, accepted leakage `[inference]`).
- **Vendor models in demo versus repeatability.** Vendor-controlled changes and removed sampling parameters on newer Claude models mean outputs are not exactly repeatable; cached replay and repeat runs are the mitigation.
- **Swiss slice.** Nothing found here supplies a Swiss gold-set or multilingual benchmark; the evaluation plan assumes Michael and the attorney can label Swiss decisions, which `docs/grill-me/answers.md` records as not yet stated.
- **Public EDGAR and US opinions versus memorisation.** Public text is easy to source but likely seen by vendor models, which can inflate US scores `[inference]`.
- **Zero budget for third-party review.** Option 12 is the strongest credibility step and depends on a favour.
- **Pooled cross-firm statistics (target architecture).** Evaluation of the anonymised view needs its own test: a minimum-group-size check that fails if a small group is shown. Not covered by a gold-set approach `[inference]`.

## 11. Leaning (not a recommendation)

- **Harness:** plain scripts and files in git (option 1), adding promptfoo (option 2) only if the grid comparison is wanted. Reason: boring, model-neutral, no new dependency; the others add learning cost for a one-person part-time build.
- **Extraction metrics:** CUAD-style precision, recall, F1, Jaccard at 0.5 and per-type counts (option 7); AUPR only if the extractor outputs a confidence. Reason: public reference point and standard.
- **Linking metric:** candidate recall at k, then lawyer accept / edit / reject rate, split by tier. Reason: separates "never found it" from "found it and judged it wrongly".
- **Grounding:** automatic quote and ID checks on every output (option 9). Reason: free, runs always, targets the criticised failure mode.
- **Gold set:** pilot 20 as dev, locked test of the following disputes, split by contract family and party, stratified as in section 5, pre-registered thresholds (option 11).
- **Agreement:** report raw agreement, label counts and a list of disagreements; kappa or AC1 only as supplements.
- **Tier calibration:** tier reliability table with Wilson intervals; reliability diagram only for model confidence, with 3 to 5 bins; sigmoid over isotonic if recalibrating.
- **Regression:** pin IDs and prompt hashes, golden replay (option 14), at least three repeats, acceptance rule written before the run.
- **Demo day:** cached golden examples plus a labelled degradation ladder, with a "could not assess" state distinct from "no evidence".
- **Model as judge:** triage only, measured against the lawyer first.

## 12. Unverified and open facts (ranked)

1. Whether Michael and the attorney can label Swiss decisions in German, French and Italian. This decides whether a Swiss gold set exists at all.
2. Hours per dispute from the 20-dispute pilot. Sets the true gold-set size and how many are double-labelled.
3. How often courts name the specific clause (docs/grill-me flags this as unmeasured). Decides how much of linking is T1 versus T2 or T3 and so how much evaluation data is T1.
4. Memorisation: whether the chosen vendor model has seen the US test contracts and opinions. Changes how much to trust US scores.
5. Licences for promptfoo and Inspect, and whether either collects telemetry. Matters if a tool will ever touch client material.
6. Full GPT-4 and tool-by-tool numbers in the Stanford paper (second half of the HTML not read); and Vals reports not read in full.
7. Current vendor retirement and notice policies other than Anthropic's, and whether a dated snapshot exists for each shortlisted model.
8. Whether any benchmark exists for dispute-linked clause flags (a quick search found none, but coverage was shallow `[unverified]`).
9. A live count from the Charlotin hallucination database, if the number is quoted to an audience.
10. Whether a second, independent lawyer reviewer can be found for a blind sample.

## 13. Sources (all accessed 2026-12-01)

- https://law.stanford.edu/publications/hallucination-free/ : Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools (publication page, via search results).
- https://arxiv.org/html/2405.20362 : same paper, arXiv HTML, first 100,000 characters read.
- https://arxiv.org/abs/2405.20362 : abstract (17 to 33 percent range).
- https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries : Stanford HAI news on the study.
- https://arxiv.org/abs/2401.01301 : Large Legal Fictions, Dahl et al.
- https://arxiv.org/abs/2103.06268 : CUAD paper (abstract page).
- https://ar5iv.labs.arxiv.org/html/2103.06268 : CUAD paper HTML mirror, metrics and results.
- https://www.atticusprojectai.org/cuad : CUAD overview (no metrics on page).
- https://huggingface.co/datasets/theatticusproject/cuad-qa : CUAD-QA card (train 22,450, test 4,182 samples).
- https://arxiv.org/abs/2508.03080 : ContractEval.
- https://www.promptfoo.dev/docs/intro/ : promptfoo docs.
- https://inspect.aisi.org.uk/ : Inspect docs.
- https://github.com/confident-ai/deepeval : DeepEval.
- https://github.com/explodinggradients/ragas : Ragas.
- https://github.com/EleutherAI/lm-evaluation-harness : lm-evaluation-harness.
- https://scikit-learn.org/stable/modules/calibration.html : probability calibration guide.
- https://arxiv.org/abs/1706.04599 : On Calibration of Modern Neural Networks.
- https://platform.claude.com/docs/en/about-claude/model-deprecations : Anthropic model deprecations.
- https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5712640/ and https://pmc.ncbi.nlm.nih.gov/articles/PMC4236536 : kappa paradox and Gwet AC1 (via search summary, pages not opened).
- https://www.lawnext.com/2025/10/vals-ais-latest-benchmark-finds-legal-and-general-ai-now-outperform-lawyers-in-legal-research-accuracy.html ; https://www.vals.ai/industry-reports/vlair-10-14-25 : Vals legal research benchmark (via search summary, pages not opened).
- https://www.damiencharlotin.com/hallucinations/ : AI Hallucination Cases database (via search results, not opened).
- Local: `docs/grill-me/domains/05-extraction-labelling.md`, `docs/grill-me/domains/03-data-sourcing.md`, `docs/research/05b-ai-models.md`, `docs/grill-me/answers.md`.
