# 03 Data sourcing and licensing

Prepared 2026-12-01 for the grill-me interview. All URLs accessed 2026-12-01. Overview section 7 settles "public data and public contracts are fine for the demo"; nothing below re-asks that, but Q3.2 challenges one edge of it (public is not the same as commercially reusable).

## Top 3

1. Q3.1: How do we get a real contract-to-dispute link from public data at all (contract-first, dispute-first, or hand-built seed)?
2. Q3.3: Where does the denominator come from, i.e. how do we know a contract with no dispute in our data really had none?
3. Q3.2: Which licence line does the demo respect, given the biggest public contract corpus is non-commercial?

## What we already know

- **SEC EDGAR** is free to download. Fair-access limit is 10 requests/second, a declared User-Agent is required, and the page lists no other reuse restrictions. https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
- **EDGAR exhibits can be redacted.** Since the 2019 amendments, filers may redact material contracts (Item 601(b)(10)) without a confidential-treatment request if the information is immaterial and competitively harmful. Redactions are bracketed; SEC staff comments on them are not public. https://www.sec.gov/corpfin/confidential-treatment-applications
- **CUAD**: 510 contracts, 41 clause categories, CC BY 4.0 (card tag). Contracts come from EDGAR (per secondary summaries; the Atticus page itself does not say so). It labels clauses only. It has no dispute data. https://huggingface.co/datasets/theatticusproject/cuad ; https://zenodo.org/records/4595826
- **LEDGAR**: about 850k provisions, 12.5k labels, scraped from SEC filings; the licence is not stated in the sources I could open (unsourced). https://aclanthology.org/2020.lrec-1.155
- **Stanford Material Contracts Corpus (MCC)**: 1,038,766 SEC-filed contracts, 2000 to 2023, each linked back to its EDGAR filing, metadata machine-generated, licence **CC BY-NC-SA 4.0**; commercial use needs permission from the authors. No dispute data. https://mcc.law.stanford.edu/ ; https://arxiv.org/html/2504.02864v1
- **Pile of Law**: dataset-level CC BY-NC-SA 4.0; per-subset licences unclear. https://huggingface.co/datasets/pile-of-law/pile-of-law
- **CourtListener bulk data**: opinions, dockets, citations; marked Public Domain Mark 1.0 ("free of known copyright restrictions"); quarterly snapshots. RECAP documents are not listed on the bulk page. https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data
- **RECAP coverage is patchy by design.** Documents enter mainly when users or clients buy them from PACER; no completeness figure; attachment handling not stated. https://wiki.free.law/c/courtlistener/help/data-coverage/federal-cases-and-filings
- **PACER**: $0.10/page, $3 cap per document, waived if a quarter's charges are $30 or less; the page is silent on bulk or resale. https://pacer.uscourts.gov/pacer-pricing-how-fees-work
- **Caselaw Access Project**: access limits expired in 2024; bulk data on case.law. CC0 is stated only by third-party mirrors. https://lil.law.harvard.edu/blog/2024/03/26/transitions-for-the-caselaw-access-project
- **CanLII** terms bar bulk or systematic downloading; CanLII sued Caseway AI in November 2024 (allegations only, no ruling found). https://www.law360.ca/ca/articles/2260474 ; https://www.lawnext.com/2024/11/major-canadian-legal-research-service-sues-ai-startup-claiming-wrongful-use-of-its-court-decisions.html
- **italaw** (investment arbitration awards): current terms (updated 2025-11-08) allow republication with conditions but restrict AI and automated access. Seen only via search snippets; the terms page returned 403. https://www.italaw.com/node/13960
- **ICC awards**: those made from 2019 on may be published after two years on an opt-out basis; parties can object or require anonymisation; publication needs specific consent where a confidentiality agreement exists; published via Jus Mundi. A 2026 ICC Note exists and was not read. https://legalblogs.wolterskluwer.com/arbitration-blog/revised-icc-note-to-parties-and-tribunals-will-publication-of-awards-become-the-new-normal/ ; https://iccwbo.org/news-publications/news/icc-and-jus-mundi-launch-partnership-to-publish-icc-arbitral-awards/
- **No public dataset links SEC contracts to the disputes they caused.** A search found none; MCC and CUAD stop at the contract. You would join to dockets yourself. https://arxiv.org/html/2504.02864v1
- **iManage** exposes a REST API (v2, Work 10.2 or later) and has partner bulk-export tools; I found nothing usable on NetDocuments or on client-consent rules. https://learn.microsoft.com/en-us/connectors/imanagework/ ; https://imanage.com/technology-partners/gdsi/document-exporter-for-imanage

## Questions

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

### Q3.3: How do we establish that a contract in the graph had no dispute?
- Why it matters: The flag in overview section 5 ("11 of 140") needs a denominator. Public data shows disputes that were litigated and published; absence from dockets does not mean no dispute (settlements, confidentiality, arbitration). Every rate would be skewed by an unknown amount.
- Decision it unlocks: Whether the demo may state rates at all, or only counts and case studies.
- Options: A) Treat "no public dispute found" as no dispute, with a loud caveat. Simple; biased. B) Report only conditional statistics (given a dispute occurred, which clause patterns appear) and never a dispute rate. Honest; loses the headline number. C) Restrict to a closed population where disputes are fully observable (for example all Delaware Chancery cases over one agreement type). Credible rate; narrow.
- Recommended default: B for the public-data demo; real rates wait for firm data, where the firm knows its own matters (Q3.9).
- Depends on: Q3.1; domain 7 (statistics/uncertainty) and domain 2.
- Can research answer it first? partly: literature on observed versus latent dispute rates and selection effects (landscape session).
- Evidence: none beyond overview risk 2.

### Q3.4: Which dispute sources do we mine: federal and state courts, arbitration awards, or company disclosures?
- Why it matters: Each has a different yield and licence. Court records are public but fragmented. italaw restricts automated access and is mostly state-versus-investor, not commercial contracts. ICC awards are published only on an opt-out basis, anonymised, 2019 onward, so the contract is usually unrecoverable.
- Decision it unlocks: Which source gets a connector first.
- Options: A) Court opinions via CourtListener and CAP. Open, bulk, public-domain mark; opinions often quote the clause; the contract is often not attached. B) Arbitration awards (italaw, Jus Mundi). Rich reasoning; terms restrict automation, and the underlying contract is often not public. C) 10-K/8-K legal-proceedings disclosures. Ties a named company to a dispute; thin on clause detail.
- Recommended default: A, because it is the only source that is both bulk-licensed and quotes clause text; use B and C for spot checks only.
- Depends on: Q3.1, Q3.2; domain 11 (jurisdiction/practice area).
- Can research answer it first? yes: measure how often opinions quote the clause; read the full italaw terms; check what Jus Mundi permits.
- Evidence: https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data ; https://www.italaw.com/node/13960 ; https://legalblogs.wolterskluwer.com/arbitration-blog/revised-icc-note-to-parties-and-tribunals-will-publication-of-awards-become-the-new-normal/ (access 2026-12-01)

### Q3.5: What counts as "damages" in the demo, and which source supplies it?
- Why it matters: The graph's Damages node needs numbers. Judgments and awards are public only sometimes; most disputes settle confidentially. Unreported amounts must not be coded as zero.
- Decision it unlocks: The Damages node schema (value, type, reliability) and which disputes qualify for the demo.
- Options: A) Amounts stated in opinions or awards. Hard numbers; small and skewed to cases litigated to the end. B) Amounts disclosed in 10-K/8-K (settlements, reserves). Covers settlements; sparse and aggregated. C) Qualitative only for the demo ("unknown" is a first-class value). Honest; no exposure figure.
- Recommended default: A with B where available, and "unknown" modelled explicitly, never zero.
- Depends on: Q3.3; domain 4 (graph model) and domain 7.
- Can research answer it first? partly: existing studies of disclosed settlement amounts; sample a few hundred opinions to see how often a dollar figure appears.
- Evidence: none (unsourced); overview risk 2.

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

### Q3.8: Is the demo corpus US-only, or does it include Canadian material?
- Why it matters: CanLII bars bulk and systematic downloading and is in litigation over exactly that, so Canadian cases cannot be mined like CourtListener. Which jurisdiction Law Firm X practises in (domain 11) may force the issue.
- Decision it unlocks: Whether the demo is US-law only with a "Canada later" note, or needs an alternative Canadian source.
- Options: A) US-only demo (EDGAR plus CourtListener/CAP). Buildable now; may not match a Canadian firm's practice. B) Add Canada via a negotiated CanLII arrangement or SEDAR+ filings plus a permitted case source. Relevant to the firm; slower and licence-uncertain. C) US demo, then ingest the firm's own Canadian matters (Q3.11). Avoids scraping; the firm's data must carry itself.
- Recommended default: A with C as the plan, because it avoids CanLII's terms and the firm's own matters are the real Canadian data anyway.
- Depends on: Q3.11; domain 11 and domain 1 (users: which firm).
- Can research answer it first? partly: whether CanLII offers a research or commercial licence; SEDAR+ terms; the Caseway outcome (not found).
- Evidence: https://www.law360.ca/ca/articles/2260474 (access 2026-12-01)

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
