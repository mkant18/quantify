# Training and evaluation data the first dataset lane missed
Researched: 2026-12-02. Scope: what `03-datasets.md` and synthesis section 3 did not cover. No dataset was downloaded; only cards, READMEs, APIs and landing pages were read.

## Bottom line

Nothing public links a contract's text to a dispute over it and the damages that followed. That gap from lane 3 still stands. What the new search found is (a) three usable partial links, (b) one genuinely strong dispute-side base-rate source that lane 3 missed (the FJC Integrated Database), (c) a set of CC BY clause datasets built from EDGAR that fit the "wording pattern" job, and (d) several licence traps, the worst being the Material Contracts Corpus, which is the biggest contract set and is non-commercial.

## How to read the licence column

Each licence carries one of three tags, because most were read on a card and not at a licence file.

- **[S]** read on the publisher's own page, README or licence statement.
- **[C]** a tag on a Hugging Face card or API record only. Treat as a claim, not a grant.
- **[Q]** a search snippet only. Unverified.

"Commercial?" is my reading, not legal advice. Underlying-document rights are a separate question from the dataset licence.

## Ranked table

| # | Item and URL | Contents and size | Licence | Commercial? | Relevance | Job served |
|---|---|---|---|---|---|---|
| 1 | **FJC Integrated Database (civil)** https://www.fjc.gov/research/idb | Every federal district civil case filed or terminated, 1970 to present, refreshed quarterly. Fields confirmed in CourtListener's import model: nature of suit, jurisdiction, class action flag, monetary demand (thousands of dollars), procedural progress, disposition, nature of judgment, judgment for which party, amount received (thousands), first-listed plaintiff and defendant (truncated), dates. Annual SAS or tab-delimited files. Size not stated. | None stated. Page says access follows Judicial Conference policy [S] | Likely, as US federal data. Not confirmed | **High** | Dispute-side base rates by contract category, forum, outcome and amount. Quantification engine (D) |
| 2 | **alea-institute clause sets** https://huggingface.co/datasets/alea-institute/alea-clause-same-diff and `/alea-clause-type`, `/alea-clause-presence-yn` | `same-diff`: 22,976 rows, 9,045 real version pairs of clauses from EDGAR material agreements, plus 2,443 synthetic number edits. `clause-type`: about 29,600 rows over 79 clause types, labels from drafters' own section captions. | CC BY 4.0 [S on the card] | Yes on the card. Underlying filings are EDGAR | **High** | Wording-variant grouping and clause classification (C, D) |
| 3 | **ACORD** https://huggingface.co/datasets/theatticusproject/acord | 114 expert queries, 126,662 query-clause pairs rated 0 to 4 across 9 categories (limitation of liability, indemnification, liquidated damages and others). BEIR format. ACL 2025. | CC BY 4.0 [S, Atticus's own card] | Yes on the card | **High** | Clause similarity and retrieval. Closest thing to a "which wording resembles which" test set (D) |
| 4 | **Material Contracts Corpus (Stanford)** https://mcc.law.stanford.edu/ | 1,038,766 SEC exhibits (types 2, 10, 99), 2000 to 2023, quarterly updates. Party names and agreement type are machine-generated and may be wrong. | **CC BY-NC-SA 4.0** [S] | **No.** Commercial use needs a request to the maintainers | High on content, **blocked** on licence | Contract side at scale (B). See traps |
| 5 | **Arbel SEC Exhibit 10 set** https://huggingface.co/datasets/yonathanarbel/SEC_Exhibit_10 | 1,287,933 text files, 2001 to 2024, with structure CSVs. | MIT [C] | Doubtful. Same underlying filings as #4 under a different tag | Med | Contract side (B) |
| 6 | **ASBCA decisions** https://huggingface.co/datasets/Kmisener/ASBCA_3P | 836 Armed Services Board of Contract Appeals decisions over 3 pages, 2010 to Aug 2026. Case name, docket, date, PDF text. `disposition` was null in every row I saw. | CC BY 4.0 [C, personal scrape] | Probably, since the decisions are US government works. Scrape tag is not a licence from the Board | **High** | Real contract disputes with clauses and money in the text (C) |
| 7 | **CBCA decisions** https://huggingface.co/datasets/Kmisener/CBCA_3P | Civilian Board of Contract Appeals, same builder and design | CC BY-NC 4.0 [C] | Tag says no. Underlying decisions are likely public domain, so re-scrape from cbca.gov | Med-high | Same as #6 |
| 8 | **ICAT** (Indian Contracts in Adjudicated Texts) https://huggingface.co/datasets/schematise/ICAT-version1 | Expert-annotated matrix of clauses discussed in 60 Indian judgments, a clause training file, and the judgment PDFs. Under 1,000 rows. | CC BY-SA 4.0 [S, card] | Yes, with share-alike obligations | **High** on concept, low on scale | Clause-to-judgment link (C) |
| 9 | **Contractual Events in Court Decisions** https://zenodo.org/record/8098312 | 207 Louisiana opinions, 3,934 sentences, 4,440 entities, 1,794 events (contract formation, execution, termination). Built on the US Caselaw dataset. About 858 kB. | CC BY 4.0 [S, Zenodo record] | Yes | Med | Training an extractor for contract events in opinions (C). No damages fields seen |
| 10 | **CourtListener bulk data** (status update) https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data | Courts, dockets, clusters, opinions, citation map, parentheticals, an "Integrated DB" import, quarterly snapshots. | Public Domain Mark 1.0, "free of known copyright restrictions" [S] | Bulk files: apparently yes. This differs from the API membership terms and the site's CC BY-ND content licence in lane 3. Confirm with Free Law Project | **High** | Dispute side. Joins to #1 (B) |
| 11 | **LegalBench-RAG** https://github.com/zeroentropy-ai/legalbenchrag | Retrieval tests over ContractNLI, CUAD, MAUD and PrivacyQA, with character-span ground truth. Prebuilt copy on Dropbox, or regenerate with an LLM. | Repo MIT [S]. Source datasets keep their own terms | Check each source | Med | Evaluating clause retrieval (D) |
| 12 | **MLEB** https://isaacus.com/mleb | `contractual-clause-retrieval`: 45 clause types, 90 pairs, CC BY 4.0. `consumer-contracts-qa`: CC BY-NC 4.0. `legal-rag-bench`: CC BY-NC-SA 4.0. `scalr`: CC BY 4.0. | Mixed [C, checked per dataset] | Per dataset | Low-med | Embedding-model comparison (D) |
| 13 | **CLERC** https://huggingface.co/datasets/jhu-clsp/CLERC | US federal case retrieval and analysis. About 106k annotated queries, 28 GB. The paper reports 1.84M case documents and 23.7M passages [Q on those counts]. Built on Harvard CAP. | **No licence tag; README "in progress"** | Unknown | Low-med | Finding opinions that discuss a clause (B) |
| 14 | **Caselaw Access Project mirrors** https://huggingface.co/datasets/common-pile/caselaw_access_project | 6.9M cases, 78 GB, CAP plus CourtListener, public-domain documents only per the card. | No tag on common-pile [C]. `free-law/Caselaw_Access_Project` is tagged CC0 but gated (manual approval) [C] | Likely. Status update to lane 3, which found no named licence | Med | Dispute side (B) |
| 15 | **ContractBench** https://huggingface.co/datasets/micro1-inc/ContractBench | 210 public redlining tasks over 21 negotiation scenarios, with playbooks and graded criteria. 140 more held out. | CC BY 4.0 [S, card] | Yes | Low-med | Evaluating drafting and review (F) |
| 16 | **COLIEE** https://sites.ualberta.ca/~rabelo/COLIEE2024/ | Federal Court of Canada case entailment and Japanese Civil Code bar-exam tasks. | Bilateral data-use memorandum, research use only, delete on exit [Q, via snippets] | **No** | Low | Legal NLI (not needed) |
| 17 | **Mining legal arguments, corporate case law** https://huggingface.co/datasets/lbrenap1/mining-legal-arguments-us-corporate-case-law | Expert-annotated argument nodes and relations, 1k to 10k rows, tagged tax law. | CC BY 4.0 [S, card] | Yes | Low | Argument mining |
| 18 | **CISG-online** https://cisg-online.org/ | 7,430 decisions (6,442 court, 988 arbitral) on international sales contracts, free to read [Q]. | Reuse terms not found | Unknown | Med | International sales-contract outcomes, if reuse allowed |
| 19 | **italaw and UNCTAD ISDS Navigator** https://www.italaw.com/ | Free investment treaty awards (full text). A Mendeley set of 75 awards (v1, March 2026) and an UNCTAD Excel export of case metadata. | Not read | Unknown | Low | Treaty claims, not contract claims [Q] |
| 20 | **BJS Civil Justice Survey of State Courts, 2005** https://www.icpsr.umich.edu/web/NACJD/studies/23862 | Sample of state trial-court civil cases including 8,917 contract trials [Q]. | Restricted; access request through ICPSR [Q] | Unlikely | Low-med | Base rates for state contract trials |

## Notes on the items that matter most

### FJC Integrated Database (checked carefully)

- **What I verified.** The FJC research guide says civil files include nature of suit, jurisdiction, origin, plaintiff and defendant names, class action allegation, procedural progress at termination, and "the nature and amounts of judgment". The field list above is from the model that CourtListener uses to import the file (`FjcIntegratedDatabase` in the `freelawproject/courtlistener` repository). Its help text says the demand and the amount received are in thousands of dollars.
- **Contract categories.** Nature-of-suit code 190 is "Other Contract", with neighbouring codes for insurance, Miller Act, negotiable instruments, contract product liability and franchise. That list is my recall of the JS 44 civil cover sheet, not read from the codebook. I could not retrieve the codebook itself: the guide names it but does not link it, and a guessed URL returned 404. Confirm the code list and the unit conventions there.
- **Limits.** Free Law Project says many fields are "artificially truncated" at source, including party names. Judge fields are blank. Each quarterly update can overwrite earlier case records. The IDB holds no clause text and no opinion, only outcomes and amounts.
- **Reliability of the money fields: not checked.** Eisenberg and Schlanger, "The Reliability of the Administrative Office of the U.S. Courts Database", 78 Notre Dame L. Rev. 1455 (2003), tests exactly this. I found the citation but did not read the findings. Read it before quoting any amount from this file.
- **No licence.** The page names none. It is federal data and CourtListener redistributes it, but a firm should ask IDBonline@fjc.gov before a commercial product depends on it.
- **Why it matters.** It gives case-level base rates: how many federal contract suits end in a plaintiff judgment, a settlement or dismissal, and the recorded amount when there is one. That is the denominator the walk-through flag in the project overview needs, and it is free.

### EDGAR-derived clause sets

The alea-institute sets are real EDGAR clause text with labels taken from the drafters' own headings (the LEDGAR method) and version pairs of the same clause. That is the nearest thing to a pre-built "wording variants" corpus. The "same-diff" set marks 2,443 of its Different rows as synthetic, so filter on that flag.

### Government contract appeals boards

These are the only free, public-domain, full-text contract disputes I found where the opinion recites the clause, the breach and the quantum. The weakness is that the underlying contracts are not public, and the clause text comes only from what the board quotes. The ASBCA also publishes yearly decision lists on Data.gov marked public domain [Q]. The Hugging Face scrapes are small and uneven, and their licence tags are the scrapers' own. For a real build, collect from the boards' sites at a polite rate and keep the originating URL on every record.

## Gold: contract-to-dispute links

Nothing found has the full chain of contract text, clause, dispute, outcome and damages. Here are the partial links, best first.

1. **ICAT** (60 Indian judgments, expert-annotated). It maps clause types to how courts treated them. It is tiny and India-specific, but it is the only labelled "clause appears in a judgment" set I found. Share-alike applies.
2. **ASBCA and CBCA decisions.** The dispute, the clause (often a FAR clause) and the money sit in one document. The contract is not public. This is a partial link through the opinion.
3. **Contractual Events in Court Decisions.** Teaches a model to find contract formation, performance and termination events in opinions. It does not carry clause text or damages fields that I could see.
4. **alea-legal-nli** is a misleading name. It is a claim-correction set over court opinions, SEC filings and agency text, not a contract-to-dispute link. I mention it so nobody picks it for that.

Join recipes. These are my inference and none is verified end to end.

- **IDB to RECAP docket.** Use the docket number and district to find the same case in CourtListener's RECAP data, where complaint exhibits may include the contract. Free Law Project documents the join through its case-numbers API. Hit rate unknown.
- **EDGAR party names to case captions.** Match Material Contract party names (from EDGAR or the MCC metadata) against opinion captions in CAP or CourtListener. Expect false matches on common names.
- **MAUD to Delaware merger-dispute opinions.** MAUD labels deal points in 152 merger agreements. Opinions on material-adverse-effect disputes are in CAP and CourtListener. I did not check which of MAUD's deals were litigated.
- **Investment arbitration** (italaw, UNCTAD) links treaty claims to awards, not private contract clauses. Low value for Quantify.

## Licence traps

- **Material Contracts Corpus.** Largest contract set, CC BY-NC-SA on its own site. A search snippet called it "fully open", which is wrong for commercial use. Commercial use needs a request to the maintainers.
- **Mirrors disagree about the same filings.** The Arbel set is tagged MIT, `chenghao/sec-material-contracts` (1,141,632 exhibits, 150 GB uncompressed) is tagged CC BY-SA 4.0, and the MCC is CC BY-NC-SA. All three draw on EDGAR Exhibit 10 filings. The tags cannot all be right as grants. Use EDGAR directly under SEC fair-access rules, or use a set whose card you have read.
- **ContractNLI.** One-line status: the authors' page says CC BY 4.0 and points to a licence file, and says nothing on non-commercial use. It does not separately license the source contracts, which came from search engines and SEC filings. The `kiddothe2b` mirror is still tagged CC BY-NC-SA 4.0, as re-checked today.
- **LegalBench.** The Hugging Face card says CC BY 4.0, but the repo says licences vary per task and asks users to follow each dataset creator's licence. Pick tasks one by one.
- **LEXTREME.** One CC BY 4.0 tag over twelve constituent datasets. The card does not list their licences. A related Swiss judgment-prediction set is CC BY-SA, and an ECHR set (`jonathanli/echr`) is CC BY-NC-SA.
- **MLEB.** A mix of CC BY, CC BY-NC and CC BY-NC-SA across its sub-sets.
- **No licence at all.** CLERC and common-pile CAP carry no licence tag. Public-domain case law is probably fine, but the dataset wrapper and the OCR corrections are a separate question.
- **Personal scrapes.** ASBCA_3P (CC BY) and CBCA_3P (CC BY-NC) carry tags chosen by one uploader for US government documents. The NC tag is not binding on the underlying public-domain text, but it is a reason not to redistribute that copy.
- **Gated or bilateral access.** COLIEE needs a signed memorandum, limits use to research and requires deletion on exit. The CC0-tagged CAP copy needs manual approval.
- **Synthetic sales listing.** `HaseebDev/employment_contract_disputes` calls itself a synthetic "premium" B2B set under CC BY-NC with a Discord contact. Do not use it for training or evaluation.
- **Share-alike.** ICAT (CC BY-SA) and the BEIR-style outputs derived from it may force share-alike on anything built from them. Have the firm's counsel decide before mixing.

## What I did not find or did not check

- **Damages-labelled breach-of-contract outcome sets.** None. Searches of Hugging Face for "breach", "damages", "arbitration" and "contract dispute" returned security-breach data, synthetic sets and unrelated items.
- **Jury verdict datasets.** No open US civil jury-verdict set found. Trellis and Docket Alarm remain the only routes, as in lane 3.
- **SCALES-OKN.** The GitHub organization holds software (PACER-tools GPL-3.0, an ontology repo, and others). I found no hosted docket data and no data licence. The `scales-okn` Hugging Face organization returned nothing from the API. Treat as not available until checked.
- **CAS (sport arbitration), Kluwer, ICC, LCIA.** Not checked in depth. Kluwer is a paid service, and CAS and ICC awards are mostly confidential or published selectively.
- **UNCITRAL CLOUT.** Only reached through CISG-online's links. Bulk terms not found.
- **ContractEval and other 2026 contract benchmarks.** I did not locate a separate "ContractEval". ContractBench (above) is the one I found.
- **CaseHOLD.** No licence tag on Hugging Face. Not read further; little use here.
- **Multilingual contract sets.** Seen but not read in full: a Japanese contract understanding set (CC BY 4.0 [C]), a Polish abusive-clauses set (CC BY-NC-SA [C]), `a2aj/canadian-case-law` (MIT tag [C], source and CanLII relationship unchecked), and AGB-DE with 3,764 annotated German consumer-contract clauses [Q].
- **Better Call CLAUSE** (arXiv 2511.00340): CC BY 4.0 benchmark of perturbed CUAD and ContractNLI text. Low relevance.
- **Atticus Project newer releases.** ACORD (January 2025) is the latest on its Hugging Face page. No 2026 release found.
- **ACORD's underlying clause sources** are not stated in the card text I read.

## What this changes for the demo

1. Add the **FJC IDB** (via CourtListener's import or the FJC files) as the free base-rate table for federal contract suits. Check the amount fields against the reliability literature first.
2. Use **ACORD** and the **alea-institute** sets (all CC BY 4.0) to build and test the wording-pattern grouping. Avoid the MCC until its commercial terms are cleared, and take contracts straight from EDGAR.
3. Add **ASBCA decisions**, collected from the Board's site, as a free source of full contract disputes with money in the text.
4. Keep hand-building the clause-to-dispute link, as lane 3 concluded. **ICAT** and the **Contractual Events** set show what hand labelling looks like at small scale.

## Sources

All accessed 2026-12-02.

- FJC IDB page: https://www.fjc.gov/research/idb
- FJC IDB research guide: https://www.fjc.gov/sites/default/files/IDB-Research-Guide.pdf
- FJC IDB model in CourtListener code: https://github.com/freelawproject/courtlistener/blob/main/cl/recap/models.py
- Free Law Project, IDB facts: https://free.law/idb-facts/
- Eisenberg and Schlanger (citation only): https://scholarship.law.nd.edu/ndlr/vol78/iss5/2
- CourtListener bulk data: https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data
- ACORD card: https://huggingface.co/datasets/theatticusproject/acord ; paper https://arxiv.org/abs/2501.06582
- alea-institute: https://huggingface.co/datasets/alea-institute/alea-clause-same-diff ; https://huggingface.co/datasets/alea-institute/alea-clause-type ; https://huggingface.co/datasets/alea-institute/alea-legal-nli
- Material Contracts Corpus: https://mcc.law.stanford.edu/ ; https://arxiv.org/abs/2504.02864
- SEC exhibit mirrors: https://huggingface.co/datasets/yonathanarbel/SEC_Exhibit_10 ; https://huggingface.co/datasets/chenghao/sec-material-contracts ; https://huggingface.co/datasets/arthrod/sec-ex10-exhibits
- ASBCA and CBCA scrapes: https://huggingface.co/datasets/Kmisener/ASBCA_3P ; https://huggingface.co/datasets/Kmisener/CBCA_3P ; Data.gov ASBCA listings https://catalog.data.gov/dataset/armed-services-board-of-contract-appeals-published-decisions-2014
- ICAT: https://huggingface.co/datasets/schematise/ICAT-version1
- Contractual Events: https://zenodo.org/record/8098312 ; https://ceur-ws.org/Vol-3437/paper3LPLR.pdf
- LegalBench: https://github.com/HazyResearch/legalbench ; https://huggingface.co/datasets/nguha/legalbench
- LegalBench-RAG: https://github.com/zeroentropy-ai/legalbenchrag
- MLEB: https://huggingface.co/datasets/isaacus/contractual-clause-retrieval ; https://huggingface.co/datasets/isaacus/mleb-scalr ; https://huggingface.co/datasets/isaacus/mleb-consumer-contracts-qa ; https://huggingface.co/datasets/isaacus/legal-rag-bench
- CLERC: https://huggingface.co/datasets/jhu-clsp/CLERC ; https://arxiv.org/abs/2406.17186
- CAP mirrors: https://huggingface.co/datasets/common-pile/caselaw_access_project ; https://huggingface.co/datasets/free-law/Caselaw_Access_Project
- ContractBench: https://huggingface.co/datasets/micro1-inc/ContractBench
- ContractNLI: https://stanfordnlp.github.io/contract-nli/ ; https://huggingface.co/datasets/kiddothe2b/contract-nli
- LEXTREME: https://huggingface.co/datasets/joelniklaus/lextreme
- COLIEE memoranda: https://sites.ualberta.ca/~rabelo/COLIEE2024/
- Argument mining: https://huggingface.co/datasets/lbrenap1/mining-legal-arguments-us-corporate-case-law
- Synthetic listing: https://huggingface.co/datasets/HaseebDev/employment_contract_disputes
- CISG-online: https://cisg-online.org/
- Investment arbitration: https://data.mendeley.com/datasets/2cstvvhdm5 ; https://investmentpolicy.unctad.org/investment-dispute-settlement
- BJS CJSSC 2005: https://www.icpsr.umich.edu/web/NACJD/studies/23862
- SCALES-OKN: https://github.com/scales-okn
- Hugging Face dataset API used for licence tags and sizes: https://huggingface.co/api/datasets
- Better Call CLAUSE: https://arxiv.org/abs/2511.00340
