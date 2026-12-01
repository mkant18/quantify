# Lane 2: Why it hasn't been done
Researched: 2026-12-01   Agent: Lane 2 research agent (Claude Sonnet 5.5)

Method note: about 13 searches and 5 fetches. Only the two arXiv pages were read directly. Everything else comes from search-result summaries of the linked pages, not the full papers. Academic findings are therefore marked single-source unless two independent pages agree. All access dates are 2026-12-01.

## Bottom line
The nearest published work does not link clause wording to dispute outcomes at a firm level. It studies how often terms appear, how bond prices react, and how lawyers draft. It does not measure which clause caused which dispute and at what cost. The best-evidenced barriers are selection bias in litigated cases, secrecy of settlements, and lawyer drafting habits that keep boilerplate unchanged. Some contract-text-to-dispute prediction exists, but it is narrow (prediction-market rules, construction) and weak at the level of individual cases. Billable-hour disincentives, malpractice exposure and "no labelled cause-and-effect data" are plausible but I found no direct evidence for them. Public data can support a demo, but it will be biased toward cases that were litigated.

## Findings

### A. Structural reasons with some evidence

1. **Litigated cases are a biased sample of disputes.** Priest and Klein (1984) modelled that cases reaching trial are those where the parties' expectations diverge, so win rates in litigated cases say little about the underlying disputes. Their strong prediction (plaintiff win rate near 50%) has only modest empirical support, but the selection logic itself is treated as sound. Method: formal economic model, tested by later empirical papers (for example Siegelman and Donohue on employment cases, where win rates moved with the business cycle).
   - https://www.yalejreg.com/print/the-selection-of-disputes-at-forty/ (accessed 2026-12-01)
   - https://www.rand.org/pubs/reports/R3032.html (accessed 2026-12-01)
   - Confidence: verified (multiple independent pages describe the same model and its mixed empirical support; I did not read the originals).

2. **Settlement terms are private and hard to study.** A 2026 Stanford policy brief says secret settlements are private contracts that are notoriously difficult to study, and that the policy debate lacks empirical evidence. Engstrom and co-authors analysed 250,000+ Los Angeles Superior Court filings (machine learning plus about two dozen practitioner interviews) to assess California's STAND Act. They found no sign it changed litigation intensity. The settlement-amount finding in that work is interview-based, not a systematic dataset. Bachar's article examines confidentiality and plaintiffs' settlement decisions.
   - https://clp.law.stanford.edu/wp-content/uploads/2026/05/Secret-Settlement-Reform_Final.pdf (accessed 2026-12-01)
   - https://lawreview.uchicago.edu/sites/default/files/2025-01/02_Engstrom%20et%20al._ART_Final.pdf (accessed 2026-12-01)
   - Confidence: single-source for the "hard to study" claim (the Stanford brief, as summarised); the Engstrom study is a primary source.

3. **Lawyers rarely change boilerplate, even after a court surprises them.** Gulati and Scott's book on the pari passu clause (sovereign bonds) reports that more than 90% of contracts issued after the surprising ruling did not clarify the clause. Method: more than 1,000 sovereign debt contracts reviewed, plus hundreds of practitioner interviews. They attribute the inertia to big-firm pressures (volume, hidden conflicts), not to evidence-based drafting. Weidemaier, Scott and Gulati (Law & Social Inquiry) combine interviews and a contract dataset and find lawyers' own origin stories for the clause are inaccurate.
   - https://scholarship.law.columbia.edu/faculty_scholarship/1707 (accessed 2026-12-01)
   - https://scholarship.law.duke.edu/faculty_scholarship/2468/ (accessed 2026-12-01)
   - https://resolve.cambridge.org/core/journals/law-and-social-inquiry/article/origin-myths-contracts-and-the-hunt-for-pari-passu/70E5CE4CBE71CB6C30597BDF8410FF8F (accessed 2026-12-01)
   - Confidence: verified (Columbia and Duke abstracts agree; Cambridge page independent for the second study).

4. **Markets often do not price clause wording, so there is no "evidence loop".** Scott, Choi and Gulati (BU Law Review, 2020) report that more than a dozen studies failed to find a price effect for collective action clauses. Their own test uses Venezuela's debt crisis and also finds no price differences. They argue pricing depends on whether an activist creditor is seen to enforce. Kahan's comment broadly agrees but disputes parts of the model. Choi and Gulati (2004, "Innovation in Boilerplate") use 1995 to early 2004 sovereign bond data and attribute slow adoption of new terms to issuers' lawyers handling many offerings.
   - https://www.bu.edu/bulawreview/files/2020/01/SCOTT-CHOI-GULATI.pdf (accessed 2026-12-01; PDF did not render through my fetch tool, so I relied on the search summary)
   - https://www.bu.edu/bulawreview/files/2020/01/KAHAN.pdf (accessed 2026-12-01)
   - Confidence: single-source for the details (search summary of the PDFs); the existence of the paper and the comment is verified.

5. **Dispute-resolution clauses are widely studied as drafting choices, not as causes of outcomes.** Eisenberg and Miller coded thousands of exhibits to SEC filings. Findings: about 11% of about 2,858 contracts had binding arbitration clauses and the rate fell with standardisation; about 20% waived jury trial; fee-shifting clauses departed from the American rule in about 60% of 2,347 contracts. These measure prevalence and correlates (contract type, forum, standardisation). The search results did not show any linkage to litigation rates.
   - https://gretchen.law.nyu.edu/fac-articles/780 (accessed 2026-12-01)
   - https://scholarship.law.cornell.edu/facpub/342 (accessed 2026-12-01)
   - Confidence: single-source (search summary; the specific figures should be checked against the papers before reuse).

6. **Law firm templates drive which terms appear.** One University of Chicago Law Review article reportedly finds that whether a contract addresses dispute settlement is determined almost entirely by the law firm's template. Buccola and Hoffman's "Precedent Terms" (2025) argues many terms vary between deals without moving price, and uses interviews in the leveraged loan market (interviews suggest they account for a large share of variation). This means clause variation in a firm's history may reflect template lineage, not deliberate choices, which complicates causal inference.
   - https://lawreview.uchicago.edu/print-archive/stickiness-and-incomplete-contracts (accessed 2026-12-01)
   - https://chicagounbound.uchicago.edu/law_and_economics/1032/ (accessed 2026-12-01)
   - Confidence: single-source each.

7. **Efforts clauses: the literature is doctrinal, not empirical.** Delaware decisions (Williams, Akorn, Alliance Data, ITG Brands) are read by practitioners as treating "efforts" variants as largely interchangeable and "best efforts" as qualified by reasonableness, contrary to the drafters' hierarchy. A Georgetown Law Journal piece (Thau, 2021) critiques this and argues for a hierarchy. I did not find a systematic empirical study of efforts-clause wording against outcomes. Method of this literature: case-law analysis.
   - https://www.skadden.com/insights/publications/2018/10/reasonable-efforts-clauses-in-delaware (accessed 2026-12-01)
   - https://restructuring.weil.com/international/the-supposed-hierarchy-of-efforts-clauses/ (accessed 2026-12-01)
   - https://www.law.georgetown.edu/georgetown-law-journal/wp-content/uploads/sites/26/2021/03/Thau_Is-This-Really-the-Best-We-Can-Do-American-Courts-Irrational-Efforts-Clause-Jurisprudence-and-How-We-Can-Start-to-Fix-It.pdf (accessed 2026-12-01)
   - Confidence: verified for the case-law reading (Skadden and Weil independent); the "no empirical study found" point is a negative and unverified.

### B. Prediction from text or case records

8. **Predicting disputes from contract text (prediction-market rules).** Mahrous and Di Pietro (arXiv, October 2026): near-census of 802,863 resolved Polymarket markets (Jan 2023 to May 2026), launch-time features only. Dispute AUC about 0.78 but precision very low (base rate 0.31%, average precision 0.012). Wording added little over topic; performance fell sharply under a time-split for volume. The authors present the results as associations, not causal effects of drafting. This is a lone analogue, not legal contracts between firms.
   - https://arxiv.org/abs/2610.29578 (accessed 2026-12-01; read directly; preprint, not peer reviewed as far as I could see, though the page says accepted at ICAIF 2026)
   - Confidence: single-source.

9. **Predictability of civil litigation is limited, especially for business cases.** Lera, Firouzi, Habshush and Mahari (arXiv, May 2026, v3 October 2026): 835,190 filings in 102,721 federal and state cases across 12 states. They forecast plaintiff win, loss or settlement from the record at each filing. Overall 61% of forecasts are correct; business/corporate, IP and property cases and corporate-party cases are the least predictable; richer facts, judge and counsel data add little for unpredictable cases. Directly relevant: Quantify's target (commercial disputes) sits in the hard region.
   - https://arxiv.org/abs/2605.06151 (accessed 2026-12-01; read directly; preprint)
   - Confidence: single-source.

10. **Other ML dispute-prediction work is in narrow fields and gains from text are modest.** Construction dispute outcome models using contract, dispute and project attributes reached about 72% accuracy with an SVM (2024 journal paper, paywalled; abstract only). A financial-ADR settlement paper reports F1 0.70 to 0.73 with a multi-task text model. A patent thesis found patent text embeddings did not improve prediction. These are search-summary descriptions only.
    - https://www.emerald.com/insight/content/doi/10.1108/ECAM-05-2023-0510/full/html (accessed 2026-12-01; paywalled)
    - https://arxiv.org/pdf/2607.17112 (accessed 2026-12-01)
    - https://epublications.vu.lt/object/elaba:277679252/277679252.pdf (accessed 2026-12-01)
    - Confidence: single-source each; I did not open the full texts.

### C. Confidentiality, incentives (partly evidenced)

11. **Client confidentiality constrains pooling client data into a tool.** ABA Formal Opinion 512 (July 2024) says client informed consent is required before inputting representation information into generative AI tools, including self-learning ones, and that boilerplate engagement-letter consent is not enough. Some commentators argue it does not require consent for all AI use. This is about generative AI tools, not graph analytics, but the confidentiality logic (Rule 1.6) would be applied to any cross-client use. Note: a firm analysing its own matters internally is a different case from pooling across firms or clients.
    - https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/ (accessed 2026-12-01)
    - https://jolt.law.harvard.edu/digest/ai-confidentiality-and-the-stratified-legal-profession (accessed 2026-12-01)
    - Confidence: verified for the opinion's consent requirement (two sources agree; the ABA news page returned 403 so I did not read the ABA's own summary directly); my application to graph analytics is unverified.

12. **Billable-hour incentives dampen efficiency tools (recent evidence is about AI, not contract analytics).** Bloomberg Law (October 2025) quotes a legal tech executive saying lawyers have few short-term incentives to become more efficient with AI. An ACC-Everlaw survey (about 650 respondents, mid-2025) found nearly 60% of in-house counsel saw no noticeable savings from outside counsel's AI use. A LexisNexis UK survey says only 17% think the billable hour will be abandoned because of AI. These are vendor-commissioned or media-reported surveys; Bloomberg is partly paywalled (excerpts only).
    - https://news.bloomberglaw.com/states-of-play/ai-does-little-to-reduce-law-firm-billable-hours-survey-shows (accessed 2026-12-01)
    - https://www.lexisnexis.co.uk/insights/the-ai-culture-clash/index.html (accessed 2026-12-01)
    - Confidence: single-source each (the claims are about attitudes to AI and fees, not about evidence-based drafting tools).

## What I could not find or confirm
- **Direct evidence for several named reasons.** Malpractice exposure from relying on a risk score, data silos between firms and clients as a cited barrier, and the scarcity of labelled cause-and-effect data: I found no study or authoritative source for any of these. They are plausible but unevidenced (see below).
- **Any study that links specific contract clauses to dispute rates or costs at scale.** Not found; a negative result from about 13 searches, so not conclusive. The nearest items are pricing studies (CACs), prevalence studies (Eisenberg and Miller) and the Mahrous and Di Pietro preprint.
- **Eisenberg and Miller on litigation rates:** the results I saw measured clause prevalence, not litigation outcomes. I did not verify whether they link to litigation anywhere.
- **Full texts.** I did not read the Priest-Klein, Choi-Gulati, Gulati-Scott, Eisenberg-Miller or efforts-clause papers directly; the BU Law Review PDFs would not render. Treat figures as leads to check against the papers.
- **Unrecorded damages.** Nothing found on how often damages and costs are not recorded in firm systems.
- **Pre-2025 "foundational" lists.** I did not look for the Katz-Bommarito-Blackman Supreme Court prediction work or sovereign-bond "pari passu" litigation counts.

### Plausible but unevidenced (not found in sources)
- Firms and clients hold the relevant data in separate silos, with no party seeing both the contract and the full dispute cost. (Plausible given points 2 and 11; no direct source.)
- Malpractice or negligence exposure if a lawyer relies on a numeric clause "risk score". (No source found.)
- Labelled "this clause caused this dispute" data barely exists, and causation in disputes is itself contested. (Partly consistent with the Mahrous and Di Pietro preprint's associational caveat, but no source states this.)
- Small samples per clause type inside a single firm. (Reasonable inference from the rarity of disputes in item 8, but unmeasured.)

## Implications for Quantify
- Position the demo as showing associations and case histories, not causal scores. Both the prediction preprints frame results as associational, and business disputes are the least predictable class (item 9).
- Expect selection bias in public data (item 1): public litigation only shows disputes that were not settled quietly. Say so on screen.
- Template lineage (item 6) is a confounder: log which template each contract came from.
- Cost and damages fields will often be missing or unreliable (item 2); design for "unknown" rather than zero.
- A firm-internal deployment avoids the cross-client pooling problem but still needs a confidentiality review (item 11).
- Pitch to firms and clients on a basis that does not depend on the billable hour being replaced (item 12): for example, fixed-fee or in-house teams.
- Present outputs as decision support with sources and uncertainty, not a score a lawyer is relying on (a design choice guarding against the unevidenced malpractice concern).

## Open questions this raises for Michael
1. Is the first user a firm analysing its own matters, or a client analysing its own panel? That decides the confidentiality and silo problems.
2. Is a correlational "what happened in similar contracts" view enough for the demo, or do you want to claim causation?
3. Which clause family should the demo use? Efforts clauses and pari passu have public case law but no outcome dataset I could find.
4. Do you want me to read the primary papers (Priest-Klein, Scott-Choi-Gulati, Eisenberg-Miller) before anything is quoted in a pitch?
5. Do you want a lawyer's view on professional-liability exposure before any score-like output is shown to clients?

## Sources (full list)
All accessed 2026-12-01.
- https://www.yalejreg.com/print/the-selection-of-disputes-at-forty/
- https://www.rand.org/pubs/reports/R3032.html
- https://clp.law.stanford.edu/wp-content/uploads/2026/05/Secret-Settlement-Reform_Final.pdf
- https://lawreview.uchicago.edu/sites/default/files/2025-01/02_Engstrom%20et%20al._ART_Final.pdf
- https://scholarship.law.columbia.edu/faculty_scholarship/1707
- https://scholarship.law.duke.edu/faculty_scholarship/2468/
- https://resolve.cambridge.org/core/journals/law-and-social-inquiry/article/origin-myths-contracts-and-the-hunt-for-pari-passu/70E5CE4CBE71CB6C30597BDF8410FF8F
- https://www.bu.edu/bulawreview/files/2020/01/SCOTT-CHOI-GULATI.pdf
- https://www.bu.edu/bulawreview/files/2020/01/KAHAN.pdf
- https://gretchen.law.nyu.edu/fac-articles/780
- https://scholarship.law.cornell.edu/facpub/342
- https://lawreview.uchicago.edu/print-archive/stickiness-and-incomplete-contracts
- https://chicagounbound.uchicago.edu/law_and_economics/1032/
- https://www.skadden.com/insights/publications/2018/10/reasonable-efforts-clauses-in-delaware
- https://restructuring.weil.com/international/the-supposed-hierarchy-of-efforts-clauses/
- https://www.law.georgetown.edu/georgetown-law-journal/wp-content/uploads/sites/26/2021/03/Thau_Is-This-Really-the-Best-We-Can-Do-American-Courts-Irrational-Efforts-Clause-Jurisprudence-and-How-We-Can-Start-to-Fix-It.pdf
- https://arxiv.org/abs/2610.29578
- https://arxiv.org/abs/2605.06151
- https://www.emerald.com/insight/content/doi/10.1108/ECAM-05-2023-0510/full/html
- https://arxiv.org/pdf/2607.17112
- https://epublications.vu.lt/object/elaba:277679252/277679252.pdf
- https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/
- https://jolt.law.harvard.edu/digest/ai-confidentiality-and-the-stratified-legal-profession
- https://news.bloomberglaw.com/states-of-play/ai-does-little-to-reduce-law-firm-billable-hours-survey-shows
- https://www.lexisnexis.co.uk/insights/the-ai-culture-clash/index.html
