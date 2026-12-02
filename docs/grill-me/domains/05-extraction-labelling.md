# 05 Extraction and labelling

Prepared 2026-12-01 for the grill-me interview. Research access date for all URLs: 2026-12-01. No research synthesis existed when this was written, so "Can research answer it first?" points at the landscape session where relevant.

## Top 3

- **Q5.1** What does a `triggered-by` edge actually assert (court finding, pleaded allegation, or someone's judgment)? Every downstream number inherits this definition (overview risk 5).
- **Q5.2** Who makes the causation judgment, and who signs it off? The cost and credibility of the whole system sit here.
- **Q5.3** How does a public contract get matched to the public dispute about it? Without that link the demo has no graph, and no ready dataset provides it.

## What we already know

- CUAD: 510 contracts, 41 clause types, 13,000+ annotations, labelled by law students under lawyer supervision. https://www.atticusprojectai.org/cuad (2026-12-01).
- CUAD effort: each student had 70-100 hours of training and each label was checked by three more annotators. The authors value the dataset at over $2M, assuming 9,283 pages, 4+ reviews each, 5-10 minutes a page, at $500/hour. That is an assumption, not recorded spend. Via search summary of https://arxiv.org/pdf/2103.06268 (2026-12-01). Dividing $2M by 13,000 labels gives roughly $150 per label (my arithmetic).
- CUAD is clause-finding only. I found no dataset linking clauses to litigation outcomes. A UK study of 60,379 contract cases works at topic level, and its abstract names clause-risk prediction only as a future use: https://www.cambridge.org/engage/coe/article-details/637c101621b45c8f0f245373 (2026-12-01). A contractual-events-in-case-law dataset (207 documents) is event extraction, not clause-to-outcome: search-result summary only, https://ceur-ws.org/Vol-3437/paper3LPLR.pdf (2026-12-01, not opened in full).
- ContractNLI: 607 contracts, evidence spans plus entailed/contradicted/not-mentioned labels. One primary annotator plus two Mechanical Turk workers, with merged spans reviewed by the primary. No agreement figure reported; pay averaged $18.31/hour. https://arxiv.org/html/2110.01799v1 (2026-12-01).
- LEDGAR: about 100,000 provisions from 60,000+ SEC contracts, 12,000+ multilabel labels, built semi-automatically with noise-removal work. https://aclanthology.org/2020.lrec-1.155/ (2026-12-01). How labels were assigned was not stated on the page I could read.
- Zero-shot GPT-4 on 12 CUAD clause types: micro-F1 0.90 vs 0.95 for fine-tuned RoBERTa. Per-class results are uneven (Volume Restriction F1 about 0.55). The authors recommend human QA when error tolerance is low. https://www.frontiersin.org/articles/10.3389/frai.2023.1279794/full (2026-12-01).
- ContractEval (4 proprietary and 15 open models on CUAD): most models perform like junior legal assistants. Open models often answer "no related clause" when one exists, so recall is the weak side. https://arxiv.org/abs/2508.03080 (2026-12-01).
- Lawyers disagree on legal annotation. Two human-rights experts annotating rationales showed weak agreement, mostly from underspecified legal context: https://arxiv.org/abs/2310.11878 (2026-12-01). A 2024 AI & Law paper cites a 29-paper review with mean kappa about 0.76 (Cohen) and alpha about 0.68 (via search summary of https://link.springer.com/article/10.1007/s10506-024-09423-9, 2026-12-01, page not opened). Kappa collapses on skewed classes while Gwet's AC1 stays high (same search results, secondary).
- Weak supervision (Snorkel-style labelling functions combined by a generative model) is established: https://arxiv.org/pdf/1711.10160 (2026-12-01). I found no legal-specific guidance on audit sample sizes (unsourced).
- Not found: any published inter-annotator agreement on "which clause caused this dispute". Treat causation labelling as unmeasured territory (an absence in about 13 searches only, not proof).

## Questions

### Q5.1: What does a `triggered-by` edge assert: a court's finding, a party's allegation, or a lawyer's judgment of causation?
- Why it matters: Without a fixed meaning, an edge from a court holding and an edge from a model's guess get counted together, and the flag's "11 of 140" is meaningless. Overview risk 5 is this question.
- Decision it unlocks: The evidence-grade scheme on the edge (overview section 9 already puts "who made the judgment" there) and which grades count in the headline statistic.
- Options: A) Single edge type, grade stored but all grades counted (simple, mixes weak and strong evidence). B) Tiered grades: T1 court/tribunal finding, T2 pleaded or argued by a party, T3 reviewer or model inference. Headline counts T1 only, others shown separately (honest, but T1 is a tiny sample). C) Only T1 ever enters the graph (cleanest, may leave almost no data, and settlements never appear).
- Recommended default: B. It keeps the sparse data and stops weak links driving the headline number.
- Depends on: Q5.4, Q5.8; domain 4 (edge schema), domain 7 (how tiers enter the estimate).
- Can research answer it first? partly (look up how case-law or contract-analytics tools label "cause" and whether any grade systems exist). The rest is Michael's call.
- Evidence: overview sections 8 (item 5) and 9; none (no external source).

### Q5.2: Who makes and signs off each causation judgment: the court record alone, a model with lawyer confirmation, a lawyer from scratch, or a panel?
- Why it matters: This sets cost, speed and trust. If the firm's lawyers must read every dispute, it does not scale. If a model decides alone, the wrong link poisons the statistics.
- Decision it unlocks: The labelling workflow and the role of the firm's lawyers in the demo and later.
- Options: A) Model proposes, one lawyer confirms or corrects (fast, single-reviewer error, anchoring on the model's answer). B) Two lawyers label independently, third adjudicates on disagreement (CUAD-style rigour, expensive). C) Model-only for T3 links, human review only for T1/T2 and for anything shown in a flag (cheap, but T3 evidence is unaudited).
- Recommended default: A for the demo with B on a 10-20% audit sample (my number, unsourced), so we measure the disagreement rate the literature does not give us.
- Depends on: Q5.1, Q5.7, Q5.8; domain 1 (do the firm's lawyers have time and want this role?), domain 6 (which model).
- Can research answer it first? partly (cost and agreement benchmarks exist for clause finding, not for causation). The staffing choice is Michael's.
- Evidence: https://arxiv.org/pdf/2103.06268 via search summary (three extra verifiers per label); https://arxiv.org/abs/2310.11878 (2026-12-01).

### Q5.3: How do we link a public contract to the public dispute that concerns it?
- Why it matters: The demo needs contract-and-dispute pairs. Contracts live in SEC exhibits or similar, and disputes live in court or arbitration records. No ready dataset joins them (see above). A wrong join attaches a clause history to the wrong dispute.
- Decision it unlocks: The demo's source pairing strategy and the entity-resolution step in the pipeline.
- Options: A) Start from disputes: take judgments that quote contract language and recover the clauses from the judgment text (no join needed, but we see only the clauses the court quoted, and the "140 contracts without disputes" denominator is missing). B) Start from contracts: find disputes by party names, dates and agreement titles (gives the denominator, but name matching is fuzzy and most disputes are not public). C) Hybrid: A for the numerators and B for a small sampled denominator.
- Recommended default: C, starting with A. It shows the flag's shape early, and the denominator is labelled "sample, not census".
- Depends on: Q5.11; domain 3 (which sources exist), domain 2 (demo scope), domain 8 (party names in public records).
- Can research answer it first? partly (the landscape session should say which public corpora cover both sides). Which compromise is acceptable is Michael's call.
- Evidence: no linking dataset found: https://www.cambridge.org/engage/coe/article-details/637c101621b45c8f0f245373 (2026-12-01).

### Q5.4: Which dispute documents are read for the causation link: judgments only, or also pleadings, awards and settlement memos?
- Why it matters: Judgments are public and carry a court's reasoning. Pleadings are one-sided. Awards and settlement memos are mostly confidential, yet most disputes settle (overview risk 2). Judgments only silently restricts the graph to disputes that went the distance.
- Decision it unlocks: Which document parsers get built first and which evidence tier (Q5.1) each document type can feed.
- Options: A) Judgments only (public, highest tier, selection-biased). B) Judgments plus pleadings where public (more volume, T2 only, one-sided). C) All four types, using the firm's private files in a real deployment (matches the product, but cannot be shown on public data).
- Recommended default: A for the demo, with the parser designed so B and C slot in. State the bias on the demo.
- Depends on: Q5.1, Q5.3; domain 3 (availability), domain 2.
- Can research answer it first? yes (availability of public pleadings, awards and settlement terms).
- Evidence: none gathered; overview section 8 item 2.

### Q5.5: How is a contract segmented into clauses, and is the boundary rule fixed or learned?
- Why it matters: Every later step (classification, pattern assignment, the clause-instance node) depends on where one clause ends. Bad segmentation of numbered sub-clauses or cross-references splits one obligation in two or merges two.
- Decision it unlocks: The clause-instance definition (domain 4) and the parser to build.
- Options: A) Rule-based on headings and numbering (predictable, breaks on scans, tables and unnumbered text). B) LLM segmentation with a fixed schema (robust to messy layout, costs more, drifts between runs). C) Rules first, LLM repair on documents that fail validation checks.
- Recommended default: C. Rules are cheap, and the validator plus LLM fallback catches the messy files.
- Depends on: domain 4 (granularity of "clause instance"), Q5.6.
- Can research answer it first? partly (look up segmentation accuracy on CUAD or EDGAR contracts). Tolerance for error is Michael's call.
- Evidence: CUAD and LEDGAR are available as reference corpora: https://www.atticusprojectai.org/cuad, https://aclanthology.org/2020.lrec-1.155/ (2026-12-01).

### Q5.6: Which clause-type taxonomy do we classify into: CUAD's 41, LEDGAR-style provision headings, or our own?
- Why it matters: A taxonomy built for another purpose may not carry the distinctions that matter in disputes (best efforts versus commercially reasonable efforts may sit inside one type). A mismatch makes the pattern layer (overview risk 4) do all the work.
- Decision it unlocks: The label set, and whether existing models and data can be reused.
- Options: A) CUAD's 41 types as is (public data and baselines exist, designed for M&A review, not dispute risk). B) Own taxonomy built from the dispute side (fits purpose, no external data or benchmark). C) CUAD types as the coarse level, our own sub-patterns beneath, built when disputes demand them.
- Recommended default: C. It reuses CUAD for the coarse step and lets disputes define the finer split.
- Depends on: domain 4 (clause type versus pattern), Q5.5; domain 11 (practice area).
- Can research answer it first? yes (CUAD type list, LEDGAR label noise, coverage of dispute-relevant clauses).
- Evidence: https://www.atticusprojectai.org/cuad, https://aclanthology.org/2020.lrec-1.155/ (2026-12-01).

### Q5.7: How do we handle disagreement between labelers (metric, sample, adjudication rule)?
- Why it matters: Legal annotators disagree, and kappa misleads on rare classes. A single "agreement is 0.8" can hide that dispute links, the rare class, are where reviewers split.
- Decision it unlocks: The audit protocol, the reported agreement metric, and whether disputed labels are dropped, adjudicated, or kept as soft labels.
- Options: A) Double-label a sample, report Gwet's AC1 or Krippendorff's alpha, a senior lawyer adjudicates (standard, adjudicator becomes a bottleneck). B) Keep both labels and carry disagreement as lower confidence on the edge (honest, complicates the statistics). C) Majority of three, no adjudication (cheap, pushes ambiguous cases to a coin flip).
- Recommended default: A for the audit sample, with B for unresolved cases. The edge already carries a confidence field.
- Depends on: Q5.2, Q5.8; domain 7 (can the estimator use soft labels?).
- Can research answer it first? yes (agreement metrics on skewed legal labels; reference rates).
- Evidence: https://arxiv.org/abs/2310.11878; mean kappa/alpha figures via https://link.springer.com/article/10.1007/s10506-024-09423-9 (secondary, 2026-12-01).

### Q5.8: How much human labelling can we afford for the demo, in lawyer hours and money?
- Why it matters: CUAD took a year and dozens of annotators. If the demo plan silently assumes hundreds of lawyer-labelled disputes, it will stall.
- Decision it unlocks: The target size of the gold set and the demo's labelled dispute count.
- Options: A) Michael or one lawyer labels a small gold set (about 50 to 100 disputes; cheap, single annotator). B) Hire law students or contract lawyers (CUAD route; real money and training time). C) No human gold set, model-only plus spot checks (fastest, nothing measures the error).
- Recommended default: A, because it gives error rates per step (Q5.10) and costs days, not weeks. The sizes are my estimate (unsourced).
- Depends on: Q5.2, domain 2 (demo size), domain 10 (budget), domain 1 (who the reviewer is).
- Can research answer it first? partly (reference costs: about $150 per CUAD label by arithmetic; $18.31/hour MTurk pay on ContractNLI). Budget is Michael's decision.
- Evidence: https://arxiv.org/pdf/2103.06268 via search summary; https://arxiv.org/html/2110.01799v1 (2026-12-01).

### Q5.9: What role does an LLM labeller play, and do we add weak supervision on top?
- Why it matters: Zero-shot GPT-4 scored micro-F1 0.90 on 12 CUAD types, but per-type F1 fell to 0.55 and open models under-detect clauses. Using it unchecked repeats the wrong-link risk. Not using it makes the project unaffordable.
- Decision it unlocks: Which steps are automated, and whether labelling functions plus a label model (Snorkel style) get built.
- Options: A) LLM for clause finding and classification, humans only audit (cheap, per-type recall needs checking). B) LLM proposes dispute-to-clause links, human verifies each (slower, needed for causation). C) Weak supervision: several noisy labellers (regex, LLM prompts, heuristics) combined statistically (more engineering, estimates each source's accuracy without a full gold set).
- Recommended default: A for clause steps and B for causation. Defer C until the gold set (Q5.8) exists, since that is how a label model gets checked.
- Depends on: Q5.8, Q5.10; domain 6 (model choice), domain 8 (sending private text to a hosted model).
- Can research answer it first? yes (current LLM-on-CUAD and long-document causation benchmarks; the landscape session covers models).
- Evidence: https://www.frontiersin.org/articles/10.3389/frai.2023.1279794/full, https://arxiv.org/abs/2508.03080, https://arxiv.org/pdf/1711.10160 (2026-12-01).

### Q5.10: What accuracy must each step reach before a flag is shown?
- Why it matters: Errors multiply across segmentation, classification, pattern mapping and causation linking. Four steps at 90% each give about 66% end to end (my arithmetic), and the causation step is the least measured. One wrong flag in front of a partner costs trust.
- Decision it unlocks: Per-step acceptance thresholds, and what the flag says when a step is below threshold.
- Options: A) One end-to-end number checked on the gold set (simple, hides which step fails). B) A separate gate per step, each measured on the gold set (shows where to invest, needs a big enough gold set). C) Show the flag with an "unverified" label below threshold instead of hiding it (more informative, risks lawyers ignoring the label).
- Recommended default: B, with link precision as the gate that matters most: a flag cites specific disputes, so a false link is worse than a missed one. Thresholds are Michael's to set.
- Depends on: Q5.8, Q5.9; domain 7 (how label error widens the interval), domain 1 (the harm of a false flag).
- Can research answer it first? partly (reference accuracies for the early steps; none published for causation).
- Evidence: https://www.frontiersin.org/articles/10.3389/frai.2023.1279794/full (2026-12-01); the multiplication is arithmetic.

### Q5.11: How do we label "no dispute" so a contract with no found dispute is not counted as a good outcome?
- Why it matters: The flag's rate is disputes over contracts. Most disputes settle in private, so "no public dispute" is unknown, not zero. Labelling it as zero flatters the safe side. This also drives the denominators in Q5.3.
- Decision it unlocks: A three-state contract label (dispute found, none found, not searched or unknown) and how the statistics treat each.
- Options: A) Binary dispute/no dispute (simple, biased). B) Three states with "unknown" excluded from the rates (honest, shrinks the denominator). C) Keep unknowns in the denominator but model the chance a dispute would have been visible (principled, needs data we may not have).
- Recommended default: B for the demo, with C noted as later work. The flag text should say "of contracts we could check".
- Depends on: Q5.3; domain 7 (selection bias handling), domain 3.
- Can research answer it first? partly (how visible disputes are in public records, from the sourcing research).
- Evidence: overview section 8 item 2; none (no external source).

### Q5.12: How are multi-clause causation and partial attribution represented, if at all?
- Why it matters: Disputes often turn on several clauses together (an efforts clause plus termination plus notice). Forcing one cause per dispute misattributes loss. Weights per clause need numbers no court provides.
- Decision it unlocks: Whether `triggered-by` is one edge, a set of edges, or an edge with a role or weight, and how damages are split.
- Options: A) Set of edges, each counted fully, no damage split (simple, double-counts the loss per clause). B) Edges with roles (primary, contributing), with damages tied to the dispute rather than split (workable, role is another judgment to label). C) Numeric weights summing to one (expressive, false precision and hard to reproduce).
- Recommended default: B, with damages shown at dispute level and not split by clause. It fits the "approximate, not precise" stance in section 7.
- Depends on: Q5.1, Q5.7; domain 4 (edge schema), domain 7 (counting rule).
- Can research answer it first? partly (how courts discuss multiple causes; sample real judgments). The counting rule is Michael's.
- Evidence: none gathered; overview section 9.

### Q5.13: Do we store raw model outputs and rationale so labels can be redone when a model or the taxonomy changes?
- Why it matters: Labels will be regenerated with new models. If only final labels are kept, there is no way to find which edges changed or to rerun an audit. Edge provenance (evidence span, judge) is already in the strawman, but versioning is not.
- Decision it unlocks: The storage design for prompts, model versions, spans, raw outputs and label history.
- Options: A) Store final label and span only (small, not reproducible). B) Store model version, prompt id, raw output and reviewer history per edge (reproducible, more storage and privacy surface). C) B plus a frozen gold set re-run on every change (regression-tested, adds process).
- Recommended default: C in a light form: keep B and re-run the gold set before changing any model or prompt.
- Depends on: Q5.8; domain 4 (provenance model), domain 9 (storage), domain 8 (retaining source text).
- Can research answer it first? no (engineering choice).
- Evidence: none.

### Q5.14: Do we challenge the strawman and label causation at the clause instance, or at a coarser level?
- Why it matters: Overview section 9 puts the edge at Dispute to Clause instance. A court may name an issue ("the efforts obligation") and not a clause, or rely on the contract as a whole. Forcing clause-level labels may invent precision the record does not contain. This challenges the strawman, not a settled decision.
- Decision it unlocks: The target granularity of the label, and so the instructions to labelers.
- Options: A) Clause instance as drafted (precise, often unsupported by the record). B) Clause type or issue, with the instance recovered only where the text quotes it (matches the record, coarser statistics). C) Both: record the dispute's named issue first, with the clause link optional.
- Recommended default: C. It keeps the court's own words and lets the pattern layer mature.
- Depends on: domain 4 (granularity), Q5.1, Q5.6.
- Can research answer it first? partly (read 10 to 20 real judgments to see how specifically courts name clauses). Michael decides how coarse a flag may be.
- Evidence: overview section 9; no external source. The 207-document contractual-events data (https://ceur-ws.org/Vol-3437/paper3LPLR.pdf, 2026-12-01, abstract only) shows sentence-level events, not clause links.
