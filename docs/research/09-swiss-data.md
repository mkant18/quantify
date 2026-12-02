# 09 Swiss public data for a clause-to-dispute demo

Access date for everything below: 2026-12-01 unless stated. "Own query" means I ran the query myself against the live entscheidsuche.ch search endpoint (`https://entscheidsuche.ch/_search.php`, Elasticsearch syntax, as documented in https://entscheidsuche.ch/pdf/EntscheidsucheAPI.pdf). Only searches and single-page fetches were done; no datasets were downloaded.

## 1. Court decisions: source table

| Source | Coverage | Languages | Access | Terms |
|---|---|---|---|---|
| entscheidsuche.ch (aggregator, non-profit association) | 772,994 documents indexed (own query, 2026-12-01). Federal: CH_BGer 179,884; CH_BGE 21,435; CH_BVGE (Federal Administrative Court) 95,316; CH_BSTG (Federal Criminal Court) 11,970. Zurich: ZH_HG (Handelsgericht) 4,728; ZH_OG 30,439. BGer I. civil division (folder CH_BGer_004, where commercial contract cases sit as 4A_*) 19,110. | DE, FR, IT (auto-detected per document in the JSON) | Open API; per-case PDF/HTML/JSON files under https://entscheidsuche.ch/docs | See licence quotes below |
| bger.ch "Alle Urteile" (non-published BGer decisions) | "Seit 2007 sind alle Bundesgerichtsentscheide, grundsätzlich in anonymisierter Form, in der Datenbank 'Alle Urteile' zugänglich" and "ab 2000, grösstenteils" (https://www.bger.ch/home/juridiction/jurisdiction-recht.html) | DE, FR, IT (language of proceedings) | Web search; 2 s delay between requests is noted in a research codebook (unverified at source) | bger.ch footer: "Copyright Tribunal fédéral – Tous droits réservés" |
| BGE / "Leitentscheide" | Published leading decisions; 21,435 in entscheidsuche (own query). HF card: about 21K cases, about 14K DE, 6K FR, 1K IT | DE/FR/IT | bger.ch, servat.unibe.ch (old BGE) | as above |
| Cantonal courts, e.g. Zurich Handelsgericht | ZH_HG: 4,728 docs in entscheidsuche (own query). The court's own site and date range: unverified | DE | via entscheidsuche | per court (unverified) |
| Federal Administrative / Criminal Courts | BVGE 95,316; BSTG 11,970 (own query). Mostly public-law, little commercial contract content (assumption) | DE/FR/IT | entscheidsuche | per court (unverified) |
| opendata.swiss | No BGer decision dataset found in my search. General portal terms only (see quotes) | n/a | n/a | n/a |
| Academic bulk sets on Hugging Face (rcds): swiss_rulings 637K cases (DE ~319K, FR ~246K, IT ~71K); swiss_leading_decisions 21K; swiss_judgment_prediction 85K | Up to 2022 ("© Swiss Federal Supreme Court, 2002-2022") | DE/FR/IT | HF (not downloaded) | Licence conflict, see quotes |

## 2. Sample of 10 BGer contract decisions (4A_* series, found by own queries)

Selection method: phrase queries in the BGer I. civil division folder, date from 2015, top 3 hits per phrase ("Haftungsausschluss", "best efforts", "Freizeichnungsklausel", "Schadloshaltung", "Konventionalstrafe", "indemnify"); then the first 10 distinct hits with a contract subject were fetched from https://entscheidsuche.ch/docs/CH_BGer/ and read by script plus excerpts. Not a random sample, so it overstates how often clauses are quoted. Hit counts for the phrases in that folder since 2015: Haftungsausschluss 16, best efforts 5, Freizeichnungsklausel 10, Schadloshaltung 15, Konventionalstrafe 55, indemnify 7 (own queries).

| # | Case | Date | Lang | Subject | Clause quoted verbatim? | Outcome stated | Amount stated |
|---|---|---|---|---|---|---|---|
| 1 | 4A_352/2023 | 2025-01-16 | DE | Car purchase; confidentiality and refund clauses (cl. 6, 8.4, English text inside DE decision) | Yes, long verbatim quote | Proceeding written off as moot (Verfügung), costs CHF 2,500 + 3,500 | CHF 88,500 claimed; lower courts CHF 30,000 + EUR 45,000 |
| 2 | 4A_240/2021 | 2021-11-02 | DE | Domestic arbitration award challenged; exclusion of liability in supplier T&Cs Art. 5b, 9c | Yes ("Die strittigen Klauseln lauten wie folgt", then English text) | Award item 2 set aside, remitted to sole arbitrator | Several (CHF 1.33m, EUR 97k etc.) |
| 3 | 4A_356/2015 | 2016-02-04 | DE | Arbitration; Ziff. 11.1 "Purchase Contract" half-share of "project losses" | Clause identified and paraphrased with key terms quoted; full text not seen in my excerpt | Appeal dismissed; costs CHF 55,000 | CHF 16.2m / 21.9m / EUR 22.8m |
| 4 | 4A_444/2017 | 2018-04-12 | DE | Property sale; Freizeichnungsklausel Ziff. IV.2 | Yes, full clause | Costs split between claimants and defendant 2 (direction of merits outcome not read) | CHF 140,969.25 |
| 5 | 4A_38/2021 | 2021-05-03 | DE | Used-car sale "ab Platz, ohne Garantie"; fraud carve-out Art. 199 OR | Only the short phrase "ab Platz, ohne Garantie" | Appeal dismissed | CHF 40,000 + USD 846.25 |
| 6 | 4A_528/2025 | 2026-04-29 | DE | Share purchase; MSPA Section 12.1.1 environmental risk sharing / indemnity | Yes, full English text of 12.1.1 | Appeal dismissed; costs CHF 16,000 | CHF 10m / 20m cap |
| 7 | 4A_404/2017 | 2018-07-26 | FR | International arbitration; garantie clause art. 6.13 of a STA (share transfer) | Referred to and described; verbatim text not seen in excerpt | Appeal dismissed | Not captured by my regex (amounts in "fr.") |
| 8 | 4A_579/2017 | 2018-05-07 | DE | Employment; Konventionalstrafe clause | Yes, verbatim | Mixed/dismissed, costs CHF 7,500 | CHF 50,000 per breach; CHF 150,000 |
| 9 | 4A_563/2021 | 2023-02-09 | DE | Works contract; T&C Ziff. 3.4 Haftungsausschluss for consequential damage | No, only described | Appeal not entered into (Nichteintreten) | CHF 499,132.45 etc. |
| 10 | 4A_279/2022 | 2022-07-06 | DE | Fee claim | No | Not entered into | CHF 71,341 |

Tally: verbatim clause quoted in 5 of 10 (1, 2, 4, 6, 8); partial or paraphrase in 3 (3, 5, 7); none in 2 (9, 10). Amounts are stated in all 10 (dispute value or costs); a merits outcome is clear in 8; 2 are procedural. Caveat: #3 and #7 were judged from excerpts, so "verbatim" there is unconfirmed. Many BGer decisions are procedural (BGG Art. 108 non-entry, arbitration challenges with narrow review), which means the clause may not be the subject of the decision at all.

Language: 9 DE, 1 FR in this sample (one IT hit exists, 4A_497/2015, not read). Parties appear as "A.________" or "B.________ AG in Liquidation" (see anonymisation).

Not tested: Art. 97 OR general breach decisions at scale, Zurich Handelsgericht decisions, and commercial decisions from cantons other than Zug/Aargau/Thurgau/Lucerne/Zurich.

## 3. Licence and terms quotes

- entscheidsuche.ch API doc (3 July 2022): "This is an open API to be used to access documents made available by entscheidsuche.ch. You are free to use the API and the cases in any way you want. However, we ask you to be kind to our server and not to generate too much load. It would like to ask you to mention entscheidsuche.ch as your source and support entscheidsuche.ch with a donation if you use the API commercially – however this is not a legal requirement." (https://entscheidsuche.ch/pdf/EntscheidsucheAPI.pdf). This is a developer note, not a licence, and it binds only the aggregator, not the courts' copyright.
- bger.ch page footer (fetched 2026-12-01): "Copyright Tribunal fédéral – Tous droits réservés" (https://www.bger.ch/home/juridiction/jurisdiction-recht.html).
- HF dataset cards for the rcds corpora (https://huggingface.co/datasets/rcds/swiss_leading_decisions/blob/main/README.md, https://huggingface.co/datasets/rcds/swiss_rulings/blob/main/README.md): "We release the data under CC-BY-4.0 which complies with the court licensing." The card also states the court's website content "is licensed under the Creative Commons Attribution 4.0 International licence", but the YAML header says cc-by-sa-4.0. I could not find that CC BY 4.0 statement on bger.ch itself, and the bger.ch footer I saw says all rights reserved. Treat as a conflict; confirm with the court or counsel before redistributing.
- opendata.swiss default terms (https://opendata.swiss/en/terms-of-use via search snippet): "The information published on opendata.swiss is not normally subject to copyright", and the portal applies this to "official decrees and non-internal administrative decisions". Not a statement about BGer decisions. Wording is from a search summary, not read on the page.
- Federal Art. 5 URG (Swiss Copyright Act) excludes official decisions from copyright: unsourced here (from general knowledge); verify.

## 4. Contracts

| Source | What exists | Findable count |
|---|---|---|
| SEC EDGAR full-text search, "governed by the laws of Switzerland" (own query, 2001 to 2026-12-01, all document types) | 1,002 hits across 8-K, 20-F, 10-Q, 10-K, F-1, S-4 etc.; top filers include Novartis, Addex, Weatherford, Syngenta, WISeKey, Auris Medical | about 1,000 documents (exhibits plus filing bodies; not deduplicated; exhibit-only share not measured) |
| EDGAR, "governed by Swiss law" | Returns 10,000+ but dominated by UBS and Credit Suisse structured-note prospectuses (424B2), which are not negotiated contracts | not usable as a count |
| EDGAR, "Swiss Rules of International Arbitration" | 359 hits (own query); top filers Hudson, WISeKey, Relief Therapeutics | about 360 documents |
| SIX ad hoc filings, Handelsregister (Zefix/SHAB), company websites | Not checked. Handelsregister publishes company data, not contracts (assumption). SIX ad hoc announcements are press releases, not full contracts (assumption) | unverified; likely tens, not thousands |

Estimate: a few hundred to about 1,000 Swiss-law contracts reachable via EDGAR, most in English, biased to pharma/biotech licensing, M&A and financing. Most are redacted or not tied to a known dispute. Swiss contracts in the courts' own decisions are only the quoted fragments.

## 5. Datasets or studies linking Swiss contracts to disputes

None found. A search for Swiss contract corpora linked to court disputes returned only: Swiss court-decision sets (Niklaus, Chalkidis et al., rcds on Hugging Face), CUAD (US, about 500 contracts, 41 clause types), AGB-DE (German consumer contracts), and Chalkidis 2017 (993 EDGAR contracts, not Swiss) (searches 2026-12-01; papers not read). The only "link" available is the verbatim clause quoted inside a decision, as in the sample above.

## 6. Practicalities

Anonymisation (bger.ch rules, https://www.bger.ch/home/juridiction/jurisdiction-recht/anonymisierungsregeln.html, fetched 2026-12-01):
- Art. 1: purpose "die Persönlichkeitsrechte der am Verfahren beteiligten natürlichen und juristischen Privatpersonen zu wahren" (so companies are anonymised too).
- Art. 1(3): "Die Anonymisierung schliesst nicht aus, dass Verfahrensbeteiligte durch Recherchen ausfindig gemacht oder von Personen, die mit den Einzelheiten des Falles vertraut sind, erkannt werden können."
- Art. 4: not anonymised in general: authorities and public bodies; names inseparable from the legal question (name, firm, trademark law, or a party's significance such as a monopolist); notorious names (e.g. from the media); lawyers of the parties.
- Art. 7: "Der Wohnort oder der Sitz einer Partei ist in der Regel zu anonymisieren."
- Effect on linking: a decision cannot be tied to a named public contract unless the party is identifiable from facts (product, amounts, dates, counsel). Lawyer names stay visible, which helps manual matching. A cited 2019 study (found via search, not read) said anonymisation of pharma parties could be lifted in 84% of cases at the BGer (https://www.srf.ch/news/panorama/brisantes-experiment-gelungen-so-koennen-anonymisierungen-in-gerichtsurteilen-aufgehoben-werden). Re-identifying parties may raise ethical and legal issues; check before doing it systematically.
- In my sample, parties appeared as "A.________" and "B.________ AG in Liquidation", and the foreign product maker as "X.________".

Share of Swiss Rules / SCAI arbitration awards that are public: no figure found. Swiss Rules Art. 44 has a general confidentiality duty (https://www.swissarbitration.org/wp-content/uploads/2024/09/Swiss-Arbitration-Centre_International-Swiss-Rules-2021-EN.pdf, via search summary; text not read). The ASA Bulletin publishes redacted awards (https://www.lalive.law/the-swiss-arbitration-associations-bulletin-asa-bulletin/). The only arbitration material in the public record is BGer challenge decisions (4A_356/2015, 4A_240/2021, 4A_404/2017 in my sample), which quote the underlying clause. I would guess the share is very low but I have no source: unsourced.

## 7. Verdict

A Swiss demo is feasible with real data in a limited form. It is not feasible as a linked, full-contract dataset.

- Real hand-labelled cases: yes, at demo scale. Roughly half the sampled contract decisions quote the clause verbatim and state amounts, in DE/FR with the clause often in English. About 5 of 10 here; with 19,110 civil-division decisions (BGer_004) and phrase hits in the tens per clause type, a few dozen to low hundreds of usable cases is plausible. Hand-label 20 to 30 to prove it.
- Contract-side linking: not feasible. Parties are anonymised, no Swiss contract-to-dispute dataset exists, and the roughly 1,000 EDGAR Swiss-law documents are not tied to decisions. So the graph would be clause-text-in-decision to outcome, not public contract to dispute.
- Method demo on translated or synthetic material is only needed for the contract half.
- Licence is unresolved (court footer "Tous droits réservés" versus a CC BY 4.0 claim on HF). Use entscheidsuche links and short quotes, and clear redistribution before shipping a corpus.

## 8. Unverified or not done

- bger.ch licence for reuse (the CC BY 4.0 claim comes only from dataset cards).
- opendata.swiss quote is from a search snippet, not the page.
- Zurich Handelsgericht's own site, date range and terms; other cantonal terms.
- Whether Federal Administrative/Criminal court decisions contain commercial contracts.
- Sample #3 and #7 verbatim status and #4 merits direction; sample is not random.
- Art. 100 OR sample: I did not retrieve decisions applying it as the central issue, only clause-type phrases. Case numbers 4A_38/2021 and 4A_352/2023 were taken from commentary; 4A_352/2023 turned out to be a short "Verfügung" (write-off), not the substantive decision commentators describe, so the commentary may refer to a different docket (unchecked).
- EDGAR counts are not deduplicated or limited to exhibits; SIX, Handelsregister/Zefix, SHAB not examined.
- Swiss Rules Art. 44 text and any publication-share statistic.
- Datasets-linking-contracts-to-disputes search was one query; papers not read.
- bger.ch publication PDF (urteilsveroeffentlichung_d.pdf) returned 404.
