# Workstream 1 manifest: dispute-side data

Accessed 2026-12-02. Raw files live under `M:/Coding_Projects/quantify/data/raw/<folder>/`, never in the worktree.

| Source | Folder | Licence (excerpt, as read at source) | Licence URL | Accessed | Size | Rows | Script |
|---|---|---|---|---|---|---|---|
| FJC Integrated Database, civil contract cases (CourtListener's IDB mirror; FJC's own files are robots-blocked, see Blocked) | `fjc_idb/` | CourtListener: "Our bulk data files are free of known copyright restrictions." (Public Domain Mark 1.0). FJC page: "This website is produced and published at U.S. taxpayer expense." | https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data ; https://www.fjc.gov/research/idb | 2026-12-02 | `contract_cases.parquet` 77,412,468 bytes (73.8 MiB); mirror `fjc-integrated-database-2026-09-30.csv.bz2` 279,626,492 bytes (266.7 MiB) | 1,260,062 contract civil cases, 39 columns | `fjc_idb.py` |
| CourtListener bulk opinions, keyword-filtered, plus their clusters | `courtlistener/` | "Our bulk data files are free of known copyright restrictions." (Public Domain Mark 1.0) | https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data | 2026-12-02 | In progress (see Pending). `opinions_parts/`, `contract_clusters.parquet` | In progress | `courtlistener.py` |
| ASBCA decisions, Hugging Face mirror `Kmisener/ASBCA_3P` (private use, not redistributed) | `asbca/` | Decisions are U.S. Government works: "Copyright protection under this title is not available for any work of the United States Government" (17 U.S.C. §105). Mirror card tag: "license: cc-by-4.0" (the uploader's tag, not the Board's). | https://www.law.cornell.edu/uscode/text/17/105 ; https://huggingface.co/datasets/Kmisener/ASBCA_3P | 2026-12-02 | `asbca_over_3pages.jsonl` 31,926,902 bytes (30.4 MiB) | 836 decisions (fields include `pdf_url` and `source_page_url` on asbca.mil) | `asbca.py` |
| CBCA decisions (cbca.gov CDA listing, 300 most recent) | `cbca/` | "Copyright protection under this title is not available for any work of the United States Government" (17 U.S.C. §105). Board site: no separate statement found. | https://www.law.cornell.edu/uscode/text/17/105 | 2026-12-02 | 300 PDFs, 32,541,545 bytes (31.0 MiB) + `metadata.csv` 68,059 bytes | 300 decisions (`metadata.csv` has 300 rows) | `cbca.py` |

## NOS codes (FJC contract cases)

Source: JS 44 civil cover sheet, CONTRACT column, https://www.uscourts.gov/sites/default/files/js044.pdf (fetched 2026-12-02; robots.txt allows). This is not the IDB codebook. Quoted text: "110 Insurance", "120 Marine", "130 Miller Act", "140 Negotiable Instrument", "150 Recovery of Overpayment", "151 Medicare Act", "152 Recovery of Defaulted Student Loans", "153 Recovery of Overpayment" (veteran's benefits), "160 Stockholders' Suits", "190 Other Contract", "195 Contract Product Liability", "196 Franchise". Check against the codebook before quoting any figure.

## Pending

- **CourtListener pull (background).** Stage 1 keeps opinions whose `plain_text` contains "breach of contract", "breach of the agreement", "liquidated damages", "limitation of liability", "indemnif" or "termination for convenience". It stops at 3,000 kept or 4.5 GB compressed, and writes `opinions_parts/part-NNNNN.parquet` (columns: id, cluster_id, type, download_url, plain_text). Stage 2 makes one pass over the clusters file (2,467,613,433 bytes) and writes `contract_clusters.parquet`. Dockets are not read. Log: `courtlistener/pull.log`. Resume: `cd M:/Coding_Projects/quantify/.claude/worktrees/models-stack-data-synthesis-3f3718 && nohup .venv/Scripts/python.exe -I -m pipeline.ingest.sources.courtlistener >> M:/Coding_Projects/quantify/data/raw/courtlistener/pull.log 2>&1 &`. A rerun re-reads from byte 0 (bz2 cannot be entered mid-file), skips stored ids, and its re-read bytes count against `--max-gb` again. Opinions file is 55,252,643,429 bytes (51.46 GiB); the full file is not affordable. Observed yield: about 2 kept opinions per 100 MB compressed (11 kept by 524 MB), so the 4.5 GB cap, not the 3,000 target, will stop stage 1 at roughly 90 kept opinions. The match is on the opinion text in the CSV only.
- **Clusters: court.** `opinion-clusters` carries no court field. Court sits on the docket, and the dockets file is not read.
- **FJC codebook.** Not retrieved (robots-blocked). See NOS codes above.
- **ASBCA official site.** Parsing from asbca.mil is not written (see Blocked).
- **FJC date check.** `date_filed` in the mirror runs from 1964-07-28 to 2021-06-30. Not checked against the codebook.

## Blocked

- **FJC's own IDB files and codebook (fjc.gov).** `https://www.fjc.gov/robots.txt` disallows `/research/idb/` and `/sites/default/files/idb` and sets `Crawl-delay: 30`. The civil data files and codebook sit on those paths; the research guide (`/sites/default/files/IDB-Research-Guide.pdf`, allowed) names them without links. The scripts do not fetch them.
- **asbca.mil.** HTTP 403 "Access Denied" (Akamai edge) for `/` and `/robots.txt`, from the declared user agent. Not worked around (no user-agent spoofing, no headless browser). The Hugging Face mirror above is used instead.
