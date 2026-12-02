# Quantify grill-me question bank

Purpose: the full question bank for a later grill-me interview with Michael about Quantify. It holds every question from the 11 domain files (`domains/`) and the red-team file (`red-team.md`), with duplicates collapsed. `ask-first.md` holds the ranked subset to ask first.

Ids are stable and match the domain files (Q1.x to Q11.x) and `red-team.md` (QR.1 to QR.12). A merged question keeps its id and appears as a one-line stub pointing to its canonical question; an `Adds:` line records any option or point the canonical question lacks.

## Duplicate clusters

Only questions that ask the same decision are merged. Related-but-different questions stay separate, for example: Q1.1 (user), Q2.1 (demo audience) and Q10.1 (buyer); Q5.1 (what the edge asserts) and Q5.14 (label granularity) vs Q4.6 and Q5.12 (multi-clause); Q9.12 (graph snapshots) vs Q6.9 (model-output audit); Q1.2 (moment of use) vs Q2.5 (full loop); Q10.4 (who owns the moat) vs Q10.2; Q4.9 and Q11.8 (private outcomes) vs Q7.5; Q4.12 vs QR.11 (pitch wording).

| Canonical | Merged ids | Shared decision |
|---|---|---|
| Q3.1 | Q5.3, Q11.4 | How the demo links each public contract to the public dispute about it (dispute-first, contract-first, hybrid or hand-built seed). |
| Q7.4 | Q3.3, Q4.4, Q5.11, QR.3 | Which contracts form the denominator, and how a contract with no found dispute is established, stored and labelled. |
| Q5.2 | Q6.4, QR.4 | Who proposes and who signs off each triggered-by causation judgment (court record, model, lawyer, panel). |
| Q4.6 | Q5.12 | How a dispute caused by several clauses is represented and how damages are attributed. |
| Q10.1 | QR.8 | Who the first paying buyer is. |
| Q10.2 | Q8.9, Q9.6 | Whether the graph is single-firm only or pooled across firms (or with a shared public layer). |
| Q11.1 | Q2.12, Q3.8 | Which jurisdiction (and practice area) bounds the demo corpus. |
| Q11.3 | Q10.3 | Which practice area and contract type comes first. |
| Q9.1 | Q2.11, Q10.11 | Whether the first demo is a Word add-in, a standalone web page, or an integration layer. |
| Q7.8 | QR.9 | The minimum evidence below which no flag is shown. |
| Q6.1 | Q8.10, QR.12 | Whether and on what terms a model API may read real client text. |
| Q8.4 | Q4.11 | Whether the graph stores verbatim clause text or only patterns, ids and features. |
| Q5.10 | Q6.8 | The accuracy bar extraction and linking must meet before a flag is shown. |
| Q6.9 | Q5.13 | Whether raw model outputs, versions and rationale are stored so labels can be reproduced and redone. |
| Q4.2 | Q5.6 | Which clause-type taxonomy is used. |
| Q2.3 | QR.7 | Whether demo data is real, synthetic or a labelled hybrid. |
| Q7.12 | QR.10 | Whether v1 compares two wordings with a statistic or only describes past disputes. |
| Q7.5 | Q2.10, Q3.5, QR.1 | What counts as damages or cost, where it comes from, and how missing amounts are shown. |
| Q8.7 | QR.5 | The legal and contractual basis for using one client's matters to produce patterns for others. |
| Q8.5 | QR.6 | Who can see provenance behind a flag, given conflicts and walls. |

## Questions by domain

## Domain 1: Users and the moment of use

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
- Evidence: as above; accessed 2026-12-01.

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

## Domain 2: Demo scope and success criteria

### Q2.1: Who is the first demo audience, and what single belief must they hold afterwards?
- Why it matters: An innovation/KM head wants method and risk answers, a managing partner wants a business case, an investor wants market size. One demo cannot serve all; building for all yields a diluted one.
- Decision it unlocks: The audience persona, the one-sentence belief to test, and what gets cut.
- Options: A) Firm innovation/KM head: credible on method, but they gate rather than buy. B) Managing/practice-group partner: closer to budget, less patience for statistics. C) Investors/advisers: easiest to reach, but invites market claims that this domain does not need.
- Recommended default: A, with the belief "this firm's own history could produce flags like this, and the flags are honest about uncertainty", because the overview names a firm as the target and innovation heads run pilots.
- Depends on: domain 1 (users), domain 10 (business model), Q2.2.
- Can research answer it first? partly (who actually runs legal-AI pilots at firms); only Michael knows who he can reach.
- Evidence: https://www.harvey.ai/en-US/blog/how-legal-teams-are-driving-real-results-with-ai (executive alignment before pilots, vendor source; accessed 2026-12-01)

### Q2.2: What is the demo's "success" test: reaction in the room, or a measurable result?
- Why it matters: Without a stated test, the demo grows until it feels finished. Firms themselves use predefined criteria; a demo with none cannot lead to a pilot.
- Decision it unlocks: Pass/fail criteria for the demo, such as "the firm agrees to a pilot on its own data" versus "audience can name what the flag told them".
- Options: A) Next-step commitment (a scoped pilot or data conversation). B) Measured accuracy on a held-out labelled set. C) Qualitative "makes sense" feedback.
- Recommended default: A as the headline, backed by one small version of B, because a commitment is the only outcome that proves the idea mattered.
- Depends on: Q2.1, Q2.7.
- Can research answer it first? partly (how pilots are scored); the chosen threshold is Michael's.
- Evidence: https://www.barbri.com/resources/how-to-evaluate-ai-law-firm-tools (accessed 2026-12-01)

### Q2.3: Should the demo use real public contracts linked to real public disputes, synthetic data, or a labelled hybrid?
- Why it matters: Real linked data is scarce (I found no public contract-to-dispute linkage), so a fully real demo may have too few examples for any interval to mean anything. Fully synthetic data risks the demo proving only that the pipeline can recover what was planted, and a firm that spots invented disputes will discount everything.
- Decision it unlocks: Data plan for the demo and the labelling banner on every screen.
- Options: A) Fully real: honest, but possibly tiny n and weak links. B) Hybrid: real contracts and real disputes where they exist, synthetic only for volume, each item visibly tagged real or synthetic. C) Fully synthetic: controllable, but the most misleading.
- Recommended default: B, with synthetic items excluded from any headline statistic, because it keeps the story honest while allowing the graph to be big enough to show intervals.
- Depends on: domain 3 (data sourcing: how many linkable public disputes exist), domain 5 (labelling effort).
- Can research answer it first? yes (count public contract-dispute pairs: case exhibits on CourtListener/RECAP, SEC litigation, arbitration awards); the landscape session should size this before Michael decides.
- Evidence: https://mcc.law.stanford.edu/ ; https://www.axiomlaw.com/blog/legal-ai-adoption-code-cracked (accessed 2026-12-01)

### Q2.4: How narrow should the demo be: one clause pattern, one clause family, or the whole contract?
- Why it matters: The overview's own risk list (unit of analysis, small samples) says wording patterns are hard to define. A broad demo multiplies the chance that one visible flag is wrong.
- Decision it unlocks: The clause scope for the demo and which domain 4 and 11 choices can be postponed.
- Options: A) One pattern (for example the "best efforts" versus "commercially reasonable efforts" comparison the overview uses): deepest, easiest to defend, but looks like a toy. B) One clause family (efforts, limitation of liability, indemnity): shows the pattern idea and several comparisons. C) A full-contract scan: impressive, but the most exposed to errors.
- Recommended default: B, limited to two or three well-litigated families, because it shows "comparing wordings" (the core promise) without needing a full taxonomy.
- Depends on: Q2.3, domain 4 (granularity of "wording"), domain 11 (practice area and jurisdiction).
- Can research answer it first? partly (which clause families produce enough published litigation); the choice of the story is Michael's.
- Evidence: https://arxiv.org/abs/2103.06268 (CUAD clause types; accessed 2026-12-01)

### Q2.5: Does the demo show a flag on a new draft (the full loop), or only the graph and its statistics?
- Why it matters: The full loop is what the pitch promises, but it needs extraction, matching, statistics and an interface all working. A graph-only demo is cheaper but is the part every analytics tool can show.
- Decision it unlocks: Whether draft-checking is built for the demo and in what form.
- Options: A) Full loop: paste or upload a draft, get flags with provenance. Strongest, highest build cost. B) Graph explorer plus a pre-run flag on a prepared draft: cheaper, but the audience may suspect it was rehearsed. C) Statistics tables and charts only: cheapest, fails to show the pitch.
- Recommended default: A in a plain web page with a pasted clause (not a Word add-in), because the flag at the point of drafting is what separates Quantify from a dashboard, and it can be tested on a clause the audience supplies.
- Depends on: domain 9 (Word add-in versus other), Q2.6.
- Can research answer it first? partly (how comparable tools present clause flags and playbook checks).
- Evidence: https://www.artificiallawyer.com/2026/01/13/what-actually-matters-when-youre-evaluating-legal-ai-in-2026/ (Word/Outlook fit; sponsored; accessed 2026-12-01)

### Q2.6: Can the audience try their own clause live, or is the demo scripted?
- Why it matters: Curated demos are what firms say fail on messy real work. A live-input demo exposes failures in the room, but a scripted one hides them, and a firm that finds out later will trust nothing.
- Decision it unlocks: Whether the demo has an "unseen clause" step and an honest "no flag / not enough data" outcome.
- Options: A) Fully live on any clause: most credible, risk of embarrassing failure. B) Scripted on prepared clauses: safe, and the most "trust me". C) Scripted plus one live "bring a clause" step that may return "insufficient evidence".
- Recommended default: C, because showing the system saying "not enough data" is itself evidence of honesty and limits the downside of a bad live result.
- Depends on: Q2.5, domain 7 (when the system abstains).
- Can research answer it first? partly (what firms report about curated versus real documents).
- Evidence: https://www.artificiallawyer.com/2026/01/13/what-actually-matters-when-youre-evaluating-legal-ai-in-2026/ (accessed 2026-12-01)

### Q2.7: How will the demo's flags be checked for correctness, and by whom?
- Why it matters: Overview risk 5 says the dispute-to-clause link is a judgment and every downstream number depends on it. If nobody independent checks the demo's labels, the demo can only claim to be consistent, not right.
- Decision it unlocks: A labelled evaluation set size and whether a lawyer is involved before the demo.
- Options: A) Michael alone labels a small set (cheap, not independent). B) A practising lawyer spot-checks a sample and the demo reports the agreement rate. C) Compare against labels already published in public data (CUAD clause labels for clause identification only; not dispute causation).
- Recommended default: B for the dispute-to-clause links (the least checkable part) and C for clause identification, because the demo can then state a measured error rate instead of asserting quality.
- Depends on: domain 5 (labelling and review), domain 1 (access to a lawyer reviewer).
- Can research answer it first? partly (inter-annotator agreement benchmarks for contract labelling).
- Evidence: https://arxiv.org/abs/2103.06268 (accessed 2026-12-01)

### Q2.8: What must the demo refuse to show, and how are the limits displayed?
- Why it matters: Invented numbers, cherry-picked flags, and synthetic disputes shown as real are the credibility killers. The overview's caveats (settlement bias, small n, unadjusted confounders) are easy to hide on a polished screen.
- Decision it unlocks: A written "never show" list and mandatory display fields on every flag.
- Options: A) Strict: every flag carries n, interval, source count, a real/synthetic tag, and a caveat line; flags below a minimum n are withheld. B) Moderate: caveats in an expandable panel. C) Caveats only in the spoken script.
- Recommended default: A, because the settled decision on intervals and reasoning is hollow if the demo hides caveats; the interval must also stay wide when data is thin, not be narrowed for the demo.
- Depends on: domain 7 (minimum n and interval method), Q2.3.
- Can research answer it first? partly (how risk-score products show uncertainty; legal-AI evaluation guidance).
- Evidence: https://abovethelaw.com/legal-innovation-center/2024/01/08/beyond-the-hype-mastering-the-art-of-legal-tech-demos-inspired-by-googles-gemini (accessed 2026-12-01, per search summary)

### Q2.9: How are flags chosen for the demo without cherry-picking?
- Why it matters: Showing only the best three flags overstates reliability. A firm will ask "how many did it get wrong?"
- Decision it unlocks: A selection rule for demo examples and a report of misses.
- Options: A) Pre-register: fix the evaluation clauses before running, show all results including misses. B) Show the best, mention the rest exist. C) Random sample shown alongside the curated best.
- Recommended default: A with one slide of failures, because a firm innovation team scoring on predefined criteria will trust a stated miss rate more than a perfect run.
- Depends on: Q2.7, Q2.4.
- Can research answer it first? no (a process choice; the practice itself is standard).
- Evidence: (unsourced)

### Q2.10: What does the demo say about damages when most real disputes have no recorded amount? — merged into Q7.5
- Adds: Illustrative dollars on synthetic cases only, clearly labelled (C); the share of missing damages shown beside each figure.

### Q2.11: Is a Word add-in or other embedded delivery needed in the first demo? — merged into Q9.1
- Adds: A labelled mock-up of the Word pane as a design slide (B). Default differs: A web page for the live demo plus B as a slide.

### Q2.12: Which jurisdiction and practice area should the demo be bounded to? — merged into Q11.1
- Adds: Also bounds the practice area; adds Canadian or UK commercial (B) and multi-jurisdiction (C). Default A unless the target firm is non-US.

### Q2.13: How much does the demo say about the next step on real firm data?
- Why it matters: The demo is public-data, yet the pitch is about "a firm's history". If the demo implies the graph will look like this on the firm's data, a skeptical partner will ask about its own file quality and confidentiality.
- Decision it unlocks: The claim made about the next step (pilot on firm data) and what the demo says about data handling.
- Options: A) Demo shows only public data and explicitly describes the pilot path (anonymized, clause-level only). B) No mention of firm data. C) Offer an on-the-spot trial on a few firm contracts.
- Recommended default: A, because the settled decision on anonymization at build time means the demo can state the intended handling without promising what is unbuilt.
- Depends on: domain 8, domain 10, Q2.2.
- Can research answer it first? partly (how firms negotiate data custody in pilots).
- Evidence: https://www.legaltechnologyhub.com/contents/code-words-flu-season-and-a-privilege-problem-how-seedless-builds-a-fictional-world/ (data custody terms, per search summary; accessed 2026-12-01)

### Q2.14: What is the demo's time and effort budget?
- Why it matters: Public data linkage and labelling (Q2.3, Q2.7) can swallow months. Without a cap the demo scope will expand to fit the time.
- Decision it unlocks: A deadline, a size for the labelled set, and what is cut first.
- Options: A) A few weeks, one clause family, a small hand-checked set. B) Two to three months, multiple families. C) Open-ended.
- Recommended default: A as the first milestone, with the full-loop scope of Q2.5 kept and the data scope shrunk first, because a small honest graph with a working flag beats a large unverified one.
- Depends on: Q2.3, Q2.4, Q2.7.
- Can research answer it first? no (depends on Michael's time and the audience's schedule).
- Evidence: (unsourced)

## Domain 3: Data sourcing and licensing

### Q3.1: Which linking strategy builds the demo's contract-to-dispute pairs: contract-first, dispute-first, or a hand-built seed set?
- Why it matters: Public contract corpora (CUAD, MCC) have no disputes; public dockets have disputes but the contract is rarely attached or identifiable. Pick wrong and the demo graph has either thousands of contracts with no edges or a few edges with no base rate.
- Decision it unlocks: The pipeline's entry point and the first ingestion job.
- Options: A) Dispute-first: find federal cases (RECAP, CAP) where the contract is an exhibit or quoted, then fetch the matching EDGAR contract. Most real edges and the court names the clause; coverage is patchy and the matching is manual. B) Contract-first: take EDGAR EX-10 contracts and search dockets and 10-K legal-proceedings text for the same parties. Gives a denominator; party-name matching is noisy and most disputes are not public. C) Hand-built seed: 30 to 50 well-known disputes (for example Delaware merger-agreement cases) curated by hand, with the contract pulled from EDGAR. Highest label quality and demo punch; not statistically meaningful and curator-dependent.
- Recommended default: C for the first demo, with A as the scale-up path; the demo needs credible edges before it needs a base rate (the base rate is Q3.3).
- Depends on: Q3.3, Q3.6; domain 2 (demo scope) and domain 5 (labelling).
- Can research answer it first? partly: the landscape session may show whether anyone has built EDGAR-to-docket matching; test how often RECAP complaints actually carry the contract as an attachment.
- Evidence: https://wiki.free.law/c/courtlistener/help/data-coverage/federal-cases-and-filings ; https://arxiv.org/html/2504.02864v1 (access 2026-12-01)

### Q3.2: What licence line does the demo respect: research and non-commercial only, or commercial-safe sources only?
- Why it matters: MCC (the largest EDGAR corpus) is CC BY-NC-SA 4.0, and ShareAlike may attach to derivatives. A firm demo that leads to a paid product could be tainted if built on NC data. This challenges the edge of settled decision 2: "public" does not mean "commercially reusable". Raw EDGAR filings carry no stated restriction on the page I read, so fetching them directly avoids the problem.
- Decision it unlocks: Whether MCC and Pile of Law are allowed as inputs or only as benchmarks.
- Options: A) Commercial-safe only: pull raw EDGAR, use CUAD (CC BY), CourtListener (public domain mark), CAP. Clean; more own plumbing. B) Allow NC corpora for the demo, rebuild before any paid use. Faster; risks a quiet carry-over of derived labels or embeddings. C) Ask Stanford for a commercial licence. Possible and low effort; adds a dependency and a delay.
- Recommended default: A, because raw EDGAR is the same contracts as MCC and the plumbing is a one-time cost.
- Depends on: Q3.4; domain 10 (business/liability: is the demo itself commercial?).
- Can research answer it first? partly: read the full MCC licence and the CUAD terms; whether ShareAlike reaches model weights and graph outputs needs a lawyer (unsourced).
- Evidence: https://mcc.law.stanford.edu/ ; https://huggingface.co/datasets/theatticusproject/cuad (access 2026-12-01)

### Q3.3: How do we establish that a contract in the graph had no dispute? — merged into Q7.4
- Adds: Option B (report only conditional statistics, never a rate) and C (restrict to a closed population where disputes are fully observable, e.g. Delaware Chancery).

### Q3.4: Which dispute sources do we mine: federal and state courts, arbitration awards, or company disclosures?
- Why it matters: Each has a different yield and licence. Court records are public but fragmented. italaw restricts automated access and is mostly state-versus-investor, not commercial contracts. ICC awards are published only on an opt-out basis, anonymised, 2019 onward, so the contract is usually unrecoverable.
- Decision it unlocks: Which source gets a connector first.
- Options: A) Court opinions via CourtListener and CAP. Open, bulk, public-domain mark; opinions often quote the clause; the contract is often not attached. B) Arbitration awards (italaw, Jus Mundi). Rich reasoning; terms restrict automation, and the underlying contract is often not public. C) 10-K/8-K legal-proceedings disclosures. Ties a named company to a dispute; thin on clause detail.
- Recommended default: A, because it is the only source that is both bulk-licensed and quotes clause text; use B and C for spot checks only.
- Depends on: Q3.1, Q3.2; domain 11 (jurisdiction/practice area).
- Can research answer it first? yes: measure how often opinions quote the clause; read the full italaw terms; check what Jus Mundi permits.
- Evidence: https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data ; https://www.italaw.com/node/13960 ; https://legalblogs.wolterskluwer.com/arbitration-blog/revised-icc-note-to-parties-and-tribunals-will-publication-of-awards-become-the-new-normal/ (access 2026-12-01)

### Q3.5: What counts as "damages" in the demo, and which source supplies it? — merged into Q7.5
- Adds: Source choice (opinions or awards vs 10-K/8-K disclosures); "unknown" modelled explicitly, never zero.

### Q3.6: Who builds and signs off the gold set of verified contract-clause-dispute links?
- Why it matters: Overview risk 5. Every downstream number depends on whether the dispute really turned on that clause. No public dataset supplies these labels.
- Decision it unlocks: The labelling budget, the reviewer (Michael, a lawyer, a paid annotator) and the accuracy bar for model-made links.
- Options: A) Michael or a lawyer contact labels 50 to 100 links. Cheap and trusted; slow and one person's judgment. B) Pay trained annotators, as CUAD did with law students (70 to 100 hours of training each). Scales; costs money and needs a protocol. C) Take the court's own stated holding as the label, model-extracted, with no human sign-off. Defensible provenance; courts often cite several clauses.
- Recommended default: C, then A spot-checks a sample, because the court is the one authority already on the record.
- Depends on: Q3.1; domain 5 (extraction/labelling) and domain 6 (AI models).
- Can research answer it first? partly: CUAD's annotation protocol; whether any legal dataset has dispute-to-clause labels.
- Evidence: https://publications.cohubicol.com/typology/cuad/ (access 2026-12-01)

### Q3.7: Do we accept redacted or incomplete EDGAR contracts in the graph?
- Why it matters: Filed exhibits may bracket out prices, volumes and sometimes schedules (Item 601(b)(10)). Deal size is in the strawman Deal context node; if redacted, the size-adjusted flag in the walk-through cannot be computed.
- Decision it unlocks: Whether redaction is a field on the Contract node and what happens to contracts below a completeness threshold.
- Options: A) Keep all and flag redaction level. Maximum data; noisy. B) Drop contracts with material redactions. Cleaner; shrinks the sample and may bias toward lower-value deals. C) Keep, but fill deal size from the surrounding 8-K or 10-K text. Better; extra extraction step.
- Recommended default: A, with redaction recorded, because dropping data is irreversible and the field costs one column.
- Depends on: Q3.2; domain 4.
- Can research answer it first? yes: what fraction of EX-10 exhibits are redacted, and in which sectors.
- Evidence: https://www.sec.gov/corpfin/confidential-treatment-applications (access 2026-12-01)

### Q3.8: Is the demo corpus US-only, or does it include Canadian material? — merged into Q11.1
- Adds: Canada via a CanLII arrangement or SEDAR+ (B); US demo then ingest the firm's own Canadian matters, Q3.11 (C). Default A with C as the plan.

### Q3.9: What minimum data package must a real firm supply, and who at the firm can authorise it?
- Why it matters: The business case rests on a firm's history. If the real inputs (matter-linked contracts, dispute files, outcomes) live across the DMS, matter management and billing systems, with no matter-to-document key, ingestion fails.
- Decision it unlocks: The firm-onboarding checklist and what the demo must prove to win access.
- Options: A) DMS export only (iManage or NetDocuments, via API or partner bulk export). Easiest; no outcomes or costs. B) DMS plus matter-management export (matter type, parties, status, outcome). Gives the dispute link; needs IT and records staff. C) B plus billing and time data. Gives dispute cost; most sensitive, hardest to approve.
- Recommended default: B, because outcome and the contract-to-matter link are the product's core and billing can follow.
- Depends on: Q3.10, Q3.11; domain 1 (who at the firm), domain 8 (anonymization/ethics) and domain 10.
- Can research answer it first? partly: iManage and NetDocuments API scopes and export limits (iManage found, NetDocuments not); what law-firm analytics vendors ask for.
- Evidence: https://learn.microsoft.com/en-us/connectors/imanagework/ (access 2026-12-01)

### Q3.10: Do we use a firm's billing data as the cost-of-dispute measure when awards are unknown?
- Why it matters: Damages are the weakest public field (Q3.5). A firm knows its fees per matter. But legal spend measures cost to the client, not the loss the clause caused, and it ties client billing to the graph.
- Decision it unlocks: Whether Damages has a second type, "cost to resolve", alongside "awarded".
- Options: A) Include fees as a labelled cost field. Fills the empty column; mixes two things unless typed. B) Exclude billing and use outcomes only. Cleaner; the exposure number stays mostly missing. C) Use hours or matter duration as a coarse proxy instead of dollars. Less sensitive; less meaningful.
- Recommended default: A with a separate type, so the flag can say "cost to resolve" and "awarded" apart.
- Depends on: Q3.5, Q3.9; domain 7 and domain 8.
- Can research answer it first? no (a design judgment; research can only show what similar tools do).
- Evidence: none.

### Q3.11: What is the path from demo data to a firm's data, and where does the firm's data physically live?
- Why it matters: Settled decisions 3 and 7 say anonymization happens at graph build. Data sourcing decides where client data goes: firm-hosted, our cloud, or pooled, and whether it is ever mixed with public data. Engagement letters may bar use of client documents beyond the matter.
- Decision it unlocks: The ingestion architecture and the contract terms for the pilot.
- Options: A) Firm-hosted deployment. Client data never leaves; heavier to run and support. B) Our hosted, single-tenant copy per firm. Easier to run; needs a client-consent and security review. C) Pooled cross-firm graph. Best statistics; the hardest consent problem.
- Recommended default: A for the first pilot, because it keeps the confidentiality questions inside the firm.
- Depends on: Q3.9; domain 8, domain 9 (product architecture) and domain 10.
- Can research answer it first? partly: confidentiality and consent rules for the firm's jurisdiction (unsourced); vendor patterns for law-firm AI tools.
- Evidence: none (unsourced).

### Q3.12: Do we buy or license a legal dataset, or use only free public data until the firm pilot?
- Why it matters: Paid providers (docket analytics, contract databases) might solve Q3.1 and Q3.5 faster but bring licence limits on reuse, and cost.
- Decision it unlocks: Whether the demo budget includes data spend, and which providers to approach.
- Options: A) Free only. Zero cost; limited coverage. B) One paid source for dockets or outcomes. Better linking; reuse limits on AI and redistribution are common (unsourced). C) PACER direct for a few dozen priority cases ($0.10 per page, $3 cap per document). Cheap and precise; manual.
- Recommended default: A plus C for the curated seed set, because C costs tens of dollars and avoids a vendor licence.
- Depends on: Q3.1, Q3.2; domain 10.
- Can research answer it first? yes: the landscape session should price and list providers, with their AI-use terms.
- Evidence: https://pacer.uscourts.gov/pacer-pricing-how-fees-work (access 2026-12-01)

## Domain 4: Graph model and granularity

### Q4.1: Is the statistical unit a clause type, a lawyer-curated pattern, a data-derived cluster, or exact text?
- Why it matters: Every flag count ("140 contracts, 11 disputes") depends on it. Too coarse hides the gap between "best efforts" and "commercially reasonable efforts"; too fine leaves n=1 everywhere. Overview risk 4 names the problem, not the answer.
- Decision it unlocks: The definition of the node statistics attach to, and the demo flag format.
- Options: A) Lawyer-defined pattern families inside a fixed type taxonomy (explainable, slow, labour-bound). B) Embedding clusters (scales, but drift and hard to explain to a partner). C) Hybrid: type from a taxonomy, pattern defined by a short list of lawyer-readable features (efforts standard, cap basis, carve-outs) extracted by a model (explainable and scalable; needs a feature schema per type).
- Recommended default: C, for 3 to 5 clause types in the demo; features are legible, so a partner can disagree with a pattern rather than a cluster id.
- Depends on: Q4.2; domain 5 (can extraction fill the features reliably?); domain 7 (minimum n per pattern).
- Can research answer it first? partly (how CUAD, LEDGAR and contract-analytics vendors define sub-clause variants; whether anyone publishes pattern-level outcome data).
- Evidence: https://www.atticusprojectai.org/cuad (2026-12-01).

### Q4.2: Which taxonomy is the type layer: CUAD 41, SALI LMSS, LEDGAR labels, or our own?
- Why it matters: The type layer parents every pattern and is the fallback when a pattern is too thin. A licensed taxonomy carries legal and portability consequences.
- Decision it unlocks: The type vocabulary and its licence constraints.
- Options: A) CUAD (CC BY 4.0, free, but M&A-oriented, so gaps for supply and services disputes). B) SALI LMSS (broad, OWL-native, ecosystem value; CC BY-ND spec means no derivatives, and clause-type coverage is unconfirmed). C) Own small taxonomy for the demo, mapped to CUAD ids (fits the chosen dispute types; mapping work later).
- Recommended default: C with a documented CUAD mapping, since CUAD's M&A orientation may not match the demo's dispute types.
- Depends on: Q4.1; domain 2 (which clause types the demo covers); domain 11 (practice area).
- Can research answer it first? yes (check CUAD's category list against candidate demo clause types; check LMSS for clause-level classes and what CC BY-ND means for extending it).
- Evidence: https://www.atticusprojectai.org/cuad ; https://sali.org/Using-the-LMSS (2026-12-01).

### Q4.3: When a pattern definition changes, are historical statistics recomputed, and is the old version kept?
- Why it matters: A split or merge silently changes counts behind a flag someone already relied on. Without versioning a flag cannot be reproduced; with naive recompute the audit trail breaks.
- Decision it unlocks: Whether patterns are immutable-versioned and whether flags cite a taxonomy version.
- Options: A) Immutable pattern versions, `supersedes` edges, stats per version, old versions retained (reproducible; more complexity). B) Overwrite and recompute, changelog only (simple; flags not reproducible). C) Freeze patterns for the demo, design versioning later (cheapest; migration risk).
- Recommended default: C, but store `taxonomy_version` on every instance-to-pattern edge from day one, which makes A possible later at near-zero cost.
- Depends on: Q4.1, Q4.12.
- Can research answer it first? partly (ontology versioning practice; the Dagstuhl paper is about statutes, so related but not the same).
- Evidence: https://drops.dagstuhl.de/storage/08tgdk/tgdk-vol004/tgdk-vol004-issue002/TGDK.4.2.4/TGDK.4.2.4.pdf (2026-12-01).

### Q4.4: Do contracts with no known dispute go into the graph, and how many? — merged into Q7.4
- Adds: A per-contract field recording which sources were searched for disputes, so absence is not read as evidence.

### Q4.5: Is the contract node one document, or an agreement family (master, SOWs, amendments, side letters)?
- Why it matters: Disputes cite the agreement as amended. Without amendments, a clause removed later still gets blamed and counts are wrong.
- Decision it unlocks: Whether there is an Agreement-family node and an `amends` edge, and which version a Clause instance belongs to.
- Options: A) One node per executed document with `amends` edges and effective dates (accurate; more extraction). B) One node per family with consolidated latest text (simple; loses history). C) Demo ignores amendments and says so.
- Recommended default: C, choosing standalone demo contracts; reserve `family_id` and `amends` fields.
- Depends on: Q4.4; domain 5 (can amendments be linked automatically?).
- Can research answer it first? partly (how EDGAR exhibits mark amendments; whether MCC metadata exposes it).
- Evidence: https://mcc.law.stanford.edu/ (2026-12-01).

### Q4.6: Can a dispute be triggered by a combination of clauses, and how is that represented?
- Why it matters: Cap, indemnity and carve-out interplay is a standard drafting and litigation issue. A one-clause edge drops the interaction or inflates the wrong pattern's rate.
- Decision it unlocks: Whether an "Issue" node sits between Dispute and clause instances, and whether stats exist at combination level.
- Options: A) Single edge; interactions captured as clause features (the cap pattern has "carves out indemnity: yes/no") (simple, stats per pattern). B) Issue node with 1..n clause instances and a role per clause (accurate; combination counts become tiny). C) A, plus an Issue node used only for display and provenance.
- Recommended default: A for statistics with a "co-implicated clauses" tag on the edge, because combination-level n will be too small to estimate. Revisit if the demo corpus shows many multi-clause disputes.
- Depends on: Q4.1; domain 5 (labelling multi-clause causes); domain 7.
- Can research answer it first? partly (practitioner sources exist; no empirical study found).
- Evidence: https://docket.acc.com/node/4168 ; https://www.americanbar.org/groups/intellectual_property_law/publications/landslide-extra/limitations-of-liability/ (2026-12-01).

### Q4.7: What time model does the graph carry: signing date only, or signing, filing, resolution and legal-regime dates?
- Why it matters: Disputes lag signing by years, so young contracts look safe. Law changes alter what a wording does. Without dates a flag cannot say "this is a 2010s pattern".
- Decision it unlocks: Required date properties on Contract, Dispute and Resolution, and whether vintage is a covariate or a filter.
- Options: A) Dates as plain properties, vintage computed at query time (cheap). B) Bitemporal (valid time and record time) so label corrections are reproducible (heavy). C) No time in the demo.
- Recommended default: A, plus an `observed_through` date per source so exposure time can be computed.
- Depends on: Q4.4; domain 7 (censoring and survival treatment).
- Can research answer it first? partly (the statistics side is domain 7; data side is which dates public sources give).
- Evidence: none (unsourced).

### Q4.8: Is negotiation history (drafts, redlines, who asked for what) in the graph?
- Why it matters: Wording often reflects bargaining power, which confounds outcomes (risk 1). But redlines are firm-private and absent from public data.
- Decision it unlocks: Whether the schema reserves Draft/Revision nodes now and whether the demo mentions it.
- Options: A) Out of the demo; later firm-private extension. B) Minimal "negotiated: yes/no, concession direction" property. C) Full revision graph (only possible with firm data).
- Recommended default: A. It cannot be shown with public data; put it on the roadmap, not the schema.
- Depends on: domain 3 (will the firm supply drafts?); domain 2.
- Can research answer it first? no (scope call for Michael).
- Evidence: none.

### Q4.9: How are unknown and partial outcomes (confidential settlement, no damages figure) represented?
- Why it matters: Overview risk 2: most disputes settle quietly. If missing damages become null or zero, medians are biased. The sketch's Damages node implies a value exists.
- Decision it unlocks: Whether Resolution carries an outcome enum (judgment, settled-undisclosed, dismissed, withdrawn, unknown) and whether Damages is a typed property (awarded, claimed, estimated, undisclosed) instead of a node.
- Options: A) Damages as properties with status and source; "undisclosed" explicit (simple). B) Damages as a node, several estimates per dispute (supports claimed vs awarded; heavier). C) Coarse bucket only (low, medium, high, undisclosed).
- Recommended default: A with claimed and awarded as separate fields; the demo will have few of either and a node adds nothing.
- Depends on: domain 3; domain 7 (selection bias).
- Can research answer it first? partly (what damage fields public decisions reliably give).
- Evidence: none (unsourced).

### Q4.10: Does the graph record party role (supplier or buyer, licensor or licensee) and which side the clause binds?
- Why it matters: "Best efforts" binds one party. Shown to the other side's lawyer, the same flag means the opposite.
- Decision it unlocks: Whether Clause instance has `obligates_party` / `benefits_party` and whether flags are side-specific.
- Options: A) Roles as properties on the clause instance (extractable; moderate effort). B) Party nodes with role edges (enables counterparty analysis; raises anonymization issues). C) No role in the demo.
- Recommended default: A. Cheap now, and flag wording depends on it.
- Depends on: Q4.1; domain 1 (which side the user acts for); domain 8 (party nodes and anonymization).
- Can research answer it first? no.
- Evidence: none.

### Q4.11: Which nodes survive anonymization: is the clause text stored in the graph, or only ids and features? — merged into Q8.4
- Adds: Defer for the public-data demo but build the separation of a restricted text store from graph ids, hashes and features so it is not a rewrite.

### Q4.12: Property graph, RDF/OWL, or relational tables with a graph view?
- Why it matters: Statistics are mostly counts and joins; traversals are shallow (contract to clause to pattern to dispute). The choice affects tooling, versioning and who can query it.
- Decision it unlocks: The datastore and schema language for the demo.
- Options: A) Property graph (e.g. Neo4j): edges with properties (provenance, confidence) are natural; weaker formal validation. B) RDF/OWL/SHACL: aligns with SALI's OWL form and has strong validation; edge properties need reification, steeper learning. C) Relational (e.g. Postgres) node and edge tables, with a graph visualisation on top: best for counts, intervals and audit.
- Recommended default: C for the demo; the workload is aggregation with provenance, not multi-hop traversal. Keep node and edge tables so a move to A is cheap. This only partly challenges "graph-based" in section 7: the model stays a graph, but need not live in a graph database.
- Depends on: Q4.3, Q4.11; domain 9.
- Can research answer it first? partly (no independent benchmark found; check what comparable legal knowledge-graph products use).
- Evidence: https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/ (vendor); https://drops.dagstuhl.de/storage/08tgdk/tgdk-vol004/tgdk-vol004-issue002/TGDK.4.2.4/TGDK.4.2.4.pdf (2026-12-01).

### Q4.13: What is the minimum node and edge set for the demo?
- Why it matters: The sketch has 7 node types and 7 edge types. Building all of them delays the one thing a firm needs to see: a believable flag with provenance.
- Decision it unlocks: The cut line for the demo schema and the "later" list.
- Options: A) Contract, Clause instance, Clause pattern, Dispute, Outcome (damages as properties), `triggered-by` with provenance; context as Contract properties. B) The full section 9 set. C) A plus Agreement family and party role.
- Recommended default: A. Context, Resolution and Damages collapse into properties; amendments, negotiation history and interactions are reserved, not built.
- Depends on: Q4.1, Q4.4, Q4.5, Q4.9; domain 2.
- Can research answer it first? no (demo scope call for Michael).
- Evidence: none.

## Domain 5: Extraction and labelling

### Q5.1: What does a `triggered-by` edge assert: a court's finding, a party's allegation, or a lawyer's judgment of causation?
- Why it matters: Without a fixed meaning, an edge from a court holding and an edge from a model's guess get counted together, and the flag's "11 of 140" is meaningless. Overview risk 5 is this question.
- Decision it unlocks: The evidence-grade scheme on the edge (overview section 9 already puts "who made the judgment" there) and which grades count in the headline statistic.
- Options: A) Single edge type, grade stored but all grades counted (simple, mixes weak and strong evidence). B) Tiered grades: T1 court/tribunal finding, T2 pleaded or argued by a party, T3 reviewer or model inference. Headline counts T1 only, others shown separately (honest, but T1 is a tiny sample). C) Only T1 ever enters the graph (cleanest, may leave almost no data, and settlements never appear).
- Recommended default: B. It keeps the sparse data and stops weak links driving the headline number.
- Depends on: Q5.4, Q5.8; domain 4 (edge schema), domain 7 (how tiers enter the estimate).
- Can research answer it first? partly (look up how case-law or contract-analytics tools label "cause" and whether any grade systems exist). The rest is Michael's call.
- Evidence: overview sections 8 (item 5) and 9; no external source.

### Q5.2: Who makes and signs off each causation judgment: the court record alone, a model with lawyer confirmation, a lawyer from scratch, or a panel?
- Why it matters: This sets cost, speed and trust. If the firm's lawyers must read every dispute, it does not scale. If a model decides alone, the wrong link poisons the statistics.
- Decision it unlocks: The labelling workflow and the role of the firm's lawyers in the demo and later.
- Options: A) Model proposes, one lawyer confirms or corrects (fast, single-reviewer error, anchoring on the model's answer). B) Two lawyers label independently, third adjudicates on disagreement (CUAD-style rigour, expensive). C) Model-only for T3 links, human review only for T1/T2 and for anything shown in a flag (cheap, but T3 evidence is unaudited).
- Recommended default: A for the demo with B on a 10-20% audit sample (my number, unsourced), so we measure the disagreement rate the literature does not give us.
- Depends on: Q5.1, Q5.7, Q5.8; domain 1 (do the firm's lawyers have time and want this role?), domain 6 (which model).
- Can research answer it first? partly (cost and agreement benchmarks exist for clause finding, not for causation). The staffing choice is Michael's.
- Evidence: https://arxiv.org/pdf/2103.06268 via search summary (three extra verifiers per label); https://arxiv.org/abs/2310.11878 (2026-12-01).

### Q5.3: How do we link a public contract to the public dispute that concerns it? — merged into Q3.1
- Adds: Hybrid option: A for numerators plus a small sampled denominator labelled "sample, not census" (its default is C, starting with A).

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

### Q5.6: Which clause-type taxonomy do we classify into: CUAD's 41, LEDGAR-style provision headings, or our own? — merged into Q4.2
- Adds: CUAD types as the coarse level with own sub-patterns beneath, built as disputes demand (C); LEDGAR-style headings as a candidate.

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

### Q5.11: How do we label "no dispute" so a contract with no found dispute is not counted as a good outcome? — merged into Q7.4
- Adds: A three-state label (dispute / no dispute / unknown) with unknowns excluded from rates, or kept in and the chance a dispute would be visible modelled.

### Q5.12: How are multi-clause causation and partial attribution represented, if at all? — merged into Q4.6
- Adds: Edges with roles (primary, contributing) or numeric weights summing to one; damages kept at dispute level and not split by clause.

### Q5.13: Do we store raw model outputs and rationale so labels can be redone when a model or the taxonomy changes? — merged into Q6.9
- Adds: A frozen gold set re-run on every model or taxonomy change; reviewer history stored per edge.

### Q5.14: Do we challenge the strawman and label causation at the clause instance, or at a coarser level?
- Why it matters: Overview section 9 puts the edge at Dispute to Clause instance. A court may name an issue ("the efforts obligation") and not a clause, or rely on the contract as a whole. Forcing clause-level labels may invent precision the record does not contain. This challenges the strawman, not a settled decision.
- Decision it unlocks: The target granularity of the label, and so the instructions to labelers.
- Options: A) Clause instance as drafted (precise, often unsupported by the record). B) Clause type or issue, with the instance recovered only where the text quotes it (matches the record, coarser statistics). C) Both: record the dispute's named issue first, with the clause link optional.
- Recommended default: C. It keeps the court's own words and lets the pattern layer mature.
- Depends on: domain 4 (granularity), Q5.1, Q5.6.
- Can research answer it first? partly (read 10 to 20 real judgments to see how specifically courts name clauses). Michael decides how coarse a flag may be.
- Evidence: overview section 9; no external source. The 207-document contractual-events data (https://ceur-ws.org/Vol-3437/paper3LPLR.pdf, 2026-12-01, abstract only) shows sentence-level events, not clause links.

## Domain 6: AI model selection

### Q6.1: May a firm's real client contracts be sent to a third-party model API, and if so under what minimum conditions?
- Why it matters: Overview section 7 says anonymization happens at graph build, and public data is fine for the demo. It does not say whether text is anonymized before or after it reaches a model. If extraction runs on raw text, the API is where confidentiality is first exposed, and the build must be API-based or self-hosted from day one.
- Decision it unlocks: the data-handling tier for the production pipeline, and whether a self-hosted path must be built at all.
- Options: A) Never; all client text is processed on infrastructure the firm controls (open-weight models; weakest quality, highest ops cost). B) Only via enterprise terms with ZDR inside a firm-controlled cloud tenancy in a Canadian region (Bedrock/Vertex/Azure); good quality, vendor and region lock. C) Direct vendor API with ZDR and a DPA; simplest and best models, but residency may not be Canadian. D) Anonymize locally first (pattern/NER scrub), then any API; cheaper, but scrub errors leak and may hurt extraction.
- Recommended default: B for any real client data; A and D not built until a firm demands them. The demo uses public data on a direct API (C), so nothing is blocked.
- Depends on: Q6.2; domain 8 (anonymization timing, law-society confidentiality rules), domain 10 (liability if a vendor leaks), domain 1 (the first firm's own IT policy).
- Can research answer it first? partly (vendor terms, regional availability, law-society guidance in the target province); the risk appetite is Michael's and the firm's.
- Evidence: https://platform.claude.com/docs/en/manage-claude/data-residency ; https://www.cba.org/Publications-Resources/Practice-Tools/Ethics-of-Artificial-Intelligence-for-the-Legal-Pr/Guidelines-Relating-to-Use (accessed 2026-12-01)

### Q6.2: Is Canadian (or EU) in-region processing a hard requirement, a selling point or irrelevant?
- Why it matters: Per the sources above, first-party Anthropic offers only US/global inference; OpenAI's in-region inference is US/EU; Canadian in-region Claude is through Bedrock profiles. A hard requirement narrows the vendor set and changes cost; getting it wrong either blocks sales or over-engineers.
- Decision it unlocks: the allowed hosting regions and thus the shortlist of platforms.
- Options: A) Hard requirement: inference and storage in the firm's home jurisdiction (narrower model choice, some lag behind newest versions). B) Preferred, with documented exceptions for US processing under ZDR (flexible; needs clear per-firm disclosure). C) Not required; global routing (cheapest, best capacity, likely a deal-breaker for conservative firms).
- Recommended default: B for the demo and first pilot, with region as configuration rather than code, so A is a switch.
- Depends on: Q6.1; domain 11 (which province/country the first firm sits in), domain 1 (who the first buyer is).
- Can research answer it first? partly (what regions each vendor offers per model today); Michael decides the target jurisdiction.
- Evidence: https://platform.claude.com/docs/en/manage-claude/data-residency ; https://aws.amazon.com/blogs/machine-learning/accelerate-generative-ai-innovation-in-canada-with-amazon-bedrock-cross-region-inference (accessed 2026-12-01)

### Q6.3: Which model class does first-pass clause extraction and segmentation: frontier LLM, small LLM, or fine-tuned encoder?
- Why it matters: Extraction runs over every contract in the history, so it dominates cost. But a missed or misbounded clause silently removes a data point from the denominator of every rate. ContractEval suggests open models often say "no clause" when one exists, which biases rates in a hard-to-see way.
- Decision it unlocks: the extraction architecture and its budget per contract.
- Options: A) Frontier LLM for everything (highest recall and flexibility; costliest, version churn). B) Cheap LLM first pass, frontier LLM on low-confidence or high-stakes clause types (cost-efficient; needs a routing rule and calibration). C) Fine-tuned encoder, CUAD-style (cheap, deterministic, auditable; needs labels and covers only trained clause types, whereas graph "wording patterns" may not map to CUAD's 41 types).
- Recommended default: B, with the clause-type list kept open-ended (not tied to CUAD) and a hand-labelled gold set of about 100 contracts to measure recall before trusting any rate.
- Depends on: Q6.8; domain 4 (clause taxonomy, pattern granularity), domain 5 (who labels the gold set), domain 2 (demo contract count).
- Can research answer it first? partly (current model scores on CUAD/ContractEval tables and pricing); the accuracy bar is Michael's call.
- Evidence: https://arxiv.org/abs/2508.03080 ; https://www.atticusprojectai.org/cuad (accessed 2026-12-01)

### Q6.4: Does a model propose the dispute-to-clause "triggered-by" link, and who confirms it? — merged into Q5.2
- Adds: Model proposes with cited evidence spans; model-only links with confidence propagated into the interval; court-stated links tagged highest trust.

### Q6.5: How is "similar wording" computed to assign clause instances to clause patterns: embeddings, LLM judgment, rules, or a mix?
- Why it matters: Overview risk 4 (unit of analysis). Retrieval embeddings reward topical similarity, but "best efforts" vs "commercially reasonable efforts" differ by two words and matter completely. Wrong similarity either merges patterns that should be separate or splits one into tiny-sample fragments.
- Decision it unlocks: the similarity model and the test used to judge a pattern assignment.
- Options: A) Legal embeddings (voyage-law-2 or similar) plus clustering (fast, cheap; weak on small decisive word differences, vendor lock). B) LLM-assigned normalized pattern labels (precise on key terms; non-deterministic, costly, drifts between versions). C) Hybrid: embeddings find candidate neighbours, LLM or rules decide same pattern, key terms (efforts standard, cap, carve-outs) extracted explicitly (best precision, most code).
- Recommended default: C, because patterns are where statistics attach in the strawman graph, so they need a defensible same/different test, not just a nearest-neighbour score.
- Depends on: Q6.6; domain 4 (what "a wording" means, pattern granularity).
- Can research answer it first? partly (published embedding benchmarks are retrieval-based and do not test near-duplicate discrimination; this needs a small in-house test set).
- Evidence: https://blog.voyageai.com/2024/04/15/domain-specific-embeddings-and-retrieval-legal-edition-voyage-law-2/ ; https://arxiv.org/html/2510.19365v1 (accessed 2026-12-01)

### Q6.6: Do we depend on a proprietary embedding API, or insist on self-hostable open-weight embeddings?
- Why it matters: Vectors are stored and clusters built on them. If a vendor retires or silently updates the model, pattern assignments must be redone and old results cannot be reproduced.
- Decision it unlocks: the embedding model, and whether vectors are treated as a disposable cache or a record.
- Options: A) Vendor API (voyage-law-2, OpenAI, Kanon): best reported quality; ongoing cost, retirement risk, text leaves the firm. B) Open-weight model self-hosted (a legal-BERT or general open embedder): stable, no egress, likely lower legal quality (unsourced). C) Both: open model as system of record, vendor model as challenger scored on our test set.
- Recommended default: C, starting with the vendor model on public demo data, every vector tagged with model name and version.
- Depends on: Q6.1, Q6.5, Q6.9.
- Can research answer it first? yes for the shortlist, licences and MLEB-style comparisons; a local test is still needed.
- Evidence: https://arxiv.org/html/2510.19365v1 (accessed 2026-12-01)

### Q6.7: Build on prompted off-the-shelf models, buy a legal-AI vendor's extraction, or fine-tune our own?
- Why it matters: Harvey and other vendors already do clause extraction. Building duplicates them; buying puts a third party in the data path and gives it the labels. Fine-tuning needs labelled data the project does not yet have.
- Decision it unlocks: whether the model layer is our code, a vendor integration, or a training project.
- Options: A) Prompt general frontier models with our own schema (fastest, full schema control; no moat, prompt-engineering fragility). B) Buy extraction from a legal-AI vendor and import its output (less to build; schema mismatch with our graph, licence and data-use terms). C) Fine-tune an open model on lawyer-confirmed labels (cheaper at scale, private; needs thousands of labels and ML ops).
- Recommended default: A for the demo; revisit C once the Q6.4 label set exists. The differentiator is the graph and its outcomes, not the extractor.
- Depends on: Q6.3, Q6.4; domain 10 (where the moat is), domain 5 (realistic label volume).
- Can research answer it first? partly (the landscape session should list vendors; their API terms and schema openness need checking).
- Evidence: https://www.harvey.ai/blog/contract-intelligence-benchmark ; https://www.vals.ai/industry-reports/vlair (accessed 2026-12-01)

### Q6.8: What accuracy bar must extraction and linking meet, measured on what, before a number is shown to a lawyer? — merged into Q5.10
- Adds: Match a lawyer baseline on a held-out set (A); no threshold, with label error flowing into the interval (C).

### Q6.9: What is the reproducibility and audit contract for every model-made output?
- Why it matters: A flag shows provenance to a lawyer who may rely on it. If a vendor deprecates a model, or a "latest" alias is silently updated, the same contract can yield different labels and a flag can change with no new evidence. Without stored raw outputs a past flag cannot be explained.
- Decision it unlocks: the metadata stored on each label and the policy when models change.
- Options: A) Pin exact dated model IDs; store prompt, version, parameters, raw output and hash per label; re-run only on a deliberate versioned release (strong audit; storage and manual re-run process). B) Pin versions but regenerate everything on any model change (always current; flags move without warning). C) Use latest aliases, log only final labels (cheap; non-reproducible).
- Recommended default: A, with the gold set re-scored on each model change and a written "label set v-N" release note, because the output claims to rest on evidence.
- Depends on: none directly; informs Q6.4, Q6.6, Q6.10; domain 4 (provenance fields on edges), domain 9 (storage and versioning of the graph), domain 10 (what an auditor could demand).
- Can research answer it first? partly (vendors' deprecation windows and snapshot policies; the policy itself is a design choice).
- Evidence: not gathered; deprecation policies unchecked (unsourced).

### Q6.10: One model family for everything, or a different family for checking?
- Why it matters: A model that both proposes and validates a label tends to confirm its own mistakes. A different family as checker reduces that, but adds cost and a second vendor in the data path (Q6.1).
- Decision it unlocks: the number of model families and vendors in the pipeline.
- Options: A) Single vendor and family (simplest contract; correlated errors). B) Two families, the second verifies disagreements (decorrelated errors; double vendor review and bills). C) One model plus human sampling only (cheap; humans catch only what they sample).
- Recommended default: C for the demo; add B for the linking step only if Q6.4 shows disagreement matters.
- Depends on: Q6.1, Q6.4; domain 5 (human review capacity).
- Can research answer it first? partly (published evidence on LLM-as-judge self-preference in legal tasks).
- Evidence: none gathered (unsourced).

### Q6.11: What monthly model budget and per-contract cost ceiling should the design target?
- Why it matters: Frontier-model cost on long contracts across thousands of documents, plus re-runs per Q6.9, can dominate the project. An unstated ceiling means an architecture gets built, then thrown away.
- Decision it unlocks: whether to use batch processing, prompt caching and cheap-first routing, and the demo corpus size.
- Options: A) Tight ceiling (tens of dollars for the demo): small models, small corpus. B) Moderate (hundreds to low thousands): frontier models on a few hundred contracts. C) No fixed ceiling until the demo works.
- Recommended default: B with a hard stop; research supplies unit prices and batch discounts before the interview.
- Depends on: Q6.3; domain 2 (demo corpus size), domain 10 (funding).
- Can research answer it first? yes for unit prices and batch discounts; the ceiling is Michael's.
- Evidence: not gathered; see https://platform.claude.com/docs/en/about-claude/pricing (unsourced here).

### Q6.12: Must the demo's model stack match the stack a real firm would later get?
- Why it matters: If the demo uses direct APIs on public contracts but production needs a Canadian cloud tenancy (Q6.2), "it worked in the demo" does not carry over, and numbers shown to a first firm may change when models switch.
- Decision it unlocks: whether the demo pins the production-grade model path early or uses the fastest path and plans a migration.
- Options: A) Fastest direct API, migrate later (fastest; risk of quality drift and rework). B) Build through the target platform (for example Bedrock in Canada) from the start (no migration surprise; slower setup, a cloud account to create). C) Run both once and compare (extra work, but yields evidence for Q6.2 and Q6.6).
- Recommended default: A for building, plus one comparison run on the production-path model before the first firm meeting.
- Depends on: Q6.2, Q6.9; domain 2 (what the demo must prove).
- Can research answer it first? partly (which models exist on the target platform in the target region).
- Evidence: https://aws.amazon.com/blogs/machine-learning/accelerate-generative-ai-innovation-in-canada-with-amazon-bedrock-cross-region-inference (accessed 2026-12-01)

### Q6.13: Is multilingual or civil-law (for example French, Quebec) support a model-selection criterion now, or deferred?
- Why it matters: Many models are strongest on English, US-style contracts (unsourced general claim; voyage-law-2 does report gains on German and Chinese sets). If the target is Canadian, bilingual contracts and civil-law concepts change which models qualify.
- Decision it unlocks: whether non-English capability is a selection criterion in the first model shortlist.
- Options: A) English common law only for now (simple; limits market). B) English plus French required (wider fit; harder evaluation). C) Language-agnostic by design (flexible; unverifiable without per-language test sets).
- Recommended default: A, with language stored as an attribute on every document, since the jurisdiction is not yet decided.
- Depends on: domain 11 (jurisdiction and practice area), domain 3 (which public data exists in which language).
- Can research answer it first? partly.
- Evidence: https://blog.voyageai.com/2024/04/15/domain-specific-embeddings-and-retrieval-legal-edition-voyage-law-2/ (accessed 2026-12-01)

### Q6.14: Is the model choice disclosed to the firm, and may the firm veto or swap the provider?
- Why it matters: A firm's risk team may approve one vendor and refuse another, and professional-conduct guidance puts the burden on the lawyer. If the model is hard-wired, a veto kills the sale.
- Decision it unlocks: whether the product has a provider setting and a published list of subprocessors.
- Options: A) Fixed vendor, disclosed (simple; sale depends on that vendor's acceptance). B) Pluggable provider behind one interface, the firm picks from an approved list (more sales paths; extra testing, results differ per provider). C) Bring-your-own-endpoint in the firm's own cloud (strongest confidentiality; most support work).
- Recommended default: B in the interface design only, supporting one provider in practice until a firm asks for another.
- Depends on: Q6.1, Q6.9; domain 9 (architecture seams), domain 10 (liability, subprocessor contracts).
- Can research answer it first? no (a business decision informed by how firms buy legal software).
- Evidence: https://www.cba.org/Publications-Resources/Practice-Tools/Ethics-of-Artificial-Intelligence-for-the-Legal-Pr/Guidelines-Relating-to-Use (accessed 2026-12-01)

## Domain 7: Statistics and showing uncertainty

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

## Domain 8: Anonymization, confidentiality and ethics

### Q8.1: What testable standard must the graph meet to be called "anonymized" (the defensibility bar)?
- Why it matters: "Anonymized" with no test means anyone can say it is fine and nobody can show it. The clause-level graph is full of quasi-identifiers (deal size, dates, industry, rare clause text, forum), and the legal tests differ (ABA "no reasonable likelihood"; OPC "serious possibility"; Quebec "irreversible"; GDPR singling out, linkability, inference).
- Decision it unlocks: The acceptance test for every graph-build step, and the wording used in the demo and sales conversations.
- Options: A) Adopt a qualitative "no reasonable likelihood a recipient could identify the client or the matter" test, checked by a red-team attempt. Trade-off: closest to the lawyer-facing rule, but subjective. B) Add formal thresholds (minimum group size k per attribute combination, small-cell suppression). Trade-off: auditable, but k-anonymity is weak for high-dimensional data and gives false comfort. C) Differential privacy on released statistics. Trade-off: strongest guarantee for counts and intervals, but costly in accuracy when disputes are rare, which is already the core statistical problem.
- Recommended default: A as the governing test, backed by B-style minimum cell sizes and a documented red-team attempt, because the audience is a lawyer judging a "matter" not a data subject, and C would erode already-thin signal.
- Depends on: Q8.3, Q8.6; domain 7 (statistics/uncertainty) on how much small-cell suppression the estimates can tolerate.
- Can research answer it first? partly (the legal tests are research; which one Michael designs to is his call).
- Evidence: https://www.mass.gov/supreme-judicial-court-rules/rules-of-professional-conduct-rule-16-confidentiality-of-information; https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2026/pipeda-2026-001/; https://arxiv.org/pdf/2007.00765 (all accessed 2026-12-01).

### Q8.2: Is the raw-ingestion step (reading real client contracts and files to build the graph) itself permitted, before anything is anonymized?
- Why it matters: Overview section 7 settles that anonymization happens at build time. That makes the build step the point where confidential information is read by extraction models, staff and possibly vendors. Opinion 512 and state opinions focus on exactly that kind of processing. This reopens a settled point in part: not the timing, but the assumption that anonymizing at build time makes the pipeline safe.
- Decision it unlocks: Where the build runs (inside the firm's perimeter or a vendor), which models may see raw text, and whether client consent is needed to ingest.
- Options: A) Build inside the firm's own environment, with models and vendors under zero-retention, no-training terms. Trade-off: slower, more setup for a demo. B) Firm uploads to a Quantify-hosted pipeline under a data processing agreement. Trade-off: faster, but the firm must stand behind a vendor under 1.6 and 477R. C) Require client consent per matter before ingestion. Trade-off: cleanest ethically, likely impractical for historic files.
- Recommended default: A for any firm data; B only after the firm's ethics partner signs off; C only for matters the firm flags as sensitive. A keeps the confidentiality question inside the firm's existing duty.
- Depends on: Q8.7, Q8.10; domain 6 (AI models), domain 9 (architecture).
- Can research answer it first? partly (what the rules say about vendor processing); the firm's ethics partner decides.
- Evidence: https://www.ncbar.gov/for-lawyers/ethics/adopted-opinions/2024-formal-ethics-opinion-1/; https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/ (accessed 2026-12-01).

### Q8.3: Which deal and dispute attributes get generalized, banded or dropped, and by how much?
- Why it matters: The strawman Deal context node (size band, industry, jurisdiction, governing law, party type) plus dates and rare clauses can single out a matter. Too coarse and the flag's adjustment for deal size is worthless; too fine and a client is recognizable to anyone who knows the deal.
- Decision it unlocks: The attribute schema and band widths, plus which attributes are used only for computing statistics and never displayed.
- Options: A) Fixed coarse bands (for example size in 3 to 5 bands, year not date, industry at sector level). Trade-off: simple, loses precision. B) Adaptive generalization that widens bands until each cell has at least k contracts. Trade-off: better utility, bands shift as data changes and complicate provenance. C) Keep fine values internally, expose only model outputs. Trade-off: best statistics, but the stored graph is then the confidential asset and not anonymized at all.
- Recommended default: A for what is stored, with B as a later refinement. This follows the section 7 decision that the graph itself is anonymized.
- Depends on: Q8.1, Q8.6; domain 4 (graph model), domain 7.
- Can research answer it first? partly (guidance on quasi-identifiers and generalization); the band choices need data and a risk posture from Michael.
- Evidence: https://arxiv.org/pdf/2007.01688; https://www.pierceatwood.com/alerts/data-de-identification-spectrum (accessed 2026-12-01).

### Q8.4: Does the graph store verbatim clause text, or only normalized patterns?
- Why it matters: The strawman stores "the actual text of one clause in one contract" as a Clause instance. Verbatim text of an unusual clause can identify a deal, a party, or the drafting lawyer, and may contain names, amounts, defined terms and bespoke carve-outs.
- Decision it unlocks: Whether Clause instance nodes hold text at all, and what scrubbing (named entity removal, defined-term replacement) runs before storage.
- Options: A) Store verbatim text, scrubbed of entities. Trade-off: best similarity matching and human review, but rare clauses stay recognizable. B) Store normalized pattern plus an embedding, no text. Trade-off: harder to audit a label and harder for a lawyer to trust, but safer. C) Store text only for clauses that appear in at least k contracts, otherwise pattern only. Trade-off: rare clauses (often the risky ones) lose their evidence.
- Recommended default: C, because it protects the rare, recognizable clauses while keeping text where it is already common practice.
- Depends on: Q8.1, Q8.3; domain 4 (granularity), domain 5 (extraction), domain 6 (embeddings can leak text).
- Can research answer it first? partly (whether embeddings can be inverted to text is a technical literature search; unsourced here).
- Evidence: none found.

### Q8.5: Who inside the firm can see provenance ("click through to the 11 disputes"), given conflicts and walls?
- Why it matters: The flag design shows sources. A lawyer acting against Client A could see, through a provenance trail, patterns drawn from A's disputes. That touches Rule 1.9(c) (former client) and 1.8(b) (current client) in the US, SRA information barriers in the UK, and conflicts rules in Canada. The overview lists cross-client use as risk 6 but does not say how provenance is gated.
- Decision it unlocks: The access model for provenance and whether the system respects the firm's existing ethical walls.
- Options: A) Provenance shows only anonymized attributes and counts, never client-identifying detail, to every user. Trade-off: weaker "trust but verify". B) Full provenance, filtered by the firm's conflicts and wall data for each user. Trade-off: needs integration with the firm's conflicts system, high build cost. C) Full provenance only to a custodian (ethics partner or knowledge lawyer), summary to everyone else. Trade-off: slow, but defensible.
- Recommended default: A for the demo, with C available as an exception route, since B depends on firm systems we will not have yet.
- Depends on: Q8.1, Q8.12; domain 1 (users), domain 9.
- Can research answer it first? partly (how law firms implement walls and conflicts checks); the posture is Michael's.
- Evidence: https://www.sra.org.uk/solicitors/guidance/ethics-guidance/confidentiality-client-information/; https://www.abajournal.com/magazine/article/ethics_opinion_makes_confidentiality_exception_for_generally_known_info (accessed 2026-12-01).

### Q8.6: How do we test for linkage to public dockets, filings and press before calling a graph anonymized?
- Why it matters: Litigated disputes leave public traces (court dockets, reasons for judgment, SEC and SEDAR filings, news). A dispute date, forum, claim amount band and industry may match one public record, which reveals the client and the underlying contract. Importantly, "publicly available" is not the same as the "generally known" exception in 1.9(c).
- Decision it unlocks: Whether a linkage red-team is a required release gate, and which attributes of litigated disputes (as opposed to settled ones) are stripped.
- Options: A) Manual red-team: try to match graph records to public sources before release. Trade-off: realistic, but depends on effort and skill. B) Automated uniqueness scoring across attribute combinations. Trade-off: scalable, but does not see outside data. C) Exclude or heavily coarsen public-record disputes. Trade-off: safest, but those are the disputes with the best data.
- Recommended default: A plus C for dates and amounts of public litigation; the demo built on public data does not have this risk because it is already public, so the gate matters for firm data only.
- Depends on: Q8.1, Q8.3; domain 3 (data sourcing).
- Can research answer it first? partly (published re-identification studies on court records; none on contract disputes were found).
- Evidence: https://arxiv.org/pdf/2007.01688; https://www.hks.harvard.edu/publications/saying-its-anonymous-doesnt-make-it-so-re-identifications-anonymized-law-school-data (accessed 2026-12-01).

### Q8.7: Who owns and may use derived patterns, and what do engagement letters and client OCGs say?
- Why it matters: Anonymization is a rule-of-ethics question, but reuse is also a contract question. OCGs increasingly forbid putting client data into systems that train models, and clients can demand deletion or clawback. A pattern derived from a client's dispute may breach those terms even if no one can identify the client.
- Decision it unlocks: The consent model (opt-in, opt-out, none), what the firm tells clients, and which matters are eligible to enter the graph.
- Options: A) Opt-in per client, new engagement letter language going forward, historic files excluded unless the client agrees. Trade-off: small data at first, strongest position. B) Review existing letters and OCGs, include matters where terms permit and exclude those that forbid. Trade-off: gets history, but a manual review per client. C) Treat anonymized patterns as the firm's own work product and proceed without client consent. Trade-off: most data, but exposes the firm to client and regulator objection; needs an ethics opinion first.
- Recommended default: B for the first firm, with A language added to future engagement letters, and C only if the firm's ethics counsel supports it in writing.
- Depends on: Q8.2, Q8.9, Q8.13; domain 10 (business and liability).
- Can research answer it first? partly (what typical OCG and engagement clauses say); the risk posture is Michael's and the firm's.
- Evidence: https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-december/how-protect-law-firm-data-era-gen-ai/ (accessed 2026-12-01, secondary).

### Q8.8: Does the graph create privilege and discoverability problems of its own?
- Why it matters: Labels such as "clause X caused dispute Y, losses Z" come from lawyers' assessments of privileged files. The graph could also become a record that a firm knew a wording was risky. If it is hosted outside the firm, privilege over the inputs may be argued. These are separate from anonymization and nothing in sections 7 or 8 covers them.
- Decision it unlocks: Whether the graph and its flags are treated as privileged work product, where they are stored, and whether the output text of flags avoids statements that become admissions.
- Options: A) Treat the graph as firm internal work product, firm-controlled storage, labelled as such. Trade-off: protection depends on the court agreeing. B) Keep only de-privileged, anonymized aggregates and discard labelling notes. Trade-off: weakens provenance and label audit (risk 5). C) Take advice per jurisdiction and design accordingly. Trade-off: slow, but correct.
- Recommended default: C before any firm data, with A as the working assumption. Privilege rules differ by jurisdiction and this needs a lawyer.
- Depends on: Q8.2, Q8.12; domain 9 (where data lives), domain 11 (jurisdiction).
- Can research answer it first? partly (privilege treatment of AI-processed and vendor-hosted material is partly published: https://resourcehub.bakermckenzie.com/en/resources/global-attorney-client-privilege-guide/north-america/canada/topics/07---artificial-intelligence); a qualified opinion is needed either way.
- Evidence: that Baker McKenzie guide (accessed 2026-12-01, only seen as a search result, not read).

### Q8.9: Is the first product single-firm only, or does it pool across firms? — merged into Q10.2
- Adds: Aggregate-statistics sharing under contract (B). Default differs: A for the demo and first firm, with no pooling designed in until the first firm's ethics review has passed.

### Q8.10: What conditions must the AI models and vendors meet when they touch raw client text? — merged into Q6.1
- Adds: Vendor conditions vetted per firm (zero-retention, no-training, data residency); public APIs allowed for the public-data demo only.

### Q8.11: Which privacy statutes do we design for, given contracts contain personal information?
- Why it matters: Contracts and pleadings name signatories, individuals, directors and witnesses. Anonymization of personal information is itself a processing step under GDPR and under Quebec's regime. Quebec requires a purpose statement, risk analysis, review and a register; PIPEDA uses the "serious possibility" test. Choosing the wrong baseline means rework.
- Decision it unlocks: The strictest-common baseline for the pipeline, and whether we need a records-of-anonymization register from day one.
- Options: A) Design to the strictest (Quebec and GDPR style) from the start, including a register and periodic review. Trade-off: more engineering up front, easiest to expand across jurisdictions. B) Design to PIPEDA and the ABA standards and add stricter rules per market. Trade-off: faster, risks retrofit. C) Remove all natural-person data at ingestion and treat the rest as non-personal. Trade-off: simplest, but company-related data about identifiable small-business owners can still be personal.
- Recommended default: C plus a lightweight register (A), since stripping natural-person data first is cheap and the register is a small addition.
- Depends on: Q8.1; domain 11 (jurisdiction and practice area).
- Can research answer it first? yes (statute and regulator guidance are public).
- Evidence: https://www.fasken.com/en/knowledge/2024/05/data-anonymization-under-law-25; https://ec.europa.eu/justice/article-29/documentation/opinion-recommendation/files/2014/wp216_en.pdf (accessed 2026-12-01).

### Q8.12: Who signs off before real firm data is used, and what is the evidence package?
- Why it matters: The firm's general counsel and ethics partner will ask: what did you do with our clients' information, who saw it, can a client be identified, can you delete it, who is liable. Without a defined package, the first firm conversation becomes the design review.
- Decision it unlocks: Whether the demo uses only public data until a package exists, and what the package contains (data map, anonymization test results, red-team results, vendor terms, deletion process, an ethics opinion).
- Options: A) Public data only until the package exists; independent legal-ethics opinion before firm data. Trade-off: delays real-firm credibility. B) Run a firm pilot under a limited-scope agreement with the ethics partner's sign-off and no client-identifying data leaving the firm. Trade-off: credibility earlier, but depends on partner support. C) Use synthetic data modelled on the firm's data. Trade-off: avoids the confidentiality problem, undersells the evidence.
- Recommended default: A with C as bridge. This is consistent with section 7 (public data is fine for the demo; confidentiality can be worked out), and it gives that work a defined gate.
- Depends on: Q8.1, Q8.2, Q8.6, Q8.7, Q8.8; domain 2 (demo scope), domain 10.
- Can research answer it first? no (a qualified ethics adviser and the target firm's own policies decide; research can list typical package contents).
- Evidence: none found.

### Q8.13: What happens when a client withdraws, a matter is sealed, or a dataset is later found re-identifiable?
- Why it matters: Anonymized statistics cannot be cleanly un-mixed, and OCGs and some clients demand deletion. Quebec requires re-review of anonymized data; the OPC puts the burden on the organization. A sealed or later-confidential matter can also become a problem after it is in the graph.
- Decision it unlocks: Whether the graph must support rebuild-by-source (re-run excluding a matter), source-level lineage even if hidden from users, and a data retention rule.
- Options: A) Keep a private source map in the firm's environment so any matter can be removed and statistics recomputed. Trade-off: the source map is itself confidential and must be protected. B) No linkage back; accept that removal is impossible and exclude only at ingestion. Trade-off: simplest, weakest answer to a client demand. C) Time-limit retention, with periodic rebuilds. Trade-off: forces hygiene, cost per rebuild.
- Recommended default: A with C for retention, since the firm can say yes to a deletion request.
- Depends on: Q8.7, Q8.1; domain 4 (graph model needs lineage), domain 9.
- Can research answer it first? partly (Quebec and OPC expectations are public); the engineering trade-off is ours.
- Evidence: https://www.fasken.com/en/knowledge/2024/05/data-anonymization-under-law-25; https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2026/pipeda-2026-001/ (accessed 2026-12-01).

## Domain 9: Product architecture

### Q9.1: What is the demo's primary delivery surface: a Word add-in, a standalone web dashboard, or both?
- Why it matters: The pitch is "a flag reaches the lawyer while drafting". A dashboard alone does not show that. A Word add-in alone costs real build time and has little room for the provenance and statistics that make the product credible.
- Decision it unlocks: What gets built first, which skills are needed, and what the demo script looks like.
- Options: A) Word add-in task pane only (most convincing, slower; Office.js plumbing, sideloading, auth). B) Web dashboard where a user pastes or uploads a draft (fast, but loses the "in the flow of drafting" story). C) Thin add-in that sends clauses to a web dashboard for the full provenance view (best story; two surfaces to build).
- Recommended default: C, with the add-in only showing flagged clauses and a "see evidence" link, because competitors all ship Word plus web and the evidence view needs more room than a task pane.
- Depends on: Q9.2; domain 2 (demo scope) and domain 1 (who the first users are).
- Can research answer it first? partly (what competitor demos show; Office.js sideload effort). Whether a pasted-draft demo would persuade Law Firm X is Michael's call.
- Evidence: https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (accessed 2026-12-01); https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01).

### Q9.2: When does a flag appear: live as they type, on demand, or on save/redline compare?
- Why it matters: Live flagging needs low latency, debouncing and a quiet UX, or lawyers switch it off. On-demand is easy but passive. Compare-time suits negotiation (counterparty paper arrives).
- Decision it unlocks: The trigger model, latency budget, and whether clause detection must run in real time.
- Options: A) Live on paragraph change (best "moment of drafting"; WordApi 1.6 events, debounce, cost per call). B) On demand, "Check this document" button (simple, predictable). C) On open/save or on comparing an incoming redline (fits negotiation, defers real-time).
- Recommended default: B for the demo, with C as the first extension, because flags rest on precomputed graph statistics and an on-demand check shows the whole document at once without a latency risk.
- Depends on: Q9.1; domain 5 (clause detection speed) and domain 6 (models).
- Can research answer it first? partly (Office.js event reliability and limits; how Spellbook, Luminance and LegalOn trigger). Lawyers' tolerance for interruptions is a user question (domain 1).
- Evidence: https://learn.microsoft.com/en-us/javascript/api/word/word.paragraph (accessed 2026-12-01).

### Q9.3: Do we support editors other than Word, and when?
- Why it matters: Building for several editors early spreads a small team thin. Skipping them may exclude firms or in-house teams on Google Docs or contract lifecycle tools (CLMs) like Ironclad.
- Decision it unlocks: Whether the core is an editor-neutral "check these clauses" API from day one.
- Options: A) Word only (focus; misses in-house and CLM buyers). B) Editor-neutral API, Word first, CLM connectors later (some upfront discipline). C) Word, Google Docs and a CLM together (breadth; Google Docs appears to lack a change event, so parity is uncertain).
- Recommended default: B, because it costs one clean API boundary now and builds no second integration.
- Depends on: Q9.8; domain 1 (outside counsel or in-house users?).
- Can research answer it first? yes (Google Docs add-on capabilities, Ironclad and other CLM extension APIs; Ironclad was not checked and is unsourced here).
- Evidence: https://developers.google.com/workspace/add-ons/concepts/editor-triggers (accessed 2026-12-01).

### Q9.4: Who hosts the graph and the AI calls: Quantify SaaS, the firm's own tenant, or a hybrid?
- Why it matters: The graph holds clause-level patterns and outcomes derived from client matters. Even anonymized, a firm's security team will ask where it lives and who can read it. Competitors answer with region-pinned cloud, zero-retention LLM terms and SOC 2.
- Decision it unlocks: Deployment topology, what security paperwork is needed, and cost to run the demo.
- Options: A) Quantify-hosted multi-tenant SaaS, region-pinned (cheapest; hardest sell to cautious firms). B) Single-tenant deployment in the firm's own cloud account (strong story; heavy ops per firm). C) Hybrid: graph and extraction inside the firm's tenant, only anonymized clause text sent to hosted model endpoints.
- Recommended default: A for the demo on public data (no client data exists), designed so C is reachable; revisit once Law Firm X's security questions are known.
- Depends on: Q9.6; domain 8 (anonymization), domain 10 (liability), domain 6 (can models run in the firm's Azure OpenAI?).
- Can research answer it first? partly (what competitors offer; Azure OpenAI regional terms). Which risk Michael will carry is his decision.
- Evidence: https://spellbook.com/security; https://www.litera.com/node/423; https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (all accessed 2026-12-01).

### Q9.5: What stores the graph: a native graph database (Neo4j, Memgraph) or Postgres with a graph layer (Apache AGE or plain relational tables)?
- Why it matters: This shapes cost, the hosting options in Q9.4, and iteration speed. The overview 9 graph is small and fixed-shape, and most of the work is aggregation per clause pattern, which is relational-friendly. This does not re-open graph-based vs graph-RAG; it is only the storage choice.
- Decision it unlocks: Database, query language and operational burden.
- Options: A) Neo4j (mature Cypher, managed AuraDB; licensing and an extra system to run). B) Postgres plus Apache AGE (one system, openCypher, managed on Azure; smaller ecosystem). C) Plain Postgres tables and recursive queries, no graph engine (simplest; harder multi-hop exploration later).
- Recommended default: B or C for the demo, because the demo graph is small, statistics are the hard part (domain 7), and one Postgres instance is what a firm's Azure team will already accept. This challenges over-engineering, not the graph design.
- Depends on: Q9.4; domain 4 (graph model: how deep the traversals go).
- Can research answer it first? yes (benchmarks at our scale, AGE maturity and limits, Neo4j licensing, Memgraph managed options).
- Evidence: https://techcommunity.microsoft.com/blog/adforpostgresql/postgresql-as-your-graph-database-in-the-ai-era/4516323; https://www.capitalone.com/software/blog/graph-database-evaluation/ (accessed 2026-12-01).

### Q9.6: Is the graph strictly per-firm, or is there ever a shared cross-firm graph? — merged into Q10.2
- Adds: Per-firm graphs plus a shared public-data base (B, its default) and opt-in pooled statistics as a later decision.

### Q9.7: How do firm documents get into the graph: bulk DMS export, DMS API/MCP connectors, or file drops?
- Why it matters: The graph needs historical contracts and dispute files, not only the current document. iManage and NetDocuments steer AI vendors toward user-permissioned MCP access, which suits live retrieval but is awkward for one-off historical ingestion, and ethical walls differ per matter.
- Decision it unlocks: Ingestion pipeline design and what we ask Law Firm X for.
- Options: A) One-time curated export by the firm's IT or knowledge-management team, processed in their environment (simplest; manual). B) Official DMS connector (iManage MCP/API, NetDocuments ndConnect) with service-account access (scalable; needs partner status and ethical-wall handling). C) Demo only: public corpus, no DMS integration.
- Recommended default: C for the demo, A for the first firm pilot, B only after a firm commits, because partner programmes are a commercial step, not a build step.
- Depends on: Q9.4; domain 3 (data sourcing), domain 5 (extraction).
- Can research answer it first? yes (iManage and NetDocuments API terms, partner requirements, whether service-account bulk access is permitted).
- Evidence: https://imanage.com/imanage-products/the-imanage-platform/ai/model-context-protocol/; https://www.netdocuments.com/ndconnect (accessed 2026-12-01; vendor).

### Q9.8: Should the API be a product, or internal only?
- Why it matters: An external API lets CLMs, other editors and a firm's own tools consume flags. It also commits us to versioning and support, and lets callers strip the uncertainty payload (interval, provenance).
- Decision it unlocks: Whether the add-in and dashboard share a documented public contract, and whether flag payloads must always include provenance and confidence.
- Options: A) Internal API only, shared by add-in and dashboard (least overhead). B) Documented API for pilot firms (enables integration; support burden). C) Full public API with SDKs (premature).
- Recommended default: A, built so the flag payload always carries provenance, interval and reasoning, because overview section 3 makes those mandatory and a stripped number would break "not a precise number".
- Depends on: Q9.3, Q9.1.
- Can research answer it first? no (product strategy); competitor API offerings can be skimmed.
- Evidence: none.

### Q9.9: Does draft text leave the lawyer's machine, and in what form?
- Why it matters: The draft under negotiation is itself confidential and often privileged. Harvey's add-in reads only the open document, which sets a visible bar. Sending whole drafts to a hosted service is a bigger ask than sending extracted clauses.
- Decision it unlocks: Where clause detection and matching run (client side, firm tenant, vendor cloud) and what the add-in may read.
- Options: A) Send the full draft to the backend (best detection; largest exposure). B) Extract and send only clause text, with party names masked client-side (smaller exposure; masking is imperfect). C) Run matching inside the firm's tenant (strongest; ties to Q9.4 options B/C).
- Recommended default: B, because it matches the "clause-level patterns" premise in overview section 7 and is buildable without per-firm infrastructure.
- Depends on: Q9.4; domain 8 (anonymization) and domain 6 (models).
- Can research answer it first? partly (Office add-in privacy and permissions model; Harvey's and Spellbook's stated handling). Acceptable exposure is a firm and Michael decision.
- Evidence: https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (accessed 2026-12-01); https://learn.microsoft.com/en-us/office/dev/add-ins/concepts/privacy-and-security (appeared in search results; not read in full).

### Q9.10: How does the lawyer act on a flag inside Word: task-pane card only, margin comment, or tracked-change suggestion?
- Why it matters: Competitors write suggestions as tracked changes and margin comments. A Quantify flag is evidence, not a rewrite; pushing a rewrite risks sliding into advice, and the "alternative wording" in overview section 5 has its own small sample. Comments left in a draft could also reach the counterparty.
- Decision it unlocks: The add-in UI contract and what may be written into the document.
- Options: A) Read-only task-pane cards, nothing written to the document (safest; least integrated). B) Margin comments with a link to evidence (familiar; leaves a trail in shared drafts). C) Alternative wording as a tracked change (most useful; strongest liability and leak risk).
- Recommended default: A for the demo, with B behind an "internal only" toggle later, because comments in a draft sent to the other side would disclose our analysis.
- Depends on: Q9.1; domain 10 (liability), domain 1 (users).
- Can research answer it first? partly (how Spellbook and LegalOn mark up; Office comment APIs). The counterparty-leak risk is unsourced and worth confirming with lawyers.
- Evidence: https://spellbook.com/security (secondary description of tracked changes and comments; accessed 2026-12-01).

### Q9.11: What is the minimum security and compliance posture before showing Law Firm X real drafts?
- Why it matters: Competitors lead with SOC 2, ISO 27001 and zero-retention LLM terms. Firm procurement will ask in the first meeting. Over-investing early delays the demo; under-investing ends the conversation.
- Decision it unlocks: Whether the demo runs only on public data and synthetic drafts, and which attestations are planned versus deferred.
- Options: A) Public data and synthetic drafts only, no attestations (fastest). B) Same, plus a written security overview and enterprise-API zero-retention model terms (cheap credibility). C) Begin SOC 2 now (slow, costly, pre-revenue).
- Recommended default: B, because overview section 7 says confidentiality is workable and B answers the first questions without a certification project.
- Depends on: Q9.4; domain 10 (business/liability), domain 8.
- Can research answer it first? yes (which attestations competitors hold and what LLM vendors offer at API level).
- Evidence: https://spellbook.com/security; https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (accessed 2026-12-01).

### Q9.12: How are graph versions handled so a flag can be reproduced later?
- Why it matters: A flag cites "11 of 140". If the graph is re-labelled or grows, the same draft gives different numbers, and a lawyer who relied on one cannot show what they saw. This is architecture, not statistics.
- Decision it unlocks: Whether graph snapshots, label versions and an audit log of served flags are in the data model.
- Options: A) Latest graph only (simple; no reproducibility). B) Versioned snapshots, each flag stamped with a graph version (reproducible; storage and tooling cost). C) Full event-sourced history (heavy).
- Recommended default: B, because the cost is a version column and archived snapshots at our size, and it protects the user.
- Depends on: Q9.5; domain 5 (label changes), domain 7 (interval recalculation).
- Can research answer it first? no (a design judgement).
- Evidence: none.

### Q9.13: Who administers the product inside a firm: who reviews labels and approves what enters the graph?
- Why it matters: Overview risk 5 says dispute-to-clause links are judgements. Someone in the firm (knowledge management, a partner) may need to correct them in a review surface, which is a product component not yet scoped.
- Decision it unlocks: Whether the standalone dashboard includes a labelling and review queue, and the roles and permissions model.
- Options: A) No firm-facing review; Quantify staff curate (simple; does not scale, firm cannot trust unseen labels). B) Dashboard review queue for KM or partners (builds trust; more UI). C) Lawyer thumbs-up/down on flags only (cheap; weak signal).
- Recommended default: B in a minimal form for the pilot, because trust in the dispute-to-clause link is the product's core risk.
- Depends on: Q9.1; domain 5 (labelling workflow), domain 1.
- Can research answer it first? partly (human-in-the-loop review UIs in tools like Kira). Who in a firm would own it is a user question.
- Evidence: none.

## Domain 10: Business model, liability and go-to-market

### Q10.1: Who is the first paying buyer for Quantify?
- Why it matters: A firm KM lead wants precedent insight, a managing partner wants risk and margin, a GC wants outside-counsel accountability, an LPL insurer wants loss prevention, a funder wants case selection. Each needs different "exposure" semantics and different demo data. Building for all five yields a demo that convinces none.
- Decision it unlocks: The demo's audience, the headline output (clause flag vs portfolio exposure vs underwriting score), and the first sales pitch.
- Options: A) Firm KM/innovation head with a managing-partner sponsor (closest to the overview's "Law Firm X"; the budget holder is often not the person who feels the pain). B) In-house legal department (cares about disputes avoided, but holds only its own contracts; see Q10.2). C) LPL insurer or broker (has claims data and a loss-prevention budget, but long sales cycle and conflicts with firms). D) Litigation funder (proven buyer of outcome data, but wants case prediction, not drafting).
- Recommended default: A, with a partner who runs a transactional group; it matches the overview's framing and the demo can be built on public data. Treat C as a later channel.
- Depends on: Domain 1 (users) and domain 2 (demo scope); Q10.2.
- Can research answer it first? partly (who buys outcome data: Solomonic, Pre/Dicta and Theo sell to funders and firms; no data on who buys clause-to-dispute analytics).
- Evidence: https://solomonic.co.uk/ ; https://lawnext.com/startup-alley-pre-dicta ; https://legaltechnology.com/litigation-outcome-prediction-startup-theo-ai-raises-4-2m-seed-funding/ (accessed 2026-12-01)

### Q10.2: Is the first customer's graph that firm's own history, or a pooled dataset across firms or clients?
- Why it matters: The overview's pitch is "a firm's whole history". One firm's history may hold too few disputes per clause pattern (risks 2 and 3). Pooling fixes sample size but sharpens the cross-client confidentiality risk (risk 6).
- Decision it unlocks: Whether the pipeline is single-tenant (graph per firm) or multi-tenant with a shared pattern layer, and whether the demo shows one firm's graph or a public-data graph.
- Options: A) Single-tenant per firm: simplest and cleanest confidentiality, but thin statistics. B) Single-tenant plus a vendor-run shared layer of anonymized clause-pattern statistics: better statistics, but firms must consent and trust the anonymization. C) Public-data-only pooled graph (court opinions, SEC-filed contracts) with the firm's data scored against it: no consent issue, but biased toward litigated, public disputes.
- Recommended default: C for the demo, A for the first pilot, B only after a firm explicitly opts in. This matches settled decisions (public data fine for the demo, anonymize at graph build).
- Depends on: Q10.4; domain 3 (data sourcing), domain 8 (anonymization/ethics), domain 7 (statistics).
- Can research answer it first? partly (how Lex Machina builds from public dockets vs private data; how Litera Kira handles customer-trained models).
- Evidence: https://www.relx.com/media/press-releases/archive/23-11-2015 ; https://www.lawnext.com/2021/08/litera-to-acquire-legal-ai-pioneer-kira-systems-enhancing-its-transaction-management-offering.html (accessed 2026-12-01)

### Q10.3: Which practice area and contract type is the beachhead? — merged into Q11.3
- Adds: Beachhead framing with M&A, construction or real estate (a leading malpractice-claim area) and employment or IP licensing options; default A narrowed to efforts, limitation, termination and indemnity.

### Q10.4: What is the moat, and who owns the data that creates it?
- Why it matters: Three candidate moats pull in different directions: (i) proprietary outcome data, a data-rights and anonymization problem; (ii) labelled causation data (which clause caused which dispute), a labelling-operations asset; (iii) network effects across firms, which require pooling (Q10.2). Gavelytics died holding real data without funding, so data alone is not enough.
- Decision it unlocks: Contract terms on data rights (who owns the derived graph and labels), what the pipeline logs (label provenance, reviewer, confidence), and whether to build labelling tooling as a first-class feature.
- Options: A) Labelled causation data as the moat (vendor owns derived pattern statistics and labels; the firm owns raw documents). B) Firm owns everything, Quantify sells software and expertise only: easy sale, no compounding asset. C) Shared consortium dataset with contribution-for-access terms: strongest moat, hardest to start.
- Recommended default: A. The labels (dispute-to-clause judgments with evidence spans, per the overview's "triggered-by" edge) are the scarce, compounding asset, and the pipeline should record them with provenance from day one.
- Depends on: Q10.2; domain 5 (extraction/labelling), domain 8 (anonymization/ethics), domain 4 (graph model).
- Can research answer it first? partly (how Lex Machina, Solomonic and Theo describe their data assets; whether any hold clause-level labels).
- Evidence: https://www.lawnext.com/2023/01/shuttered-legal-analytics-company-gavelytics-is-acquired-by-recently-launched-analytics-company-pre-dicta.html ; https://siliconangle.com/2025/11/12/legal-ai-startup-theo-ai-lands-3m-grow-predictive-litigation-tools/ (accessed 2026-12-01)

### Q10.5: How is Quantify priced?
- Why it matters: Seat pricing (the Harvey model) fits a drafting add-in but not a tool used by a few KM staff and read by many lawyers. Matter pricing ties revenue to deals. A platform fee fits a data asset. The choice sets how usage is metered and what the product must log.
- Decision it unlocks: Whether the build needs seat management, per-matter metering or tenant-level licensing, and what the first pilot offer looks like.
- Options: A) Per-seat (familiar; Harvey is reported near $1,200 per lawyer per month with a 20-seat floor, but those are unverified estimates, and firms are reportedly pushing back on it). B) Per-matter or per-draft-reviewed (aligns with value and with client-billable cost recovery, but revenue is lumpy and metering is needed). C) Annual platform licence by firm and practice group, like Lex Machina quotes (predictable, simple). D) Success-linked or pilot-fee-then-licence (low barrier; weak for a vendor with no track record).
- Recommended default: C, with a fixed-fee paid pilot first, because the demo has no seats or matters to meter and Lex Machina-style quotes by practice area match a graph scoped to one contract type.
- Depends on: Q10.1, Q10.3.
- Can research answer it first? yes (competitor pricing: Lex Machina quote structure, Harvey seats, Pre/Dicta per-case, Kira/Luminance licences; read the Law360 pushback article).
- Evidence: https://www.eesel.ai/blog/harvey-ai-pricing ; https://www.law360.com/pulse/articles/2387366 ; https://getpulsesignal.com/pricing/lexmachina ; https://lawnext.com/startup-alley-pre-dicta (accessed 2026-12-01)

### Q10.6: Does a billable-hour firm have any reason to buy a tool whose success is fewer disputes?
- Why it matters: Better drafting reduces disputes, and disputes are a large revenue line for firms that also draft. If the transactional and litigation partners share a P&L, the sponsor may be conflicted. The overview does not address this.
- Decision it unlocks: The value proposition shown in the demo (risk reduction for the client, negotiation leverage, pricing of fixed-fee deals, business-development proof) and who the internal champion is.
- Options: A) Sell to the transactional side as client retention and risk pricing for fixed-fee deals (where the firm bears the dispute cost). B) Sell as business-development proof (Lex Machina is used for track-record pitching), showing clients evidence-based drafting. C) Skip firm P&L and sell to in-house teams who benefit directly from fewer disputes (see Q10.1).
- Recommended default: A with B as secondary. Firms under fixed-fee or success-fee deals carry the dispute cost themselves, and client demand rather than technology drives that shift (Bloomberg Law, dated surveys).
- Depends on: Q10.1; domain 1 (users).
- Can research answer it first? partly (current alternative-fee share from Altman Weil or Bloomberg Law reports; evidence that firms buy analytics for pitching). The internal incentive at a specific firm is only for Michael to judge.
- Evidence: https://news.bloomberglaw.com/payroll/analysis-billable-hour-thrives-despite-alt-legal-fees ; https://lexmachina.com/about (accessed 2026-12-01)

### Q10.7: What does the product claim, and what does it record, so a wrong or missing flag does not become the firm's negligence claim?
- Why it matters: A missed flag invites "the tool did not warn us"; a spurious flag distorts negotiating positions. Professional duty stays with the lawyer (ABA Opinion 512 on competence and supervision), and vendors such as Harvey disclaim output and exclude consequential damages. The overview already says "not a causal verdict"; the question is what the product must technically do to back that up.
- Decision it unlocks: Required product behaviours: mandatory display of sample size, interval and caveats on every flag; "no flag" worded as "no match in this graph" and never as "safe"; an audit log of what was shown to whom and when; versioned graph snapshots.
- Options: A) Decision-aid framing only: disclaimers in terms plus caveats in every flag (market practice, lowest build). B) A plus an immutable audit trail and graph-version stamp on each flag (supports the firm's supervision duties and later defence of a claim; moderate build). C) B plus a vendor indemnity or higher liability cap negotiated with the firm (a sales differentiator, but needs Quantify's own E&O cover).
- Recommended default: B. An audit trail and a "coverage statement" (how many contracts and disputes the graph holds in this area) are cheap to build early and expensive to retrofit.
- Depends on: Q10.8; domain 7 (uncertainty), domain 9 (architecture).
- Can research answer it first? partly (vendor terms across Harvey, Legora, Kira; broker guidance on AI use and E&O). A lawyer must review actual terms; this is not legal advice.
- Evidence: https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/ ; https://www.harvey.ai/en-US/legal/platform-agreement ; https://law.stanford.edu/2025/03/21/navigating-ai-vendor-contracts-and-the-future-of-law-a-guide-for-legal-tech-innovators (accessed 2026-12-01)

### Q10.8: Does Quantify carry its own tech E&O cover, and from when?
- Why it matters: Firms' procurement and insurers will ask. Cover for software that advises on legal risk is not routine, and "silent AI" exclusions are reportedly appearing in professional policies. A public-data demo needs none; a pilot on live matters probably does.
- Decision it unlocks: Whether a pilot is gated on an insurance purchase, and whether the first pilot is restricted to historical backtests to avoid reliance risk.
- Options: A) No cover; pilots restricted to retrospective backtests and training sessions (cheapest; limits the pitch). B) Buy tech E&O before any live-matter pilot (spend and underwriter questions). C) Require the firm to accept the tool "as is" under a firm-side supervisory policy (shifts risk; the firm's PI insurer may then ask about it).
- Recommended default: A for the demo and a first retrospective pilot, then B before any live-matter use. Spending and insurance purchases are Michael's call, not an agent's.
- Depends on: Q10.7.
- Can research answer it first? partly (broker commentary on AI and PI; whether insurers ask about specific tools). Quotes need a broker.
- Evidence: https://www.brownejacobson.com/insights/the-word-february-2026/pi-insurers-questions-about-clients-ai-usage ; https://kennedyslaw.com/en/thought-leadership/article/2025/from-innovation-to-indemnity-ai-promises-efficiency-but-has-potential-to-leave-solicitors-with-increased-risk-and-costs (accessed 2026-12-01)

### Q10.9: Should LPL insurers and brokers be a customer, a design partner, or a data source?
- Why it matters: Insurers hold the best dataset on which drafting mistakes cost money (claims files), and the ABA Profile of Legal Malpractice Claims is built from insurer-submitted data. They also have a motive to reward firms that reduce claims. But their claims concern the firm's own malpractice, not clients' contract-to-dispute outcomes, so the data points at a different graph.
- Decision it unlocks: Whether the schema must model malpractice claims as a second kind of dispute node, and whether any early conversation is opened with a broker.
- Options: A) Ignore insurers for now (focus; leaves a plausible channel and data source untouched). B) Approach one broker or insurer as design partner for loss-prevention framing (credible, but long sales cycle and confidentiality). C) Use published aggregate claims statistics only, as a calibration layer.
- Recommended default: C now, and B only after a firm pilot, since insurers' current interest in AI is about governance, not adopting new tools.
- Depends on: Q10.1; domain 3 (data sourcing).
- Can research answer it first? partly (what the 2020-2023 ABA Profile publishes; whether insurers have funded loss-prevention analytics).
- Evidence: https://www.americanbar.org/books/inv/book/445730309/ ; https://thedailyrecord.com/2026/08/25/ai-hallucinations-legal-malpractice-insurance/ (accessed 2026-12-01)

### Q10.10: Is the litigation-funder market a bridge product, or a distraction?
- Why it matters: Funders already pay for outcome data (Solomonic, Pre/Dicta, Theo Ai), but they buy case-level prediction, not drafting flags. The same graph (dispute to resolution to damages) could support case valuation and fund the company earlier than firms do.
- Decision it unlocks: Whether the damages and resolution nodes are modelled for valuation use, and whether a second output type stays on the roadmap.
- Options: A) Stay drafting-only (focus; slower revenue). B) Offer funders a "dispute exposure by clause" view from the same graph (reuses the build; competes with better-funded Theo and Solomonic). C) Pivot to funder or insurer first (fastest revenue; moves the product away from the overview's pitch).
- Recommended default: A for the demo, with the damages model kept general; revisit B after the landscape research shows whether clause-level valuation exists anywhere. This tests, but does not overturn, the settled pitch.
- Depends on: Q10.1; domain 4 (graph model), domain 7 (statistics).
- Can research answer it first? yes (funder buying behaviour, price points, whether any funder uses clause-level data).
- Evidence: https://solomonic.co.uk/ ; https://legaltechnology.com/litigation-outcome-prediction-startup-theo-ai-raises-4-2m-seed-funding/ ; https://abovethelaw.com/2024/06/3-questions-for-a-legal-tech-founder-and-handicapper-part-ii (accessed 2026-12-01)

### Q10.11: Do we build a Word-side drafting product or an analytics product that incumbents could integrate? — merged into Q9.1
- Adds: Option C, an API or data layer licensed into Harvey, Litera or a CLM, which exposes the data moat. Default A, with an export shape that keeps C possible.

### Q10.12: Which headline does a flag lead with when buyers want a single exposure number?
- Why it matters: Funders, insurers and GCs buy numbers; partners pass on ranges. A competitor showing a clean score makes an honest interval look weaker. This is a go-to-market tension with the settled output decision (approximation, interval, reasoning), not a challenge to it.
- Decision it unlocks: What the flag leads with (interval, a low/medium/high band, or a point estimate with the interval one click away) and how sales material describes accuracy.
- Options: A) Interval first, always (honest; harder to sell). B) Banded rating with interval and sample size on drill-down (readable; risks being read as a score). C) Point estimate with interval attached (what buyers ask for; conflicts with the settled decision and with Q10.7).
- Recommended default: B, with the banding rule published in the product (for example, no band shown when n is below a stated threshold). It respects the settled decision while giving partners something to read in a meeting.
- Depends on: Q10.7; domain 7 (statistics/uncertainty), domain 2 (demo scope).
- Can research answer it first? partly (how Pre/Dicta and Lex Machina present predictions and uncertainty). The right level of hedge is Michael's call.
- Evidence: https://lawnext.com/startup-alley-pre-dicta ; https://abovethelaw.com/2024/06/3-questions-for-a-legal-tech-founder-and-handicapper-part-ii (accessed 2026-12-01)

### Q10.13: What must a first customer give, and what must Quantify promise, to start a pilot?
- Why it matters: A firm's contracts and dispute files are the pipeline's most sensitive input, and buyers are slow (3 to 12 months reported for in-house, with procurement and infosec). The pilot terms decide whether anything can start before the data process is built.
- Decision it unlocks: A one-page pilot offer (scope, data access, deliverable, duration, fees, confidentiality, exit) and what the demo must show to justify the ask.
- Options: A) Retrospective backtest on a firm-selected set of closed matters, run inside the firm's environment (strong confidentiality, slower to build). B) Quantify-hosted pilot on de-identified extracts (faster; heavier consent and trust demands). C) Public-data-only pilot to win trust before any private data (no friction; weaker proof).
- Recommended default: C leading into A: show the public-data demo, then offer a backtest inside the firm's environment. It matches "public data first" and leaves the confidentiality question to the firm's risk team.
- Depends on: Q10.2, Q10.8; domain 8 (anonymization/ethics), domain 3 (data sourcing).
- Can research answer it first? partly (typical pilot structures from legal-tech vendors; procurement durations). Whether Michael has a first firm to approach is only his to say.
- Evidence: https://www.acc.com/sites/default/files/2021-09/ACC_2021_Legal_Tech_Report.pdf (accessed 2026-12-01)

## Domain 11: Jurisdiction and practice area

### Q11.1: Which governing law and practice area does the demo cover first?
- Why it matters: Every other choice (data source, clause taxonomy, labelling rules, statistics) is built for one legal system. A "cover everything" demo gives thin samples everywhere and runs straight into risk 3 (small samples).
- Decision it unlocks: One named slice, for example "US (Delaware/NY law) commercial supply and licensing agreements" or "Canadian (Ontario/BC) construction contracts".
- Options: A) US commercial contracts (supply, licensing, services) from EDGAR, disputes from CourtListener: most open data, but only filers' contracts, often redacted, and most US contract litigation involves private deals not on EDGAR. B) Canada, one practice area (construction on CCDC forms, or commercial supply): matches a Canadian firm if that is where Michael is, but contract data is thin and CanLII is hard to bulk access. C) UK (English-law commercial contracts, or JCT/FIDIC construction): well-reported case law, but contracts are not public and bulk judgment analysis needs a licence.
- Recommended default: A for the demo's data, with the clause-pattern design kept jurisdiction-aware (Q11.5), because it is the only option where both sides can be had without negotiation. Revisit once Q11.2 says where Law Firm X sits.
- Depends on: Q11.2; domain 2 (demo scope), domain 3 (data sourcing), domain 1 (who the first user is and where they practise).
- Can research answer it first? partly (volume of usable contract-plus-dispute pairs per option; the pick is Michael's).
- Evidence: see "What we already know"; no volume numbers found yet (unsourced).

### Q11.2: Where does Law Firm X (the demo audience) practise, and must the demo match their governing law?
- Why it matters: A flag built on Delaware outcomes is close to irrelevant to an Ontario drafting partner. A mismatch makes the demo look naive however good the engine is.
- Decision it unlocks: Whether the demo is "same law as the audience" or "proof of method on another law", and how it is pitched.
- Options: A) Match the audience's law: persuasive, but may force the thinnest data. B) Use US data and say plainly it demonstrates the method, with firm-own data to follow: easy, but the audience must accept a translation step. C) Two mini-slices (one US, one local): shows portability, doubles the labelling.
- Recommended default: B unless the audience's law has enough public data (see Q11.1). A method demo with honest caveats beats a thin local one.
- Depends on: Q11.1; domain 1 (users) and domain 2 (demo scope).
- Can research answer it first? no (only Michael knows who the audience is).
- Evidence: none.

### Q11.3: Which practice area is first: construction, commercial supply/licensing, M&A, employment, leases?
- Why it matters: Areas differ in how standardised the wording is, how often disputes become public judgments, and whether damages are recorded. Picking by "interesting" rather than data fit produces a graph with no dispute edges.
- Decision it unlocks: The clause taxonomy, the dispute type to extract, and the damages definition.
- Options: A) Construction (CCDC, AIA, JCT, FIDIC): highly standard text so patterns form easily and disputes are well documented, but many go to arbitration or adjudication and private-sector contracts are rarely public. B) Commercial supply/licensing/services: contracts are on EDGAR and efforts, limitation and indemnity clauses are well litigated, but wording is custom so patterns are fuzzy. C) M&A: EDGAR has many merger agreements and Delaware Chancery opinions quote clauses in detail, but disputes are rare per deal and amounts huge, so statistics are weak. D) Employment or leases: many public judgments, few public contracts.
- Recommended default: B, narrowed to two or three clause families (efforts, limitation of liability, indemnity), matching the overview's "best efforts" walk-through. Keep A as the second area because of standard forms.
- Depends on: Q11.1, Q11.4; domain 4 (graph model, pattern granularity) and domain 5 (labelling).
- Can research answer it first? partly (counts of public contracts and judgments per area; which areas have standard-form text in public filings).
- Evidence: CCDC dispute structure at https://mondaq.com/canada/construction-planning/1388496/construction-industry-disputes-use-of-negotiation-mediation-and-arbitration-clause (accessed 2026-12-01); the rest unsourced.

### Q11.4: How do we get the dispute side for public contracts, given contracts and judgments live in different sources? — merged into Q3.1
- Adds: Option C (a firm's own files for a small private slice) and D (synthetic or hand-built exemplar); notes exhibits are redacted and the overview's "11 of 140" needs denominators.

### Q11.5: Is governing law part of a clause pattern's identity?
- Why it matters: "Best efforts" is read differently in England and Canada than in US states. If statistics pool across laws, a flag can be confidently wrong. If every pattern is split by law, samples shrink to nothing.
- Decision it unlocks: Whether the pattern key is (wording) or (wording, governing law), and what the schema carries. This challenges the section 9 strawman, which keeps governing law only on Deal context.
- Options: A) Pattern identity includes governing law: correct, but divides the sample by the number of laws. B) Pattern is wording only, governing law is a covariate in the estimate: shares strength, but needs a partial-pooling model and can still mislead where law flips meaning. C) Wording only, plus a hand-curated list of "law-sensitive" clause families (efforts, good faith, penalties, limitation of liability) that are split by law: pragmatic, needs legal input.
- Recommended default: C, because most boilerplate is law-neutral and a short curated list covers the known divergences.
- Depends on: Q11.1; domain 4 (pattern granularity), domain 7 (hierarchical models, pooling).
- Can research answer it first? partly (which clause families are known to diverge across US, Canadian and English law; the efforts commentary is a start).
- Evidence: https://www.torys.com/fr-CA/our-latest-thinking/publications/transaction-tips/2017/05/whats-it-going-to-take-efforts-clauses-in-commercial-contracts (accessed 2026-12-01).

### Q11.6: Within the US (or Canada), is the jurisdiction field country-level or state/province-level?
- Why it matters: US contract law is state law, and Canadian common law varies by province (Quebec is civil law). Pooling hides the same divergence as Q11.5. Delaware and New York dominate big commercial contracts, so a state filter may still leave decent samples (unsourced).
- Decision it unlocks: The jurisdiction field's granularity (country, state/province, court).
- Options: A) Country only: simplest, mixes state rules. B) State or province for everything: matches how law works, thinner cells. C) State-level for NY and Delaware only, "other" for the rest: most volume and the clearest case law.
- Recommended default: C if the US is chosen. If Canada, Ontario, BC, Alberta and Quebec as separate values.
- Depends on: Q11.1, Q11.5.
- Can research answer it first? yes (distribution of governing-law clauses in EDGAR exhibits; CUAD has a Governing Law label).
- Evidence: https://arxiv.org/pdf/2103.06268 (accessed 2026-12-01); the distribution itself not found.

### Q11.7: Which judgment sources is the demo allowed to use, given different bulk-access terms?
- Why it matters: CourtListener is open. The UK National Archives needs a licence for computational analysis. BAILII and CanLII bar bulk automated download, and CanLII has sued over it. Scraping the wrong source for a demo creates a legal problem before a first client exists.
- Decision it unlocks: The allowed list of judgment sources and whether to request licences.
- Options: A) CourtListener only (US): no permission cost, US only. B) Apply to The National Archives for a computational-analysis licence (UK): legitimate, but slow and the terms are unknown. C) Ask CanLII or Canadian courts directly for permission: needed if Canada is picked, outcome unknown. D) Hand-collect a few judgments through normal reading access: grey area for systematic use, tiny scale.
- Recommended default: A for the first demo, with B and C as parallel requests if Michael wants UK or Canada later.
- Depends on: Q11.1; domain 3 (data sourcing), domain 10 (liability for data terms).
- Can research answer it first? yes (current CanLII terms text, TNA licence conditions, whether Canadian courts publish their own judgments under open terms).
- Evidence: https://caselaw.nationalarchives.gov.uk/re-use-find-case-law-records, https://www.bailii.org/bailii/faq.html, https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data (all accessed 2026-12-01). CanLII terms not read (403).

### Q11.8: How does the graph represent disputes that go to arbitration or settle privately?
- Why it matters: Risk 2 (selection bias) is partly a jurisdiction and practice-area effect. Construction and cross-border supply push disputes to arbitration, so public judgments over-represent contracts that lacked arbitration clauses or were challenged in court.
- Decision it unlocks: Whether a dispute-forum field exists, how "no public dispute" is encoded (none vs unknown), and the caveat text.
- Options: A) Treat missing as "none": simplest, wrong, and under-states rates in arbitration-heavy areas. B) Store a forum field plus an "observability" score per contract (public court vs arbitration vs unknown): honest, adds modelling work. C) Restrict the demo to court-default areas (commercial supply, Delaware M&A): sidesteps the problem for the demo but hides the risk instead of solving it.
- Recommended default: B in the schema, C in the demo scope.
- Depends on: Q11.3; domain 7 (statistics, selection) and domain 4 (graph schema).
- Can research answer it first? partly (arbitration award publication policies; no publication-rate figure found).
- Evidence: https://www.mccarthy.ca/en/insights/blogs/international-arbitration-blog/behind-closed-doors-confidentiality-and-arbitration (accessed 2026-12-01).

### Q11.9: Do standard-form construction contracts (CCDC, AIA, JCT, FIDIC) anchor pattern identity?
- Why it matters: Standard forms give canonical clause text and edition numbers, which helps with risk 4 (unit of analysis). But disputes often arise in the bespoke amendments ("supplementary conditions"), which are rarely public (unsourced).
- Decision it unlocks: Whether a pattern is "form clause plus amendment", and whether construction becomes the second area.
- Options: A) Anchor on form clauses and treat deviations as the signal: clean, but needs full contracts with amendments. B) Use forms only as a labelled taxonomy for judgments: works with judgments alone, no denominators. C) Skip construction: avoids the problem, loses the best-structured domain.
- Recommended default: B for any construction content in the demo. Revisit A with firm data.
- Depends on: Q11.3, Q11.4; domain 5 (extraction).
- Can research answer it first? partly (whether public construction judgments cite form clause numbers consistently; whether form text can be reused, since CCDC documents are probably copyrighted (unsourced)).
- Evidence: https://mondaq.com/canada/construction-planning/1388496/construction-industry-disputes-use-of-negotiation-mediation-and-arbitration-clause (accessed 2026-12-01).

### Q11.10: Do we warn the user when the draft's governing law differs from the evidence's law?
- Why it matters: An English-law drafter could see a flag derived only from Delaware cases. Without a warning, lawyers will assume the evidence applies.
- Decision it unlocks: A product rule (suppress, show with warning, or show as is) and the matching provenance fields.
- Options: A) Suppress flags with no same-law evidence: safe, but often silent. B) Show with a prominent "evidence from another law" label and a known-divergence note: more useful, relies on Q11.5's list. C) Show as is: misleading.
- Recommended default: B.
- Depends on: Q11.5; domain 9 (product architecture) and domain 10 (liability).
- Can research answer it first? no (a product decision).
- Evidence: none.

### Q11.11: Is the first contract set public-company filings or a firm's own matters, and does that skew the jurisdiction mix?
- Why it matters: EDGAR filers are large, US-centric and redacted, so the demo skews to big-deal wording. A real firm's files are mostly mid-market and local, so calibration from EDGAR may not transfer.
- Decision it unlocks: Whether the demo claims "public filings as proxy" and how deal size is handled.
- Options: A) Public filings only: easy, skewed. B) Add a firm sample once available: representative, needs client trust and anonymization (domain 8). C) Add other public sources (government procurement, municipal construction tenders): broader, but local and varied in format.
- Recommended default: A for the demo, B as the planned next step, and state the skew in the pitch.
- Depends on: Q11.1; domain 3 (data sourcing) and domain 8 (anonymization).
- Can research answer it first? partly (what other public contract sets exist; the landscape session should list them).
- Evidence: https://www.troutman.com/insights/sec-eliminates-competitive-harm-requirement-for-confidential-treatment-of-material-contracts-and-agreements (accessed 2026-12-01).

### Q11.12: Does the schema separate governing law, forum or seat, and party location?
- Why it matters: Many cross-border supply deals have governing law X, court Y and parties in Z. One "jurisdiction" field mislabels them, and the effect of forum on outcomes becomes untestable.
- Decision it unlocks: The fields on Deal context, and how much extraction accuracy is needed for each.
- Options: A) One jurisdiction field: simple, wrong for cross-border. B) Three fields (governing law, forum/seat, party domicile): correct, more extraction work. C) Governing law and forum only: middle path.
- Recommended default: C, adding domicile only if the firm's clients are cross-border.
- Depends on: Q11.1, Q11.5; domain 4 (graph model) and domain 5 (extraction accuracy of these fields).
- Can research answer it first? partly (how accurately current models extract governing-law and forum clauses; CUAD has a governing-law label).
- Evidence: https://arxiv.org/pdf/2103.06268 (accessed 2026-12-01).

## Red team

### QR.1: What is the "cost" in a flag allowed to be built from? — merged into Q7.5
- Adds: The firm's internal figures (fees plus settlement) as the production source (C), every dollar labelled by source and reliability. Default A for the demo, C for production.

### QR.2: Should the graph carry non-clause drivers (counterparty, performance events, price shocks, prior negotiation) as first-class nodes, or stay clause-only?
- Options: A) Clause-only (simplest, but flags will be confounded). B) Add counterparty and deal-context covariates only (cheap, partly deconfounds). C) Add performance and market-event nodes (closest to reality, but data mostly does not exist in a contract archive).
- Recommended default: B, and say in every flag that performance and market events are not modelled.
- Can research answer it first? partly (a hand-coded sample of 30 to 50 disputes from published decisions could estimate how often the stated cause was wording versus performance).
- Why it matters: Disputes mostly follow performance failures, shocks and relationship breakdown, so a clause-only graph measures who uses a wording more than whether the wording causes disputes.
- Depends on: Q4.8, Q7.6

### QR.3: Which contracts count in the denominator, and is every flag required to show the baseline dispute rate and contract-years of exposure? — merged into Q7.4
- Adds: Exposure time: baseline dispute rate per contract-year shown beside every flag; option C, a ranked list of past disputes with no rate.

### QR.4: Who is allowed to assign the "triggered-by" edge? — merged into Q5.2
- Adds: Option A, only links where a court or tribunal states the clause was the basis; interpretation shifts by forum and over time, so measure inter-rater agreement and tag governing law.

### QR.5: What is the legal basis the product will assume for cross-client use? — merged into Q8.7
- Adds: Consent in engagement letters (A), firm-level determination that aggregate patterns are know-how (B), public and non-client material only until an ethics opinion (C, default for the demo); notes Dispute and Resolution nodes sit in privileged material.

### QR.6: What can a lawyer see when they click a flag's "sources"? — merged into Q8.5
- Adds: A minimum cell size below which no flag appears (default A) and source detail only for conflict-cleared lawyers (B); the red team argues provenance click-through contradicts anonymization-at-build.

### QR.7: What does the first demo actually show? — merged into Q2.3
- Adds: Hand-labelled set of public decisions with a "no statistics at this size" banner (B); pilot on Firm X's closed matters (C).

### QR.8: Who is the first paying user and what do they sign? — merged into Q10.1
- Adds: Individual deal partners (B) and in-house counsel (C, which avoids QR.5 because the client owns its contracts); also asks what the buyer signs.

### QR.9: What is the minimum evidence below which no flag is shown? — merged into Q7.8
- Adds: Pool across firms or into broader clause families (C). Default A, hard suppression with the threshold set after seeing real counts.

### QR.10: Does v1 ship wording-versus-wording comparison, or only a description of past disputes tied to a pattern? — merged into Q7.12
- Adds: Stratified comparison within deal context (B) and a full adjusted model with interaction terms (C). Default A, descriptive only for the demo and first pilot.

### QR.11: Do you want the "not graph-RAG" line kept in the pitch, and if so what test makes it true?
- Options: A) Drop the phrase; define the product by what it outputs (rates, intervals, provenance). B) Keep it, and require at least one headline query that uses graph structure. C) Build relational tables first and move to a graph only if a query needs it.
- Recommended default: C, and reword the pitch per A.
- Can research answer it first? partly (what graph-structure queries have value in contract risk can be searched; the pitch wording is Michael's).
- Why it matters: The core computation is a group-by plus retrieval plus generated text, so "not graph-RAG" is a label unless some headline query truly uses graph structure.
- Depends on: Q4.12

### QR.12: Where may a language model read client documents? — merged into Q6.1
- Adds: Client consent on top of zero-retention (the red team cites ABA Formal Opinion 512), which may be needed before the graph exists; public documents only until the firm agrees (C).

## Counts

- Total questions: 157 (145 domain, 12 red team)
- Merged (stubs): 31
- Canonical or unique (full entries): 126
