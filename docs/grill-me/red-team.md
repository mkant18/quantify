# Red team: why Quantify might fail

Written 2026-12-01 against `docs/00-project-overview.md`. All "accessed" dates are 2026-12-01. About 25 searches/fetches were used; most results were search-engine summaries, not the primary documents, and I say so where it matters. Arithmetic marked "(my calc)" is mine, not a source's. Anything marked "(unsourced)" is argument or general knowledge I did not verify.

## Summary

- **R1** Outcome data is a filtered slice: most disputes settle quietly, so the observed disputes and dollar figures are the unrepresentative tail.
- **R6** Anonymization at build time does not protect clients, and the "click through to sources" feature in section 5 defeats it by design.
- **R5** Using client A's matter to advise client B is a confidentiality problem before any anonymization question, and anonymization may not cure it.
- **R3** The flag has no denominator: no base rate of disputes for comparable contracts, no exposure time, so "8%" cannot be read as risk.
- **R7** Public data rarely links a contract to the clause that caused its dispute, so the demo cannot show the core edge on real data.
- **R2** Disputes are mostly driven by what happens after signing (performance, counterparty, shocks); a clause-only graph omits the main drivers.
- **R9** One firm's history is too small for the headline feature: comparing two wordings needs roughly 550 contracts per wording (my calc).
- **R4** The "triggered-by" label is a contestable judgment, and legal meaning of the same wording shifts by jurisdiction and over time.
- **R10** Confounding and feedback: clauses are chosen because deals are risky, and flags change drafting, which changes the data.
- **R8** Commercial: legal-analytics is a thin, consolidating market; per-firm data is a weak moat; the buyer and the liability for a wrong flag are undefined.
- **R11** "Not graph-RAG" is a label unless defined by what is computed; the statistics do not need a graph.
- **R12** LLM extraction over client contracts is itself a disclosure to a third party.

## Objections

### R1: The observable disputes are a filtered, biased slice
- Strongest version: The pitch needs "which clause caused which dispute, and what it cost". But disputes that reach a visible record are selected. One widely quoted but unnamed-source claim is that about 97% of civil cases settle before trial; the one specific dataset I found (about 3,642 international arbitration cases) shows about 59% settle or are withdrawn, falling to 43% for claims of $10M or more. Selection theory (Priest-Klein) says litigated cases are the ones where the parties disagree most, so a trial or award is the unrepresentative case, not the typical one. Settlement amounts are usually undisclosed, and even Lex Machina's damages data covers awards and court-approved settlements, not private ones. So the "cost" half of the graph is mostly missing or biased toward large, fought cases. The overview already lists this risk (8.2), but treats it as a caveat; it is the central constraint on every dollar figure.
- Evidence:
  - Settlement ~97% (op-ed, no studies named): https://www.law.com/2018/09/11/settlement-should-never-be-the-only-option/ (accessed 2026-12-01).
  - DRD arbitration data, 59% settle/withdraw, 43% at $10M+: https://legalblogs.wolterskluwer.com/arbitration-blog/a-data-driven-exploration-of-arbitration-as-a-settlement-tool-what-happens-when-cases-do-not-settle-before-a-hearing/ and https://legalblogs.wolterskluwer.com/arbitration-blog/a-data-driven-exploration-of-arbitration-as-a-settlement-tool-are-case-outcomes-affected-by-the-size-of-the-claim/ (accessed 2026-12-01).
  - Selection hypothesis: https://nber.org/papers/w4508 and https://www.rand.org/pubs/reports/R3032.html (accessed 2026-12-01). The 50% prediction itself has only modest empirical support, so cite the selection logic, not the 50%.
  - Lex Machina damages scope and settlement data living in a separate product: https://www.lexisnexis.com/community/insights/legal/b/thought-leadership/posts/a-panoramic-view-of-litigation-analytics-and-claim-valuation-with-lex-machina-and-lexis-verdict-settlement-analyzer (accessed 2026-12-01).
  - I found no sourced share of contract disputes that go to confidential arbitration. (unsourced)
- What would have to be true for it to be wrong: The firm's own matter system records settlement amounts and fees for nearly all disputes, including confidential ones, so the firm's internal view is close to complete for its own clients.
- Question for Michael (QR.1): What is the "cost" in a flag allowed to be built from?
  - Options: A) Dispute incidence only, no dollars (honest, but loses the "quantify" promise). B) Dollars only from court awards and approved settlements (public, but biased to big fought cases). C) The firm's internal figures (fees plus settlement) from its own matters (closest to complete, but depends on the firm and on R5).
  - Recommended default: A for the demo, C as the production target, with every dollar figure labelled by source and reliability (the overview already has a "reliability" field on Damages).
  - Can research answer it first? partly (what share of a typical firm's disputes have recorded settlement amounts is a firm question, not a web question).

### R2: Clause patterns leave out what mostly drives disputes
- Strongest version: Disputes typically follow performance failures, price or demand shocks, relationship breakdown and counterparty behaviour. A graph whose edges are contract -> clause -> dispute cannot represent any of those. A flag on "best efforts" will mostly measure which kinds of deals and counterparties use "best efforts". The overview names this as risk 8.1 but the strawman graph (section 9) has no node for counterparty history, performance events, market shocks, negotiation history or clause interactions (for example, a termination right that makes a liability cap irrelevant). The "Deal context" node is static, anonymized attributes.
- Evidence: I did not find a source that directly compares drafting defects against performance failure as dispute causes. The closest is empirical work on inter-firm disputes using one set of 102 law-firm dispute files, which examines complexity, relational governance, repeat dealing and contract detail as influences on how disputes resolve (https://economix.fr/uploads/source/doc/workshops/2008_contracting/Lumineau-Oxley.pdf, accessed 2026-12-01; same dataset appears in several papers, so not independent). A World Commerce & Contracting-linked 2026 report summary says only 6-9% of respondents name disputes and claims as a major cause of contract value erosion, ranking last (https://ironcladapp.com/resources/articles/key-takeaways-from-the-roi-of-contracting-excellence-2026-report, accessed 2026-12-01; secondary summary, and it measures value erosion, not dispute causes). The honest status is: plausible, partly supported, not proven. That uncertainty is itself the point.
- What would have to be true for it to be wrong: In the firm's actual dispute files, a lawyer-reviewed sample shows most disputes turned on a specific wording and not on performance or relationship, so the clause is the controllable cause. This is testable on a small sample.
- Question for Michael (QR.2): Should the graph carry non-clause drivers (counterparty, performance events, price shocks, prior negotiation) as first-class nodes, or stay clause-only?
  - Options: A) Clause-only (simplest, but flags will be confounded). B) Add counterparty and deal-context covariates only (cheap, partly deconfounds). C) Add performance and market-event nodes (closest to reality, but data mostly does not exist in a contract archive).
  - Recommended default: B, and say in every flag that performance and market events are not modelled.
  - Can research answer it first? partly (a hand-coded sample of 30 to 50 disputes from published decisions could estimate how often the stated cause was wording versus performance).

### R3: The flag has no denominator or exposure time
- Strongest version: "11 of 140 (8%)" is a count of disputes among contracts containing the wording. It says nothing about whether 8% is high. A reader needs the dispute rate for comparable contracts without the wording (the base rate), and for how long each contract has been exposed. A five-year-old contract and a six-month-old contract count equally in the 140. Contracts that never reached the firm again, or ended quietly, look like "no dispute" even if a dispute happened elsewhere. I found no sourced base rate for contracts that end in litigation; the closest was the report summary above, which is not a base rate. (unsourced)
- Evidence: unsourced for the base rate. The point is arithmetic and design, not empirical.
- What would have to be true for it to be wrong: The graph records all executed contracts with dates and tracks each to expiry or dispute (survival analysis with contract-years), so the denominator is real. That is a data-collection promise, not a given.
- Question for Michael (QR.3): Which contracts count in the denominator, and is every flag required to show the baseline dispute rate and contract-years of exposure?
  - Options: A) Count only contracts the firm drafted and later saw (smaller, but defined). B) Count all contracts in the firm's archive, and report dispute rate per contract-year. C) Skip the rate and show only a ranked list of past disputes (no statistics, closer to precedent search).
  - Recommended default: B, with the baseline always shown beside the wording rate.
  - Can research answer it first? partly (survival-analysis methods can be looked up; whether the archive records contract end dates cannot).

### R4: The "triggered-by" edge is a judgment, and meaning moves
- Strongest version: Every number rests on someone deciding which clause caused a dispute. Courts decide the legal question presented, not the cause of the dispute. A clause named in a complaint is not a cause. Also, the same wording gets different treatment by forum and over time. Efforts clauses are a live example: Delaware courts have tended to use "best efforts" and "reasonable best efforts" interchangeably, while practitioners treat them as a ladder, and New York courts look at the totality of circumstances. In sovereign bonds, the pari passu clause was read by New York courts in 2011 in a way the market said it did not mean, after which the clause's risk profile changed overnight. So historical rates can be wrong as soon as an interpretation shifts.
- Evidence:
  - Delaware/New York efforts clauses: https://www.taftlaw.com/news-events/law-bulletins/efforts-covenants-in-delaware-contracts/ and https://www.law.georgetown.edu/georgetown-law-journal/wp-content/uploads/sites/26/2021/03/Thau_Is-This-Really-the-Best-We-Can-Do-American-Courts-Irrational-Efforts-Clause-Jurisprudence-and-How-We-Can-Start-to-Fix-It.pdf (accessed 2026-12-01; secondary and a student note).
  - Pari passu: https://scholarship.law.columbia.edu/faculty_scholarship/1707 and the Choi/Gulati/Scott "black hole" work described at https://www.cambridge.org/core/product/B552F863A9B9A578267FD3A5D807B5D9/core-reader (accessed 2026-12-01).
- What would have to be true for it to be wrong: Labels are made by a reviewer with an audit trail, inter-rater agreement is measured and high, and wording patterns are tagged with governing law so that a shift in interpretation is visible.
- Question for Michael (QR.4): Who is allowed to assign the "triggered-by" edge?
  - Options: A) Only where a court or tribunal states the clause was the basis (clean, but few cases). B) A lawyer confirms each link (credible, slow, costs money). C) A model proposes and a sampled lawyer audit reports an error rate (scales, but errors flow into every figure).
  - Recommended default: A for the demo, B for any firm pilot, and C only once an audit error rate is measured.
  - Can research answer it first? no (needs Michael's call on cost versus credibility; I can only show that inter-rater agreement should be measured).

### R5: Cross-client use is a confidentiality problem regardless of anonymization
- Strongest version: The duty of confidentiality attaches to information relating to the representation, and it is wider than "do not disclose". Under the US Model Rules, 1.6 protects all information relating to a representation, and 1.8(b) bars use to a client's disadvantage without consent; New York's version goes further and bars use for the advantage of the lawyer or a third person; NSW rules allow use of one client's information for another client's benefit only with informed consent. Anonymizing the output may not cure the fact that the firm used client A's matter to produce advice for client B. In Canada, Michael's likely jurisdiction, I could not retrieve the text or commentary of Federation of Law Societies Model Code rule 3.3-1, so the Canadian position is not verified here. Separately, privileged litigation material (strategy, assessments of merit) is a worse input than closed, non-privileged contract text, and the graph's "Dispute" and "Resolution" nodes sit squarely in the privileged zone. Outside counsel guidelines and engagement letters may also restrict secondary use; I found nothing sourced on that. (unsourced)
- Evidence:
  - ABA Model Rule 1.8 comment: https://americanbar.org/groups/professional_responsibility/publications/model_rules_of_professional_conduct/rule_1_8_current_clients_specific_rules/comment_on_rule_1_8.html (accessed 2026-12-01).
  - NY Rule 1.6(a) and NYSBA Op. 991: https://nysba.org/ethics-opinion-991/ (accessed 2026-12-01).
  - NSW Conduct Rules 2015, rule 11: https://legislation.nsw.gov.au/view/whole/html/inforce/2024-08-09/sl-2015-0244 (accessed 2026-12-01).
  - Canadian Model Code (text not verified): https://flsc.ca/wp-content/uploads/2024/05/2024-Model-Code-of-Professional-Conduct.pdf (accessed 2026-12-01).
- What would have to be true for it to be wrong: The governing law-society rules and commentary treat firm-level, de-identified precedent and know-how as outside "use of client information", or each client's engagement terms consent to aggregate learning. Neither is established here.
- Question for Michael (QR.5): What is the legal basis the product will assume for cross-client use?
  - Options: A) Client consent in engagement letters (strongest, but retrofitting old matters is impossible and new consent slows adoption). B) A firm-level determination that aggregate de-identified patterns are firm know-how (cheap, but untested and a regulator may disagree). C) Only use public material and the firm's own non-client work until a ruling or opinion is obtained (safe, limits value).
  - Recommended default: C for the demo; get a written opinion from the relevant law society or ethics counsel before any live firm data.
  - Can research answer it first? partly (the Canadian rule text and any law-society guidance on know-how or AI can be looked up; the decision about risk appetite cannot).

### R6: Anonymization does not protect clients, and provenance click-through defeats it
- Strongest version: The graph keeps clause patterns, deal size band, industry, jurisdiction, governing law, party type, and outcomes. In a niche market those are quasi-identifiers. A rare clause plus a $10M band plus a year plus a forum can match a public docket entry in a few steps. The classic re-identification result is that {ZIP, gender, birth date} alone uniquely identified about 87% of the 1990 US population (later re-estimated at 61 to 63% on 2000 data), which shows that few ordinary attributes can be enough. More important, the section 5 flag says "Sources: 11 disputes, 140 contracts (click through)". If a lawyer can click through to the underlying matters, the system shows the firm's other clients' contracts to whoever is drafting, which is the exact exposure anonymization is meant to prevent. Anonymization-at-build and provenance-on-flag contradict each other, and the overview does not say which wins.
- Evidence:
  - Sweeney paper: https://dataprivacylab.org/projects/identifiability/paper1.pdf (accessed 2026-12-01).
  - Golle re-estimate (61%/63%): https://crypto.stanford.edu/~pgolle/papers/census.pdf (accessed 2026-12-01).
  - EFF note that such results show potential, not certainty, of re-identification: https://eff.org/node/60774 (accessed 2026-12-01).
  - Public contracts can be matched to named companies via SEC exhibits (with redactions of non-material confidential terms): https://SEC.gov/corpfin/announcement/new-rules-and-procedures-exhibits-containing-immaterial (accessed 2026-12-01).
- What would have to be true for it to be wrong: Attributes are coarsened until each combination covers a minimum number of matters (k-anonymity-style cells), and click-through is limited to aggregate statistics or to lawyers who already acted on the underlying matters.
- Question for Michael (QR.6): What can a lawyer see when they click a flag's "sources"?
  - Options: A) Aggregates only, with a minimum cell size below which no flag appears (safest, less persuasive). B) Source detail only for lawyers already conflict-cleared on that matter (workable, needs permissions plumbing). C) Full anonymized text of source clauses (most persuasive, highest re-identification risk).
  - Recommended default: A, with a minimum count of matters per displayed cell set by Michael after seeing real counts.
  - Can research answer it first? partly (k-anonymity thresholds and legal-document de-identification practice can be researched; the threshold is a risk decision).

### R7: Public data rarely links a contract to the clause that caused its dispute
- Strongest version: "Public data is fine for the demo" assumes public data has the shape of the graph. It mostly does not. CUAD gives 510 commercial contracts with 41 hand-labelled clause types (CC BY 4.0), but the sources I saw describe clause labels only and no dispute outcomes. Court opinions describe disputes and quote clauses, but they are the settled-tail-of-the-tail (R1), and rarely include the full contract or counterfactual undisputed contracts. EDGAR gives many contracts, with confidential pricing and some terms redacted, and no outcomes. So a demo on real public data would have thousands of contracts with no disputes and a few dozen disputes without full contract text, linked by hand. That cannot show the statistics (R9) and only shows a retrieval-style lookup. Any demo built on a firm's real data returns to R5.
- Evidence:
  - CUAD size and licence: https://zenodo.org/records/4595826 and https://ieee-dataport.org/documents/cuad-contract-understanding-atticus-dataset-legal-ai-and-contract-review (accessed 2026-12-01). I did not confirm the contracts' origin (EDGAR) from these results.
  - EDGAR redaction rules: https://www.skadden.com/insights/publications/2023/01/guide-to-maintaining-the-confidentiality (accessed 2026-12-01).
  - Dispute-linked public sources: unsourced (no public dataset I found links contract text, causing clause, and outcome together; this is an absence of evidence from a limited search, not proof).
- What would have to be true for it to be wrong: A small set (say 30 to 60) of published decisions with full contract text can be hand-labelled and is persuasive enough to a firm without any statistical claim.
- Question for Michael (QR.7): What does the first demo actually show?
  - Options: A) A clearly labelled synthetic graph with realistic numbers (fast, proves nothing about data). B) A hand-labelled set of public decisions with clause text and the court's stated reasoning (real, small, no statistics). C) A pilot on Firm X's own closed matters under agreement (most convincing, triggers R5 and R6 immediately).
  - Recommended default: B, with an explicit "no statistics at this size" banner; use A only for UI.
  - Can research answer it first? partly (a web search can size how many decisions have usable full text; whether a firm is persuaded is a Michael question).

### R8: Commercial viability is unproven and the moat is weak
- Strongest version: Litigation analytics exists and has consolidated: LexisNexis bought Lex Machina (2015) and Ravel Law (2017); Gavelytics, a seven-year-old state-court analytics company with $5.7M raised, closed in June 2022 for lack of financing and its platform was acquired by Pre/Dicta. Other legal-tech failures show the failure modes: ROSS (data and legal dispute), Atrium (business model), LexisNexis Firm Manager (adoption). None is the same product, so this is an analogy, not proof. Specific to Quantify: (a) one firm's history is a small private dataset, so the data moat is thin and the product is not obviously portable between firms; (b) the buyer is unclear (knowledge management, risk partner, general counsel); (c) a flag that is wrong or missing creates a negligence question the vendor and firm have not priced; (d) partners may reject a tool that says their precedent is risky; billable-hours incentives do not reward fewer disputes (unsourced).
- Evidence:
  - https://techcrunch.com/2017/06/10/venture-backed-ravel-law-sells-to-lexisnexis/ (accessed 2026-12-01).
  - https://www.lawnext.com/2022/06/litigation-analytics-company-gavelytics-is-shutting-down-tomorrow.html (accessed 2026-12-01).
  - https://www.lawnext.com/2024/04/the-five-most-momentous-legal-tech-fails.html (accessed 2026-12-01; this article does not state Gavelytics' cause, the funding reason comes from the shutdown coverage).
  - https://techindex.law.stanford.edu/companies/lex-machina (accessed 2026-12-01).
- What would have to be true for it to be wrong: A named firm commits budget for a specific user (for example, a risk or practice-support partner), accepts the liability framing in writing, and the data needed already exists in a usable form.
- Question for Michael (QR.8): Who is the first paying user and what do they sign?
  - Options: A) The firm's risk or knowledge-management function (access to archives, quiet, slow budget). B) Individual deal partners (fast feedback, no data rights). C) In-house counsel at a client (own contracts, strongest rights over data, smaller archive per buyer).
  - Recommended default: C is worth a look because the client owns its contracts and disputes, which removes R5; A if Firm X must be the demo partner.
  - Can research answer it first? partly (what in-house teams buy now and how contract-analytics vendors price is researchable; Michael's relationships are not).

### R9: One firm cannot power the headline feature
- Strongest version: The namesake is comparing two wordings by track record. With dispute rates around 8% versus 4%, a two-proportion test at 80% power and 5% significance needs about 550 contracts per wording (my calc). Any further stratification by deal size, industry, jurisdiction or counterparty (the overview's own caveat) multiplies cells and divides counts. The firm's contracts are also clustered (same templates, same repeat counterparties), so they are not independent and the effective sample is smaller than 140. Add many patterns tested at once and false flags are certain unless corrected for multiple comparisons.
- Evidence: Arithmetic (my calc). The Wilson interval for 11/140 is about 4.4% to 13.5% (my calc), so the overview's "4% to 14%" is arithmetically fine, but it covers sampling noise only. Wilson is a sensible default for small proportions: https://arxiv.org/pdf/2109.02516 (accessed 2026-12-01).
- What would have to be true for it to be wrong: Effects are large (for example 20% versus 2%), or the system pools across firms or uses hierarchical (partial-pooling) estimates, so small cells borrow strength from related patterns.
- Question for Michael (QR.9): What is the minimum evidence below which no flag is shown?
  - Options: A) Hard suppression below a set number of disputes and contracts (honest, many wordings never flagged). B) Show with a wide interval and an "insufficient data" label (more coverage, risk of over-reading). C) Pool across firms or into broader clause families (more power, needs more data sharing and loses specificity).
  - Recommended default: A, with the threshold set after seeing real counts in the demo data.
  - Can research answer it first? partly (power and hierarchical-model approaches can be researched; the threshold is a product-risk choice).

### R10: Confounding, clause interactions and feedback loops
- Strongest version: Clauses are chosen because deals are risky: a strong protective clause appears in difficult deals, so it will show a high dispute rate and look harmful (confounding by indication). A tool that then steers lawyers away from protective wording would be perverse. Clause interactions (an uncapped indemnity beside a narrow cap, or "best efforts" beside an express exclusivity right) mean a single-clause pattern is the wrong unit. Negotiation history (who conceded what) is absent. And once the firm uses the flags, drafting changes, so the future data differ from the past data the rates came from.
- Evidence: unsourced (statistical reasoning; standard confounding and Goodhart-style feedback). The overview concedes confounding in 8.1 and 5 ("not yet adjusted for") but does not say how adjustment would work.
- What would have to be true for it to be wrong: The product only presents past cases and their reasoning (no rate, no ranking, no recommendation), so no causal reading is invited.
- Question for Michael (QR.10): Does v1 ship wording-versus-wording comparison, or only a description of past disputes tied to a pattern?
  - Options: A) Descriptive only: show past disputes and the court's reasoning, no comparative rate. B) Stratified comparison within deal context where counts allow. C) Full adjusted model with interaction terms.
  - Recommended default: A for the demo and the first pilot; B once R9's threshold is met.
  - Can research answer it first? no (it is a scope decision; research can only estimate sample needs).

### R11: "Not graph-RAG" may be a label, not a distinction
- Strongest version: Stripped down, the core computation is: map each clause to a pattern, then count disputes by pattern and context and compute an interval. That is a group-by over a table, which needs no graph database. The "resembles" step is nearest-neighbour matching on embeddings, which is retrieval. The explanation ("why you should care") will be produced by a language model reading source passages, which is retrieval-augmented generation. So the system is retrieval plus statistics plus generated text, and the graph is a storage choice. The distinction the overview wants (structure is computed over, not fed to a chatbot) is real in principle, but only if some computation actually uses graph structure (multi-hop paths, clause co-occurrence, connected counterparties) that a table cannot do. The strawman graph (section 9) has only shallow, tree-like edges.
- Evidence: unsourced (design argument). I did not research graph-RAG literature within the search budget.
- What would have to be true for it to be wrong: There is a specified query that needs graph traversal (for example, risk from clause combinations or counterparty networks), and the "triggered-by" edge carries evidence that affects the computation.
- Question for Michael (QR.11): Do you want the "not graph-RAG" line kept in the pitch, and if so what test makes it true?
  - Options: A) Drop the phrase; define the product by what it outputs (rates, intervals, provenance). B) Keep it, and require at least one headline query that uses graph structure. C) Build relational tables first and move to a graph only if a query needs it.
  - Recommended default: C, and reword the pitch per A.
  - Can research answer it first? partly (what graph-structure queries have value in contract risk can be searched; the pitch wording is Michael's).

### R12: LLM extraction is itself a disclosure
- Strongest version: Section 6C assumes AI models do the extraction and linking. Sending client contracts and dispute files to a model provider is a disclosure to a third party. ABA Formal Opinion 512 (2024) is reported to say lawyers should get informed consent before putting information relating to a representation into self-learning generative AI tools, even in a closed firm system, and that boilerplate consent is not enough; one commentary argues this is narrower than it sounds. So the build step may need client consent before the graph exists, which hits R5 earlier than the overview assumes.
- Evidence: secondary summaries only, not the opinion text: https://www.americanbar.org/groups/litigation/resources/newsletters/ethics-professionalism/generative-ai-lawyers-part-2-maintaining-confidentiality/ and https://jolt.law.harvard.edu/digest/ai-confidentiality-and-the-stratified-legal-profession (accessed 2026-12-01). Opinion text: https://lprb.mncourts.gov/Pages/Formal Opinion 512 - Generative Artificial Intelligence Tools.pdf (accessed 2026-12-01; not read in full).
- What would have to be true for it to be wrong: Extraction runs on infrastructure the firm controls, with no retention or training, and the applicable Canadian guidance accepts that arrangement without client consent.
- Question for Michael (QR.12): Where may a language model read client documents?
  - Options: A) Only on firm-controlled or self-hosted models (strongest, higher cost and weaker models). B) A vendor API under a zero-retention contract plus client consent (better models, consent friction). C) Public documents only until the firm agrees otherwise.
  - Recommended default: C for the demo, A for any pilot.
  - Can research answer it first? partly (current Canadian law-society AI guidance can be looked up; the vendor-risk choice is Michael's).

## Weak spots in the overview's own claims

### "Anonymization is done when the graph is built" (section 7, workstream E)
- The weakness: It treats anonymization as a technical step that resolves confidentiality. Two problems. First, the use of one client's matter to advise another is the issue, and removing names does not obviously cure it (R5). Second, anonymized outputs of a small, niche population can be re-identified from a few attributes and public dockets, and the section 5 "click through" provenance reverses the protection (R6). "Confidentiality problems can be worked out" is a hope, not a decision.
- Suggested rewording: "The graph stores clause-level patterns and outcomes. Before any client data is used, we decide (a) the legal basis for cross-client use, (b) the minimum cell size for anything displayed, and (c) what provenance a lawyer may see. Until then, only public or firm-own data."
- Decision needed: QR.5, QR.6.

### "The graph stores clause-level patterns and outcomes" (section 7, section 9)
- The weakness: Clause patterns omit counterparty behaviour, performance failures, market shocks, negotiation history and clause interactions (R2, R10). The "Deal context" node is static. The system can honestly claim to describe wording in past disputes, not to predict which wording prevents disputes.
- Suggested rewording: "The graph records which clause patterns appeared in disputes, with deal context. It does not model performance, market events or negotiation history, and every flag says so."
- Decision needed: QR.2, QR.10.

### Section 5 example flag
- Confidence interval: "about 8%; roughly 4% to 14%" matches a binomial interval on 11/140 (my Wilson calc: about 4.4% to 13.5%), but it reflects only sampling noise. It ignores clustering by template and counterparty, label error from R4, and unobserved contracts. Presenting it as "95% confidence" implies more than it supports.
- "Identified as a cause": Passive voice hides who identified it (court, lawyer, model). Section 9's edge stores this, but the flag text drops it. It also sits oddly beside section 4's "not a causal verdict".
- Missing denominator: There is no baseline dispute rate for comparable contracts without the wording, no contract-years of exposure and no treatment of contracts still running (R3). 8% could be below or above the norm.
- Loss figures: The flag shows a low, high and median of recorded losses while its own caveat says most disputes settled with undisclosed amounts. The median is then computed from a biased minority (R1) and should state how many of the 11 had a recorded figure.
- Comparison: The alternative wording line needs about 550 contracts per arm to separate 8% from 4% (R9, my calc).
- Suggested rewording: "Of 140 contracts with this wording (total exposure [X] contract-years), 11 had a later dispute that [a court / a reviewing lawyer / the model] attributed to this clause; the rate for comparable contracts without it is [y]. Interval covers sampling error only. Amounts are known for [k] of the 11."
- Decision needed: QR.1, QR.3, QR.4, QR.9.

### "Public data and public contracts are fine for the demo" (section 7)
- The weakness: Public sources split into contracts without outcomes and outcomes without full contracts (R7). A demo on them either relies on hand-linking a handful of cases or fakes the statistics. "Fine" is not established.
- Suggested rewording: "The demo uses a small hand-labelled set of public decisions with full clause text to show provenance and reasoning. It makes no statistical claims."
- Decision needed: QR.7.

### "Not graph-RAG" (section 4, section 7)
- The weakness: The statistics are table operations, the similarity step is retrieval, and the explanation is generated from retrieved passages (R11). The phrase currently describes an intention, not a testable property.
- Suggested rewording: "Quantify computes rates and intervals over labelled contract and dispute records, and shows the source passages behind each number. A language model may write the explanation, but it does not produce the numbers."
- Decision needed: QR.11.

### "Output is an approximation with a confidence interval" (sections 3, 4, 7)
- The weakness: A confidence interval conveys a precision that the data cannot support given selection, label error and confounding. A lawyer may read "4% to 14%" as the likely range of true risk. An uncertainty range that is not the real uncertainty is a hazard, not a caveat.
- Suggested rewording: "Where counts are too low or labels too uncertain, show no number. Otherwise show the interval together with the list of what it does not cover."
- Decision needed: QR.9.

### "Graph design and product architecture are separate tracks" (section 7)
- The weakness: The product question (what a lawyer sees at drafting time) determines how much provenance, how fine a pattern, and what minimum counts are acceptable, so it constrains the graph. If provenance must be click-through, anonymization changes (R6). Treating them as separate hides this dependency.
- Suggested rewording: "Graph design and product architecture are developed separately but share three fixed interfaces: what a flag shows, what provenance is visible, and the minimum evidence for a flag."
- Decision needed: QR.6, QR.9.

## Not checked or weak in this document
- Canadian confidentiality rule text (FLSC Model Code 3.3-1 and provincial commentary) was not retrieved; the Canadian position is open.
- Most sources are search-engine summaries of secondary commentary, not primary documents. The ABA Opinion 512 text, the Lumineau-Oxley paper, Adams's efforts study and the ICC/AAA statistics were not read in full.
- No sourced base rate for contracts that end in litigation, and no sourced share of contract disputes that end in confidential arbitration, was found.
- I did not research graph-RAG literature, hierarchical-model methods, or any competitor in contract (as opposed to litigation) analytics.

## What this changes in the overview

Added by the orchestrating session, 2026-12-01. These are proposals for Michael to approve, not edits already made: the overview is unchanged.

1. **Section 5 (example flag):** add the denominator and time basis ("140 contracts *observed for N contract-years*, from source S"), relabel "identified as a cause" with its evidence grade (court finding, pleaded or inferred), and state that public-data intervals reflect sampling noise only. Otherwise the walk-through teaches the overclaim it warns against (R3, R4).
2. **Section 7, "public data is fine for the demo":** add "for permission; feasibility depends on how many contract-to-dispute pairs public sources actually link" (R7). Make the demo's claim descriptive unless a complete denominator exists (`ask-first.md` items 3 and 4).
3. **Section 7, "anonymization is done when the graph is built":** extend to "and holds at display time". Provenance click-through must respect cell-size or conflict limits (R6). Note separately that ingestion and cross-client *use* need their own legal basis, which anonymization doesn't supply (R5, R12).
4. **Section 7, "confidentiality problems can be worked out":** keep it, but add a hard gate: no firm client data enters the graph before a written ethics opinion (R5).
5. **Section 8 risks:** add four. (a) No denominator or exposure time. (b) Post-signing drivers (performance, counterparty, market shocks) are outside the graph (R2). (c) One firm's history may be too small for wording comparisons (R9, roughly 550 contracts per wording, an unsourced calculation). (d) Feedback: flags change drafting, which changes future data (R10).
6. **Section 9 strawman:** put governing law into pattern identity for law-sensitive clause families. Add party role, the evidence grade on `triggered-by`, and a record of which sources were searched before a contract is called "no dispute" (R4, Q11.5, Q4.4).
7. **Sections 4 and 7, "not graph-RAG":** define it by what is computed (counts and estimates over typed edges, never an LLM-written answer from retrieved text), or drop the label (R11).
8. **Section 1 (pitch):** "roughly what exposure it carries" promises dollars that the demo can't support. Phrase the demo-stage pitch as evidence and provenance first, with the number arriving with firm data (R1).
