# Quantify demo stack

Flags contract clauses that resemble wordings that led to disputes, with provenance, an exposure estimate and an interval. Design notes are in `docs/`; this README is how to run the code.

Everything runs locally. Nothing is deployed and no paid service is needed; API backends switch on only when their key is in `.env`.

## Layout

```
data/        raw downloads live in $QUANTIFY_DATA_DIR; only MANIFEST.md is tracked
pipeline/    Python package (installed into .venv as `pipeline`): ingest (download + load), extract, link, models, stats
api/         FastAPI app
web/         Vite/React app: review screen + web fallback
addin/       Word task-pane add-in (sideload only)
infra/       docker-compose.yml (Postgres 16 + pgvector)
docs/setup/  decisions.md, runbook.md, bakeoff-results.md
```

## Run it

```powershell
copy .env.example .env          # then fill in EDGAR_USER_AGENT and any API keys you have
uv sync --all-extras            # Python deps into .venv
docker compose -f infra/docker-compose.yml up -d
uv run python -m pipeline.ingest.migrate      # create tables
uv run python -m pipeline.ingest.load_all     # load downloaded data into Postgres
uv run uvicorn api.main:app --reload          # API on :8000
cd web; npm install; npm run dev              # web app on :5173
uv run pytest                                 # tests
```

Downloads, the bake-off, the stats models and the Word add-in each have their own command in [docs/setup/runbook.md](docs/setup/runbook.md).
