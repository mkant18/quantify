# 08. Contract-to-dispute yield in public US court opinions

Date: 2026-12-01 (all URLs accessed this date)

## Bottom line

In a small, non-random sample of 15 opinions, 13 quoted the clause and stated an outcome ("usable"), and 5 also stated a damages figure. The sample is biased toward easy cases, so treat the true rate as lower. I could not get search hit counts, so the reachable-total estimate is a formula, not a number.

## Method

- CourtListener API: HTTP 401 (needs auth). CourtListener web search and opinion pages: 403 or empty. Justia opinion pages: 403. So no hit counts and no full-text search from CourtListener.
- CAP (static.case.law): individual case files fetch fine (for example `https://static.case.law/f2d/601/cases/0609-01.json`). It is a static file tree with no full-text search, so it cannot be queried by clause. Its index lists reporter folders only, with no case counts (https://static.case.law/). `VolumesMetadata.json` exceeded the fetch size limit (10 MB), so no total count.
- Workaround: I used web search (Justia, CourtListener and FindLaw result listings) to find candidate opinions per clause family, then read each opinion's full text from CAP static files by citation. Each opinion was read by a fetch-tool summariser, not by me line by line, so the table answers are not hand-checked.
- Sample is 15, not the ~30 targeted. Efforts 6, limitation of liability 5, indemnity 4. Stopped at the ~25-fetch soft cap, and several fetches were spent on blocked sites.
- Not random. Candidates came from search-engine hits on doctrinal phrases, so they skew to well-known, mostly appellate, mostly 1976 to 2008 cases. CAP coverage is historical, so recent cases are absent.

## Table

Usable = quotes clause AND states outcome. Column (a) = quotes clause verbatim, (b) = states outcome, (c) = states a damages or dollar amount, (d) = identifies the wording that drove the dispute.

| # | Case (CAP URL) | Family | (a) | (b) | (c) | (d) |
|---|---|---|---|---|---|---|
| 1 | Bloor v. Falstaff, 601 F.2d 609 (2d Cir. 1979) https://static.case.law/f2d/601/cases/0609-01.json | efforts | Y | Y (affirmed) | N (only a $29,193.50 deduction, no total) | Y |
| 2 | Jillcy Film v. HBO, 593 F. Supp. 515 (S.D.N.Y. 1984) https://static.case.law/f-supp/593/cases/0515-01.json | efforts (clause is "negotiate exclusively and in good faith", a neighbour of efforts) | Y | Y (partial) | N | Y |
| 3 | Thompson v. Liquichimica, 481 F. Supp. 365 (S.D.N.Y. 1979) https://static.case.law/f-supp/481/cases/0365-01.json | efforts | Partial (full letter is in an earlier opinion) | Procedural only (leave to amend granted) | N | Y |
| 4 | Kardios v. Perkin-Elmer, 645 F. Supp. 506 (D. Md. 1986) https://static.case.law/f-supp/645/cases/0506-01.json | efforts | N (clause absent from the signed contract, only in drafts) | Y (SJ for defendant) | N | Y |
| 5 | Triple-A Baseball v. Northeastern Baseball, 832 F.2d 214 (1st Cir. 1987) https://static.case.law/f2d/832/cases/0214-01.json | efforts | Y | Y (specific performance) | N (price terms only) | Y |
| 6 | Western Geophysical v. Bolt, 584 F.2d 1164 (2d Cir. 1978) https://static.case.law/f2d/584/cases/1164-01.json | efforts | Y | Y (affirmed) | Y ($848,544 incl. interest) | Y |
| 7 | Berwind v. Litton, 532 F.2d 1 (7th Cir. 1976) https://static.case.law/f2d/532/cases/0001-01.json | limit. of liability | Y | Y | Y ($119,043.70, up from $25,672.70) | Y |
| 8 | Cole Energy v. Ingersoll-Rand, 678 F. Supp. 208 (C.D. Ill. 1988) https://static.case.law/f-supp/678/cases/0208-01.json | limit. of liability | Y | Y (partial SJ) | N | Y |
| 9 | Caudill Seed v. Prophet 21, 123 F. Supp. 2d 826 (E.D. Pa. 2000) https://static.case.law/f-supp-2d/123/cases/0826-01.json | limit. of liability | Y | Y (MTD granted in part) | N | Y |
| 10 | Chatlos Systems v. NCR, 635 F.2d 1081 (3d Cir. 1980) https://static.case.law/f2d/635/cases/1081-01.json | limit. of liability | Y | Y | Y ($120,710.92 total; $63,558.16 consequential part reversed) | Y |
| 11 | Johnson v. Mobil Oil, 415 F. Supp. 264 (E.D. Mich. 1976) https://static.case.law/f-supp/415/cases/0264-01.json | limit. of liability | Y | Y (MSJ denied) | N | Y |
| 12 | Hooper Assocs. v. AGS Computers, 74 N.Y.2d 487 (1989) https://static.case.law/ny-2d/74/cases/0487-01.json | indemnity | Partial ("reasonable counsel fees") | Y | Nominal only ($1 per cause) | Y |
| 13 | Waltuch v. Conticommodity, 88 F.3d 87 (2d Cir. 1996) https://static.case.law/f3d/88/cases/0087-01.json | indemnity (charter indemnity, not an arm's-length commercial contract) | Partial (abbreviated) | Y | Y ($1,228,586.67) | Y |
| 14 | Nova Research v. Penske, 405 Md. 435, 952 A.2d 275 (2008) https://static.case.law/md/405/cases/0435-01.json | indemnity | Y | Y | N (amounts sought, not awarded) | Y |
| 15 | Atlantic Contracting v. Ulico, 380 Md. 285, 844 A.2d 460 (2004) https://static.case.law/md/380/cases/0285-01.json | indemnity (reimbursement clause in a surety deal) | Y | Y | Y ($20,698.62 paid; $5,750 fees remanded) | Y |

Judgement calls: #2 counted as usable (the clause is a good-faith negotiation clause, not a strict efforts clause). #12 and #13 counted as usable on partial quotes. #3 and #4 not usable. #12's $1 nominal damages not counted as a damages figure.

## Yield (rough)

| Measure | Count | Share |
|---|---|---|
| Usable (clause quoted AND outcome stated) | 13 of 15 | about 87% |
| Usable AND damages figure stated | 5 of 15 (#6, #7, #10, #13, #15) | about 33% |

By family: efforts 4 of 6 usable, 1 of 6 with damages. Limitation of liability 5 of 5 usable, 2 of 5 with damages. Indemnity 4 of 4 usable, 2 of 4 with damages.

Caveats, stated plainly:
- The sample is small (n=15) and not random. A 95% interval on 13 of 15 is very wide (roughly 60% to 98%).
- Selection bias pushes the rate up. I picked opinions that search engines surfaced because they discuss the clause. Most keyword hits in a full corpus will be passing mentions or boilerplate, and those will not be usable.
- Most opinions are appellate or well-known. Trial-level opinions and unpublished orders probably quote less and state fewer amounts.
- Damages in opinions are often pre-trial or remanded, so a stated figure is not always the final award.
- Reasonable planning range: usable about 40% to 85% of keyword hits that are real contract disputes, with damages about 15% to 35%. This range is my judgement from the sample, not measured.

## Reachable total (rough estimate)

I could not obtain hit counts. CourtListener search and API were blocked (401/403), CAP has no search, and a web search for published counts of efforts-clause opinions found none (it only surfaced doctrinal articles, for example Georgetown Law Journal, "Is This Really the Best We Can Do", https://www.law.georgetown.edu/georgetown-law-journal/wp-content/uploads/sites/26/2021/03/Thau_Is-This-Really-the-Best-We-Can-Do-American-Courts-Irrational-Efforts-Clause-Jurisprudence-and-How-We-Can-Start-to-Fix-It.pdf). I will not invent a hit count. The arithmetic is therefore a template:

```
reachable usable pairs = H x r x u
H = hits for family query (e.g. "best efforts" AND "breach of contract") in CourtListener/CAP   [NOT OBTAINED]
r = share of hits that are genuine contract disputes over that clause   [unmeasured; assume 0.3 to 0.7]
u = usable rate from this sample, discounted: 0.4 to 0.85 (observed 0.87)
with damages: replace u with 0.15 to 0.35 (observed 0.33)
```

Per 1,000 raw hits that gives roughly 120 to 600 usable pairs, and roughly 45 to 245 with damages (r and u ranges are my assumptions, unsourced). Next step for a real number: run the three queries in CourtListener with an authenticated API token (a human or a permitted account has to do that) and plug H in.

## Is the full contract available?

- Opinions typically quote only the disputed clause. In the sample, the full agreement was reproduced in none of the 15 as far as I could tell (unverified, since the reader was a summariser). Several (#3, #4) show the full text lives in earlier opinions or drafts.
- EDGAR carries some material contracts of public companies. The Stanford Material Contracts Corpus holds about 1 million SEC-filed contracts, 2000 to 2023 (https://mcc.law.stanford.edu/, https://arxiv.org/pdf/2504.02864). Most sampled cases (#1 to #11) pre-date 2000, and many litigated contracts are between private parties, so EDGAR is likely to cover only a minority. I did not measure that share (unverified).

## Published work linking EDGAR contracts to court dockets or opinions

One search found none. The nearest are contract-side only: the Material Contracts Corpus (above) and CUAD (https://arxiv.org/pdf/2103.06268), which annotates EDGAR contracts and has no court opinions. Absence from one search is not proof none exists (unverified).

## Unverified

- Every per-opinion answer in the table comes from a fetch-tool summary of the CAP file. I did not read the opinions myself.
- Hit counts: CourtListener and CAP queries not possible from this environment.
- The sample reached 15, not 30.
- No post-2008 cases sampled except via search listings; recent Delaware Chancery efforts cases (Auris/Fortis v. J&J, Alexion) were seen only in law-firm summaries (e.g. https://corpgov.law.harvard.edu/2024/10/17/chancery-finds-that-buyers-breached-their-efforts-obligation-auris-and-alexion), which report near-$1 billion damages in Auris. Not opened at source.
- Share of litigated contracts findable on EDGAR.
- "Still good law" status of any case.

## Sources

- CAP static index: https://static.case.law/ (accessed 2026-12-01)
- CAP case files: the 15 URLs in the table (accessed 2026-12-01)
- Search listings (Justia, CourtListener, FindLaw titles only; pages themselves blocked): via web search 2026-12-01
- Material Contracts Corpus: https://mcc.law.stanford.edu/ and https://arxiv.org/pdf/2504.02864 (2026-12-01)
- CUAD: https://arxiv.org/pdf/2103.06268 (2026-12-01)
- Harvard Corp Gov summary of Auris/Alexion: link above (2026-12-01, from search listing)
