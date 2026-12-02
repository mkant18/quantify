# Data manifest

Every dataset pulled for the demo. Raw files live in `$QUANTIFY_DATA_DIR/raw/<source>/` (see `.env.example`); this file is the only tracked part of `data/`.

Rule: download only if the licence, read **at the source** (not a card tag), allows commercial use, or the work is a US government work.

## Downloaded

| Source | Folder | Licence (excerpt, as read at source) | Licence URL | Accessed | Size | Rows | Script |
|---|---|---|---|---|---|---|---|

## Pending (script ready, not yet run or still running)

| Source | Why pending | Command |
|---|---|---|

## Blocked on licence

| Source | Licence found | Why blocked | Alternative |
|---|---|---|---|
| Stanford Material Contracts Corpus | CC BY-NC-SA | Non-commercial | EDGAR exhibit-10 pull (our own script) |
| CBCA Hugging Face mirror | NC tag | Non-commercial tag | Re-scrape cbca.gov (US government work) |
| COLIEE | Research-only agreement | Non-commercial | none |
| ContractNLI mirror | Research-only | Non-commercial | none |
