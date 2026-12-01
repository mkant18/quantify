# Lane 1: Existing Products (contract analytics, CLM, AI drafting, litigation analytics)
Researched: 2026-12-01   Agent: Lane 1 research agent (Claude Haiku 5.5)

## Bottom line
I found no commercial product that joins a firm's contract wording to post-signature dispute outcomes or cost at clause level. Contract tools (Litera's Kira, Luminance, Spellbook, Harvey, Ironclad, Workday/Evisort) extract, review, redline and draft clauses, and some vendors say they use "historical outcomes" without showing how. Litigation tools (Lex Machina, Pre/Dicta, Trellis, Solomonic, Theo AI) forecast or describe court outcomes by judge, motion, court or case type, not by contract term. The nearest match is an academic proposal, Spencer Williams's 2019 "Predictive Contracting" article. Treat the gap as provisional: this was a limited search of about 22 lookups, and several vendor claims could not be checked against primary sources.

## Findings

Comparison table (details and sources in the numbered findings below):

| # | Product (vendor) | Category | Main users | Delivery | Links clause wording to dispute outcome or cost? |
|---|---|---|---|---|---|
| 1 | Kira (Litera) | Clause extraction and review | Law firms, deal teams (M&A, finance, real estate) | Enterprise software, part of Litera suite | No (no outcome or dispute analytics on vendor page) |
| 2 | Zuva Analyze and DocAI (Zuva) | Clause extraction, API | Corporate legal departments (Analyze); developers (DocAI) | SaaS and API | No evidence found |
| 3 | Luminance | Contract intelligence (Discover, Negotiate, Automate) | Enterprise legal, procurement, finance | Enterprise platform | No (vendor page mentions risk and financial exposure, not disputes) |
| 4 | Spellbook | AI drafting and redlining in Word, plus lifecycle | In-house and law firm commercial teams | Word add-in, web | No evidence found |
| 5 | Harvey | General legal AI (drafting, research, agents) | Large law firms, in-house teams | Enterprise SaaS | No evidence found for outcome linkage |
| 6 | Ironclad | CLM with AI assistant and analytics | Enterprise legal, procurement | Cloud SaaS, annual contracts | Partly claimed (clause-performance analytics); no dispute data shown |
| 7 | Evisort (now Workday) | Contract repository and AI extraction | Workday customers, finance and HR | Within Workday suite | No evidence found |
| 8 | Lexion (DocuSign, unconfirmed) | CLM and AI extraction | Enterprise legal | SaaS | Not confirmed |
| 9 | Lex Machina (LexisNexis) | Litigation analytics incl. contracts module | Litigators, in-house counsel, firms | Web platform | No clause-level analysis found; outcomes by case type |
| 10 | Pre/Dicta | Judicial and motion outcome prediction | Litigators, funders | Web platform | No; judge and motion-level |
| 11 | Trellis | State trial court analytics | Litigators | Web platform | No; judge, motion and court-level |
| 12 | Solomonic | UK High Court litigation analytics | UK litigators, funders | Web platform | No clause-level analysis found; claims and outcome tendencies |
| 13 | Theo AI | Settlement and case-outcome prediction | Litigation funders, firms | Platform | No; case-level prediction |
| 14 | Thomson Reuters CoCounsel | GenAI for legal, incl. contract review and tabular analysis | Law firms, corporate legal | Web and Word | Not confirmed for outcomes |
| 15 | Bloomberg Law | Litigation analytics and research | Litigators | Web | Not found |

### A. Contract analytics and review

**1. Kira is now a Litera product, and its vendor page describes extraction and review for deal teams, not outcome analytics.** Litera agreed to acquire Kira Systems in August 2021, and the acquisition took Kira's core contract-analysis product, Workbench, and its brand. Sources: https://www.lawnext.com/2021/08/litera-to-acquire-legal-ai-pioneer-kira-systems-enhancing-its-transaction-management-offering.html and https://www.canadianlawyermag.com/resources/legal-technology/acquisition-by-litera-is-a-helpful-step-on-road-to-ubiquity-in-contract-analysis-kira-systems-ceo/358837 (both accessed 2026-12-01). Confidence: verified (two independent sources). The Litera Kira page, accessed 2026-12-01 at https://www.litera.com/products/kira (the old kirasystems.com URL redirects there), lists more than 1,400 pre-built smart fields, collaborative review grids for M&A, real estate and finance, and Microsoft 365 integration. It says nothing about disputes, litigation or outcome forecasting. Its "predictive AI" refers to extraction accuracy. Confidence: verified (primary vendor page; absence observed on that page only).

**2. Zuva was spun out of Kira and sells to in-house teams, not law firms.** Zuva launched DocAI as an API product in 2021 and an end-user tool, Zuva Analyze, in September 2024. Per the 2024 LawSites report, the Litera acquisition terms restrict Analyze to corporate legal departments. Sources: https://www.lawnext.com/2024/09/kira-spin-off-zuva-unveils-new-contract-review-ai-for-in-house-legal-teams-zuva-analyze.html and https://lawnext.com/2021/09/fueled-by-20m-raise-kira-spin-off-zuva-reveals-its-first-product.html (accessed 2026-12-01). The 2021 article headline refers to a $20M raise, which I did not check further. Confidence: single-source for the sales restriction and funding. Zuva's own site was not fetched.

**3. Luminance positions itself as enterprise contract intelligence, not dispute analytics.** The vendor site describes three products: Discover (portfolio risk and obligations), Negotiate (precedent and playbook use during negotiation) and Automate (intake-to-signature workflows). It targets Legal, Procurement, Finance and others, and claims more than 1,000 enterprise customers. Source: https://www.luminance.com/ (accessed 2026-12-01, summarised by fetch). The page does not mention dispute outcomes or litigation, and it does not tie specific clauses to costs. Confidence: verified (primary vendor page); the customer count and "75% reduction" figure are vendor claims.

**4. Thomson Reuters CoCounsel offers contract review and tabular analysis, and its productivity figure comes from a commissioned study.** CoCounsel Legal's 2026 features include an agentic contract review layer and Tabular Analysis, which extracts fields such as governing law and confidentiality clauses across many documents. Sources: https://legal.thomsonreuters.com/blog/tabular-analysis-in-cocounsel-legal-turn-thousands-of-documents-into-actionable-insights/ and https://legal.thomsonreuters.com/en/products/cocounsel-legal/corp (accessed 2026-12-01, via search results). The "75% reduction in contract review time" claim is attributed to a Forrester Total Economic Impact study commissioned by Thomson Reuters. Confidence: single-source for the product features; the 75% figure is vendor-sponsored.

**5. Spellbook is an AI drafting and redlining tool built into Word, and in July 2026 it added autonomous lifecycle management.** Its Word-based redlining proposes tracked changes under the lawyer's name and flags non-market terms. Sources: https://spellbook.com/gpt-4 and https://www.spellbook.com/ai-contract-drafting (accessed 2026-12-01, via search results). A National Law Review article reports the July 2026 "Autonomous Contract Management" launch, 4,500 legal teams in 85 countries, and more than $120M raised across four rounds, plus a $40M debt facility from RBCx. Source: https://natlawreview.com/article/spellbook-builds-its-ai-foundation-launch-autonomous-contract-management (accessed 2026-12-01). Confidence: single-source for the funding and customer figures; the product features come from the vendor's marketing pages, not checked against a primary page. The search summary also reported a projected $100M ARR for 2026, which I could not trace to a specific page, so I have left it out. No outcome or dispute linkage was found.

**6. Ironclad reached $200M ARR and offers analytics that it frames around deal speed and revenue, not disputes.** Ironclad's own announcement, dated 12 February 2026, reports more than $200M in annual recurring revenue. Source: https://ironcladapp.com/news/ironclad-surpasses-200-million-in-annual-recurring-revenue (accessed 2026-12-01; only the headline and date were available, not the full article). Its analytics article says portfolio dashboards can show clause usage, turnaround times and risk distribution, and that analytics can reveal which clause positions yield better results. The example given concerns deal speed and revenue, not disputes. Source: https://ironcladapp.com/resources/articles/contract-management-analytics-turning-data-into-decisions (accessed 2026-12-01, via search summary; not fetched). Confidence: verified for ARR (primary source, headline only); single-source for the analytics description. Pricing is not published; Sacra describes it as premium and annual (https://sacra.com/c/ironclad/, accessed 2026-12-01; secondary, unverified).

**7. Workday acquired Evisort in September 2024.** Workday announced the agreement on 17 September 2024 for an undisclosed price, to add contract document intelligence to its finance and HR products. Sources: https://newsroom.workday.com/2024-09-17-Workday-Signs-Definitive-Agreement-to-Acquire-Evisort?asPDF=1 and https://techcrunch.com/2024/09/17/workday-acquires-ai-powered-document-platform-evisort (accessed 2026-12-01). Confidence: verified (primary press release plus TechCrunch). No outcome or dispute linkage was found.

**8. Lexion's acquisition by DocuSign is unconfirmed.** A CB Insights comparison page says DocuSign acquired Lexion in May 2024. I found no DocuSign press release or second source. Source: https://www.cbinsights.com/compare/evisort-vs-lexion (accessed 2026-12-01). Confidence: unverified.

**9. Harvey is a general legal AI platform with a September 2026 raise at a $15.5B valuation.** Harvey's announcement, dated 9 September 2026, reports a $550M round at a $15.5B valuation, co-led by Diffusion and Lightspeed Venture Partners. It says about 80% of AmLaw 100 firms use the platform and that five of the Fortune 10 use it in-house. Source: https://www.harvey.ai/blog/harvey-raises-dollar550m-at-a-dollar155b-valuation-to-help-legal-teams-own-their-intelligence (accessed 2026-12-01, fetched). Dates conflict: SiliconANGLE reported on 7 August 2026 that Harvey was "reportedly raising" at $15.5B (https://siliconangle.com/2026/08/07/legal-ai-startup-harvey-reportedly-raising-500m-15-5b-valuation/), and DefiLlama lists 8 August 2026 (https://defillama.com/pre-ipo/harvey). Confidence: verified for the announcement itself (primary); the closing date is single-source. Harvey's contract-intelligence blog (https://www.harvey.ai/blog/contract-intelligence, accessed 2026-12-01, via search summary only) frames clause-level search as retrieval for disputes, not outcome analysis. Confidence: unverified. I did not confirm any earlier-2026 round figures beyond a CFOtech headline (https://cfotech.com.au/story/harvey-raises-usd-200-million-in-ai-legal-funding, $200M at $11B, March 2026, single-source).

### B. Clause risk and outcome linkage (the Quantify-relevant gap)

**10. Vendors say their tools learn from dispute history, but I found no published method or validation.** SpotDraft says its contract scoring draws on historical outcomes (https://www.spotdraft.com/blog/contract-analytics, accessed 2026-12-01, via search summary), and DocJuris says its system compares provisions against historical outcomes (https://www.docjuris.com/post/contract-analytics, accessed 2026-12-01, via search summary). Neither page, as summarised, explains how outcomes are linked or tested. Confidence: unverified. A search summary also cites a 27% fall in post-signature disputes at one enterprise; I could not trace the source, so it is omitted.

**11. Spencer Williams's "Predictive Contracting" (2019) is the closest concept in print, but it is a proposal, not a product.** The article appeared in the Columbia Business Law Review in 2019. It proposes that drafters use data on whether contracts led to litigation, with a system that predicts links between terms and outcomes, and it discusses data privacy, unauthorised practice and information inequality as constraints. Sources: https://journals.library.columbia.edu/index.php/CBLR/article/view/3425 and https://core.ac.uk/download/267804895.pdf (accessed 2026-12-01; the PDF was not read in full). Confidence: verified for existence and summary (journal page); single-source for the full content description.

**12. A single informal test suggests text-only dispute prediction is possible in one narrow domain.** A blog post reports that a tool scoring prediction-market resolution rules predicted which contracts would be disputed better than chance. I did not open the post, so I have not recorded its URL or figures. Confidence: unverified. It is not evidence about legal contracts.

### C. Litigation and outcome analytics

**13. Lex Machina's contracts module tracks outcome findings and damages by case type, not by clause.** LexisNexis reports that the contracts module covers about 85,000 commercial cases plus about 50,000 non-commercial contract cases since 2009. It tracks findings such as breach, existence, rescission, termination and defences, along with timing, damages and judge, counsel and party data. Its 2024 report counts more than $13B in contract damages for 2021 to 2023. Sources: https://www.lexisnexis.com/community/insights/legal/lex-machina/b/lex-machina/posts/lex-machina-releases-its-2024-contracts-commercial-litigation-report and https://legal.lexisnexis.com/2024-Contract-Lit-Report (accessed 2026-12-01, via search summary; the Lex Machina and LexisNexis pages failed to fetch). Confidence: single-source (vendor-reported). The search summary found no clause-level analysis, such as indemnity or liability-cap outcomes.

**14. Pre/Dicta predicts motion outcomes for federal judges, and it does not link to contract wording.** It began with motions to dismiss, using docket data and judge biographical and financial data, and by November 2023 covered summary judgment, transfer, class certification and motions to compel. Its August 2025 update added appellate forecasting and more motion types. Sources: https://www.globenewswire.com/news-release/2023/11/14/2780154/0/en/Pre-Dicta-Expands-its-AI-Powered-Litigation-Prediction-Platform-Now-Includes-Motion-for-Summary-Judgment-Class-Certification-Case-Timelines-and-More.html (2023), https://www.lawnext.com/2025/08/legal-analytics-platform-pre-dicta-expands-its-judicial-modeling-adding-appellate-forecasting-enhanced-biographical-analysis-and-comparative-predictions.html (2025), and https://www.lawnext.com/2022/07/new-judicial-analytics-product-predicts-motion-outcomes-with-claimed-86-7-accuracy.html (2022) (all accessed 2026-12-01). Confidence: verified for module expansion (two sources). The accuracy claim is self-reported and inconsistent: the 2022 headline says 86.7%, and the 2023 release cites 85%. Unverified.

**15. Trellis covers state trial courts and reports judge and motion ruling rates.** Trellis describes judge reports with ruling and grant rates and projected durations. An Above the Law article reports coverage of 17 states, roughly 475 counties and more than 100 million filings. Sources: https://blog.trellis.law/trellis/stop-guessing-and-see-exactly-how-state-courts-rule-on-motions-and-other-key-litigation-events/ and https://abovethelaw.com/?p=846669 (accessed 2026-12-01, via search summary). Confidence: single-source; coverage figures are vendor and press claims. No contract-term linkage found.

**16. Solomonic covers UK High Court commercial disputes, with outcome tendencies but no clause analysis found.** Its commercial module covers banking, business, shipping, technology, commercial and construction claims since 2014, with party and firm data and outcome tendencies. A Court of Appeal module was announced in January 2026, which HSF Kramer also reported. Sources: https://solomonic.co.uk/product and https://www.hsfkramer.com/news/2026-01/solomonic-partners-with-hsf-kramer-to-extend-litigation-analytics-into-court-of-appeal (accessed 2026-12-01, via search summary). The 12,500 user count is self-reported. Confidence: verified for module scope (vendor site plus HSF Kramer); user count unverified.

**17. Theo AI predicts case outcomes and settlements, and its funding is about $10M across three rounds.** It raised a $2.2M pre-seed in November 2024, a $4.2M seed in May 2025 (co-led by NextView and Collide Capital), and a further round in November 2025 led by Run Ventures. Sources: https://www.artificiallawyer.com/2024/11/20/theo-ai-raises-2-2m-for-litigation-outcome-prediction/, https://www.artificiallawyer.com/2025/05/19/theo-ai-bags-4-2m-seed-for-case-prediction/ and https://siliconangle.com/2025/11/12/legal-ai-startup-theo-ai-lands-3m-grow-predictive-litigation-tools/ (accessed 2026-12-01). Confidence: verified for the first two rounds (two sources); the November 2025 amount is inconsistent ($3M headline, $3.4M in the body), and the CB Insights total of $9.8M is single-source. Its focus is case and settlement prediction for funders and firms, not contract terms.

**18. Thomson Reuters's "Know Your Judge" is powered by a Litigation Analytics product, but I could not confirm whose.** The search summary describes it as analysing a judge's past rulings and cited precedents. I did not open the page it came from. Confidence: unverified.

## What I could not find or confirm
- **Bloomberg Law's litigation analytics and contract tools:** no results addressed the 2026 offering, so I cannot compare it.
- **A commercial product that links clause wording to post-signature dispute or cost data:** none found. Vendors use phrases such as "historical outcomes" with no method or validation published. This is absence of evidence from a limited search.
- **Lexion and DocuSign:** the acquisition appears in one database only.
- **Luminance and Spellbook revenue:** a search summary gave ARR figures ($30M for Luminance in 2024; a $100M 2026 projection for Spellbook), but I could not trace them to a source URL, so I have not used them.
- **Ironclad funding and valuation:** Sacra reports about $333M raised and a $3.2B valuation in 2025, while a tear sheet dates the $3.2B valuation to January 2022 (Caplight data). Sources conflict and neither is primary. Unverified.
- **Ironclad's AI launches:** the March 2026 assistant and October 2026 procurement agents appear only in a search summary. Unverified.
- **Pricing for any product:** no vendor publishes list prices for these tools, and I did not seek out third-party price data.
- **Icertis, Gartner-rated tools, Clio, DocuSign CLM, Concord, LegalSifter and Kira's Zuva pricing:** not researched in depth; not covered beyond the snippets above.
- **Lex Machina and LexisNexis pages:** direct fetches failed (one header overflow, one redirect not followed). Their claims come from search summaries.
- **The Harvey contract-intelligence and SpotDraft/DocJuris pages:** read only as search summaries, not fetched.
- **The Williams PDF:** the journal abstract was reviewed, not the full article.
- **Trellis and Solomonic product pages:** coverage numbers are vendor and press claims, not checked against primary data.

## Implications for Quantify
- **The gap is real in public sources, but narrow.** Contract tools extract and draft; litigation tools predict court outcomes by judge, motion or case type. Neither joins a firm's own clauses to its own disputes and costs. That join is what Quantify proposes, so the positioning holds, provided it is stated as "not found in public sources as of 2026-12-01".
- **Lex Machina and Solomonic are the data-adjacent comparators.** Both hold public court outcomes. A demo could use public court data for outcome side, with clearly labelled synthetic or public contract text, without needing their data.
- **Theo AI and Pre/Dicta show that outcome prediction sells**, which supports the commercial case for a decision tool, but both are judge- or case-level. Quantify's clause-level claim should be presented as a hypothesis to test, not a proven result.
- **Expect buyers to ask how Quantify differs from Kira, Spellbook and Ironclad.** Those vendors already have clause extraction and redlining; Quantify's distinctive part is the outcome and cost link.
- **Demo risk:** the vendors' "historical outcomes" language suggests prospects may already believe this exists. Quantify will need a worked example showing a clause-to-dispute chain with the method visible.

## Open questions this raises for Michael
1. Is the first demo's dispute and cost data going to be public (for example, US federal contract cases from Lex Machina-style public dockets), synthetic, or a mix? Each choice has different evidence strength.
2. Does "clause risk" mean the clause caused the dispute, or that the clause co-occurs with disputes? The answer determines whether a claim of causation is available.
3. Should Quantify compete with Kira, Spellbook and Ironclad, or position as a layer on top of their extraction output?
4. Have you spoken to any firm's legal ops team about whether they track dispute cost by clause? That is the assumption Lane 1 cannot test.
5. Should a follow-up lane check Icertis, DocJuris and SpotDraft in depth, and attempt to read the Lex Machina and Trellis product pages directly?

## Sources (full list)
All sources accessed 2026-12-01.

1. https://www.lawnext.com/2021/08/litera-to-acquire-legal-ai-pioneer-kira-systems-enhancing-its-transaction-management-offering.html (Litera acquisition of Kira, 2021)
2. https://www.canadianlawyermag.com/resources/legal-technology/acquisition-by-litera-is-a-helpful-step-on-road-to-ubiquity-in-contract-analysis-kira-systems-ceo/358837 (Kira acquisition, 2021)
3. https://www.litera.com/products/kira (Kira product page; fetched)
4. https://www.lawnext.com/2024/09/kira-spin-off-zuva-unveils-new-contract-review-ai-for-in-house-legal-teams-zuva-analyze.html (Zuva Analyze, 2024)
5. https://lawnext.com/2021/09/fueled-by-20m-raise-kira-spin-off-zuva-reveals-its-first-product.html (Zuva DocAI, 2021)
6. https://www.luminance.com/ (Luminance product page; fetched)
7. https://legal.thomsonreuters.com/blog/tabular-analysis-in-cocounsel-legal-turn-thousands-of-documents-into-actionable-insights/ (CoCounsel Tabular Analysis; search result)
8. https://legal.thomsonreuters.com/en/products/cocounsel-legal/corp (CoCounsel contract review and 75% claim; search result)
9. https://spellbook.com/gpt-4 (Spellbook Word redlining; search result)
10. https://www.spellbook.com/ai-contract-drafting (Spellbook drafting; search result)
11. https://natlawreview.com/article/spellbook-builds-its-ai-foundation-launch-autonomous-contract-management (Spellbook July 2026 launch and funding; search result)
12. https://ironcladapp.com/news/ironclad-surpasses-200-million-in-annual-recurring-revenue (Ironclad $200M ARR, 12 Feb 2026; fetched headline)
13. https://ironcladapp.com/resources/articles/contract-management-analytics-turning-data-into-decisions (Ironclad analytics; search result)
14. https://sacra.com/c/ironclad/ (Ironclad funding and pricing; secondary, unverified)
15. https://newsroom.workday.com/2024-09-17-Workday-Signs-Definitive-Agreement-to-Acquire-Evisort?asPDF=1 (Workday/Evisort press release)
16. https://techcrunch.com/2024/09/17/workday-acquires-ai-powered-document-platform-evisort (Workday/Evisort)
17. https://www.cbinsights.com/compare/evisort-vs-lexion (Lexion acquisition claim; single source)
18. https://www.harvey.ai/blog/harvey-raises-dollar550m-at-a-dollar155b-valuation-to-help-legal-teams-own-their-intelligence (Harvey round; fetched)
19. https://siliconangle.com/2026/08/07/legal-ai-startup-harvey-reportedly-raising-500m-15-5b-valuation/ (Harvey reported raise, Aug 2026)
20. https://defillama.com/pre-ipo/harvey (Harvey round date conflict; secondary)
21. https://www.harvey.ai/blog/contract-intelligence (Harvey contract intelligence; search summary only)
22. https://cfotech.com.au/story/harvey-raises-usd-200-million-in-ai-legal-funding (Harvey March 2026 round; single source)
23. https://www.spotdraft.com/blog/contract-analytics (SpotDraft outcome scoring claim; search summary only)
24. https://www.docjuris.com/post/contract-analytics (DocJuris outcome comparison claim; search summary only)
25. https://journals.library.columbia.edu/index.php/CBLR/article/view/3425 (Williams, Predictive Contracting, 2019)
26. https://core.ac.uk/download/267804895.pdf (Williams paper PDF; not read in full)
27. https://www.lexisnexis.com/community/insights/legal/lex-machina/b/lex-machina/posts/lex-machina-releases-its-2024-contracts-commercial-litigation-report (Lex Machina 2024 contracts report; search summary)
28. https://legal.lexisnexis.com/2024-Contract-Lit-Report (Lex Machina contract litigation report; search summary)
29. https://www.globenewswire.com/news-release/2023/11/14/2780154/0/en/Pre-Dicta-Expands-its-AI-Powered-Litigation-Prediction-Platform-Now-Includes-Motion-for-Summary-Judgment-Class-Certification-Case-Timelines-and-More.html (Pre/Dicta 2023)
30. https://www.lawnext.com/2025/08/legal-analytics-platform-pre-dicta-expands-its-judicial-modeling-adding-appellate-forecasting-enhanced-biographical-analysis-and-comparative-predictions.html (Pre/Dicta 2025)
31. https://www.lawnext.com/2022/07/new-judicial-analytics-product-predicts-motion-outcomes-with-claimed-86-7-accuracy.html (Pre/Dicta 2022 launch and accuracy claim)
32. https://blog.trellis.law/trellis/stop-guessing-and-see-exactly-how-state-courts-rule-on-motions-and-other-key-litigation-events/ (Trellis; search result)
33. https://abovethelaw.com/?p=846669 (Trellis coverage; search summary)
34. https://solomonic.co.uk/product (Solomonic product; search result)
35. https://www.hsfkramer.com/news/2026-01/solomonic-partners-with-hsf-kramer-to-extend-litigation-analytics-into-court-of-appeal (Solomonic Court of Appeal, Jan 2026)
36. https://www.artificiallawyer.com/2024/11/20/theo-ai-raises-2-2m-for-litigation-outcome-prediction/ (Theo AI pre-seed)
37. https://www.artificiallawyer.com/2025/05/19/theo-ai-bags-4-2m-seed-for-case-prediction/ (Theo AI seed)
38. https://siliconangle.com/2025/11/12/legal-ai-startup-theo-ai-lands-3m-grow-predictive-litigation-tools/ (Theo AI November 2025 round)
39. https://www.cbinsights.com/company/theo-ai/financials (Theo AI total funding; secondary)
40. https://www.cbinsights.com/investor/ironclad (Ironclad funding tracker; conflicting, secondary, unverified)
