# Lane 7: Regulatory and ethics scan
Researched: 2026-12-01   Agent: Claude (research agent, Lane 7)

NOT LEGAL ADVICE. This is a scan to feed a design interview. Every finding lists what a lawyer must confirm. Access date for all URLs below is 2026-12-01 unless stated. Several primary sources (ABA site, LSO site) returned HTTP 403 to automated fetch and were not worked around. Much of this rests on secondary summaries from search results, and is labelled that way.

## Bottom line (3 to 6 sentences)
Using one client's matter to inform another client's work is a confidentiality question first (Canada Model Code 3.3, ABA Rule 1.6 and 1.9(c), SRA Code 6.3), and a privacy-law question second, and only where individuals can be identified. Nothing I found says it is forbidden. Nothing I found blesses an "anonymize at ingest" design either. The consistent pattern is that confidentiality duties attach to information relating to the representation, not only to names, so stripping identifiers may not be enough on its own. Consent through engagement letters is the usual route, but ABA Opinion 512 (per secondary summaries) says boilerplate consent is not adequate. For the demo, public data avoids nearly all of this. For a real firm deployment, the questions to settle are consent wording, re-identification risk in small matter populations, vendor and AI-model data handling, and where data is stored.

## Findings

### Canada: professional rules

1. **Model Code duty is broad and has a separate "use of confidential information" subsection.** The Federation of Law Societies Model Code rule 3.3-1 requires a lawyer to hold in strict confidence all information concerning a client's business and affairs, with listed exceptions (client authorization, legal compulsion, and similar). The 2024 Code's table of contents has a separate "Use of Confidential Information" subsection under 3.3. I did not read the commentary text, so I cannot say what it says about using one client's information to benefit another.
   Source: https://flsc.ca/wp-content/uploads/2024/05/2024-Model-Code-of-Professional-Conduct.pdf and a commentary paper at https://cbr.cba.org/index.php/cbr/article/view/4333 (search-result summaries; PDF fetch returned unreadable binary) (accessed 2026-12-01). Also the BC copy of the Model Code: https://www.lawsociety.bc.ca/docs/practice/resources/bc-code/fls-model-code.pdf
   Confidence: single-source (secondary summaries of the rule text).
   Lawyer to confirm: exact text of 3.3-1 and the "use" commentary in the Ontario and BC versions, and whether anonymized, aggregated use is "use" of client information at all.

2. **Canadian rules are broader than the US on use.** One Canadian commentary paper contrasts the Model Code with ABA Rule 1.9, which permits some use of former-client information where it does not disadvantage the client. This is a secondary reading.
   Source: https://cbr.cba.org/index.php/cbr/article/view/4333 (via search summary, accessed 2026-12-01).
   Confidence: unverified.
   Lawyer to confirm: whether Canadian rules prohibit use even where the client is not disadvantaged, in each target province.

3. **Ontario (LSO) generative AI white paper, April 2024.** Per Osler (published 25 April 2024), it tells licensees to safeguard client information, put adequate security in place where confidential or privileged information may be entered, and treats the unanticipated spread of confidential information as a main risk. One factor in deciding whether to tell clients about AI use is whether client personal or proprietary information would be entered. CIPPIC criticises it for not setting minimum standards on data residency, retention, encryption and contract terms.
   Sources: https://www.osler.com/en/insights/updates/law-society-of-ontario-publishes-guidance-for-licensees-with-respect-to-the-use-of-generative-ai/ ; https://www.cippic.ca/post/addressing-ai-use-in-the-legal-profession (CIPPIC via search summary) (accessed 2026-12-01). The LSO's own pages returned 403.
   Confidence: single-source (Osler; CIPPIC only via search summary).
   Lawyer to confirm: the white paper text directly, and the current LSO Rules of Professional Conduct chapter 3 (3.3 confidentiality, 3.4 conflicts, 3.1-2 technology competence).

4. **British Columbia (LSBC) has a practice resource on professional responsibility and generative AI.** It covers competence, confidentiality, information security, fraud, plagiarism and copyright, and policy development. The LSBC AI page notes consultants presented to Benchers on 17 April 2026 on possible regulatory responses, so rules may change. LSBC practice advisors take ethics questions.
   Source: https://www.lawsociety.bc.ca/about-us/priorities/artificial-intelligence-(ai)-and-the-legal-profession/ (accessed 2026-12-01). I did not open the guidance PDF itself.
   Confidence: verified for existence and scope (regulator's own page); contents of guidance not read.
   Lawyer to confirm: current guidance text and any new rule or Bencher decision after April 2026.

5. **Other Canadian regulators issued AI guidance** (Alberta, Manitoba, Saskatchewan, per Osler; Alberta PDF exists). Not read.
   Source: https://www.osler.com/en/insights/updates/law-society-of-ontario-publishes-guidance-for-licensees-with-respect-to-the-use-of-generative-ai/ (accessed 2026-12-01).
   Confidence: single-source.
   Lawyer to confirm: which provinces a target firm practises in.

### US: ABA

6. **Rule 1.9(c) splits use from disclosure.** Per secondary sources: 1.9(c)(1) bars using former-client information to the client's disadvantage unless permitted by the rules or the information is "generally known". 1.9(c)(2) bars revealing it with no "generally known" exception. "Generally known" is not defined in the Model Rules. Michigan ethics opinion RI-377 treats it as widely recognized by the public or the client's industry, and says publicly available is not necessarily generally known. ABA Formal Opinion 479 (2017) takes a narrow view of "generally known" (per a Minnesota summary).
   Sources: https://www.michbar.org/opinions/ethics/numbered_opinions/RI-377 ; https://minnlawyer.com/2018/02/19/quandaries-and-quagmires-new-aba-op-479-using-former-clients-information/ ; ABA rule page (403 to my fetch): https://americanbar.org/groups/professional_responsibility/publications/model_rules_of_professional_conduct/rule_1_9_duties_of_former_clients (all accessed 2026-12-01, via search summaries).
   Confidence: single-source (secondary).
   Lawyer to confirm: rule text and comments in each target state, noting that 1.9(c) is about former clients and Rule 1.8(b) covers current clients (not researched).

7. **ABA Formal Opinion 512 (generative AI, issued July 2024).** Per secondary summaries, it applies Rule 1.6 to AI tools. It says lawyers should get informed consent before putting information relating to a representation into a self-learning tool, even in a firm-closed system, where outputs could disclose that information. Informed consent means adequate explanation of material risks and alternatives (Rule 1.0(e)). Generic boilerplate in engagement letters is not enough. A Harvard JOLT digest argues the opinion is read more broadly than its text supports. If no client information goes into the tool, consent is not required, though Rule 1.4 may still require telling the client.
   Sources: https://www.americanbar.org/groups/litigation/resources/newsletters/ethics-professionalism/generative-ai-lawyers-part-2-maintaining-confidentiality/ ; https://jolt.law.harvard.edu/digest/ai-confidentiality-and-the-stratified-legal-profession ; https://thebarexaminer.ncbex.org/article/fall-2024/generative-artificial-intelligence-tools/ (all accessed 2026-12-01, via search summary). The opinion PDF returned 403 and a mirror 404.
   Confidence: verified at the level of several secondary sources agreeing; the primary text was not read.
   Lawyer to confirm: the opinion's exact wording on in-firm tools and on what counts as "information relating to the representation", and whether a Quantify model trained or tuned on matter data is a "self-learning" tool.

8. **State bars are separate.** Washington advisory opinion 202402 (on anonymized client data reported to funders) warns anonymized sets can be combined with other data to re-identify clients, so stripping names may not satisfy confidentiality.
   Source: https://ao.wsba.org/print.aspx?ID=1704 (search summary, accessed 2026-12-01).
   Confidence: single-source.
   Lawyer to confirm: the opinion text and the equivalent in the firm's home states. This is the closest thing I found to authority on anonymized reuse.

### UK: SRA

9. **SRA Code of Conduct for Solicitors paragraph 6.3** requires keeping current and former clients' affairs confidential unless disclosure is required or permitted by law or the client consents (quoted via a search result). SRA guidance says client information should not go to third parties without consent.
   Sources: https://www.sra.org.uk/solicitors/guidance/ethics-guidance/confidentiality-client-information/ (search summary) (accessed 2026-12-01).
   Confidence: single-source.
   Lawyer to confirm: current Handbook text, and the paragraph on using one client's confidential information for another (I could not confirm 6.5 or the exact conflict-related paragraph).

10. **SRA AI materials.** The Risk Outlook on AI (20 November 2023) lists client confidentiality as a key concern, including the security of data held by the system provider. A later SRA "Misuse of AI" warning notice (one law firm summary dates it 17 August 2026) says free and paid tools may lack contractual and technical safeguards, that client information should only go into AI systems with those safeguards, and that entering case details into public tools may breach confidentiality and could waive privilege.
    Sources: https://www.sra.org.uk/sra/research-publications/artificial-intelligence-legal-market ; https://www.sra.org.uk/solicitors/guidance/misuse-ai/ ; https://www.hsfkramer.com/notes/insurance/2026-posts/solicitors-regulation-authority-issues-a-warning-notice-on-the-misuse-of-ai (accessed 2026-12-01, via search summaries).
    Confidence: single-source for the warning notice date and content; verified for the Risk Outlook's existence.
    Lawyer to confirm: the warning notice date and text (read directly).

### Privacy law and residency

11. **PIPEDA identifiability test.** The OPC's approach (Loblaw findings, per secondary summaries): de-identified data is still personal information if there is a "serious possibility" of linking it back to an individual. Zero risk is not required. The organisation bears the burden of showing anonymization works, and risk must be reassessed over time. The Federal Court has adopted the "serious possibility" test.
    Sources: https://iapp.org/news/a/notes-from-the-iapp-canada-key-lessons-from-the-opc-s-loblaw-decision ; https://www.mltaikins.com/insights/anonymization-done-right-lessons-from-the-federal-privacy-commissioner/ (accessed 2026-12-01, via search summaries).
    Confidence: verified (multiple secondary sources agree; primary OPC text not read).
    Lawyer to confirm: whether PIPEDA or a provincial law (BC PIPA, Alberta PIPA, Quebec Law 25) applies to the firm's handling, and whether the data concerns individuals at all (corporate parties are generally not "individuals"; I did not verify this).

12. **Quebec Law 25** defines anonymized information as information that, at all times and on reasonably foreseeable circumstances, irreversibly no longer identifies a person directly or indirectly. A regulation adopted 15 May 2024 sets criteria (including a re-identification risk analysis, periodic re-checks, and no need to show zero risk).
    Sources: https://www.fasken.com/en/knowledge/2024/05/data-anonymization-under-law-25 ; https://www.osler.com/en/insights/updates/quebec-anonymization-requirements-lessons-lingering-questions/ ; regulation: https://www.legisquebec.gouv.qc.ca/en/document/cr/A-2.1,%20r.%200.1%20 (accessed 2026-12-01, via search summaries).
    Confidence: verified (multiple secondary sources).
    Lawyer to confirm: this is the strictest Canadian anonymization standard found, and matters if any Quebec data or firm is in scope.

13. **UK GDPR and ICO anonymisation guidance** (published 28 March 2025, flagged as under review for the Data (Use and Access) Act) uses a "reasonably likely" test and a "motivated intruder" concept. I could not read the detail.
    Source: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/about-this-guidance/ (accessed 2026-12-01).
    Confidence: single-source (the page only names the concepts).
    Lawyer to confirm: whether GDPR or UK GDPR applies at all (only if EU or UK individuals' data is processed), and the current ICO text. I did not research GDPR Recital 26 or the EU anonymisation opinions, so EU treatment is not covered.

14. **Data residency.** Per the Nova Scotia Barristers' Society (undated), no Canadian law society it knew of prohibits US-located cloud storage of client information; Nova Scotia requires Canadian storage when acting for public entities under its Personal Information International Disclosure Act; BC rules let the Law Society declare a specific vendor not a permitted cloud storage provider (Rule 10-3(5)); Saskatchewan's checklist advises Canada-facing providers. CIPPIC wants minimum residency standards. A 2026 BLG piece covers the US CLOUD Act and data sovereignty.
    Sources: https://nsbs.org/?p=16310 ; https://www.lawsociety.bc.ca/docs/practice/resources/guidelines-cloud.pdf ; https://devsite.lawsociety.sk.ca/wp-content/uploads/2020/06/lsscloudcomputingchecklist.pdf ; https://www.blg.com/en/insights/2026/04/data-sovereignty-and-the-cloud-act-what-canadian-organizations-should-know (accessed 2026-12-01, via search summaries).
    Confidence: single-source for each claim; NSBS page is undated.
    Lawyer to confirm: the current rule in the firm's province, plus any client outside-counsel guidelines (banks and governments commonly impose residency terms; I found no source on this).

## What I could not find or confirm
- Primary text of ABA Opinion 512, ABA Rule 1.9 comments, the LSO rules and white paper, and the FLSC Model Code commentary (403, 404 or unreadable PDF). All ABA and Canadian rule content above is from search summaries or secondary articles.
- Any ethics opinion that squarely addresses a firm building a cross-client analytics database from anonymized matter data. Washington 202402 is the nearest. Also not found: guidance on what aggregation threshold (minimum matters per statistic) regulators would accept. No source gave one; any threshold would be a design choice, not a rule.
- Whether client consent in engagement letters is accepted as sufficient for this use in Ontario or BC, and sample consent clauses.
- Ontario and BC rule text on conflicts (3.4) as applied to shared knowledge, and Rule 1.8(b) / 1.7 analysis in the US.
- Privilege: whether feeding privileged material to a model or graph risks waiver. Only the SRA warning notice (secondary) touches this.
- GDPR Recital 26, EDPB or EU guidance; BC PIPA and Alberta PIPA text; litigation-specific rules (sealing orders, settlement confidentiality clauses, NDAs that bar reuse). Settlement confidentiality terms are probably the biggest practical constraint on dispute and damages data and I have no source on them.
- Whether public-court data (public judgments, SEC filings) is free of these duties. It likely is for the demo, but not verified here.

## Implications for Quantify
- Demo on public data (case law, public filings) sidesteps the cross-client problem. Keep it that way until a lawyer clears a real-firm design. Public-source data still needs checks for sealed or redacted material.
- "Anonymize when the graph is built" is necessary but probably not sufficient. The duties found protect information relating to the representation, and the re-identification tests (serious possibility, reasonably foreseeable, motivated intruder) are met or failed by small cells. A clause pattern with a specific damages figure in a distinctive deal can identify the matter to anyone who knows the industry.
- Quantify's own flag format is a re-identification risk: provenance click-through to "the 11 disputes behind it" exposes the underlying matters to every lawyer who sees the flag. Design needs to decide who may see matter-level detail (ethical walls, matter team only) versus counts and ranges.
- Output design lever: show aggregate stats only above a minimum cell size, and use ranges for damages. The threshold needs a defensible rationale (lawyer and privacy expert), because no authority gives one.
- Consent: expect firms to need engagement-letter language and, per Opinion 512 as summarized, specific rather than boilerplate wording. Existing clients' letters will not have it, so historic data is the hard part.
- AI vendors: extraction and linking models read the raw contracts. Opinion 512, the LSO paper and the SRA notice all point at vendor terms (no training on inputs, retention, security). Deployment inside the firm's tenant, with a Canadian region, is the safest default.
- Quebec is the high bar for anonymization, and nothing found supports "irreversible" for litigation facts. Treat it as a stress test.
- Settlement confidentiality and outside-counsel guidelines may bar reuse regardless of the ethics rules. Plan to tag matters as eligible or ineligible at intake.

## Open questions this raises for Michael
1. Is the real target a single firm using only its own matters inside its own walls, or a pooled cross-firm graph? The legal risk is very different.
2. Who sees matter-level provenance in a flag: only lawyers on that matter, any lawyer at the firm, or no one (aggregates only)?
3. Will the first real firm contribute historic matters without fresh client consent, or only new matters under updated engagement letters?
4. Which jurisdictions come first (Ontario, BC, US states, UK)? That decides which rules and privacy laws apply.
5. Are corporate clients and parties the only data subjects, or will individuals (employees, consumers, sole proprietors) appear in disputes?
6. Is a minimum cell size, for example no flag from fewer than N matters, acceptable if it limits what the tool can say about rare wordings?
7. Can Quantify run entirely inside the firm's environment and region, including the language models?
8. Do you want a lawyer (ethics counsel) engaged before the grill-me session, to supply answers to the "Lawyer to confirm" items?

## Sources (full list)
All accessed 2026-12-01. Items marked (403) or (404) failed on direct fetch and were seen only through search summaries.
- https://flsc.ca/what-we-do/model-code-of-professional-conduct/ (fetched; points to Model Code PDF)
- https://flsc.ca/wp-content/uploads/2024/05/2024-Model-Code-of-Professional-Conduct.pdf (not read)
- https://www.lawsociety.bc.ca/docs/practice/resources/bc-code/fls-model-code.pdf (not read)
- https://cbr.cba.org/index.php/cbr/article/view/4333
- https://www.osler.com/en/insights/updates/law-society-of-ontario-publishes-guidance-for-licensees-with-respect-to-the-use-of-generative-ai/
- https://www.cippic.ca/post/addressing-ai-use-in-the-legal-profession
- https://www.lawsociety.bc.ca/about-us/priorities/artificial-intelligence-(ai)-and-the-legal-profession/
- https://www.americanbar.org/groups/litigation/resources/newsletters/ethics-professionalism/generative-ai-lawyers-part-2-maintaining-confidentiality/
- https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/ (403)
- https://www.americanbar.org/content/dam/aba/administrative/professional_responsibility/ethics-opinions/aba-formal-opinion-512.pdf (403)
- https://jolt.law.harvard.edu/digest/ai-confidentiality-and-the-stratified-legal-profession
- https://thebarexaminer.ncbex.org/article/fall-2024/generative-artificial-intelligence-tools/
- https://americanbar.org/groups/professional_responsibility/publications/model_rules_of_professional_conduct/rule_1_9_duties_of_former_clients (403)
- https://www.michbar.org/opinions/ethics/numbered_opinions/RI-377
- https://minnlawyer.com/2018/02/19/quandaries-and-quagmires-new-aba-op-479-using-former-clients-information/
- https://ao.wsba.org/print.aspx?ID=1704
- https://www.sra.org.uk/solicitors/guidance/ethics-guidance/confidentiality-client-information/
- https://www.sra.org.uk/sra/research-publications/artificial-intelligence-legal-market
- https://www.sra.org.uk/solicitors/guidance/misuse-ai/
- https://www.hsfkramer.com/notes/insurance/2026-posts/solicitors-regulation-authority-issues-a-warning-notice-on-the-misuse-of-ai
- https://iapp.org/news/a/notes-from-the-iapp-canada-key-lessons-from-the-opc-s-loblaw-decision
- https://www.mltaikins.com/insights/anonymization-done-right-lessons-from-the-federal-privacy-commissioner/
- https://www.fasken.com/en/knowledge/2024/05/data-anonymization-under-law-25
- https://www.osler.com/en/insights/updates/quebec-anonymization-requirements-lessons-lingering-questions/
- https://www.legisquebec.gouv.qc.ca/en/document/cr/A-2.1,%20r.%200.1%20
- https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/about-this-guidance/
- https://nsbs.org/?p=16310
- https://www.lawsociety.bc.ca/docs/practice/resources/guidelines-cloud.pdf
- https://devsite.lawsociety.sk.ca/wp-content/uploads/2020/06/lsscloudcomputingchecklist.pdf
- https://www.blg.com/en/insights/2026/04/data-sovereignty-and-the-cloud-act-what-canadian-organizations-should-know
