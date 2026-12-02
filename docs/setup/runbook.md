# Runbook

How to run every part of the demo stack on Michael's machine. All commands run from the repo root in PowerShell. Python always runs through the project venv; any script that reads downloaded data runs with `-I` (isolated mode), as the commands below do.

State on 2026-12-02: see "What works today" at the bottom.

## Start here (next session)

1. Merge `claude/quantify-demo-specialist-models-b02342` into `demo-stack-setup` (decision 14).
2. Set `EDGAR_USER_AGENT` and run the EDGAR exhibit-10 sample.
3. Sideload the Word add-in and test the tracked-change write (yourself: it touches the trust store and registry).
4. Put a new OpenRouter key in Doppler `quantify/dev` (`doppler secrets set OPENROUTER_API_KEY -p quantify -c dev`) to run ScaleDown classify and extract (decision 33); add `ISAACUS_API_KEY` for the Kanon rows.
5. Have a lawyer work the review queue (18 ASBCA link proposals) so real outcomes can replace the SYNTHETIC ones (decision 19).
6. When the GPU is free: `bakeoff_extract --backend nuextract2` and `--backend qwen3-1.7b-json` full runs.

## 0. One-time setup

```powershell
copy .env.example .env                 # then edit .env (see keys below)
uv sync --all-extras                    # Python 3.13 venv in .venv, GPU torch (cu126)
cd web;   npm install; cd ..
cd addin; npm install; cd ..
```

`.env` settings that matter first:

- `QUANTIFY_DATA_DIR`: where raw data lives. Default `M:/Coding_Projects/quantify/data` (the main checkout, so archiving a worktree never deletes downloads).
- `HF_HOME`: Hugging Face model cache, also under the data folder.
- `EDGAR_USER_AGENT`: must be `Quantify-research <a real contact email>` before the EDGAR pull will run.
- API keys: all optional. Each backend that lacks its key is skipped with a message. Where to get each is in `.env.example`.

## 1. Docker and Postgres

Docker Desktop was failing on 2026-12-02 (stale socket files; see decision 4). Fix once:

1. Reboot Windows.
2. Delete `%LOCALAPPDATA%\Docker\run` and the `*.stale-20261202` folders next to it, and `%LOCALAPPDATA%\docker-secrets-engine.stale-20261202`.
3. Start Docker Desktop and wait until `docker version` shows a Server section.

Then:

```powershell
docker compose -f infra/docker-compose.yml up -d        # Postgres 16 + pgvector on :5432
.venv/Scripts/python -I -m pipeline.ingest.migrate      # applies pipeline/db/migrations/*.sql in order
.venv/Scripts/python -I -m pipeline.ingest.load_all --dry-run   # row counts without a DB
.venv/Scripts/python -I -m pipeline.ingest.load_all     # loads everything downloaded
```

Loaders are idempotent, so rerunning `load_all` after new downloads is safe.

## 2. Downloads

Every script lives in `pipeline/ingest/sources/`, writes only to `$QUANTIFY_DATA_DIR/raw/<source>/`, skips finished files and takes `--dry-run`. Licence, size and row count for each are in `data/MANIFEST.md`.

| Source | Command | Notes |
|---|---|---|
| FJC IDB contract cases | `.venv/Scripts/python -I -m pipeline.ingest.sources.fjc_idb` | From CourtListener's IDB mirror. |
| CourtListener contract opinions | `.venv/Scripts/python -I -m pipeline.ingest.sources.courtlistener --max-gb 4.5` | Keyword-filtered stream of the 55 GB opinions file; stops at `--target` kept or `--max-gb` read. Rerun restarts the stream from byte 0 but skips stored ids. |
| ASBCA | `.venv/Scripts/python -I -m pipeline.ingest.sources.asbca` | Hugging Face mirror; asbca.mil blocks scripts. |
| CBCA | `.venv/Scripts/python -I -m pipeline.ingest.sources.cbca --limit 300` | `--full` for every decision. |
| ACORD, alea (3 sets), CUAD, ICAT, Contractual Events, MLEB | `.venv/Scripts/python -I -m pipeline.ingest.sources.<acord\|alea\|cuad\|icat\|contractual_events\|mleb>` | `--report` prints size and rows. |
| EDGAR exhibit-10 | `.venv/Scripts/python -I -m pipeline.ingest.sources.edgar_ex10` | Needs `EDGAR_USER_AGENT` set. Samples 2,000 exhibits; `--full` for all. Max 10 requests/second. |
| LegalBench-RAG | refuses to run | Blocked: data mixes in non-commercial corpora. |

## 3. Models and the embedder bake-off

Interfaces for the five jobs (classify, extract, embed, link, explain) are in `pipeline/models/`. `available_backends()` in `pipeline/models/registry.py` lists what runs with the current `.env`.

Bake-off commands and results: `docs/setup/bakeoff-results.md` (embedders) and `docs/setup/specialist-bakeoff-results.md` (every job, with the picks).

Build the data the demo reads (patterns, estimates, link proposals). Keyed steps run under Doppler:

```powershell
$env:HF_HUB_OFFLINE='1'
.venv/Scripts/python -I -m pipeline.link.patterns --version 1                 # wording families from CUAD clauses (Qwen3-Embedding-0.6B)
.venv/Scripts/python -I -m pipeline.stats.estimates                           # SYNTHETIC-outcome estimate rows per real pattern
doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.link.propose --backend jev --forum ASBCA --limit 200   # review-queue proposals (about $0.01)
```

## 4. Statistics

```powershell
.venv/Scripts/python -I -m pipeline.stats.synthetic        # writes SYNTHETIC_* parquet to $QUANTIFY_DATA_DIR/derived/stats
.venv/Scripts/python -I -m pipeline.stats.report           # flags from the synthetic set
.venv/Scripts/python -I -m pipeline.stats.fjc_base_rates   # base rates by nature of suit from FJC
```

Results on synthetic data: `docs/setup/stats-synthetic-results.md`. Every output carries an interval and a `covariates_adjusted` list.

## 5. API, web app and Word add-in

```powershell
.venv/Scripts/uvicorn api.main:app --reload        # http://localhost:8000 ; falls back to in-memory SYNTHETIC flags if Postgres is down
cd web;   npm run dev                              # http://localhost:5173 : "Check a clause" + "Review queue"
cd addin; npm run dev                              # task pane on https://localhost:3000
```

Word sideload (not done yet; changes Windows trust store and registry, so run it yourself):

```powershell
cd addin; npm run certs; npm run sideload          # npm run sideload:stop to undo
```

## 6. Tests

```powershell
.venv/Scripts/python -m pytest -q
cd web;   npm run build
cd addin; npm run build
```

Database tests skip with a reason when Postgres is not reachable.

## What works today (2026-12-02)

- Runs end to end on Postgres: Check a clause embeds the text, matches a real CUAD wording family (or abstains below cosine 0.6), and shows the typical clause, a template explanation and estimate intervals (SYNTHETIC outcomes, labelled). The review queue shows Jev's 18 ASBCA link proposals with verbatim evidence; approve, reject and edit persist. Evidence: `docs/evidence/2026-12-02-specialist-models/VERIFY.md`.
- Loaded: 1,140 sources, 515 contracts, 71,251 clauses, 1,222,005 disputes (FJC, ASBCA, CourtListener; CBCA texts not parsed; decision 27).
- Bake-offs done for every job; picks in `specialist-bakeoff-results.md`. The fine-tuned clause-type encoders are saved under `data/derived/models/` but are not yet wired into `/score` (the matched pattern supplies the type).
- Not run: the EDGAR pull (needs a contact), ScaleDown (key expired), Kanon (no key), Word sideload.
