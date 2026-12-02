# 13. Swiss data reuse terms and contract sources

Date: 2026-12-01. All pages accessed 2026-12-01. Builds on `docs/technical/01-ingestion-and-document-processing.md` (sections 4 and 6) and `docs/technical/00-lane-brief.md`. No dataset files were downloaded.

## 1. Scope

This lane answers three Swiss-demo questions: (1) may Quantify reuse Swiss court decisions, and how far; (2) does any public source of Swiss commercial contracts exist; (3) roughly how many Federal Supreme Court decisions concern contract disputes and quote clauses. Short answers: (1) decisions are very likely free of copyright under Art. 5 URG, but I could not read the court's own legal notice or the entscheidsuche terms, so the licence conflict on Hugging Face is only half resolved; (2) I found no public corpus of Swiss commercial contracts; (3) no count of contract decisions is findable from primary sources; a rough inference is given and flagged.

## 2. Findings by question

### Q1a. Art. 5 URG (Swiss Copyright Act)
- Art. 5 para. 1 says copyright does not protect "decisions, minutes and reports issued by authorities and public administrations" (German: "Entscheidungen, Protokolle und Berichte von Behörden und öffentlichen Verwaltungen"). Para. 2: "official or legally required collections and translations" of such works are also unprotected. Source: https://www.droit-bilingue.ch/en-de/2/23/231.1-5-8.html (bilingual copy of SR 231.1, not the official Fedlex page; Fedlex needs JavaScript and returned no text, [unverified] against the official version).
- The IGE (Swiss Federal Institute of Intellectual Property) lists "Entscheidungen" of authorities among public-domain material and says not every authority work qualifies (internal or non-sovereign documents, for example agency magazines, do not). This is from a search summary only; the IGE PDF (https://www.ige.ch/fileadmin/user_upload/schuetzen/urheberrecht/d/Public_Domain_Fact_Sheet_DE_04.2020.pdf) would not extract. [unverified]
- Reading: the judgment text itself is not copyrightable. [inference] A court may still claim rights in editorial additions (headnotes, summaries, "consolidated texts"), which is exactly what the Hugging Face card says the CC BY licence covers (see Q1c).
- Gap: Art. 5 removes copyright, not data-protection or anonymisation duties, and not database or contractual terms of a website. A lawyer should confirm. [inference]

### Q1b. bger.ch legal notice and entscheidsuche.ch terms
- bger.ch: every fetch (web tool and curl) was blocked by an Incapsula bot wall or returned empty. I could not read the legal notice. [unverified] A search summary reports the footer "Copyright Schweizerisches Bundesgericht © Alle Rechte vorbehalten" and that decisions since 2007 are published "in der Regel in einer anonymisierten Form" (https://www.bger.ch/de/index/juridiction/jurisdiction-inherit-template/jurisdiction-recht/jurisdiction-recht-urteile2000.htm, via search result only). The court's publication policy PDF (https://www.bger.ch/files/live/sites/bger/files/pdf/de/urteilsveroeffentlichung_d.pdf) returned 849 bytes (bot wall). [unverified]
- entscheidsuche.ch: the home page fetch returned only the title. The API document (https://entscheidsuche.ch/pdf/EntscheidsucheAPI.pdf, dated 2022, read via search summary only [unverified]) asks users to name entscheidsuche.ch as the source and suggests a donation for commercial API use, "not a legal requirement". Scrapers run a partial scan daily. A 2024 presentation says the association deliberately does not check anonymisation of what it publishes (search summary, [unverified]). No licence for the decision texts was found.
- Cantonal court sites: not checked (budget and the bot-wall pattern). Open.

### Q1c. Hugging Face `rcds/swiss_rulings` licence conflict
- Source: https://huggingface.co/datasets/rcds/swiss_rulings (and /raw/main/README.md), read 2026-12-01.
- Metadata header says `license: cc-by-sa-4.0`.
- Licensing Information section says "We release the data under CC-BY-4.0 which complies with the court licensing", and says the Federal Supreme Court's copyright in the site's editorial content and consolidated texts is licensed under CC BY 4.0 (reuse allowed with source credit and a note of changes). The card does not explain the mismatch.
- Other card facts: 637,292 rows; years not stated on the card, viewer shows roughly 1990 to 2020, copyright line "2002-2022"; decisions downloaded as HTML from entscheidsuche.ch, anonymised by the court before publication.
- What the court's terms say: I could not read them (bot wall), so the card's claim that the court licenses under CC BY 4.0 is second-hand. [unverified]
- Practical reading [inference]: the safer reading for Quantify is CC BY 4.0 (credit the court, note changes) and to treat the "-SA" metadata as the dataset maintainers' derivative choice. Share-alike would only bite if Quantify republished the dataset or a derivative of it. A graph of extracted facts that links to the original decision would likely not be a republication, but a lawyer should confirm. The related benchmark paper says it publishes its resources "under permissive open CC BY-SA licenses" (https://arxiv.org/abs/2306.09237), which supports the dataset-level (not court-level) origin of "-SA".

### Q2. Public sources of Swiss commercial contracts
- Commercial register (Handelsregister / Zefix): supporting documents (Belege) are public on request without proof of interest; articles of association are free online; other documents are viewed at the cantonal office, sometimes for a per-page fee. Zefix's online data covers entries and SHAB (Swiss Official Gazette of Commerce) notices only. Sources: https://www.haufe.de/id/beitrag/schweiz-i-grundlagen-HI14963168.html, https://law.ch/lawnews/2024/12/handelsregister-oeffentlichkeit-ohne-interessennachweis/, https://zh.ch/de/wirtschaft-arbeit/handelsregister/weitere-dokumente-bestellen.html (all via search summaries, [unverified]). These are corporate documents, not commercial contracts; whether a merger agreement is filed as a Beleg was not settled. [unverified]
- SIX Exchange Regulation ad hoc rules: issuers must disclose price-sensitive facts; this is a disclosure of events, not filing of contracts. Source: https://www.ser-ag.com/en/topics/ad-hoc-publicity.html and https://www.ser-ag.com/dam/downloads/regulation/listing/directives/dah-en.pdf (search summaries). I found nothing equivalent to the US requirement to file material contracts as exhibits. [inference; not confirmed by a primary-source negative]
- Academic corpora: no Swiss commercial-contract corpus found. Nearest: AGB-DE (3,764 clauses from 93 German consumer contracts, not Swiss, https://arxiv.org/abs/2406.06809), CUAD and LEDGAR (English, US filings). The SwissNLP catalogue (https://aclanthology.org/2025.swisstext-1.14.pdf, read from a saved copy) lists 30 Swiss-related corpora; it describes LEDGAR as "Legal judgments from the Swiss Federal Supreme Court", which looks like a catalogue error because LEDGAR is a contract-provision corpus from US filings [inference]. Do not rely on that entry.
- Cantonal registers and company filings: nothing found that exposes contracts. Open.
- Conclusion: the Swiss demo cannot get contract wording from public sources. It will rely on clause wording quoted inside decisions, or on firm, synthetic or consented contracts, as already flagged in doc 01, section 4, item 4.

### Q3. Yield: Federal Supreme Court contract decisions
- Volume: the court received 7,493 new cases in 2024 (7,558 in 2023) and decided 7,351 in 2024 and 7,883 in 2025 (search summaries of the court's press releases, https://bvger.ch/media-releases/2025/gemeinsame_mm_gb_2024_de.pdf, https://www.bvger.ch/bvger/documents/geschaeftsberichte/2025/gemeinsame_mm_gb_2025_de.pdf; [unverified], the 2024 annual report's civil-division breakdown was not reachable).
- Share of civil law: in the Swiss-Judgment-Prediction dataset (about 157,000 decisions, 2000 to 2020), civil law is 24 percent of French and 18 percent of Italian decisions; the German civil-law cell is garbled in the extracted text [unverified]. Source: https://arxiv.org/pdf/2110.00806 (Table 3, read from a saved PDF).
- Inference only: if civil law is roughly 15 to 25 percent of about 7,500 decisions a year, that is roughly 1,100 to 1,900 civil decisions a year, or 11,000 to 19,000 over ten years. The subset about OR contract disputes is unknown (civil law also covers family, property, debt enforcement and tenancy), and the subset that quotes clause wording is smaller again. I found no primary-source count, so I will not give a yield figure. [inference]
- What would settle it: a sample. Pull about 100 recent decisions from the 4A docket (contract-law matters at the court, as I understand the numbering [unverified]) from entscheidsuche and count how many quote a clause. This needs no bulk download.

## 3. Option table (reuse paths for the Swiss demo)

| Option | Mainstream or exotic | Maturity | Rough cost | Licence | Fit | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|
| A. Use `rcds/swiss_rulings` text as is | Mainstream (research) | Medium, snapshot to about 2022 | Free | Card conflicts: CC-BY-SA-4.0 vs CC-BY-4.0 | Fast DE/FR/IT prototype | Licence ambiguity; stale | Primary (card) |
| B. entscheidsuche.ch index plus original links | Mainstream (Swiss legal tech) | Medium, volunteer | Free, donation suggested | No licence found; source credit requested | Fresh, covers cantons | Terms unread; operator disclaims anonymisation checks | Secondary |
| C. bger.ch direct | Mainstream, fragile | Medium | Free | Footer "all rights reserved"; Art. 5 URG makes judgment text unprotected | Fresh federal decisions | Bot wall blocks scripted access | Secondary, unreadable |
| D. Link-and-extract (store facts and clause quotes, link to source, republish no full text) | Mainstream practice | Simple | Free | Lowest legal exposure [inference] | Matches "flags with sources" | Needs the lawyer's sign-off | Inference |
| E. Cantonal court sites | Mainstream | Unknown | Free | Not read | Gap-filling | Not checked | Unsourced |
| F. Commercial register supporting documents | Exotic | Low | Per-page fees, manual | Public on request | Corporate documents only | Not contracts at scale | Secondary |
| G. Firm, synthetic or consented Swiss contracts | Mainstream | Depends | Time | Own | Only route to contract wording | Needs firm partner | Inference |

## 4. Conflicts with settled constraints

- "Demo shows real patterns" conflicts with having no public Swiss contract text. Fallback: wording comes only from clause quotes in decisions; contracts are synthetic and tagged as such.
- Swiss decisions are anonymised, so party roles must come from role words in the text (see doc 01).
- Republishing decision text in the demo carries the unresolved terms question; option D avoids it.

## 5. Leaning (not a recommendation)

- Reuse: option D (link, extract, quote short passages with credit to the court), prototyping on A and refreshing from B. Reason: Art. 5 URG makes the text unprotected, yet the licence trail is unreadable, and D is safe either way.
- Contracts: plan on G. Reason: no public source exists.
- Yield: run the 100-decision sample before committing to the Swiss slice.

## 6. Unverified and open facts (ranked)

1. Text of the bger.ch legal notice (needs a browser, not a script). Would settle whether CC BY 4.0 really applies and what credit wording is required.
2. entscheidsuche terms page. Would settle redistribution of the index and texts.
3. Hand-count of clause-quoting 4A decisions (sample of 100). Would give the actual Swiss yield, or end the Swiss demo as a decision-level demo.
4. Official Fedlex wording of Art. 5 URG and whether a lawyer agrees it covers cantonal decisions and the Federal Supreme Court's headnotes.
5. Cantonal court site terms.
6. Whether any merger or share-purchase agreement is a register Beleg.
7. German civil-law share in Swiss-Judgment-Prediction Table 3.

## 7. Sources (all accessed 2026-12-01)

- https://www.droit-bilingue.ch/en-de/2/23/231.1-5-8.html, URG Art. 5 bilingual text (read)
- https://huggingface.co/datasets/rcds/swiss_rulings and /raw/main/README.md, dataset card (read)
- https://arxiv.org/pdf/2110.00806, Swiss-Judgment-Prediction (read from saved PDF)
- https://arxiv.org/abs/2306.09237, One Law, Many Languages (abstract read)
- https://aclanthology.org/2025.swisstext-1.14.pdf, SwissCoco2025 (read from saved PDF)
- https://arxiv.org/abs/2406.06809, AGB-DE (search summary)
- https://entscheidsuche.ch/pdf/EntscheidsucheAPI.pdf (search summary)
- https://www.bger.ch/... pages and PDF (blocked, unreadable)
- https://www.ige.ch/fileadmin/user_upload/schuetzen/urheberrecht/d/Public_Domain_Fact_Sheet_DE_04.2020.pdf (unreadable; search summary)
- https://www.ser-ag.com/en/topics/ad-hoc-publicity.html, https://www.ser-ag.com/dam/downloads/regulation/listing/directives/dah-en.pdf (search summaries)
- https://www.haufe.de/id/beitrag/schweiz-i-grundlagen-HI14963168.html, https://law.ch/lawnews/2024/12/handelsregister-oeffentlichkeit-ohne-interessennachweis/, https://zh.ch/de/wirtschaft-arbeit/handelsregister/weitere-dokumente-bestellen.html (search summaries)
- https://bvger.ch/media-releases/2025/gemeinsame_mm_gb_2024_de.pdf, https://www.bvger.ch/bvger/documents/geschaeftsberichte/2025/gemeinsame_mm_gb_2025_de.pdf (search summaries)
