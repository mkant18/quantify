# 11 Jurisdiction and practice area

## Top 3
- Q11.1: Which one (governing law, practice area) pair does the demo cover? Everything else in this domain follows from it.
- Q11.4: Where does the demo's dispute side come from, given that the big public contract source (EDGAR) and the big public judgment sources sit in different legal systems with restrictive access terms?
- Q11.5: Is governing law part of a clause pattern's identity, or only a covariate on deal context? (Challenges the overview section 9 strawman, which puts governing law only on Deal context.)

## What we already know
All access dates 2026-12-01. Michael's location is unknown, so Canada, US and UK all stay open.

- **US contracts are public and bulk-friendly.** EDGAR holds material contracts filed as exhibits. CUAD built 510 annotated commercial contracts (41 clause categories, CC BY 4.0 on the annotations, no warranty on the underlying contracts) from it. https://arxiv.org/pdf/2103.06268 and https://huggingface.co/datasets/theatticusproject/cuad-qa/raw/refs%2Fpr%2F1/README.md
- **US filers may redact.** Since the 2020 SEC change, redaction needs only "not material" plus "customarily and actually treated as private". So the most commercially sensitive terms (price, volumes) are often missing. https://www.troutman.com/insights/sec-eliminates-competitive-harm-requirement-for-confidential-treatment-of-material-contracts-and-agreements
- **Canadian contracts: filing exists but is thinner.** NI 51-102 s.12.2 requires material contracts to be filed on SEDAR+; the CSA has said a blanket confidentiality clause does not justify redaction. I could not confirm the current text of s.12.2 or SEDAR+ bulk-access terms (unsourced beyond this). https://www.blakes.com/insights/a-canadian-securities-law-primer-on-the-filing-of-material-contracts/
- **US judgments: open bulk data.** CourtListener bulk case-law files (opinions, dockets, citation map) are quarterly snapshots under the CC Public Domain Mark. https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data
- **UK judgments: licence needed for analysis.** The Open Justice Licence "does not permit computational analysis"; bulk programmatic analysis of Find Case Law needs a separate licence. https://caselaw.nationalarchives.gov.uk/re-use-find-case-law-records
- **BAILII** terms bar bulk downloading and automated access and point bulk users to The National Archives; one negotiated NLP download was granted to Oxford in 2021. https://www.bailii.org/bailii/faq.html and https://scl.org/?p=5017
- **CanLII:** I could not fetch its terms (HTTP 403). Press reports say they bar bulk or systematic download. CanLII sued Caseway AI in Nov 2024 over scraping about 3.5M records, and it reportedly settled in March 2026 on undisclosed terms. https://www.canadianlawyermag.com/news/general/canlii-settles-copyright-infringement-suit-with-ai-legal-assistant-caseway-ai/393881 and https://www.lawnext.com/2024/11/major-canadian-legal-research-service-sues-ai-startup-claiming-wrongful-use-of-its-court-decisions.html
- **"Efforts" wording diverges by jurisdiction (commentary, not primary cases).** England and Canada recognise a hierarchy ("best" above "reasonable"). US courts have mostly declined, and US states differ among themselves (Delaware case by case). https://www.torys.com/fr-CA/our-latest-thinking/publications/transaction-tips/2017/05/whats-it-going-to-take-efforts-clauses-in-commercial-contracts and https://www.law.georgetown.edu/georgetown-law-journal/wp-content/uploads/sites/26/2021/03/Thau_Is-This-Really-the-Best-We-Can-Do-American-Courts-Irrational-Efforts-Clause-Jurisprudence-and-How-We-Can-Start-to-Fix-It.pdf
- **Construction has staged, arbitration-first standard forms.** CCDC 2 Part 8 runs negotiation, mediation, then arbitration under CCDC 40, and Ontario courts enforce it (Bondfield v London Police, 2013 ONSC 4719). So many construction disputes may never reach a public judgment. https://mondaq.com/canada/construction-planning/1388496/construction-industry-disputes-use-of-negotiation-mediation-and-arbitration-clause and https://www.mondaq.com/canada/trials-appeals-compensation/267874/understanding-the-dispute-resolution-provisions-of-your-construction-contract-will-you-be-required-to-submit-your-construction-claim-to-arbitration
- **Arbitration privacy varies.** Canadian provincial statutes generally do not make arbitration private; confidentiality rests on agreement or arbitrator order. ICC may publish awards after two years unless parties object; LCIA does not publish. No publication-rate data found (unsourced). https://www.slaw.ca/2019/07/31/is-arbitration-private-and-confidential-in-canada/ and https://www.mccarthy.ca/en/insights/blogs/international-arbitration-blog/behind-closed-doors-confidentiality-and-arbitration
- **Not found:** any source linking EDGAR contracts to their later disputes. This linking problem is the core risk for a public-data demo. (unsourced)

## Questions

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

### Q11.4: How do we get the dispute side for public contracts, given contracts and judgments live in different sources?
- Why it matters: The graph's value is the contract-to-dispute edge. Public contracts (EDGAR) rarely come with their disputes, and public judgments rarely attach the full contract. Without a plan, the demo has nodes and no edges.
- Decision it unlocks: The demo's method for building the dispute edge.
- Options: A) Start from judgments: take cases that quote a clause and rebuild the clause instance from the judgment text. This bypasses linking, but gives no denominators, so no rates. B) Start from EDGAR contracts and search dockets and opinions for the parties: gives denominators, but linking is costly, often fails, and exhibits are redacted. C) A firm's own files for a small private slice plus public data for the rest: strongest evidence, but needs a client early (strains "public data is fine for the demo"). D) Synthetic or hand-built exemplar: fast, but weakens credibility.
- Recommended default: A for the dispute evidence plus B for a small denominator set in one clause family, and flag explicitly that rates are illustrative. This challenges the overview walk-through, whose "11 of 140" needs denominators.
- Depends on: Q11.1; domain 3 (sourcing), domain 5 (extraction), domain 7 (selection bias, denominators).
- Can research answer it first? partly (the landscape session may find existing linked datasets; CUAD does not appear to have dispute links).
- Evidence: https://arxiv.org/pdf/2103.06268 (accessed 2026-12-01); linking feasibility unsourced.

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
