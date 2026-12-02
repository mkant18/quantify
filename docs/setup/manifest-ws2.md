# Workstream 2 manifest: contract and clause data

Access date for every source: 2026-12-02. Folders are under `M:/Coding_Projects/quantify/data/raw/`, never inside the worktree. Sizes are bytes on disk and rows come from `--report` on each script.

## Downloaded

| Source | Folder | Licence (excerpt, as read at source) | Licence URL | Accessed | Size | Rows | Script |
|---|---|---|---|---|---|---|---|
| ACORD (theatticusproject/acord) | acord/ | "ACORD is licensed under Creative Commons Attribution 4.0 (CC BY 4.0), allowing both commercial and non-commercial use." (card LICENSE section) | https://huggingface.co/datasets/theatticusproject/acord | 2026-12-02 | 3,135,484 (zip + README) | 114 queries; 3,931 corpus clauses; qrels train 58,530, valid 6,143, test 61,989 | pipeline/ingest/sources/acord.py |
| ALEA same-diff (alea-institute/alea-clause-same-diff) | alea/alea-clause-same-diff/ | "CC BY 4.0. The underlying filings are public records of the U.S. Securities and Exchange Commission." (card License section) | https://huggingface.co/datasets/alea-institute/alea-clause-same-diff | 2026-12-02 | 16,921,834 | 22,976 | pipeline/ingest/sources/alea.py |
| ALEA clause-type (alea-institute/alea-clause-type) | alea/alea-clause-type/ | "CC-BY-4.0. The underlying filings are U.S. public records." (card License section) | https://huggingface.co/datasets/alea-institute/alea-clause-type | 2026-12-02 | 21,312,304 | 29,618 | pipeline/ingest/sources/alea.py |
| ALEA clause-presence-yn (alea-institute/alea-clause-presence-yn) | alea/alea-clause-presence-yn/ | "CC BY 4.0. The underlying texts are public SEC filings." (card License section) | https://huggingface.co/datasets/alea-institute/alea-clause-presence-yn | 2026-12-02 | 3,304,740 | 6,222 | pipeline/ingest/sources/alea.py |
| CUAD (TheAtticusProject/cuad, data.zip) | cuad/data.zip | Atticus CUAD page: "CC BY 4.0" linked to https://creativecommons.org/licenses/by/4.0/. HF CUAD README, LICENSE section: "CUAD is licensed under the Creative Commons Attribution 4.0 (CC BY 4.0) license and free to the public for commercial and non-commercial use. We make no representations or warranties regarding the license status of the underlying contracts, which are publicly available and downloadable from EDGAR." The GitHub repo has no LICENSE file (GitHub licence API: Not Found). | https://www.atticusprojectai.org/cuad ; https://www.atticusprojectai.org/legal/ ; https://huggingface.co/datasets/theatticusproject/cuad (CUAD_v1 README) ; https://github.com/TheAtticusProject/cuad | 2026-12-02 | 18,309,308 | 510 contracts (CUADv1.json; train 408 and test 102 in split files) | pipeline/ingest/sources/cuad.py |
| Contractual Events in Court Decisions (Zenodo 8098312) | contractual_events/ | Zenodo rights entry: "Creative Commons Attribution 4.0 International" (id cc-by-4.0) | https://zenodo.org/records/8098312 | 2026-12-02 | 857,674 | 207 text documents; 578 annotation files | pipeline/ingest/sources/contractual_events.py |
| MLEB, contractual-clause-retrieval subset (isaacus/contractual-clause-retrieval) | mleb/ | "This dataset is licensed under CC BY 4.0 which allows for both non-commercial and commercial use of this dataset as long as appropriate attribution is made to it." (card License section) | https://huggingface.co/datasets/isaacus/contractual-clause-retrieval | 2026-12-02 | 89,127 (README + 3 JSONL) | corpus 90; queries 45; default 90 (line counts) | pipeline/ingest/sources/mleb.py |
| ICAT (schematise/ICAT-version1) | icat/ | Card licence field: "license: cc-by-sa-4.0". The card has no LICENSE file and no licence prose. Share-alike applies to derived work. | https://huggingface.co/datasets/schematise/ICAT-version1 | 2026-12-02 | 82,465,421 (all six files) | train.csv 84 rows; judgment PDFs in PDFs.zip (card says n=60, not counted here) | pipeline/ingest/sources/icat.py |

## Pending

| Source | Why pending | Exact command |
|---|---|---|
| EDGAR exhibit-10 (material contracts) | `EDGAR_USER_AGENT` in `.env` is still the placeholder, and the script refuses to run. Its licence is public SEC filings (https://www.sec.gov/os/accessing-edgar-data). Only the offline self-test has run. | 1. Set `EDGAR_USER_AGENT=Quantify-research <your email>` in `.env`. 2. Run `.venv/Scripts/python -I -m pipeline.ingest.sources.edgar_ex10` (sample 2,000). For every exhibit use `--full`. Metadata: `data/raw/edgar_ex10/exhibits.csv`. |

## Blocked

| Source | Why blocked | Licence URL |
|---|---|---|
| LegalBench-RAG (zeroentropy-ai/legalbenchrag) | The repo is MIT (LICENSE read via the GitHub API), but it holds code only. The benchmark JSON and corpus are on a Dropbox folder. The benchmark is built from ContractNLI (blocked), CUAD and MAUD and PrivacyQA, each with its own terms. The query and answer files cannot be separated from those corpora, so nothing is fetched. Script: `pipeline/ingest/sources/legalbench_rag.py` (refuses to run). | https://github.com/zeroentropy-ai/legalbenchrag |
| Stanford Material Contracts Corpus | CC BY-NC-SA 4.0; commercial use needs a request to the maintainers. Not downloaded. | https://mcc.law.stanford.edu/ |
| COLIEE | Bilateral data-use memorandum, research use only, delete on exit. Not downloaded. | https://sites.ualberta.ca/~rabelo/COLIEE2024/ |
| ContractNLI | Brief lists it as blocked. The mirror is tagged CC BY-NC-SA 4.0 and the source contracts are not separately licensed. Not downloaded. | https://stanfordnlp.github.io/contract-nli/ |

## Notes

- No accounts, keys or paid services were used. No Hugging Face dataset was gated. No script runs code from the downloads.
- No extra dependencies needed: the scripts use `pipeline.ingest.fetch`, `pyarrow`, `csv` and `zipfile`, all already present in `.venv`.
- Byte budgets per script: acord 10 MB, alea 60 MB, cuad 40 MB, icat 150 MB, mleb 5 MB, contractual_events 5 MB, edgar_ex10 4 GB. Total downloaded here is about 147 MB.
