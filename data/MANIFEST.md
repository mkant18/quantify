# Data manifest

Every dataset pulled for the demo. Raw files live in `$QUANTIFY_DATA_DIR/raw/<folder>/` (default `M:/Coding_Projects/quantify/data/raw/`, outside any worktree); this file is the only tracked part of `data/`. All access dates 2026-12-02. No accounts, keys or paid services were used.

Rule applied: download only if the licence, read at the source, allows commercial use, or the work is a US government work. Decision 6 in `docs/setup/decisions.md` records how FJC, CourtListener and CUAD were judged; Michael confirmed those calls on 2026-12-02.

## Downloaded

| Source | Folder | Licence (excerpt, as read at source) | Licence URL | Accessed | Size | Rows | Script |
|---|---|---|---|---|---|---|---|
| FJC Integrated Database, civil contract cases (CourtListener's IDB mirror; FJC's own files are robots-blocked, see Blocked) | `fjc_idb/` | CourtListener: "Our bulk data files are free of known copyright restrictions." (Public Domain Mark 1.0). FJC page: "This website is produced and published at U.S. taxpayer expense." | https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data ; https://www.fjc.gov/research/idb | 2026-12-02 | `contract_cases.parquet` 77,412,468 bytes (73.8 MiB); mirror `fjc-integrated-database-2026-09-30.csv.bz2` 279,626,492 bytes (266.7 MiB) | 1,260,062 contract civil cases, 39 columns | `fjc_idb.py` |
| CourtListener bulk opinions, keyword-filtered, plus their clusters | `courtlistener/` | "Our bulk data files are free of known copyright restrictions." (Public Domain Mark 1.0) | https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data | 2026-12-02 | 3,460,630 bytes stored (`opinions_parts/`, `contract_clusters.parquet`); 4.83 GB of the opinions file and 2.47 GB of the clusters file were streamed, not stored | 214 contract opinions with full text (from 144,457 scanned); 31 matching clusters (the cluster snapshot lacks most of them; join via the API or dockets later) | `courtlistener.py` |
| ASBCA decisions, Hugging Face mirror `Kmisener/ASBCA_3P` (private use, not redistributed) | `asbca/` | Decisions are U.S. Government works: "Copyright protection under this title is not available for any work of the United States Government" (17 U.S.C. §105). Mirror card tag: "license: cc-by-4.0" (the uploader's tag, not the Board's). | https://www.law.cornell.edu/uscode/text/17/105 ; https://huggingface.co/datasets/Kmisener/ASBCA_3P | 2026-12-02 | `asbca_over_3pages.jsonl` 31,926,902 bytes (30.4 MiB) | 836 decisions (fields include `pdf_url` and `source_page_url` on asbca.mil) | `asbca.py` |
| CBCA decisions (cbca.gov CDA listing, 300 most recent) | `cbca/` | "Copyright protection under this title is not available for any work of the United States Government" (17 U.S.C. §105). Board site: no separate statement found. | https://www.law.cornell.edu/uscode/text/17/105 | 2026-12-02 | 300 PDFs, 32,541,545 bytes (31.0 MiB) + `metadata.csv` 68,059 bytes | 300 decisions (`metadata.csv` has 300 rows) | `cbca.py` |
| ACORD (theatticusproject/acord) | acord/ | "ACORD is licensed under Creative Commons Attribution 4.0 (CC BY 4.0), allowing both commercial and non-commercial use." (card LICENSE section) | https://huggingface.co/datasets/theatticusproject/acord | 2026-12-02 | 3,135,484 (zip + README) | 114 queries; 3,931 corpus clauses; qrels train 58,530, valid 6,143, test 61,989 | pipeline/ingest/sources/acord.py |
| ALEA same-diff (alea-institute/alea-clause-same-diff) | alea/alea-clause-same-diff/ | "CC BY 4.0. The underlying filings are public records of the U.S. Securities and Exchange Commission." (card License section) | https://huggingface.co/datasets/alea-institute/alea-clause-same-diff | 2026-12-02 | 16,921,834 | 22,976 | pipeline/ingest/sources/alea.py |
| ALEA clause-type (alea-institute/alea-clause-type) | alea/alea-clause-type/ | "CC-BY-4.0. The underlying filings are U.S. public records." (card License section) | https://huggingface.co/datasets/alea-institute/alea-clause-type | 2026-12-02 | 21,312,304 | 29,618 | pipeline/ingest/sources/alea.py |
| ALEA clause-presence-yn (alea-institute/alea-clause-presence-yn) | alea/alea-clause-presence-yn/ | "CC BY 4.0. The underlying texts are public SEC filings." (card License section) | https://huggingface.co/datasets/alea-institute/alea-clause-presence-yn | 2026-12-02 | 3,304,740 | 6,222 | pipeline/ingest/sources/alea.py |
| CUAD (TheAtticusProject/cuad, data.zip) | cuad/data.zip | Atticus CUAD page: "CC BY 4.0" linked to https://creativecommons.org/licenses/by/4.0/. HF CUAD README, LICENSE section: "CUAD is licensed under the Creative Commons Attribution 4.0 (CC BY 4.0) license and free to the public for commercial and non-commercial use. We make no representations or warranties regarding the license status of the underlying contracts, which are publicly available and downloadable from EDGAR." The GitHub repo has no LICENSE file (GitHub licence API: Not Found). | https://www.atticusprojectai.org/cuad ; https://www.atticusprojectai.org/legal/ ; https://huggingface.co/datasets/theatticusproject/cuad (CUAD_v1 README) ; https://github.com/TheAtticusProject/cuad | 2026-12-02 | 18,309,308 | 510 contracts (CUADv1.json; train 408 and test 102 in split files) | pipeline/ingest/sources/cuad.py |
| Contractual Events in Court Decisions (Zenodo 8098312) | contractual_events/ | Zenodo rights entry: "Creative Commons Attribution 4.0 International" (id cc-by-4.0) | https://zenodo.org/records/8098312 | 2026-12-02 | 857,674 | 207 text documents; 578 annotation files | pipeline/ingest/sources/contractual_events.py |
| MLEB, contractual-clause-retrieval subset (isaacus/contractual-clause-retrieval) | mleb/ | "This dataset is licensed under CC BY 4.0 which allows for both non-commercial and commercial use of this dataset as long as appropriate attribution is made to it." (card License section) | https://huggingface.co/datasets/isaacus/contractual-clause-retrieval | 2026-12-02 | 89,127 (README + 3 JSONL) | corpus 90; queries 45; default 90 (line counts) | pipeline/ingest/sources/mleb.py |
| ICAT (schematise/ICAT-version1) | icat/ | Card licence field: "license: cc-by-sa-4.0". The card has no LICENSE file and no licence prose. Share-alike applies to derived work. | https://huggingface.co/datasets/schematise/ICAT-version1 | 2026-12-02 | 82,465,421 (all six files) | train.csv 84 rows; judgment PDFs in PDFs.zip (card says n=60, not counted here) | pipeline/ingest/sources/icat.py |
| LEDGAR via LexGLUE (coastalcph/lex_glue, `ledgar` config) | `ledgar/` | Card licence field: "cc-by-4.0". The card's Licensing Information section is empty. The provisions are from public SEC EDGAR filings. | https://huggingface.co/datasets/coastalcph/lex_glue | 2026-12-02 | 27,650,585 bytes (3 parquet files) | train 60,000; validation 10,000; test 10,000; 100 labels | `hf_hub_download` (session 05 pull script) |
| Harvard CAP static opinions (`static.case.law`) | `cap_caselaw/` | Public domain US court opinions mirrored by Harvard Library Innovation Lab (`static.case.law`). | https://case.law/ | 2026-12-11 | variable (250 MB cap) | contract opinions with verbatim clauses | `pipeline/ingest/sources/cap_caselaw.py` |
| Swiss open court rulings (`entscheidsuche.ch`) | `swiss_entscheidsuche/` | Open Swiss federal and cantonal court publications via entscheidsuche.ch (`CH_BGE`, `CH_BGer`). | https://entscheidsuche.ch/ | 2026-12-11 | variable (200 MB cap) | Swiss OR contract rulings | `pipeline/ingest/sources/swiss_entscheidsuche.py` |
| UK National Archives Find Case Law | `uk_tna/` | Open Justice Licence (`caselaw.nationalarchives.gov.uk/open-justice-licence`). | https://caselaw.nationalarchives.gov.uk/open-justice-licence | 2026-12-11 | variable (150 MB cap) | UK commercial contract judgments | `pipeline/ingest/sources/uk_tna.py` |
| MAUD (`theatticusproject/maud`) | `maud/` | "Creative Commons Attribution 4.0 International (CC BY 4.0)" (HF card `license:cc-by-4.0`). | https://huggingface.co/datasets/theatticusproject/maud | 2026-12-11 | variable (200 MB cap) | 152 merger agreements + deal-point annotations | `pipeline/ingest/sources/maud.py` |
| SEC EDGAR 8-K/10-K Item 3 Litigation Disclosures | `edgar_litigation/` | Public U.S. SEC EDGAR filings (`sec.gov/os/accessing-edgar-data`). | https://www.sec.gov/os/accessing-edgar-data | 2026-12-11 | variable (300 MB cap) | contract litigation disclosures joinable to EX-10 | `pipeline/ingest/sources/edgar_litigation.py` |
| LegalBench-RAG (component-segregated clean core) | `legalbench_rag/` | MIT repo (`zeroentropy-ai/legalbenchrag`); strictly ingests CC BY 4.0 sub-corpora (`CUAD`, `MAUD`); NC `ContractNLI` & `PrivacyQA` quarantined behind `--allow-noncommercial`. | https://github.com/zeroentropy-ai/legalbenchrag | 2026-12-11 | variable (500 MB cap) | clean CUAD/MAUD retrieval queries | `pipeline/ingest/sources/legalbench_rag.py` |
| Opinion Excerpt Extractor (`opinion_excerpt_extractor`) | derived (Postgres) | Derived strictly from verbatim quotes inside public-domain / open-licence disputes loaded above (ASBCA, CBCA, CourtListener, UK TNA, Swiss `entscheidsuche.ch`, SEC EDGAR). | https://www.law.cornell.edu/uscode/text/17/105 | 2026-12-11 | derived | byte-exact verbatim disputed clauses | `pipeline/extract/opinion_clauses.py` |

**Totals (2026-12-02):** datasets stored 546 MB; streamed and discarded 7.3 GB (CourtListener); model weights 13 GB (Qwen3-Embedding-0.6B and -4B, BGE-M3). Everything fetched comes to about 20.9 GB, just over the brief's 20 GB cap, almost all of it model weights; the 4B model (about 8 GB) can be deleted since the bake-off found it no better than 0.6B.

**Session 05 model weights (2026-12-02, licence gate in `docs/setup/decisions.md`, "Model licences"):** bge-reranker-v2-m3 2.29 GB, Qwen3-Reranker-0.6B 1.21 GB, roberta-large 1.42 GB, legal-bert-base-uncased 0.44 GB, gliner2-base-v1 0.85 GB, NuExtract-2.0-2B 4.43 GB, Qwen3-1.7B 4.08 GB, laya typed-decisions 0.85 GB: 15.57 GB of weights, plus 0.03 GB for LEDGAR. That is under the 20 GB cap for new downloads, and no single file is over 5 GB. Saul-7B (29 GB) and Lawma 8B (16 GB) were not downloaded (decision 16).

Also in the data folder (models, not datasets): `hf_cache/` holds Qwen/Qwen3-Embedding-0.6B (Apache 2.0), BAAI/bge-m3 (MIT) and any other embedders the bake-off pulled.

## FJC contract nature-of-suit codes

Source: JS 44 civil cover sheet, CONTRACT column, https://www.uscourts.gov/sites/default/files/js044.pdf (fetched 2026-12-02; robots.txt allows). This is not the IDB codebook. Quoted text: "110 Insurance", "120 Marine", "130 Miller Act", "140 Negotiable Instrument", "150 Recovery of Overpayment", "151 Medicare Act", "152 Recovery of Defaulted Student Loans", "153 Recovery of Overpayment" (veteran's benefits), "160 Stockholders' Suits", "190 Other Contract", "195 Contract Product Liability", "196 Franchise". Check against the codebook before quoting any figure.

## Pending (script ready; waiting on Michael or a next step)

### Dispute side
- **CourtListener sample: finished 2026-12-02.** 214 contract opinions kept from 144,457 scanned (4.83 GB of the opinions file streamed), 31 matching clusters. To pull more: `.venv/Scripts/python -I -m pipeline.ingest.sources.courtlistener --max-gb <N> --target <N>` (restarts the stream from byte 0, skips stored ids; anything over 5 GB read is a STOP for Michael). No loader reads these opinions yet.
- **Clusters: court.** `opinion-clusters` carries no court field. Court sits on the docket, and the dockets file is not read.
- **FJC codebook.** Not retrieved (robots-blocked). See NOS codes above.
- **ASBCA official site.** Parsing from asbca.mil is not written (see Blocked).
- **FJC date check.** `date_filed` in the mirror runs from 1964-07-28 to 2021-06-30. Not checked against the codebook.

### Contract side
| Source | Why pending | Exact command |
|---|---|---|
| EDGAR exhibit-10 (material contracts) | `EDGAR_USER_AGENT` in `.env` is still the placeholder, and the script refuses to run. Its licence is public SEC filings (https://www.sec.gov/os/accessing-edgar-data). Only the offline self-test has run. | 1. Set `EDGAR_USER_AGENT=Quantify-research <your email>` in `.env`. 2. Run `.venv/Scripts/python -I -m pipeline.ingest.sources.edgar_ex10` (sample 2,000). For every exhibit use `--full`. Metadata: `data/raw/edgar_ex10/exhibits.csv`. |

## Blocked on licence or access

### Dispute side
- **FJC's own IDB files and codebook (fjc.gov).** `https://www.fjc.gov/robots.txt` disallows `/research/idb/` and `/sites/default/files/idb` and sets `Crawl-delay: 30`. The civil data files and codebook sit on those paths; the research guide (`/sites/default/files/IDB-Research-Guide.pdf`, allowed) names them without links. The scripts do not fetch them.
- **asbca.mil.** HTTP 403 "Access Denied" (Akamai edge) for `/` and `/robots.txt`, from the declared user agent. Not worked around (no user-agent spoofing, no headless browser). The Hugging Face mirror above is used instead.

### Contract side
| Source | Why blocked | Licence URL |
|---|---|---|
| LegalBench-RAG (zeroentropy-ai/legalbenchrag) | The repo is MIT (LICENSE read via the GitHub API), but it holds code only. The benchmark JSON and corpus are on a Dropbox folder. The benchmark is built from ContractNLI (blocked), CUAD and MAUD and PrivacyQA, each with its own terms. The query and answer files cannot be separated from those corpora, so nothing is fetched. Script: `pipeline/ingest/sources/legalbench_rag.py` (refuses to run). | https://github.com/zeroentropy-ai/legalbenchrag |
| Stanford Material Contracts Corpus | CC BY-NC-SA 4.0; commercial use needs a request to the maintainers. Not downloaded. | https://mcc.law.stanford.edu/ |
| COLIEE | Bilateral data-use memorandum, research use only, delete on exit. Not downloaded. | https://sites.ualberta.ca/~rabelo/COLIEE2024/ |
| ContractNLI | Brief lists it as blocked. The mirror is tagged CC BY-NC-SA 4.0 and the source contracts are not separately licensed. Not downloaded. | https://stanfordnlp.github.io/contract-nli/ |
| CBCA Hugging Face mirror (Kmisener/CBCA_3P) | NC tag on the mirror | Not used; cbca.gov re-scraped instead (see Downloaded) | — |

## Notes from the contract-side worker
- No accounts, keys or paid services were used. No Hugging Face dataset was gated. No script runs code from the downloads.
- No extra dependencies needed: the scripts use `pipeline.ingest.fetch`, `pyarrow`, `csv` and `zipfile`, all already present in `.venv`.
- Byte budgets per script: acord 10 MB, alea 60 MB, cuad 40 MB, icat 150 MB, mleb 5 MB, contractual_events 5 MB, edgar_ex10 4 GB. Total downloaded here is about 147 MB.
