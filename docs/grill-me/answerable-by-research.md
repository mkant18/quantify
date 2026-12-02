# Answerable by research: close these before interviewing Michael

Compiled 2026-12-01 from `domains/01` to `11` and `red-team.md`. Purpose: tell the landscape session (`prompts/01-landscape-research.md`, lanes 1 to 7, outputs in `docs/research/`) or a follow-up pass what to settle BEFORE the interview, so Michael is never asked something a search could answer.

Rule: for "partly" questions, research closes the factual half and Michael decides the rest. Do not ask Michael the factual half; put the finding into the question's options or default instead.

Id notes: red-team questions are written QR.n and map to R n in `red-team.md` (QR.1 = R1 and so on). "Prompt 01 lane" names are from that prompt's lane list (L1 products, L2 why not done, L3 datasets, L4 labelling vendors, L5 graph and stats, L5b AI models, L6 delivery, L7 regulatory). Coverage is judged from lane titles and the domain files' own pointers, not from a finished run.

## Research first (blocks the interview)

### 1. Size the real public contract-to-dispute pairs, and how to find them
- Serves: Q2.3, Q3.1, Q3.3, Q3.4, Q4.4, Q5.3, Q5.11, Q11.1, Q11.3, Q11.4, Q11.11, QR.7, and the default in Q2.4, Q2.12, Q10.3.
- Look up:
  - Dispute-first: draw a random sample of 100 to 200 CourtListener/RECAP federal complaints and opinions in contract cases (nature-of-suit 190 and similar, business contract keywords). Count how many (a) attach the contract as an exhibit, (b) quote the disputed clause, (c) name parties and date well enough to find the EDGAR filing. Check RECAP attachment handling and coverage on the CourtListener data-coverage wiki and the RECAP bulk and API pages (the bulk page does not list RECAP documents).
  - Contract-first: sample EDGAR EX-10 and EX-2 exhibits (full-text search plus MCC metadata) and match parties against dockets and 10-K "Legal Proceedings" text. Record match rate and noise.
  - Known sets: Delaware Chancery merger-agreement cases (hand-built seed candidate), any published EDGAR-to-docket linkage (search arXiv, SSRN, ACL Anthology, Stanford CodeX, Atticus, Lex Machina/Docket Alarm/Trellis methodology notes), and SEC litigation releases and arbitration awards with the contract attached.
  - Also count by governing law, contract type and clause family so Q2.4, Q10.3 and Q11.3 get real volumes.
  - Share of public contract disputes that report a dollar amount (Q2.10).
- Result changes: if the attached-contract rate is above roughly 10 to 20 percent, dispute-first (Q3.1 option A) becomes a real scale path, so the default C (hand-built seed) gets a funded A follow-on. If under a few percent, C is the only default and Q2.3 should lead with the labelled hybrid. If fewer than about 30 usable pairs exist for any one clause family, Q2.4 must default to a narrow slice and QR.7 default to "show case structure, not a rate".
- Prompt 01 coverage: partly (L3 datasets, L2 why not done). The empirical sampling (counting attachments, match rates) is probably NOT covered; make it an explicit task.

### 2. Licence terms for the data sources, read from the primary text
- Serves: Q3.2, Q3.4, Q3.8, Q3.12, Q4.2, Q11.7.
- Look up (full text, not search summaries):
  - CUAD: the Zenodo and Atticus licence (card says CC BY 4.0) and the origin of its contracts (EDGAR claim comes only from secondary summaries).
  - Stanford Material Contracts Corpus: full CC BY-NC-SA 4.0 notice, any commercial-use contact or terms, and whether ShareAlike reaches derived labels, embeddings and graph outputs (needs a lawyer for the last part; research gets the licence text and any author statement).
  - LEDGAR: licence of the dataset and of the LexGLUE/other redistributions (not stated in sources opened).
  - Pile of Law per-subset licences; Caselaw Access Project (CC0 only stated by mirrors; get Harvard LIL primary terms).
  - CourtListener: the Public Domain Mark scope for bulk opinions versus RECAP documents and any API/AI terms.
  - CanLII: current terms of use (fetch returned 403), whether a research or commercial licence exists, and the outcome of CanLII v. Caseway (settled March 2026 per one report; verify).
  - SEDAR+ bulk-access terms; UK National Archives re-use licence and BAILII terms; SEC EDGAR reuse (page lists none).
  - italaw terms (403 earlier) and Jus Mundi/ICC publication terms and the 2026 ICC Note.
  - PACER bulk/resale position; prices and AI-use clauses of paid sources (Lex Machina, Docket Alarm, Trellis, Westlaw/Lexis/Bloomberg) for Q3.12.
  - SALI LMSS licence (CC BY-ND) and what extending it means.
- Result changes: if MCC is NC-only with no carve-out, Q3.2 default A (raw EDGAR, CUAD, CourtListener) stays and MCC is benchmark only. If CUAD's licence or contract provenance differs from CC BY, drop it from the commercial-safe list. If CanLII has no research licence, Q3.8 defaults to US-only and Q11.7 drops CanLII. If a paid source allows AI use at an affordable price, Q3.12 option B becomes live.
- Prompt 01 coverage: partly (L3). Several of these pages blocked the domain agents (403); flag the pages as "fetch via a different route or record as unverified".

### 3. Law-society rules on cross-client use and AI vendor processing (Canada, US, UK)
- Serves: Q8.1, Q8.2, Q8.4, Q8.5, Q8.7, Q8.8, Q8.9, Q8.13, Q3.11, Q6.1, Q6.2, Q9.4, Q9.6, Q9.9, Q1.11, QR.5, QR.6, QR.12.
- Look up primary texts (domain agents only reached secondary copies; ABA, LSO and FLSC pages returned 403):
  - Canada: FLSC Model Code of Professional Conduct, r. 3.3-1 and commentary (confidentiality, "know-how" use), r. 3.4 conflicts and the former-client and information-barrier rules; Law Society of Ontario, BC, Alberta and Barreau du Quebec AI guidance; Quebec confidentiality and Law 25; OPC Loblaw 2026 finding and PIPEDA anonymization test; privilege treatment of AI-processed material (Baker McKenzie guide was seen only as a search result).
  - US: ABA Formal Opinion 512 full text (Rules 1.1, 1.4, 1.6, 1.8(b)), state variants (New York 1.8 wording), and the state bar opinions on AI vendors and informed consent.
  - UK/Australia: SRA confidentiality and AI guidance, Law Society of England and Wales, NSW rules (the red-team cites NSW allowing use in some circumstances; verify).
  - Cross-client precedent: how benchmarking, know-how and insurer data pools are treated; how Harvey, Luminance, DraftWise handle cross-customer learning and consent.
  - Vendor terms (zero retention, no training, region) for Anthropic, OpenAI, Azure OpenAI, Google (Q8.10, Q6.2).
- Result changes: if the rules require informed client consent for any cross-client use of confidential information even when anonymized, QR.5 and Q8.9 default to single-firm graph only and Q9.6 drops pooling. If in-region processing is only a selling point (not a rule), Q6.2 moves from "hard requirement" to "option". If vendor zero-retention API terms satisfy the guidance, QR.12 and Q8.2 default to "approved API with contractual no-training" instead of self-hosted only.
- Prompt 01 coverage: partly (L7 regulatory scan). It will likely again hit 403s; instruct it to quote primary text or mark "secondary only".

### 4. Base rates: how often contracts end in dispute, and how many disputes stay confidential
- Serves: QR.1, QR.3, QR.9, Q3.3, Q4.4, Q5.11, Q7.1, Q7.3, Q7.4, Q7.5, Q7.14, Q11.8, Q2.10.
- Look up:
  - Share of commercial contracts that reach litigation, arbitration or a written claim (any empirical study: Lumineau-Oxley, Macaulay-style surveys, World Justice Project, Fortune 1000 surveys, Queen Mary and Corporate Counsel studies, Cornell/Eisenberg style litigation-rate work).
  - Share of commercial disputes resolved by confidential settlement, mediation or arbitration; ICC and AAA/ICDR caseload and publication rates; share of arbitral awards ever published; Priest-Klein selection effect and its magnitude.
  - Settlement-amount reporting rates (what share of public decisions show a dollar figure; sample a few hundred opinions).
  - Whether anyone has measured observed versus latent dispute rates.
- Result changes: if public dockets capture only a small minority of disputes (the red-team expected this but found no figure), Q3.3 default B (conditional statistics only, no dispute rate) is hardened and QR.3 defaults to "no baseline rate on public data". If a usable published base rate exists, the headline can show a sourced reference rate and Q7.1 gains a defined estimand.
- Prompt 01 coverage: partly (L2 why not done). Likely has no sourced figure; make it explicit.

### 5. Prior art and incumbents (does anyone already sell clause-to-dispute analytics?)
- Serves: Q10.1, Q10.4, Q10.5, Q10.10, Q10.11, Q10.12, Q9.6, Q2.5, QR.8, QR.11, Q1.3, Q1.7.
- Look up: Lex Machina, Solomonic, Pre/Dicta, Theo, Gavelytics history, Harvey, Legora, Spellbook, LegalOn, Luminance, DraftWise, Litera Kira, Ironclad; pricing structures, API terms, cross-customer learning, whether any holds clause-level outcome labels; funder buying behaviour; Law360 pushback article on per-seat pricing; Altman Weil alternative-fee share.
- Result changes: if a competitor already links wording to outcome, QR.8 and Q10.4 (moat) reframe; if none, the "unsourced" absence claim in `10-business-liability.md` can be cited. Pricing evidence fixes Q10.5 options.
- Prompt 01 coverage: yes (L1, L2).

### 6. Labelling feasibility and costs
- Serves: Q3.6, Q5.1, Q5.2, Q5.5 to Q5.10, Q5.14, Q6.3, Q6.4, Q6.8, Q2.7, Q1.12.
- Look up: CUAD annotation protocol, cost and agreement; ContractEval tables (domain agent did not read the tables); current LLM scores on CUAD; any dispute-to-clause or causation-extraction dataset (arXiv 2308.11462 related); inter-annotator agreement on skewed legal labels; legal labelling vendors (Scale-AI-for-law question) and price per hour; hand-code 10 to 20 judgments to see how specifically courts name the clause (Q5.14, R2: 30 to 50 disputes).
- Result changes: gold-set size and cost in Q5.8 and the accuracy gates in Q5.10 and Q6.8; whether Q5.14 coarse (clause-family) labelling is the only workable default.
- Prompt 01 coverage: yes (L4, L5b), except the hand-coded judgment sample.

### 7. Delivery and architecture facts
- Serves: Q2.11, Q9.1 to Q9.3, Q9.5, Q9.7, Q9.10, Q9.11, Q3.9, Q4.12, Q10.11.
- Look up: Office.js add-in effort and event limits, Google Docs add-on triggers (Docs edit event not confirmed), iManage and NetDocuments API scopes and bulk-export terms (NetDocuments not found), Apache AGE versus Neo4j versus Memgraph at demo scale and licensing, SOC 2/ISO attestations competitors hold, how competitors present flags and mark up.
- Result changes: whether a Word add-in fits the demo budget (Q2.11, Q9.1); whether Postgres-first is safe (Q9.5, Q4.12).
- Prompt 01 coverage: yes (L6); NetDocuments and Ironclad likely missed.

### 8. Statistics method checks and everything else
- Serves: Q7.2, Q7.3, Q7.7 to Q7.12, QR.9, QR.10, Q1.4, Q1.8.
- Look up / compute: Wilson vs Jeffreys vs Clopper-Pearson at n 20 to 300 and 0 to 15 events; Newcombe or exact two-proportion intervals; empirical-Bayes and FDR for scanning hundreds of patterns; survival and exposure-time methods; pharmacovigilance and credibility thresholds; risk-communication and alert-fatigue literature.
- Result changes: Q7.2 and Q7.12 defaults; whether partial pooling alone covers Q7.9 without explicit FDR.
- Prompt 01 coverage: yes (L5), but the small simulation of interval choices is probably not.

## Research can close entirely (yes)

| id | what to look up |
|---|---|
| Q2.3 | Count public contract-dispute pairs: RECAP/CourtListener exhibits, SEC litigation, arbitration awards (Task 1) |
| Q2.10 | Share of public contract disputes that report an amount; litigation datasets, award repositories |
| Q2.11 | How comparable products are delivered; effort of an Office add-in |
| Q3.4 | How often opinions quote the clause; full italaw terms; what Jus Mundi permits |
| Q3.7 | Fraction of EX-10 exhibits redacted, by sector |
| Q3.12 | Price and list data providers with their AI-use terms |
| Q4.2 | CUAD category list against candidate clause types; LMSS clause classes and CC BY-ND implications |
| Q5.4 | Availability of public pleadings, awards and settlement terms |
| Q5.6 | CUAD type list, LEDGAR label noise, coverage of dispute-relevant clauses |
| Q5.7 | Agreement metrics on skewed legal labels; reference rates |
| Q5.9 | Current LLM-on-CUAD and long-document causation benchmarks |
| Q6.6 | Embedding shortlist, licences, MLEB-style comparisons (local test still needed) |
| Q6.11 | Unit prices and batch discounts for candidate models |
| Q7.2 | Interval coverage at n 20 to 300, 0 to 15 events: Jeffreys vs Wilson |
| Q7.3 | Method choice for censoring; how often public contracts carry term and termination dates (partly) |
| Q7.9 | Multiplicity control and empirical-Bayes behaviour; is a hierarchical model enough without FDR |
| Q7.11 | Risk-communication guidance on uncertainty formats (lawyer reaction partly needs user tests) |
| Q7.12 | Standard two-proportion comparison methods; small-sample choices (Newcombe, exact) |
| Q8.10 | Current vendor zero-retention and no-training terms |
| Q8.11 | Privacy statutes and regulator guidance (PIPEDA, Law 25, GDPR, CCPA etc.) |
| Q9.3 | Google Docs add-on capabilities; Ironclad and other CLM extension APIs |
| Q9.5 | Benchmarks at our scale; AGE maturity; Neo4j licensing; Memgraph managed options |
| Q9.7 | iManage and NetDocuments API terms, partner requirements, service-account bulk access |
| Q9.11 | Attestations competitors hold; LLM vendor API-level security offers |
| Q10.5 | Competitor pricing: Lex Machina, Harvey, Pre/Dicta, Kira/Luminance; Law360 article |
| Q10.10 | Funder buying behaviour, price points, clause-level data use |
| Q10.11 | Incumbent integrations and partner programmes; Litera and Harvey add-in capabilities |
| Q11.6 | Distribution of governing-law clauses in EDGAR exhibits; CUAD Governing Law label |
| Q11.7 | Current CanLII terms, TNA licence conditions, Canadian courts' own open publication terms |

## Research narrows, Michael decides (partly)

Not listed: questions marked "no" (Q1.5, Q1.9, Q2.9, Q2.14, Q3.10, Q4.8, Q4.10, Q4.13, Q5.13, Q6.14, Q7.15, Q8.12, Q9.8, Q9.12, Q11.2, Q11.10, QR.4, QR.10). Q1.10 is "no" for the decision, partly for the factual point shown below.

| id | research half | Michael's half |
|---|---|---|
| Q1.1 | Vendor positioning by role | Which role decides at target firm |
| Q1.2 | Competitor moment mapping | Which moment hurts most |
| Q1.3 | How playbook tools present fallbacks | What lawyers do with a flag |
| Q1.4 | Alert-fatigue literature | Cap, tested with lawyers |
| Q1.6 | CHI traceability evidence | How much detail is enough |
| Q1.7 | How playbook tools track overrides | Whether demo shows a feedback loop |
| Q1.8 | Frequency-format and interval literature | Audience testing |
| Q1.10 | Whether case law records which party lost | One-sided or neutral flag |
| Q1.11 | ABA 512 text | Firm policy, discoverability |
| Q1.12 | Contract-AI evaluation methods | Access to lawyers |
| Q2.1 | Who runs legal-AI pilots | Who he can reach |
| Q2.2 | How pilots are scored | The threshold |
| Q2.4 | Which clause families have enough litigation | The story |
| Q2.5 | How tools present flags and playbook checks | Full loop or graph only |
| Q2.6 | Curated vs real document reports | Scripted or live |
| Q2.7 | Inter-annotator benchmarks | Who checks |
| Q2.8 | How risk products show uncertainty | What to refuse |
| Q2.12 | Litigation data coverage by country | Target firm's location |
| Q2.13 | Pilot data-custody norms | How much to promise |
| Q3.1 | Whether EDGAR-to-docket matching exists; attachment rate (Task 1) | Entry strategy |
| Q3.2 | Full licence texts | Whether ShareAlike reach goes to a lawyer; line to respect |
| Q3.3 | Observed vs latent dispute literature | Whether to state rates |
| Q3.5 | Disclosed-settlement studies; dollar-figure rate | What counts as damages |
| Q3.6 | CUAD protocol; dispute-clause datasets | Who builds and signs off |
| Q3.8 | CanLII licence; SEDAR+ terms; Caseway outcome | US-only or not |
| Q3.9 | iManage and NetDocuments scopes; vendor asks | Package; who authorises |
| Q3.11 | Consent rules; vendor patterns | Where data lives |
| Q4.1 | How CUAD, LEDGAR, vendors define variants | Unit of analysis |
| Q4.3 | Ontology versioning practice | Recompute policy |
| Q4.4 | Any SEC-contract-to-case corpus | How many no-dispute contracts |
| Q4.5 | EDGAR amendment marking; MCC metadata | Node = document or family |
| Q4.6 | Practitioner sources on multi-clause triggers | Representation |
| Q4.7 | Which dates sources give | Time model |
| Q4.9 | Damage fields decisions reliably give | Unknown-outcome encoding |
| Q4.11 | Embedding inversion literature; domain 8 | Store text or features |
| Q4.12 | Legal knowledge-graph stacks | Store choice |
| Q5.1 | How tools label "cause"; grade systems | What the edge asserts |
| Q5.2 | Cost and agreement benchmarks | Staffing |
| Q5.3 | Which corpora cover both sides | Acceptable compromise |
| Q5.5 | Segmentation accuracy | Error tolerance |
| Q5.8 | Reference costs (about $150 per CUAD label by arithmetic; $18.31/hr ContractNLI) | Budget |
| Q5.10 | Reference accuracies for early steps | Gates |
| Q5.11 | Visibility of disputes in public records | Labelling rule |
| Q5.12 | How courts discuss multiple causes | Counting rule |
| Q5.14 | Read 10 to 20 judgments | How coarse a flag may be |
| Q6.1 | Vendor terms, regions, law-society guidance | Risk appetite |
| Q6.2 | Regions per vendor and model | Target jurisdiction |
| Q6.3 | CUAD/ContractEval scores and pricing | Accuracy bar |
| Q6.4 | Causation-extraction work | Error rate |
| Q6.5 | Embedding benchmarks (retrieval only) | Needs in-house test set |
| Q6.7 | Vendor list, API terms, schema openness | Build, buy or tune |
| Q6.8 | Inter-annotator and lawyer baselines | The bar |
| Q6.9 | Deprecation and snapshot policies | Audit contract |
| Q6.10 | LLM-as-judge self-preference evidence | One family or two |
| Q6.12 | Models on target platform and region | Stack parity |
| Q6.13 | Multilingual model support | Whether now |
| Q7.1 | How analogous tools define rates | Estimand |
| Q7.4 | Public corpus overlap; Priest-Klein | Whether firm file is complete |
| Q7.5 | Settlement-amount reporting | Whether to show a loss number |
| Q7.6 | Confounders legal-empirical studies use | Which ones to adjust |
| Q7.7 | Empirical-Bayes methods | Needs real data counts |
| Q7.8 | Pharmacovigilance and credibility thresholds | Legal-scale threshold |
| Q7.10 | Error-propagation methods | Needs pilot accuracy |
| Q7.13 | Competitor validation claims | Allowed accuracy claims |
| Q7.14 | How losses are reported publicly | Summary measure |
| Q8.1 | Legal tests for anonymization | Which one to design to |
| Q8.2 | Vendor processing rules | Ethics partner decides |
| Q8.3 | Quasi-identifier guidance | Bands, risk posture |
| Q8.4 | Embedding inversion literature | Verbatim or normalized |
| Q8.5 | How firms run walls and conflicts | Posture |
| Q8.6 | Re-identification studies on court records | Test standard |
| Q8.7 | Typical OCG and engagement clauses | Risk posture |
| Q8.8 | Privilege treatment of AI material | Needs qualified opinion |
| Q8.9 | How benchmarks and insurer pools handle it | Single or pooled |
| Q8.13 | Quebec and OPC expectations | Engineering trade-off |
| Q9.1 | Competitor demos; Office.js sideload effort | Whether paste demo persuades |
| Q9.2 | Office.js event limits; competitor triggers | Interruption tolerance |
| Q9.4 | Competitor offerings; Azure OpenAI regional terms | Which risk to carry |
| Q9.6 | Cross-customer learning norms | Appetite for pooling |
| Q9.9 | Add-in privacy model; Harvey/Spellbook handling | Acceptable exposure |
| Q9.10 | Spellbook/LegalOn markup; comment APIs | Counterparty-leak risk (confirm with lawyers) |
| Q9.13 | HITL review UIs (Kira) | Who owns it in firm |
| Q10.1 | Who buys outcome data | First buyer |
| Q10.2 | Lex Machina vs private data; Kira models | Own history or pooled |
| Q10.3 | Dispute rate by contract type; public data | Beachhead |
| Q10.4 | How competitors describe data assets | Moat |
| Q10.6 | Alternative-fee share; analytics for pitching | Internal incentive |
| Q10.7 | Vendor terms; broker E&O guidance | Lawyer review of terms |
| Q10.8 | Broker commentary on AI cover | Quotes need a broker |
| Q10.9 | ABA Profile; funded loss-prevention analytics | Role of insurers |
| Q10.12 | How Pre/Dicta and Lex Machina hedge | Level of hedge |
| Q10.13 | Pilot structures; procurement durations | Whether he has a firm |
| Q11.1 | Usable pairs per option (Task 1) | The pick |
| Q11.3 | Counts per practice area; standard forms in filings | First area |
| Q11.4 | Existing linked datasets | Compromise |
| Q11.5 | Clauses that diverge across US, Canada, England | Pattern identity |
| Q11.8 | Arbitration publication policies | Representation choice |
| Q11.9 | Form clause-number citation; CCDC copyright | Anchor choice |
| Q11.11 | Other public contract sets | Corpus choice |
| Q11.12 | Governing-law and forum extraction accuracy | Schema |
| QR.1 | Share of firm disputes with recorded amounts (firm question) | Allowed cost sources |
| QR.2 | Hand-code 30 to 50 disputes: wording vs performance cause | Clause-only or not |
| QR.3 | Survival-analysis methods; whether end dates exist | Denominator rule |
| QR.5 | Canadian rule text, know-how and AI guidance (Task 3) | Legal basis to assume |
| QR.6 | k-anonymity and de-identification practice | Threshold |
| QR.7 | Usable-full-text decisions (Task 1) | Whether firm is persuaded |
| QR.8 | In-house buying; vendor pricing | His relationships |
| QR.9 | Power and hierarchical methods | Product-risk threshold |
| QR.11 | Graph-structure queries valuable in contract risk | Pitch wording |
| QR.12 | Canadian law-society AI guidance | Vendor-risk choice |

## Known unsourced or unverified claims in the domain files

| File | Claim | What would verify it |
|---|---|---|
| `03-data-sourcing.md` | LEDGAR licence not stated | LEDGAR dataset card and LexGLUE licence |
| `03-data-sourcing.md` | italaw terms seen only as snippets (403); 2026 ICC Note unread | Fetch italaw terms; read the ICC Note |
| `03-data-sourcing.md` | Whether MCC ShareAlike reaches weights and outputs | Licence text plus a lawyer |
| `03-data-sourcing.md` | CAP is CC0 (mirrors only) | Harvard LIL primary statement |
| `03-data-sourcing.md` | Paid sources limit AI use and redistribution (unsourced); consent rules for firm data (unsourced) | Terms of Lex Machina, Docket Alarm, Westlaw etc.; Task 3 |
| `03-data-sourcing.md`, `11-jurisdiction-practice.md`, `04-graph-model.md` | No public dataset links SEC contracts to disputes (one search) | Task 1 literature and dataset search |
| `04-graph-model.md` | MCC has no contract-to-litigation links (not confirmed on site); LMSS clause coverage unconfirmed | MCC site and metadata schema; LMSS class list |
| `02-demo-scope.md` | SEC contracts are heavily US; Canadian/UK public data thinner (unsourced) | EDGAR counts by governing law; SEDAR+ and UK filing volumes |
| `02-demo-scope.md` | Dummy data undermines pilot engagement (brief, unverified) | Axiom pilot panel summary and other pilot reports |
| `01-users.md` | Evidence for Q1.8 and Q1.10 unsourced | Risk-communication literature; case-law party-loss fields |
| `05-extraction-labelling.md` | No legal audit-sample-size guidance; 10 to 20% audit rate and labelling sizes are the author's own estimates | Weak-supervision and audit-sampling literature; Task 6 |
| `06-ai-models.md` | ConReader/DeBERTa CUAD figures secondary; ContractEval tables unread; embedding open-weight quality, deprecation policies, pricing and multilingual claims unsourced | Read the arXiv papers; vendor deprecation and pricing pages |
| `07-statistics-uncertainty.md` | No clause-level dispute-rate study found; winner's curse and interval-overlap claims unsourced; Q7.13 to Q7.15 evidence unsourced | Literature search; standard stats references |
| `08-anonymization-ethics.md` | ABA, LSO, FLSC primary pages returned 403; ABA 512 content from secondary summaries; Baker McKenzie privilege guide not read; embedding inversion unsourced | Task 3; embedding inversion literature |
| `09-product-architecture.md` | Litera One includes Kira unconfirmed; Google Docs lacks an edit event (not confirmed); Ironclad unchecked; counterparty-leak risk unsourced; Microsoft privacy page not read in full | Litera docs; Google add-on trigger reference; Office privacy doc |
| `10-business-liability.md` | No competitor links clause wording to dispute outcome and cost; Harvey about $1,200 per lawyer per month and 20-seat floor (unverified estimates) | Task 5; Law360 article; vendor quotes |
| `11-jurisdiction-practice.md` | NI 51-102 s.12.2 text and SEDAR+ bulk terms unconfirmed; CanLII terms 403 and Caseway settlement via press; arbitration publication rates not found; Delaware/NY dominance (unsourced); CCDC copyright (unsourced); bespoke amendments rarely public (unsourced) | CSA/SEDAR+ pages; CanLII terms; ICC and AAA statistics; EDGAR governing-law counts; CCDC licence |
| `red-team.md` | No base rate for contracts reaching litigation; no share ending in confidential arbitration; Canadian Model Code text not verified; ABA 512, Lumineau-Oxley, Adams efforts study, ICC/AAA statistics not read in full; graph-RAG literature, hierarchical methods and contract-analytics competitors not researched; confounding/Goodhart points are argument only | Tasks 3, 4, 5, 8; read cited papers directly |
