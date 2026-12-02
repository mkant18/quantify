# 01 Users and the moment of use

Prepared 2026-12-01 for the grill-me interview. All sources accessed 2026-12-01. Most legal-tech sources are vendor marketing or vendor-commissioned analysis; they are labelled as such. Overview section 7 settles: demo first, public data fine for the demo, clause-level anonymised graph, approximation plus CI plus reasoning (not a precise number), graph-based not graph-RAG, graph and product architecture are separate tracks. Nothing below re-asks those.

## Top 3

1. **Q1.1** Who is the first named user the demo is built for (drafting associate, partner, knowledge lawyer / PSL, in-house counsel)?
2. **Q1.2** At which single moment must the demo flag land (first draft, incoming redline, negotiation prep, post-signing audit)?
3. **Q1.10** Is a flag computed for the user's client side (buyer vs supplier, licensor vs licensee), or side-neutral?

## What we already know

- **Competitors split by user.** Harvey launched with large law firms as the primary customer ([guptadeepak.com](https://guptadeepak.com/tools/top-5-ai-legal-contract-tools-2026/), secondary analysis). Spellbook positions itself for in-house teams closing contracts at volume, and Sacra reports in-house is about 60% of its revenue, growing about 3x faster than its law-firm segment (vendor-reported via [Sacra](https://sacra.com/chat/h/13061fb5-344f-41b2-acfd-be21d79f885a/)). LegalOn is organised around in-house, playbook-driven review ([Spellbook comparison page, competitor-authored](https://spellbook.com/briefs/harvey-vs-legalon)). The closest analogue to Quantify's "firm's own history" pitch is DraftWise, which sells to law firms and works inside Word on a firm's past deals ([Sacra](https://sacra.com/c/draftwise/); [DraftWise Big Law page](https://draftwise.com/big-law)).
- **Moment of use in existing tools.** Kira is positioned for due diligence review in M&A ([Litera](https://www.litera.com/products/kira); [Law Society of Ireland](https://www.lawsociety.ie/gazette/top-stories/2021/08-august/tech-provider-litera-to-acquire-ai-specialist-kira/)); Luminance started in M&A diligence and widened to the contract lifecycle ([Contrary Research](https://research.contrary.com/company/luminance)). Playbook tools target redlining third-party paper with pre-approved fallbacks and tiered escalation ([Spellbook](https://spellbook.com/learn/contract-negotiation-playbook); [Ironclad](https://ironcladapp.com/resources/articles/modern-contract-playbook)). A DraftWise-authored piece describes firm precedent used at drafting, negotiation (where partners push, which fallbacks closed deals) and onboarding new lawyers ([Artificial Lawyer, sponsored, 2026-03-18](https://www.artificiallawyer.com/2026/03/18/the-two-sources-of-legal-intelligence-market-data-and-firm-experience/)). Nobody found does post-signing outcome analytics tied to wording; searches returned none (not exhaustively checked).
- **PSLs own precedent.** The PSL role began in English firms in the 1990s, partly to draft and maintain standard-form precedents; knowledge lawyers decide what counts as gold-standard precedent ([Wikipedia](https://en.wikipedia.com/wiki/Professional_support_lawyer); [Harvey blog](https://www.harvey.ai/en-US/blog/legal-knowledge-management), vendor). No adoption survey data found.
- **Trust evidence is thin and adjacent.** In 18 interviews with non-litigation lawyers, 15 said AI errors matter because lawyers carry liability, 7 said output is usable only if sources and reasoning are traceable, and tracing citations sometimes took longer than manual checking ([arXiv 2602.06305, CHI 2026](https://arxiv.org/html/2602.06305v1)). Stanford found legal research tools hallucinated in 17% to 34% of queries, so "AI flag" scepticism is grounded ([Stanford HAI](https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries)). Searches found no study of override rates or alert fatigue in contract review specifically.
- **Alert fatigue analogue (medicine).** A systematic review of computerised order entry found average override rates of 46.2% to 96.2% ([JMIR Med Inform 2020](https://medinform.jmir.org/2020/7/e15653/)); role-tailored alerts were the most successful mitigation in a 2019 review ([cited via the 2026 review of reviews](https://www.metrohealth.org/globalassets/metrohealth-documents/population-health-research-institute/ray-wilson-et-al-2026-alert-fatigue-systematic-review.pdf)). Analogy only; not legal evidence.
- **Incentives.** Lawyers have few short-term incentives to become more efficient under hourly billing (Bloomberg Law summary, [AI Does Little to Reduce Law Firm Billable Hours](https://news.bloomberglaw.com/states-of-play/ai-does-little-to-reduce-law-firm-billable-hours-survey-shows)). ABA Formal Opinion 512 requires independent verification of AI output and extends confidentiality duties to AI use ([Thomson Reuters summary](https://www.thomsonreuters.com/en-us/posts/legal/aba-formal-opinion-512/)).

## Questions

### Q1.1: Who is the first named user the demo is built for?
- Why it matters: a partner wants a one-line verdict, an associate wants the clause to change, a PSL wants to audit and curate the evidence, and in-house counsel wants side-specific risk. Building for "lawyers" produces a screen that suits none. Overview section 5 shows a long, caveated flag that fits an analyst better than a partner.
- Decision it unlocks: persona, default level of detail, whether the demo includes curation or audit views, and who Michael recruits to test it.
- Options: A) Drafting associate (highest volume of use, but least authority to override a precedent). B) Knowledge lawyer / PSL (curates precedent, tolerates probabilistic evidence, owns playbooks; small user count and may not touch live deals). C) Partner (buys and decides, but least time and likely to want a verdict, which the overview rules out). D) In-house counsel (best-served market per competitors; not a "firm history" user, so it changes the whole data story).
- Recommended default: B as the configuring and auditing user, with A as the consumer of flags. PSLs already own precedent selection, and a PSL can judge a CI and a cause link; partners can be shown the output afterwards.
- Depends on: Q1.2; Q2 (demo scope); Q10 (who pays).
- Can research answer it first? partly. Vendor positioning is researchable (done above, vendor-biased); which role at Michael's target firm actually decides is only Michael or the firm.
- Evidence: [Sacra on DraftWise](https://sacra.com/c/draftwise/); [Harvey KM blog](https://www.harvey.ai/en-US/blog/legal-knowledge-management); accessed 2026-12-01.

### Q1.2: At which single moment must the demo flag land?
- Why it matters: the overview's architecture track assumes "the moment of drafting". But the statistics are built on past outcomes, which suit comparing two wordings in negotiation rather than live typing. The moment decides latency, interface and how much explanation fits.
- Decision it unlocks: demo script and interface shape (live Word annotation vs uploaded-document report vs query by clause).
- Options: A) First draft from precedent (competes head-on with DraftWise/Spellbook; flags must be few and instant). B) Review of an incoming counterparty redline (matches playbook tools; flags need fallback wording). C) Pre-negotiation prep (report before a call; tolerant of slow, detailed output). D) Post-signing or pre-renewal audit (no competitor found; lowest time pressure, but least obvious commercial urgency).
- Recommended default: C, delivered as a document-level report. It fits slow, caveated statistical evidence and avoids live-assistant competition. This is a soft challenge to the F workstream's "moment of drafting" framing; worth reopening because it changes whether any Word add-in is built at all.
- Depends on: Q1.1; Q9 (architecture); Q2.
- Can research answer it first? partly. Competitor moment mapping is mostly done above; which moment hurts most at the target firm is only Michael or a lawyer.
- Evidence: [Spellbook playbook guide](https://spellbook.com/learn/contract-negotiation-playbook); [Artificial Lawyer](https://www.artificiallawyer.com/2026/03/18/the-two-sources-of-legal-intelligence-market-data-and-firm-experience/); accessed 2026-12-01.

### Q1.3: What action should a flag help the lawyer take?
- Why it matters: if the flag only warns, it is easy to skip. If it offers a track-record comparison and an alternative wording, it needs the alternatives to exist in the graph with their own statistics. The overview's core promise is comparing two wordings, but a flag without a swap is a warning.
- Decision it unlocks: whether each flag must carry at least one alternative pattern with comparable statistics, and which buttons exist (swap, escalate, dismiss, note).
- Options: A) Warn only (cheap; easy to ignore and cannot justify the graph). B) Warn plus ranked alternative wordings with their own track record (matches the pitch; needs enough data on alternatives, often absent). C) Warn plus negotiation talking points (useful on a call; leans toward language generation, which edges toward the chat-style system the overview rules out).
- Recommended default: B, falling back to A with an explicit "no comparable alternative in data" line when the alternative has too little evidence.
- Depends on: Q4 (clause pattern definition); Q7 (when stats are showable).
- Can research answer it first? partly. Look up how playbook tools present fallbacks (done: pre-approved fallbacks, tiered escalation); what lawyers do with a flag is for Michael or lawyer interviews.
- Evidence: [Ironclad playbook guide](https://ironcladapp.com/resources/articles/modern-contract-playbook); accessed 2026-12-01.

### Q1.4: How many flags may one document show?
- Why it matters: medical alert override rates of 46% to 96% show that high volume trains users to dismiss everything, and Quantify's flags are heavier (stats, CI, caveats) than a playbook red or amber highlight. Too many flags and the one important flag is lost.
- Decision it unlocks: ranking rule and display cap in the demo; how many clause patterns must be covered per sample contract.
- Options: A) Show everything above an evidence floor (complete; risk of fatigue). B) Fixed cap of top N by expected exposure times confidence (focused; hides real but lower-ranked risks). C) User-set sensitivity (flexible; adds a setting, and users rarely tune them).
- Recommended default: B with N around 5 and a visible "N more below threshold" count, so the cap is honest.
- Depends on: Q1.5; Q7 (how confidence and exposure combine).
- Can research answer it first? partly. Medical alert-fatigue literature is available (analogy); no legal override-rate study found, so the cap must be tested with real lawyers.
- Evidence: [JMIR Med Inform 2020](https://medinform.jmir.org/2020/7/e15653/); [2026 review of reviews](https://www.metrohealth.org/globalassets/metrohealth-documents/population-health-research-institute/ray-wilson-et-al-2026-alert-fatigue-systematic-review.pdf); accessed 2026-12-01.

### Q1.5: What should the tool show for a clause it has no evidence on?
- Why it matters: in a graph built from sparse, selection-biased data (overview risks 2 and 3), most clauses will have no signal. A document with no flags will read as "cleared" even though it means "unknown". That is the most damaging misreading of Quantify.
- Decision it unlocks: whether the UI has a per-clause coverage state and what it says; this also decides whether coverage must be computed.
- Options: A) Silence on clauses without signal (clean; reads as clearance). B) Per-clause coverage indicator: "seen in n contracts, 0 disputes recorded" vs "not in graph" (honest; more UI, and "0 disputes" is itself biased by confidential settlements). C) One document-level coverage summary only (light; hides which clauses are blind spots).
- Recommended default: B, with the wording "no recorded disputes in data we have", never "low risk".
- Depends on: Q7; Q3 (coverage of the demo data).
- Can research answer it first? no. It is a product-honesty decision; the demo data coverage will be known after the landscape research.
- Evidence: none; overview section 8, risks 2 and 3.

### Q1.6: What does the lawyer see behind a flag to trust it?
- Why it matters: lawyers carry liability and reported that traceable sources are a condition of use (7 of 18 in one study). But the graph is anonymised, so the evidence can't be a client name or matter number. Overview section 5 promises "click through" to sources.
- Decision it unlocks: the exact provenance payload (and therefore what the anonymised graph must retain: evidence span, forum, year, who made the cause judgment, outcome type).
- Options: A) Counts only (safest on confidentiality; the lawyer cannot check anything). B) Counts plus the anonymised triggering clause text and a one-paragraph dispute summary with who judged the cause (court, lawyer or model) (checkable; more anonymisation risk). C) Public-case citations where the source is public, anonymised summaries otherwise (strong for public data; inconsistent display).
- Recommended default: C for the demo, since the demo uses public data, with B as the target for firm-internal data.
- Depends on: Q8 (anonymisation limits); Q5 (who judges cause); Q4.
- Can research answer it first? partly. CHI interview evidence suggests traceability matters; how much anonymised detail is sufficient only a lawyer can say.
- Evidence: [arXiv 2602.06305](https://arxiv.org/html/2602.06305v1); accessed 2026-12-01.

### Q1.7: Should the lawyer be able to dispute a cause link, and does that change the graph?
- Why it matters: overview risk 5 says the dispute-to-clause link is a judgment. If a PSL sees a flag built on a link they think is wrong and can only dismiss it, the flag stays wrong for everyone and trust decays; if corrections edit the graph, one lawyer's view becomes shared evidence.
- Decision it unlocks: whether the demo has a write path at all, and the data model for corrections (provenance of the correcting judgment).
- Options: A) Dismiss only, with a reason logged and never fed back (simple; known errors persist). B) Correction queued for the knowledge lawyer to review before it changes the graph (right fit with Q1.1 option B; adds review workload). C) Immediate edit by any user (fast; overwrites provenance, unsafe).
- Recommended default: A in the demo, B in the roadmap; log the dismissal reasons because they are free evidence of which flags fail.
- Depends on: Q1.1; Q5 (labelling workflow).
- Can research answer it first? partly. How playbook tools track overrides: Harvey suggests overridden rules signal a playbook revision ([Harvey playbook blog](https://www.harvey.ai/blog/contract-playbook)). Whether Michael wants the demo to show a feedback loop is his decision.
- Evidence: none in this bullet (unsourced here); see the vendor sources cited in the questions above, accessed 2026-12-01.

### Q1.8: How should exposure and probability be displayed to a lawyer?
- Why it matters: this does not reopen "approximation plus CI". It decides the form. The overview walk-through gives frequency with CI and a separate loss range. Multiplying them into one expected-loss number would look precise, which section 4 rules out; showing two ranges may be hard to act on.
- Decision it unlocks: the headline element of each flag and how the interval is drawn.
- Options: A) Two separate lines as in the walk-through: "about 8% (4 to 14%)" and "median loss [x], range [low to high]" (honest; harder to rank). B) A qualitative band (low/medium/high) with the numbers on expansion (easy to scan; hides the uncertainty and invents cut-offs). C) A single expected-exposure range (rankable; the false precision overview section 4 warns about).
- Recommended default: A as the headline, with B used only for ordering flags (Q1.4), never shown as a label.
- Depends on: Q7; Q1.4.
- Can research answer it first? partly. Risk-communication literature on frequency formats and interval displays could be summarised; whether this audience reads it correctly needs user testing.
- Evidence: none gathered (unsourced); overview sections 4 and 5.

### Q1.9: Should the user be able to narrow the reference class behind a flag?
- Why it matters: lawyers will ask "is this relevant to my deal?" The overview notes that deal size, counterparty, forum and jurisdiction are confounders. A fixed pool answers "everything we have"; a filterable one lets a lawyer remove the data they think is irrelevant, but also cut the sample to nothing.
- Decision it unlocks: whether the demo includes interactive filtering (so the stats must be computed on demand) or precomputed flags only.
- Options: A) Fixed pool, with a stated reference class (cheap; unconvincing to a sceptical partner). B) Two or three filters (jurisdiction, size band, party type), with the sample size and CI updating live (convincing; requires the engine to compute on demand and shows how thin data gets). C) Free query over the graph (powerful; this is analytics, not a flag, and a large build).
- Recommended default: B, limited to the same context fields the graph already has as the deal-context node (overview section 9); the CI widening live is itself a persuasive demo.
- Depends on: Q4 (deal context attributes); Q7; Q11 (jurisdiction).
- Can research answer it first? no (a design choice); the data coverage that makes it viable is for research.
- Evidence: none; overview section 8 risk 1 and section 9.

### Q1.10: Is a flag computed for one side of the deal, or side-neutral?
- Why it matters: a "best efforts" dispute usually hurts one party (the obligor) and benefits the other. A flag that says "this wording causes disputes" is useless to the party the wording favours, and the loss recorded is the claimant's, not the client's. The overview treats damages as one number per dispute with no party role.
- Decision it unlocks: whether the graph needs party role and which party bore the loss on the edges, and whether the user is asked "who is your client?" before any flag appears.
- Options: A) Side-neutral frequency of disputes only (simplest; loses what the lawyer needs). B) User selects their client's role; exposure is computed for that role (most useful; requires party-role labelling per dispute, which is costly to label). C) Show both sides' exposure in one view (informative in negotiation; clutters the flag).
- Recommended default: B for the single demo clause type, because the first question a negotiator asks is "is this good or bad for my client?".
- Depends on: Q4 (party role in the graph); Q5 (labelling cost); Q1.2.
- Can research answer it first? no for the decision; partly for whether public data (case law) records which party suffered loss.
- Evidence: none (unsourced); overview section 9, Damages and Dispute nodes carry no party attribute.

### Q1.11: Is a flag internal work product, or something that can be sent to a client or counterparty?
- Why it matters: a flag that says a clause in the firm's own precedent has a track record of disputes is a written statement a client or a court might later see. Partners may reject a tool that creates a record of risk the firm failed to act on. It also constrains export features and retention. Billing structures may affect who wants this tool (hourly-billing incentives noted above).
- Decision it unlocks: export formats, retention and logging defaults, and who gets to see flags.
- Options: A) Internal only, no export, no stored history (lowest risk; limits sharing with a client or a partner). B) Export a note for the lawyer's file, with a standard "evidence, not advice" header (useful; creates a record). C) Client-ready report (strong sales story; makes the numbers a client deliverable and a liability question).
- Recommended default: A for the demo; take B to the firm-liability discussion in domain 10 before building it.
- Depends on: Q10 (liability); Q8 (cross-client use and privilege).
- Can research answer it first? partly. ABA Opinion 512 on competence, verification and confidentiality is available; discoverability of AI-generated risk analysis and firm policy need a lawyer.
- Evidence: [Thomson Reuters on ABA 512](https://www.thomsonreuters.com/en-us/posts/legal/aba-formal-opinion-512/); [Bloomberg Law on billable hours](https://news.bloomberglaw.com/states-of-play/ai-does-little-to-reduce-law-firm-billable-hours-survey-shows); accessed 2026-12-01.

### Q1.12: What test would show that a lawyer trusts and would act on a flag?
- Why it matters: without a stated test the demo will be judged on how it looks. There is no independent published benchmark for contract-review trust, and the often-quoted LawGeex comparison was a vendor test of 5 NDAs with 20 lawyers. If lawyers see only confirming examples, the demo proves nothing about Quantify's specific claim: that history predicts disputes.
- Decision it unlocks: the demo evaluation protocol and which known disputes must be held out of the graph for a backtest.
- Options: A) Qualitative walkthrough with 3 to 5 lawyers (cheap; polite reactions). B) Backtest: hide a known dispute, run the earlier contract, and see whether the flag appears and lawyers say they would have acted (persuasive; requires labelled held-out cases and recruited lawyers). C) Live pilot on a firm's current drafts (strongest; blocked by confidentiality and the demo-first decision).
- Recommended default: B, with lawyers asked to rate the usefulness of flags blind, including a few that are known to be wrong, to measure whether they catch them.
- Depends on: Q1.1; Q2 (demo scope); Q3 (a public set with known dispute outcomes).
- Can research answer it first? partly. Existing contract-AI evaluation methods and benchmarks could be looked up; access to lawyers only Michael can arrange.
- Evidence: [Cambridge Network commentary on benchmark limits, secondary](https://www.cambridgenetwork.co.uk/news/why-your-legal-tech-ai-needs-be-cautious-you-are); accessed 2026-12-01.
