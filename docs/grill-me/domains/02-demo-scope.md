# 02 Demo scope and success criteria

Access date for all sources: 2026-12-01. Domains: 1 users, 2 demo scope, 3 data sourcing, 4 graph model, 5 extraction/labelling, 6 AI models, 7 statistics/uncertainty, 8 anonymization/ethics, 9 product architecture, 10 business/liability, 11 jurisdiction/practice area.

## Top 3

1. Q2.3: Is the demo data real public contracts linked to real public disputes, synthetic, or a labelled hybrid?
2. Q2.1: Who is the demo audience, and what single belief must they leave with?
3. Q2.5: Does the demo show a flag on a new draft (the full loop), or only the graph and its statistics?

## What we already know

- Overview section 7 settles: demo first, public data and contracts are fine, output is an approximation with interval and reasoning, graph-based not graph-RAG. These are not re-asked below.
- The overview's flag walk-through (section 5) uses invented numbers, labelled hypothetical. A demo must not reuse that style unlabelled. (Overview, local file.)
- Public contract text exists at scale: the Stanford Material Contracts Corpus covers over one million SEC-filed contracts (2000 to 2023), is free, but its metadata (party names, contract types) is ML-generated and may be wrong. https://mcc.law.stanford.edu/ (accessed 2026-12-01)
- Clause-labelled public contracts exist: CUAD has 510 commercial contracts with over 13,000 labels across 41 clause types, reported as CC BY 4.0 (licence evidence comes from Hugging Face and IEEE DataPort mirrors, not the Atticus site). https://arxiv.org/abs/2103.06268 ; https://ieee-dataport.org/documents/cuad-contract-understanding-atticus-dataset-legal-ai-and-contract-review (accessed 2026-12-01)
- I found no public dataset linking SEC contracts to the disputes they caused (my search returned nothing on court-exhibit linkage). Treat the linkage as something Quantify must build, so it is the hard part of any real-data demo. https://mcc.law.stanford.edu/ (accessed 2026-12-01; absence of evidence only)
- Firm pilot practice, from mostly vendor sources: time-boxed (2 to 4 weeks, or 8 in some accounts) tests on real work, scored against predefined criteria, with accuracy first and fit with Word/Outlook next. Curated demos hid failures on messy firm documents; firms want to know what mistakes occur, how often, and whether lawyers can catch them. https://www.artificiallawyer.com/2026/01/13/what-actually-matters-when-youre-evaluating-legal-ai-in-2026/ (sponsored content); https://www.barbri.com/resources/how-to-evaluate-ai-law-firm-tools (accessed 2026-12-01)
- Firm data is hard to get before benefit is shown (a chicken-and-egg problem), which is why a public-data demo comes first. https://law.stanford.edu/wp-content/uploads/2025/01/Legal-AI-Opportunities-and-Challenges-Whitepaper.pdf (accessed 2026-12-01)
- Authenticity matters in legal-tech demos; a staged demo drew backlash. https://abovethelaw.com/legal-innovation-center/2024/01/08/beyond-the-hype-mastering-the-art-of-legal-tech-demos-inspired-by-googles-gemini (accessed 2026-12-01, per search summary only)
- Synthetic legal data vendors pitch demos without client data, but this is marketing, and one pilot panel summary says dummy data undermines engagement (brief, unverified). https://www.hpcwire.com/bigdatawire/this-just-in/seedless-targets-legal-ai-data-challenges-with-synthetic-datasets/ ; https://www.axiomlaw.com/blog/legal-ai-adoption-code-cracked (accessed 2026-12-01)

## Questions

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

### Q2.10: What does the demo say about damages when most real disputes have no recorded amount?
- Why it matters: The pitch headline is "what it cost", but overview risk 2 says most disputes settle with undisclosed amounts. A demo that quotes dollars from the few public awards will mislead; one that omits dollars shows only half the idea.
- Decision it unlocks: Whether the demo includes exposure figures, and how missing damages are shown.
- Options: A) Dispute frequency and outcome only, dollars shown only where a public award exists, with the share missing displayed. B) Estimated exposure ranges from public awards, labelled as a biased subset. C) Illustrative dollars on synthetic cases only, clearly labelled.
- Recommended default: A, with the missing-damages share shown beside each figure, because it reuses the settled "approximate, with interval" rule without implying a population-level cost.
- Depends on: domain 4 (damages node), domain 7 (selection bias), Q2.3.
- Can research answer it first? yes (what share of public contract disputes report amounts; look for litigation datasets and arbitration award repositories).
- Evidence: (unsourced)

### Q2.11: Is a Word add-in or other embedded delivery needed in the first demo?
- Why it matters: Firms say adoption falls when lawyers must leave Word. But an add-in is a large build and the overview treats architecture as a separate track. This question asks only whether the demo needs it. It narrows overview section 6 workstream F rather than overturning a settled decision.
- Decision it unlocks: Demo interface: standalone web page, mocked Word screenshot, or working add-in.
- Options: A) Standalone web page: fast, the audience must imagine Word. B) Mocked-up Word pane (design only, clearly labelled mock): conveys fit cheaply. C) Working add-in: most convincing, slowest.
- Recommended default: A for the live demo plus B as a labelled design slide, because the evidence claim is what needs proving first and the integration is a known pattern.
- Depends on: Q2.5, domain 9 (product architecture).
- Can research answer it first? yes (how comparable products are delivered, and the effort of an Office add-in).
- Evidence: https://www.artificiallawyer.com/2026/01/13/what-actually-matters-when-youre-evaluating-legal-ai-in-2026/ (accessed 2026-12-01)

### Q2.12: Which jurisdiction and practice area should the demo be bounded to?
- Why it matters: Contract outcomes depend on governing law and forum, and public SEC contracts are heavily US (unsourced). Mixing jurisdictions makes pooled numbers unsound and weakens the demo for a firm outside that law.
- Decision it unlocks: The demo's legal scope and which firms it fits.
- Options: A) US commercial contracts (SEC-sourced, one or two states such as New York or Delaware law): data is plentiful. B) Canadian or UK commercial: may match the target firm, but public data is thinner (unsourced). C) Multi-jurisdiction: broad, statistically unsound.
- Recommended default: A for the demo, with a stated note that the method is jurisdiction-agnostic, unless the target firm is non-US, because data volume decides what can be shown.
- Depends on: domain 11, domain 3, Q2.1.
- Can research answer it first? partly (public litigation data coverage by country); the target firm's location is Michael's to say.
- Evidence: https://mcc.law.stanford.edu/ (accessed 2026-12-01)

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
