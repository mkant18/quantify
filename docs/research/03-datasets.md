# Lane 3: Datasets (contracts, disputes, damages)
Researched: 2026-12-01   Agent: Claude Haiku 5.5 research agent (lane 3)

## Bottom line
No public or cheap dataset links a specific contract clause to a specific dispute and its damages. The research corpora (CUAD, MAUD, ContractNLI, LEDGAR) are contract-only and carry no litigation outcome. The court-side sources (CourtListener, Harvard CAP, Trellis, Docket Alarm) carry dispute and sometimes damages data, but not the contract clauses behind them. The cheapest credible demo therefore pairs free contract corpora (CUAD, with EDGAR as the primary contract source) with one low-cost court-data source, and the clause-to-dispute link has to be built or hand-labelled for the demo. Several sources have licences that rule out a commercial demo (Pile of Law, BAILII bulk use, CourtListener's CC BY-ND content licence, SEDAR+ public-use limits), and one licence conflict (ContractNLI) needs checking at the repository. Most commercial-database prices are not published, so the figures below are third-party or unconfirmed.

## Findings

Table: what each source contains, its licence or terms, price, and the three tests that matter for Quantify. "Links clause to dispute", "damages", and "commercial demo" are my reading of the sources, with the confidence marked in the Findings list below.

| Source | Contents and size | Licence / terms | Price | Clause to dispute? | Damages? | Commercial demo? |
|---|---|---|---|---|---|---|
| SEC EDGAR | Public filings, including material contracts. Indexes from 1994Q3; XBRL data via data.sec.gov | Fair-access policy: max 10 requests/s, declare a user agent. Use terms not restricted on the page read | Free | No (contracts only, no outcome) | No (XBRL financials only) | Yes, subject to fair-access rules. Source: https://www.sec.gov/os/accessing-edgar-data (accessed 2026-12-01) |
| CUAD | 510 commercial contracts from EDGAR; 13,000+ labels across 41 clause types, including Liquidated Damages and termination fee | CC BY 4.0 (dataset card). Authors make no warranty on the underlying contracts | Free | No | Clause only (liquidated damages clause, not award amounts) | Yes on the card's terms. Underlying contract status unwarranted |
| LEDGAR (via LexGLUE) | SEC-filing contract provisions; LexGLUE uses about 80k provisions and the 100 most frequent categories | LexGLUE HF metadata lists CC BY 4.0. Source contracts from EDGAR | Free | No | No | Probably yes on the card's licence. Not verified at repo |
| ContractNLI | 607 NDAs; hypotheses labelled entailed, contradicted, or not mentioned, with evidence spans | Dataset page says CC BY 4.0. A third-party HF mirror tags it CC BY-NC-SA 4.0 (conflict, see below) | Free | No | No | Unresolved. Check the official repo LICENSE first |
| MAUD | 152 merger agreements; 92 questions; 39,000+ examples, about 47,000 annotations | LegalBench lists CC BY 4.0 (secondary) | Free | No | Deal-point terms only. Damages labels not confirmed | Probably yes on CC BY 4.0. Not verified at repo |
| Pile of Law | Legal text corpus, 256GB (per paper title); 10M to 100M entries (HF metadata) | CC BY-NC-SA 4.0 (HF card). A subset-licence discussion is open | Free | No | No | No. Non-commercial licence |
| Harvard Caselaw Access Project | US case law. Access restrictions expired March 2024; bulk data hosted by the Library Innovation Lab | Blog says no restrictions on access or use. No specific licence named | Free | Opinions only; contract text possible but not structured | Not structured. Possible in opinion text | Likely yes, but the licence is unnamed. Confirm before use |
| CourtListener / RECAP | Opinions, RECAP dockets, PACER filings; bulk CSVs for case law, people and financial disclosures | Site content CC BY-ND 4.0 (free.law announcement). API membership terms say personal, educational, research, journalistic, exploratory use. Commercial access via "commercial agreements" | Membership tiers. New default rate limit is lower than the old 5,000 req/hour; figure not stated by vendor. Anonymous limits from a third-party source only (unverified) | Possibly, via complaint exhibits in RECAP (unverified) | Possibly, via complaint demand amounts and opinions (unverified) | Doubtful. ND licence and stated use scope. Ask for a commercial agreement |
| Trellis | State trial court data: 45 states, 3,000+ courts, 2,500+ counties; dockets, rulings, verdicts, damages awards | Subscription. Connector included in active subscriptions; free trial via the Claude connector (vendor blog) | Third-party listings say about $99 to $99.95 per month; not vendor-confirmed | No contract clauses. Contract case types not named | Yes per vendor: verdicts and damages awards. Field-level detail not given | Unconfirmed. Terms not read |
| Docket Alarm | Docket and document access for US federal and state courts | Pricing page links Terms of Service; not read. Commercial use not addressed on the pricing page | Free: 5 actions/week. Pay-as-you-go: $39.99/month plus $4/document. Flat-fee: $99/user/month. PACER and state fees billed separately. Enterprise unpublished | No | Not stated on pricing page | Unconfirmed. Terms not read |
| Westlaw, Lexis, Bloomberg Law, Practical Law | Case law, dockets, secondary sources and drafting forms (Practical Law) | Licences not read. Usually restrict redistribution (unverified) | No vendor-published per-user prices found. Aggregators only (see Findings) | Not confirmed | Not confirmed | No, unless licensed. Not checked |
| SEDAR+ (Canada) | Canadian public filings, including material contracts; all filings after 1 January 2015 | Public use limited to small unaltered extracts for informational, research or internal purposes. Bulk via paid subscription | Free public access; bulk by subscription (not priced) | Unverified | No | No for public access. Bulk needs a subscription |
| BAILII | UK and Irish judgments and legislation | Bulk download, scraping and robot indexing prohibited without permission (current pages, via secondary summary) | Free | Unverified | Unverified | No for bulk. Licence needed from BAILII or The National Archives |
| EUR-Lex | EU legislation and case law | Reuse under Decision 2011/833/EU; commercial and non-commercial reuse generally allowed unless a document states otherwise | Free | No (legislation, not private contracts) | No | Yes, generally, subject to per-document conditions |
| CanLII | Canadian case law | Terms page returned HTTP 403 to automated access. Not read, and I did not work around it | Not checked | Not checked | Not checked | Not checked. Read the terms in a browser |

Findings (each with source, access date 2026-12-01, and confidence):

1. **CUAD is CC BY 4.0, with 510 contracts, 13,000+ labels and 41 clause types, including Liquidated Damages.** The HF card and the LegalBench mirror both give the licence, and the card says the contracts come from EDGAR and that the creators make no warranty on their licence status. Sources: https://huggingface.co/datasets/cuad/blame/main/README.md; https://hazyresearch.stanford.edu/legalbench/tasks/cuad_liquidated_damages.html. Confidence: single-source (I saw search summaries, not the full repo file). Note: the licence covers the annotations, not the contracts.

2. **LEDGAR and LexGLUE are sourced from SEC filings and listed as CC BY 4.0.** LexGLUE's HF metadata reads cc-by-4.0; the LEDGAR paper describes the corpus as drawn from SEC filings on EDGAR. Sources: https://huggingface.co/datasets/coastalcph/lex_glue/raw/refs%2Fpr%2F1/README.md; https://arxiv.org/pdf/2110.00976. Confidence: single-source. The CC BY-SA claim in my brief is not supported by anything I found.

3. **ContractNLI covers 607 NDAs. Its dataset page says CC BY 4.0, but an HF mirror says CC BY-NC-SA 4.0.** The mirror page (https://huggingface.co/datasets/kiddothe2b/contract-nli, accessed 2026-12-01) returned 2.6 MB and tagged the licence CC BY-NC-SA 4.0, with an empty README. The authors' page says CC BY 4.0. Sources: https://stanfordnlp.github.io/contract-nli; https://arxiv.org/pdf/2110.01799. Confidence: the licence is in conflict. Treat as unverified until checked against the official repository.

4. **MAUD covers 152 merger agreements and 92 questions, with over 39,000 examples; LegalBench lists it as CC BY 4.0.** Sources: https://arxiv.org/abs/2301.00876v3; https://aclanthology.org/2023.emnlp-main.1019. Confidence: single-source for the licence (LegalBench mirror), verified for the size figures (paper abstract). No damages labels confirmed.

5. **Pile of Law is CC BY-NC-SA 4.0 on its HF card, which rules out a commercial demo.** Source: https://huggingface.co/datasets/pile-of-law/pile-of-law. Confidence: single-source. A community thread on subset licences is open, so subsets may differ.

6. **Harvard Caselaw Access Project restrictions expired in March 2024, and the data can be used without restriction.** The Library Innovation Lab will keep bulk data available, and CourtListener already includes CAP cases. Source: https://lil.law.harvard.edu/blog/2024/03/26/transitions-for-the-caselaw-access-project (accessed 2026-12-01). Confidence: single-source (primary blog from the host). The page names no licence.

7. **CourtListener's site content is under CC BY-ND 4.0, and API access is membership-based with personal, research and similar use stated.** The default rate limit dropped in May 2026 from 5,000 requests per hour; the new figure is not stated on the announcement. Bulk CSVs cover case law, people and financial disclosures, and commercial use is through "commercial agreements." Sources: https://free.law/2026/05/07/api-included-in-memberships/; https://wiki.free.law/c/courtlistener/help/api (accessed 2026-12-01). Confidence: single-source for the licence and rate change (the announcement itself); the bulk-data and commercial-agreements wording is verified on the Free Law wiki page. The page has no date.

8. **EDGAR fair access: 10 requests per second maximum; declare a user agent; full index and XBRL data APIs are available.** Source: https://www.sec.gov/os/accessing-edgar-data (accessed 2026-12-01). Confidence: verified (primary source). The page does not address commercial use.

9. **Trellis covers 45 states, 3,000+ courts and verdicts and damages awards, with no contract-clause fields described.** Sources: https://blog.trellis.law/trellis/trellis-brings-the-largest-state-trial-court-dataset-in-the-u-s-to-claude-and-anyone-can-try-it-for-free/ (vendor blog, accessed 2026-12-01). Confidence: single-source (vendor). Field-level damages detail not confirmed. Prices come only from third-party listings: Capterra $99.00 starting; Slashdot $99.95 per month (https://www.capterra.com/p/202722/Trellis/; https://slashdot.org/software/p/Trellis.law/). Confidence: unverified.

10. **Docket Alarm publishes its own prices: free tier (5 actions/week), pay-as-you-go $39.99/month plus $4 per document, and flat-fee $99 per user per month.** PACER and state fees are billed separately; Enterprise is unpublished. Source: https://www.docketalarm.com/pricing (accessed 2026-12-01). Confidence: single-source (vendor), with an internal inconsistency on the docket-update fee ($3 per case update on the table, $3 per docket update in the FAQ). The terms are not read, so commercial use is unconfirmed.

11. **Westlaw, Lexis, Bloomberg Law and Practical Law have no vendor-published per-user prices that I could find.** Aggregator figures conflict: Practical Law from $154.05/month (G2) or $279.20 (Capterra); Lexis $75/user/month (Capterra); Westlaw from $107.25/month (Spellbook, multi-year) or $115 (TrustRadius); Bloomberg Law listed as having no pricing plans (TrustRadius). Sources: https://g2.com/products/practical-law/pricing; https://www.capterra.com/p/240700/Practical-Law/pricing/; https://spellbook.com/learn/westlaw-pricing; https://www.trustradius.com/products/bloomberg-law/pricing (all accessed 2026-12-01). Confidence: unverified.

12. **SEDAR+ public use is limited to small unaltered extracts for informational, research or internal purposes; bulk distribution is by subscription.** Sources: https://systems.securities-administrators.ca/?p=4978 (Terms of Use, last updated 28 April 2023); https://www.securities-administrators.ca/wp-content/uploads/2023/05/UPDATED-Privacy-Statement.pdf (accessed 2026-12-01). Confidence: single-source (search summary of the terms; I did not read the full page). Filings after 1 January 2015 are covered.

13. **BAILII prohibits bulk download, scraping and robot indexing without permission, and offers no API.** Sources: https://www.bailii.org/bailii/faq.html; https://knyvet.bailii.org/bailii/copyright.html (accessed 2026-12-01, via search). Confidence: single-source. The BAILII terms page returned HTTP 404 to my fetch. A mirror FAQ suggests a looser older wording; the stricter current rule governs.

14. **EUR-Lex reuse is governed by Decision 2011/833/EU; commercial and non-commercial reuse is generally allowed.** Source: https://eur-lex.europa.eu/content/legal-notice/legal-notice.html (accessed 2026-12-01). Confidence: single-source (primary). Some documents have special conditions.

15. **Rough scope of the Pile of Law corpus and a 256GB size.** Source: https://arxiv.org/abs/2207.00220 (paper title). Confidence: single-source (title only). The size is part of the paper title and was not checked against the data.

## What I could not find or confirm

- **Damages in contract datasets.** None of CUAD, LEDGAR, ContractNLI or MAUD links an award or loss figure to a dispute. CUAD's liquidated-damages label marks the clause, not any payment.
- **Clause-to-dispute linkage in any public source.** I found no public dataset joining contract text to litigation outcomes.
- **Field-level damages in Trellis and CourtListener.** Vendor and wiki pages mention damages, but not the fields, coverage by case type or dollar detail.
- **Official prices** for Westlaw, Lexis, Bloomberg Law, Practical Law and Trellis. Only aggregator figures.
- **Licence terms** for Westlaw, Lexis, Bloomberg Law, Practical Law, Docket Alarm and Trellis. I did not read the terms pages.
- **CanLII terms.** The terms page returned HTTP 403, so I did not confirm its bulk or automated-use rules. I did not try to get around this.
- **ContractNLI licence**: CC BY 4.0 (authors) against CC BY-NC-SA 4.0 (HF mirror). Not resolved.
- **LEDGAR licence**: the CC BY-SA claim in the brief is not supported. CC BY 4.0 is the only licence I found, on the LexGLUE card.
- **SEDAR+ commercial reuse clause**: I did not read the full Terms of Use.
- **BAILII terms page** returned 404; the rule rests on secondary summaries of its pages.
- **Data brokers** (Lex Machina, Bloomberg Litigation Analytics, etc.) were not researched. Lane scope listed them only generally.
- **Publication dates** for CourtListener's wiki page and the Docket Alarm FAQ are not shown.
- **Count of searches**: about 25 searches and fetches, as the brief asked. Some pages returned errors (CanLII 403, BAILII terms 404, LEDGAR HF 401, CUAD site 404; the CourtListener help page redirected to the wiki).

## Implications for Quantify

Ranked shortlist: the cheapest credible dataset combination for a demo.

1. **EDGAR (free, primary, verified) as the contract source.** Pull a small set of public material contracts (for example, merger and commercial agreements) and use them as the firm-side corpus. Check the fair-access rules: 10 requests per second and a declared user agent.
2. **CUAD (free, CC BY 4.0 on the card) as the clause taxonomy and labels.** Use its liquidated-damages and termination-fee categories to tag clauses. Note that the licence covers annotations, not the contracts.
3. **One court-data source for the dispute side.** Options:
   - Trellis: vendor-stated coverage of verdicts and damages awards. Third-party price about $99/month. Cheapest credible if its terms allow the demo. Confirm the terms and get a vendor quote first.
   - Docket Alarm: published pay-as-you-go at $39.99/month plus $4 per document. Lower entry cost, but it covers dockets, not damages, and its terms are unread.
   - CourtListener (free): useful for opinions, but the CC BY-ND 4.0 site licence and the stated personal and research use make it doubtful for a commercial demo without a commercial agreement.
4. **Optional: MAUD (free, CC BY 4.0 per LegalBench) for deal-point structure**, if the demo covers merger terms. Not needed for a dispute-linked demo.

Excluded for the demo: Pile of Law (non-commercial licence), BAILII bulk use (prohibited), SEDAR+ bulk (subscription), SEDAR+ public use (no commercial reuse).

**What would be missing**: no public dataset gives a clause-to-dispute link with damages. The demo will need a hand-built or synthetic linkage: pair a small set of public contracts with court opinions or dockets that quote or litigate the same clause, and label the damages from the opinion text. I have not verified that this is feasible at demo scale. It is my inference from the source review, not a finding.

Subscription data sources (Westlaw, Lexis, Bloomberg Law, Practical Law) are not needed for a demo and have no confirmed prices or terms.

## Open questions this raises for Michael

1. Is the demo allowed to use real contracts from EDGAR as the firm corpus, or should it use synthetic firm data to stay clear of licence and confidentiality questions?
2. Is a Trellis subscription (about $99/month per third-party listing, vendor price unconfirmed) within budget, or is a Docket Alarm pay-as-you-go trial the preferred starting point?
3. Does the demo need to cover Canada or the UK? That would bring in SEDAR+ and BAILII, both of which restrict bulk and commercial reuse.
4. Should Quantify seek a commercial agreement with CourtListener, given its CC BY-ND site licence?
5. Is damages data needed at the award level (from verdicts) or at the clause level (liquidated damages in the contract)? The answer changes which source is worth paying for.
6. Should Lex Machina or other data brokers be researched in a follow-up lane?

## Sources (full list)

All accessed 2026-12-01.

- https://www.sec.gov/os/accessing-edgar-data (SEC EDGAR fair access; primary)
- https://huggingface.co/datasets/cuad/blame/main/README.md (CUAD card; search summary)
- https://www.theatticusproject.org/cuad (CUAD site; returned 404, not used)
- https://hazyresearch.stanford.edu/legalbench/tasks/cuad_liquidated_damages.html (LegalBench CUAD mirror)
- https://huggingface.co/datasets/coastalcph/lex_glue/raw/refs%2Fpr%2F1/README.md (LexGLUE card; search summary)
- https://arxiv.org/pdf/2110.00976 (LexGLUE paper)
- https://arxiv.org/pdf/2110.01799 (ContractNLI paper)
- https://stanfordnlp.github.io/contract-nli (ContractNLI dataset page)
- https://huggingface.co/datasets/kiddothe2b/contract-nli (ContractNLI HF mirror; licence conflict)
- https://huggingface.co/datasets/nlpaueb/ledgar (LEDGAR HF; HTTP 401, not used)
- https://arxiv.org/abs/2301.00876v3 (MAUD paper)
- https://aclanthology.org/2023.emnlp-main.1019 (MAUD, EMNLP 2023)
- https://huggingface.co/datasets/pile-of-law/pile-of-law (Pile of Law card)
- https://arxiv.org/abs/2207.00220 (Pile of Law paper)
- https://lil.law.harvard.edu/blog/2024/03/26/transitions-for-the-caselaw-access-project (CAP transition; primary host)
- https://free.law/2026/05/07/api-included-in-memberships/ (CourtListener membership and rate-limit announcement)
- https://wiki.free.law/c/courtlistener/help/api (CourtListener API and bulk data; undated)
- https://www.courtlistener.com/help/api/ (redirects to the wiki above)
- https://blog.trellis.law/trellis/trellis-brings-the-largest-state-trial-court-dataset-in-the-u-s-to-claude-and-anyone-can-try-it-for-free/ (Trellis vendor blog)
- https://www.capterra.com/p/202722/Trellis/ (third-party Trellis price)
- https://slashdot.org/software/p/Trellis.law/ (third-party Trellis price)
- https://www.docketalarm.com/pricing (Docket Alarm official pricing)
- https://g2.com/products/practical-law/pricing (third-party Practical Law price)
- https://www.capterra.com/p/240700/Practical-Law/pricing/ (third-party Practical Law price)
- https://spellbook.com/learn/westlaw-pricing (third-party Westlaw price)
- https://www.trustradius.com/products/bloomberg-law/pricing (third-party Bloomberg Law pricing)
- https://systems.securities-administrators.ca/?p=4978 (SEDAR+ Terms of Use; search summary)
- https://www.securities-administrators.ca/wp-content/uploads/2023/05/UPDATED-Privacy-Statement.pdf (SEDAR+ privacy statement)
- https://www.bailii.org/bailii/faq.html (BAILII FAQ; search result)
- https://knyvet.bailii.org/bailii/copyright.html (BAILII copyright page mirror; search result)
- https://eur-lex.europa.eu/content/legal-notice/legal-notice.html (EUR-Lex legal notice)
- https://www.canlii.org/en/info/terms.html (CanLII terms; HTTP 403, not read)
</content>
