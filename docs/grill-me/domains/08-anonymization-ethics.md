# 08 Anonymization, confidentiality and ethics

Not legal advice. Every "what the rules say" item below needs confirmation by a qualified legal-ethics adviser in the firm's own jurisdiction before any real client data is used. All access dates are 2026-12-01. Several primary sources (ABA, LSO, FLSC pages) returned HTTP 403 to the fetch tool, so rule text below comes from secondary copies and is marked as such.

## Top 3

1. **Q8.1** What "anonymized" must mean in testable terms (the defensibility bar). Everything else is built against it.
2. **Q8.2** Raw client documents are processed before the graph is anonymized. Section 7 settles *that* anonymization happens at build time, not whether the build step itself is allowed. This is the one worth reopening.
3. **Q8.7** Whether the firm's engagement letters and clients' outside counsel guidelines (OCGs) permit derived patterns at all. A technically perfect anonymization can still breach a contract.

## What we already know

- **Rule text on hypotheticals is a close analogue.** ABA Model Rule 1.6 comment [4] lets a lawyer discuss a matter hypothetically if there is "no reasonable likelihood" the listener can identify the client or situation (copy of the rule in Massachusetts: https://www.mass.gov/supreme-judicial-court-rules/rules-of-professional-conduct-rule-16-confidentiality-of-information, accessed 2026-12-01; commentary: https://minnlawyer.com/2022/10/25/quandaries-quagmires-the-hypothetical-exception-to-client-confidentiality/, accessed 2026-12-01). The test is about identifiability of client or situation, not about removing names alone.
- **Former-client information.** Rule 1.9(c) bars *use* to a former client's disadvantage unless the information is "generally known", and bars *disclosure* regardless. "Generally known" is not defined in the Model Rules, and state opinions say publicly available is not automatically generally known (summary: https://www.abajournal.com/magazine/article/ethics_opinion_makes_confidentiality_exception_for_generally_known_info and Michigan RI-377 https://michbar.org/opinions/ethics/numbered_opinions/RI-377, accessed 2026-12-01). Rule 1.8(b) is the current-client equivalent; its comments say use that does not disadvantage the client is not barred (https://www.americanbar.org/groups/professional_responsibility/publications/model_rules_of_professional_conduct/rule_1_8_current_clients_specific_rules/comment_on_rule_1_8.html, accessed 2026-12-01, via search snippet).
- **ABA Formal Opinion 512 (generative AI).** Secondary summaries say it ties AI use to Rules 1.1, 1.4 and 1.6, and treats informed consent as needed before client information goes into a self-learning tool whose output could reach others; boilerplate consent in an engagement letter is insufficient (https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/ and https://lprb.mncourts.gov/Pages/Formal%20Opinion%20512%20-%20Generative%20Artificial%20Intelligence%20Tools.pdf, accessed 2026-12-01; I did not read the full opinion). Other commentary argues consent is not required for all vendor processing; Florida 24-1 recommends consent, and NC 2024 FEO 1 requires the lawyer to be satisfied about security (https://www.ncbar.gov/for-lawyers/ethics/adopted-opinions/2024-formal-ethics-opinion-1/, accessed 2026-12-01). Opinion 477R sets a "reasonable efforts" security standard scaled to sensitivity (https://www.abajournal.com/magazine/article/ethics_secure_client_communications, accessed 2026-12-01).
- **No opinion found** that says anonymized or aggregated client data is outside Rule 1.6, or that blesses a firm building a model or database from client files. Rule 1.6 covers "information relating to the representation", which is broad. Treat this as an open question for an ethics adviser (searches on 2026-12-01 found nothing direct).
- **Canada.** LSO Rule 3.3-1 requires "strict confidence" for all information concerning the client's business and affairs, with limited exceptions (text as reproduced at https://ecampusontario.pressbooks.pub/externship2022/?p=97, accessed 2026-12-01, secondary). I could not confirm whether the LSO/FLSC commentary has a hypotheticals safe harbour like ABA comment [4]. The LSO's April 2024 generative-AI white paper flags confidentiality leakage as a key concern (https://www.osler.com/en/insights/updates/law-society-of-ontario-publishes-guidance-for-licensees-with-respect-to-the-use-of-generative-ai/, accessed 2026-12-01).
- **UK.** SRA Code paragraph 6.3: keep the affairs of current and former clients confidential; the guidance calls it an unqualified duty, not just "reasonable steps"; information barriers are the default structural answer to former-client conflicts (https://www.sra.org.uk/solicitors/guidance/ethics-guidance/confidentiality-client-information/, accessed 2026-12-01).
- **Canadian privacy law.** The OPC's 2026 Loblaw finding frames anonymization as ruling out a "serious possibility" of re-identification (not zero risk), puts the burden on the organization, and weighs data characteristics, technique, and who could access the data (https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2026/pipeda-2026-001/, accessed 2026-12-01, via search summary). The OPC also said de-identification alone is generally insufficient without added safeguards (https://priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-federal-institutions/2022-23/pa_20230529_phac, accessed 2026-12-01). Quebec's anonymization regulation (in force 2024-05-30) requires a defined purpose, a prior re-identification risk analysis, and periodic review; anonymization must be irreversible (https://www.fasken.com/en/knowledge/2024/05/data-anonymization-under-law-25, accessed 2026-12-01). Bill C-27's status is unverified (unsourced: I believe it lapsed in January 2025).
- **EU/UK GDPR.** WP29 Opinion 05/2014 tests anonymity by singling out, linkability and inference, and notes that anonymizing is itself processing (https://ec.europa.eu/justice/article-29/documentation/opinion-recommendation/files/2014/wp216_en.pdf, accessed 2026-12-01). New EDPB anonymisation guidelines exist (https://www.edpb.europa.eu/system/files/2026-09/edpb_guidelines_202602_anonymisation_v1_en_0.pdf); the PDF would not parse and sources conflict on draft vs adopted status, so verify before relying on it.
- **Technical limits.** Redaction of names is weak; quasi-identifiers (dates, amounts, industry) link records to outside data (https://news.bloomberglaw.com/legal-ops-and-tech/ai-identification-means-anonymization-isnt-a-safe-legal-harbor and https://arxiv.org/pdf/2007.01688, accessed 2026-12-01). k-anonymity degrades with many attributes and can still leak attributes (https://arxiv.org/pdf/2007.00765, accessed 2026-12-01). These were designed for tables of people; none of the sources tested contracts or disputes between companies (gap).
- **Contract layer.** Engagement letters, OCGs, vendor and pilot agreements are where AI data terms sit; OCGs increasingly ban uploading client data to systems that may train models (https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-december/how-protect-law-firm-data-era-gen-ai/, accessed 2026-12-01, via search snippet). I found no source on whether anonymized derivatives escape those bans (gap).

## Questions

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
- Evidence: https://resourcehub.bakermckenzie.com/en/resources/global-attorney-client-privilege-guide/north-america/canada/topics/07---artificial-intelligence (accessed 2026-12-01, only seen as a search result, not read).

### Q8.9: Is the first product single-firm only, or does it pool across firms?
- Why it matters: Single-firm keeps data under one firm's duties and clients. Pooling gives far larger samples (the main statistical problem, risk 3) but moves client-derived data across firms, so each firm has to be sure no other firm's use disadvantages its own clients, and a breach affects several firms.
- Decision it unlocks: Tenancy and data architecture, the legal contracts between firms and Quantify, and the commercial model.
- Options: A) Single-firm graphs only, no sharing. Trade-off: small samples per firm. B) Single-firm graphs plus sharing of aggregate statistics only (counts, intervals) under a contract. Trade-off: more sample, needs thresholds, and each firm's consent. C) Full pooling into a shared graph. Trade-off: best statistics, highest confidentiality exposure and hardest to sell to a firm's general counsel.
- Recommended default: A for the demo and first firm; keep B as the roadmap. Pooling should not be designed in until the first firm's ethics review has been passed.
- Depends on: Q8.1, Q8.7; domain 10, domain 7 (how much sample the statistics need), domain 9.
- Can research answer it first? partly (the landscape session may show how others, such as benchmarking or insurer data pools, handle this); the choice is Michael's.
- Evidence: none found.

### Q8.10: What conditions must the AI models and vendors meet when they touch raw client text?
- Why it matters: Extraction and labelling (domain 5) will send contract and litigation text to models. Opinion 512 ties this to Rules 1.1, 1.4, 1.6, and the OCG trend is to ban training on client data. A single vendor default (retention, training, logging) can break the firm's duty.
- Decision it unlocks: The approved-model list, deployment mode (local, private cloud, API) and the contract terms required.
- Options: A) Local or firm-tenant models only for firm data. Trade-off: weaker models, more infrastructure. B) Commercial APIs under zero-retention, no-training, data-residency terms, vetted per firm. Trade-off: better models, firm must accept vendor risk. C) Public APIs, allowed for public-data demo only. Trade-off: cheap and fast, strictly separate from firm data.
- Recommended default: C for the demo, B for the first real firm with written terms, A where the firm or a client's OCG demands it.
- Depends on: Q8.2; domain 6 (AI models), domain 3.
- Can research answer it first? yes (current vendor zero-retention and no-training terms are checkable); the landscape session may cover model choice.
- Evidence: https://www.ncbar.gov/for-lawyers/ethics/adopted-opinions/2024-formal-ethics-opinion-1/ (accessed 2026-12-01).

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
