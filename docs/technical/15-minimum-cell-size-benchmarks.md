# Lane 15: Minimum cell size benchmarks

Researched 2026-12-01. Not legal advice. All pages accessed 2026-12-01. "Fetched" means I read the page through the fetch tool (which summarises the page, so wording is as returned, not checked against a PDF). "Search summary" means I saw only search-result text. `[unverified]` means I could not read the source.

## 1. Scope

Quantify's anonymised view shows pooled counts only when the group is big enough. This file lists the minimum group sizes ("cell sizes", meaning how many records must sit behind a published number) that regulators and statistical agencies use, so a lawyer can anchor the choice and write down the reason. A "cell" is one number in a table, for example "disputes involving this clause type, in this sector".

## 2. Benchmark table

| Body | Rule | Number | Strength of source |
|---|---|---|---|
| US CMS (via ResDAC) | No cell of 1 to 10 reported; zero allowed; no derivation of a 1 to 10 value from other cells | 11 | Fetched, primary-adjacent (ResDAC is CMS's contractor) |
| US HHS HIPAA (45 CFR 164.514) | Expert determination: risk "very small". Safe harbor: 3-digit ZIP only if the area has more than 20,000 people | No cell size; 20,000 population | Fetched via Cornell LII |
| ONS, UK (survey tables) | Do not publish if fewer than five contributors | 5 | Fetched |
| ONS, UK (administrative tables) | Cells of 1 or 2 unsafe; threshold of 3; rounding to base 3 | 3 | Fetched |
| UK ICO | No number of its own; cites the NHS standard of k = 5 for strong anonymisation | 5 (cited) | Fetched; page under review |
| Statistics Canada | No general published minimum. Postal-code data: suppress if fewer than 4 records. Small-area work: typical 5 (survey) and 10 (admin), per a StatCan paper | 4, 5, 10 | Search summary only `[unverified]` |
| Swiss FSO (BFS) | Statistical secrecy under the Federal Statistics Act; no threshold found | none found | `[unverified]` |
| Eurostat / ESS | Agencies set the threshold; examples of 3 and 5 | 3 to 5 | Search summary only `[unverified]` |
| Washington State Bar 202402 | No number; anonymisation alone is not enough | none | Fetched, primary |
| Legal benchmarking vendors | No published minimum found | none | Search and fetch |

## 3. Notes

**CMS, 11.** ResDAC states: "no cell (e.g. admissions, discharges, patients, services, etc.) containing a value of 1 to 10 can be reported directly", and "A value of zero does not violate the minimum cell size policy." It also bars any cell "that allows a value of 1 to 10 to be derived from other reported cells or information", and says percentages that allow such derivation are barred. Complementary suppression (hiding a second cell so a hidden one cannot be calculated from totals) is the usual fix; collapsing categories is another. Version date 01/26/2024. https://resdac.org/articles/cms-cell-size-suppression-policy (accessed 2026-12-01). I did not reach cms.gov itself, so "CMS policy" is as restated by ResDAC. This is the highest number in the set and the one regulated health data users most often meet. Note it applies to people-level health data, not to commercial disputes.

**HHS HIPAA.** The expert-determination route requires a qualified expert to find "the risk is very small" that the information could identify an individual, and to document methods and results. Safe harbor lets a 3-digit ZIP stay only if the combined area "contains more than 20,000 people". Neither sets a cell count. https://www.law.cornell.edu/cfr/text/45/164.514 (accessed 2026-12-01). The HHS guidance page returned HTTP 403, so HHS's own explanatory text is `[unverified]` (https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html). The 20,000 figure is a population rule for geography, which is the nearest HIPAA analogue to a minimum group size.

**ONS.** Survey tables: data "should not be published if there are fewer than five contributors"; the page ties this to the Statistics of Trade Act for business data (published 19 August 2026): https://analysisfunction.civilservice.gov.uk/policy-store/statistical-disclosure-control-for-tables-produced-from-surveys/ (accessed 2026-12-01). Administrative tables: treat cells of 1 or 2 as potentially disclosive, with 3 as the threshold; the birth characteristics dataset shows no rates where a cell has fewer than 3 births; the page does not specify a threshold of 5. https://analysisfunction.civilservice.gov.uk/policy-store/sdc-for-tables-produced-from-administrative-data/ (accessed 2026-12-01). So ONS itself uses 3 or 5 depending on data type and risk.

**UK ICO.** The ICO sets no number. It says "you cannot apply one single formula that will guarantee effective anonymisation in all instances", and cites the NHS standard, which "requires that, for strong anonymisation, k is set to five". It also frames the test as a "motivated intruder" who is "reasonably competent" with "access to appropriate resources". The page says guidance is under review after the Data (Use and Access) Act. https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/how-do-we-ensure-anonymisation-is-effective (accessed 2026-12-01). My attempt to open the older ICO code PDF returned 404. Per a search summary, the ICO has also said low numbers do not automatically create risk (ICO decision notice, https://ico.org.uk/media/about-the-ico/disclosure-log/4029803/in-scope-ic-297234-r4s5-foi-pr-s402-ic-v-miller-gia-2444-2017-final-version.pdf, `[unverified]`).

**Statistics Canada.** The standard symbol page says "x" means "suppressed to meet the confidentiality requirements of the Statistics Act" and gives no number. https://www.statcan.gc.ca/en/concepts/definitions/guide-symbol (accessed 2026-12-01). A search summary reports (a) postal-code data suppressed when fewer than 4 actual records feed a statistic and (b) a StatCan paper saying typical minimum counts are 5 for survey data and 10 for administrative data, with no official guidance for small-area estimates (sources: https://www12.statcan.gc.ca/census-recensement/2011/ref/DQ-QD/conf-eng.cfm and https://publications.gc.ca/collections/collection_2024/statcan/11-522-x/CS11-522-2022-1-8-eng.pdf). I could not open either to confirm, so both numbers are `[unverified]`. The 2011 NHS confidentiality guide returned 403. https://census.gc.ca/nhs-enm/2011/ref/DQ-QD/2011_NHS_Confidential_Guide_Public_Eng.pdf.

**Swiss FSO.** Searches found only general statements: statistical secrecy is guaranteed by the Federal Statistics Act and the office works on "Statistical Disclosure Control" (https://www.bfs.admin.ch/de/ansatz-bfs, search summary). No threshold located. `[unverified]` A Swiss lawyer or a direct request to the BFS would settle it.

**Eurostat / ESS.** The ESS Handbook on Statistical Disclosure Control (2nd edition, August 2025) exists, but the PDF would not parse and the Eurostat CROS page named no figure, so the official minimum is `[unverified]`. Search summaries say agencies set the threshold themselves: examples of 3 (Statistics Finland, https://guides.stat.fi/remote-access-to-research-data/statistical-data-protection) and "some agencies require at least five respondents in a cell, others three" (glossary citing the older ESSNet handbook, https://www.tariffnumber.com/info/abbreviations/12859). Handbook: https://ue.poznan.pl/wp-content/uploads/2025/12/KS-Handbook-on-Statistical-Disclosure-Control.pdf (not readable).

**Washington State Bar Advisory Opinion 202402** (reporting client data to legal aid funders; read in full via the print view). It sets no numeric threshold. Key holdings: "The reporting lawyer should not rely solely on anonymization to report client data in a disaggregated format"; "Lawyers must therefore avoid the assumption that the process of anonymizing data is by itself sufficient"; ZIP, sex and date of birth together would "presumptively violate RPC 1.6". Risk factors: number of fields, specificity of each field (brackets over exact values), and the program's demographics (narrow populations raise risk). General open-ended client consent is "ordinarily" ineffective, and lawyers "should not routinely seek consent" for disaggregated disclosure. The opinion concerns record-level disclosure to a funder, not pooled aggregates, so it is by analogy only. [inference] It supports requiring field-count and specificity limits as well as a cell minimum. https://ao.wsba.org/print.aspx?ID=1704 (accessed 2026-12-01). No other bar opinion was searched; coverage of other states is open.

**Legal benchmarking products.** None publishes a minimum group size that I could find.
- Thomson Reuters Law Firm Rates Report 2026: methodology names 195 US law firms in Financial Insights and survey samples; no anonymisation or minimum group size. https://www.thomsonreuters.com/en/institute/reports/law-firm-rates-report-2026
- Wolters Kluwer LegalVIEW (Real Rate Report database): "over $200B in anonymized, approved legal invoice data" per a search summary; benchmarks by timekeeper role, practice area, industry, city and AmLaw tier; the methodology PDF would not parse, so minimum counts are `[unverified]`. https://www.wolterskluwer.com/en/expert-insights/legalview-dynamicinsights-transforming-legal-benchmarking-with-data-driven-intelligence and https://assets.contenthub.wolterskluwer.com/api/public/content/2966211-legalview-dynamicinsights-fe2e32047a
- PwC BRASS (billing rate survey): per search summary, statistics are reported as quartiles and medians with the number of reporting entities in each group, and a 2019 sample marks some cells omitted for insufficient data without stating a cutoff. The PwC group description PDF returned 403. https://www.pwc.com/us/en/law-firms/surveys/assets/brass26my/2026-brass-my-comp-group-description.pdf (`[unverified]`).
- ACC and Clio: ACC did not surface; Clio says "aggregated and anonymized" without a stated minimum (search summary, https://www.clio.com/resources/legal-trends/attorney-hourly-rates-calculator/).
These are rate benchmarks, so the risk is antitrust information-sharing as much as confidentiality; PwC's mention of antitrust constraints is from a search summary only.

## 4. Differencing attack, in two sentences

A differencing attack works out a hidden small count by subtracting one published figure from another, for example two tables or filter combinations that differ by one record. ONS says cell suppression "does not protect against disclosure by differencing" while rounding and independent noise do, and CMS bans any cell that lets a 1 to 10 value be derived from others (https://analysisfunction.civilservice.gov.uk/policy-store/sdc-for-tables-produced-from-administrative-data/ and https://resdac.org/articles/cms-cell-size-suppression-policy, accessed 2026-12-01).

## 5. How a lawyer could anchor the number (not a recommendation)

- Range seen: 3 (ONS admin) to 5 (ONS survey, NHS k = 5 via ICO) to 11 (CMS). Higher numbers go with sensitive personal health data.
- [inference] A floor of 5 distinct contributing firms (not 5 disputes) is defensible by the ONS and NHS anchors; 11 is the conservative anchor if the lawyer wants the most-cited US figure. Count contributors (firms or clients), not just records, since one client's five disputes is one entity. ONS's "fewer than five contributors" wording supports counting contributors.
- Apply the minimum to every displayed combination and block differencing (fixed breakdowns, no free filter combos on the anonymised view).
- Record the reason in writing; the ICO and HHS both say no formula fits all cases.

## 6. Unverified and open facts (ranked)

1. Swiss FSO and FDPIC thresholds (none found); matters for the Swiss profile.
2. Original CMS and HHS pages (403 or reached only via ResDAC and Cornell).
3. Statistics Canada 4, 5 and 10 figures (search summary only).
4. ESS Handbook minimum frequency (PDF unreadable).
5. Whether any legal benchmarking vendor publishes a minimum group size (WK, PwC documents unreadable; ACC and Thomson Reuters Legal Executive Institute rate methodology not found).
6. Other bar opinions on anonymised cross-client use (only Washington read).

## 7. Sources

All accessed 2026-12-01.
- https://resdac.org/articles/cms-cell-size-suppression-policy (fetched)
- https://www.law.cornell.edu/cfr/text/45/164.514 (fetched)
- https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html (403)
- https://analysisfunction.civilservice.gov.uk/policy-store/statistical-disclosure-control-for-tables-produced-from-surveys/ (fetched)
- https://analysisfunction.civilservice.gov.uk/policy-store/sdc-for-tables-produced-from-administrative-data/ (fetched)
- https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/how-do-we-ensure-anonymisation-is-effective (fetched)
- https://www.statcan.gc.ca/en/concepts/definitions/guide-symbol (fetched)
- https://www12.statcan.gc.ca/census-recensement/2011/ref/DQ-QD/conf-eng.cfm, https://publications.gc.ca/collections/collection_2024/statcan/11-522-x/CS11-522-2022-1-8-eng.pdf (search summary)
- https://www.bfs.admin.ch/de/ansatz-bfs (search summary)
- https://guides.stat.fi/remote-access-to-research-data/statistical-data-protection, https://www.tariffnumber.com/info/abbreviations/12859 (search summary)
- https://ao.wsba.org/print.aspx?ID=1704 (fetched)
- https://www.thomsonreuters.com/en/institute/reports/law-firm-rates-report-2026 (fetched)
- https://www.wolterskluwer.com/en/expert-insights/legalview-dynamicinsights-transforming-legal-benchmarking-with-data-driven-intelligence (search summary)
- https://www.pwc.com/us/en/law-firms/surveys/assets/brass26my/2026-brass-my-comp-group-description.pdf (403)
- https://www.clio.com/resources/legal-trends/attorney-hourly-rates-calculator/ (search summary)
- Related: `docs/technical/10-privacy-preserving-techniques.md`, `docs/research/07-regulatory-scan.md`
