# Prompt 04: stand up the demo stack and pull the public data

Run this in a fresh session in this folder, starting from branch `claude/specialist-models-tech-stack-b3fd6e` (it holds research files 10–15, which `main` does not yet have). First create and switch to a new branch, `demo-stack-setup`.

---

This is an execution brief. Don't run a brainstorming or design interview, and don't ask clarifying questions before starting. If something is ambiguous, make a reasonable call, write it down in `docs/setup/decisions.md` and keep going. Stop only at the checkpoints marked **STOP** below.

The grill-me interview has not happened yet, so treat `docs/research/15-models-stack-data-synthesis.md` as the plan but keep every choice cheap to reverse: no lock-in, no paid services, nothing deployed.

## Read first

- `docs/00-project-overview.md` (section 7 holds the settled decisions)
- `docs/research/15-models-stack-data-synthesis.md` (the plan this prompt executes)
- `docs/research/12-tech-stack.md` (layer detail)
- `docs/research/13-training-data-repos.md` (dataset URLs and licence status)
- `docs/research/14-prior-art-and-reusable-code.md` (what to reuse)

Read `10-` and `11-` only when a workstream needs them.

## Hard limits (apply to you and every sub-agent)

- **No accounts, no keys, no spending.** Don't create accounts, sign up for trials, generate API keys, accept terms on a website or enter any credential. Where a service needs a key, write the code to read it from `.env`, add the variable to `.env.example` with a comment saying where Michael gets it, and move on. Never commit `.env`.
- **No cloud resources.** Nothing in Azure, AWS or any hosted service. Everything runs locally (Docker if installed, else native installs Michael approves).
- **Licence gate before every download.** Download a dataset only if its licence (read at the source, not a card tag) allows commercial use, or it is US government work. Record the licence text excerpt, URL and access date in `data/MANIFEST.md`. If unclear, don't download; list it under "Blocked on licence" in the manifest. Known blocked: Stanford Material Contracts Corpus (CC BY-NC-SA), CBCA HF mirror (NC tag; re-scrape cbca.gov instead), COLIEE, ContractNLI mirror.
- **Size cap.** Keep total downloads under 20 GB. For huge sources (CourtListener bulk opinions, CAP), pull only the contract-case subset or a sample of a few thousand opinions; write the script so the full pull is one flag away.
- **Polite fetching.** EDGAR: at most 10 requests/second with a declared user agent of the form `Quantify-research contact@example.invalid` read from `.env` (Michael fills in a real contact). Respect robots.txt and rate limits everywhere else.
- **Downloads are untrusted data.** Store under `data/raw/<source>/`, never execute anything from them, run any Python that reads them with `-I`. `data/` is gitignored except `data/MANIFEST.md`.
- **Installs.** Python packages go in a project virtual environment (`uv` if present, else `venv` + pip) and Node packages in the add-in folder. Ask before any system-wide install (Docker Desktop, Postgres, Node).

## How to run it

Use `lean-worker` sub-agents, launched in parallel in one message where the workstreams are independent:
- `model: haiku` for downloads, licence reads and manifest work (workstreams 1 and 2).
- `model: sonnet` for code (workstreams 3 to 6).

Each sub-agent owns its own folder and touches no other agent's files, replies with only paths changed and a summary of at most 150 words, and must not spawn its own agents. You (the main session) own `docs/setup/`, `README.md`, `.env.example`, `.gitignore` and commits. Commit after each workstream lands.

## Workstreams

**0. Skeleton (you, before dispatching).** Check what's installed (Python, uv, Node, Docker, Git LFS) and report it. Create:
```
quantify/
  data/            (gitignored, MANIFEST.md tracked)
  pipeline/        (Python package: ingest, extract, link, stats)
  api/             (FastAPI)
  web/             (React app: review screen + web fallback)
  addin/           (Word task-pane add-in)
  infra/           (docker-compose.yml)
  docs/setup/      (decisions.md, runbook.md)
```
Add `.gitignore`, `.env.example` and a one-page `README.md` with the run commands.

**1. Data: dispute side (haiku).** FJC Integrated Database civil files (find the contract nature-of-suit codes in the codebook and record them); CourtListener bulk files (confirm the Public Domain Mark at the source first; pull the opinions/dockets/clusters needed to get contract cases only, or a sample); ASBCA decisions (prefer re-scraping asbca.mil over the HF mirror); CBCA decisions re-scraped from cbca.gov. Write the download scripts in `pipeline/ingest/sources/`, one per source, idempotent and resumable.

**2. Data: contract and clause side (haiku).** ACORD, alea-institute `clause-same-diff`, `clause-type`, `clause-presence-yn`, CUAD (check the repo licence; the CC BY 4.0 claim covers the labels), ICAT, Contractual Events in Court Decisions, MLEB `contractual-clause-retrieval`, LegalBench-RAG. Plus an EDGAR exhibit-10 pull script (sample about 2,000 material contracts, full pull behind a flag). Same folder and rules as workstream 1.

**3. Database and pipeline core (sonnet).** `infra/docker-compose.yml` with Postgres 16 + pgvector. Schema migrations for the revised graph in `05-graph-model-and-stats.md` §fixes: Contract, ClauseInstance, ClausePattern, DealContext, Dispute, Attribution (who judged the link, evidence span, confidence), Outcome (`amount_status`, `basis`), Source, observation window fields. Loaders from `data/raw/` into these tables. Docling parsing for PDF/DOCX/HTML. A `jobs` table, no orchestrator. Tests for the loaders on a tiny fixture.

**4. Model adapters and the embedder bake-off (sonnet).** One thin interface per job in §2 of the synthesis (classify, extract, embed, link, explain), each with a local open-model backend and an API backend read from `.env` keys (Anthropic, OpenAI, Voyage, Cohere, Isaacus). Local backends: sentence-transformers for Qwen3-Embedding (start with the 0.6B size if the machine has no GPU), Ollama or vLLM only if already installed. Then implement the 2-day bake-off exactly as designed in `11-specialist-models-similarity-stats.md` on ACORD and alea same-diff. Run every backend that works without a key now; leave the keyed ones ready to run with one command. Write results to `docs/setup/bakeoff-results.md`.

**5. Stats layer (sonnet).** A PyMC hierarchical model for dispute rate (with exposure time) and a separate severity model with a missing-amount layer, per `05-graph-model-and-stats.md`. Run it on a clearly labelled synthetic dataset and on FJC contract-case base rates once workstream 1 lands. Every output carries an interval and a "covariates adjusted for" list.

**6. API, web and add-in shell (sonnet).** FastAPI with endpoints: score a clause, list flags, review queue (show span, approve, reject, edit). One Vite/React app serving the review screen and the web fallback. Word add-in from the Office Yeoman React template, sideloaded for local testing only, calling the same API; reading the selected clause is enough. Spike writing a tracked change using the approach in `Lordlaafje/word-redlining-plugin` (read its code, don't copy without keeping its MIT notice) and record whether it works in `docs/setup/decisions.md`. Auth is stubbed; leave an Entra ID TODO.

Order: 0 first; then 1, 2, 3 in parallel; then 4, 5, 6 in parallel once 3's schema has landed (4 needs 2's data, 5 needs 1's).

## STOP checkpoints (ask Michael, then continue)

- Before any system-wide install.
- Before any single download over 5 GB.
- When a dataset's licence is ambiguous and the dataset matters (FJC, CourtListener bulk, CUAD): show the operative text and ask.
- When a step needs a key that isn't in `.env`: list all such keys once, together, with where to get each, and carry on with everything else.

## Done means

- `docker compose up` plus one command loads the downloaded data into Postgres, and a smoke test passes end to end: ingest one contract, extract clauses, embed them, match to a pattern, return a flag with an interval through the API, and show it in the web fallback.
- `data/MANIFEST.md` lists every source with licence excerpt, URL, access date, size and row count, plus the "Blocked on licence" list.
- `docs/setup/bakeoff-results.md` has results for every no-key backend and the exact command for the keyed ones.
- `docs/setup/runbook.md` explains how to run everything, and `.env.example` lists every key with where to get it.
- Tests pass. Nothing deployed, no accounts created, no money spent.
- Everything is committed on `demo-stack-setup`, and nothing is pushed.

## Report

End with at most 15 lines: what runs, what data landed (sources, sizes), bake-off headline, keys Michael needs to supply, licences still blocked, and what was not verified.
