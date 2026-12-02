# Prompt 05: implement the full-stack demo

Two parts. Paste Part A as the first message of a new session in this repo, on branch `demo-stack-setup`. Then paste Part B as `/goal`.

---

## Part A: session prompt

You are continuing the Quantify demo build. The skeleton, data and tests from 2026-12-02 are on branch `demo-stack-setup`. Your job now is to turn that skeleton into a working demo, and to do it the hard way where it matters: real models on real data, measured, not shortcuts.

**Read first, in this order:** `docs/setup/runbook.md` ("Start here" and "What works today"), `docs/setup/decisions.md`, `docs/evidence/2026-12-02-demo-stack/VERIFY.md` (what is not verified), `data/MANIFEST.md`, then `docs/research/15-models-stack-data-synthesis.md`, `10-specialist-models-reading.md` and `11-specialist-models-similarity-stats.md`. Doc 15 is the plan. Don't re-research what those docs already settle.

**Model policy: small specialist models first.** Each of the five jobs (segment, classify, extract, embed/link, explain) uses the smallest specialist model that does it well. A frontier LLM is a comparison baseline or a fallback only, never the default. Behind the interfaces already in `pipeline/models/`, wire in and bake off at least these:

- **Embed and rerank:** Qwen3-Embedding-0.6B (current winner), BGE-M3, `BAAI/bge-reranker-v2-m3`, Qwen3-Reranker; Kanon 2 Embedder and `kanon-2-reranker` (Isaacus) when `ISAACUS_API_KEY` is set.
- **Segment:** Kanon 2 Enricher (Isaacus, keyed) against the rules splitter in `pipeline/extract/parse.py`.
- **Classify clause type:** fine-tune RoBERTa-large or DeBERTa and Legal-BERT/Contracts-BERT on LEDGAR and CUAD labels locally (16 GB GPU). Compare with the Kanon universal classifier (keyed, zero-shot) and Lawma 8B.
- **Extract parties, dates, amounts and outcomes from decisions:** GLiNER2 and NuExtract for the entity part, plus a strict-JSON small decoder. Add deterministic checks: every number must appear verbatim in the source.
- **Explain:** Saul-7B-Instruct or a small Qwen instruct model, with template fallback.

Pull any local weights through `HF_HOME`, under the licence gate below. Record each model's licence in `docs/setup/decisions.md`. Legal-BERT's CC BY-SA and any Lawma, Saul or NuExtract terms get checked at the source before use.

**How to work:**

- Follow the runbook's "Start here" list in order. Step 1 is Postgres: if Docker still won't start after my reboot, tell me straight away. Don't work around it with a second database.
- Use test-driven development for new logic.
- Dispatch coding helpers as `lean-worker` (sonnet for code, haiku for data chores), one writer per file set, and review their diffs yourself.
- Record each judgement call in `docs/setup/decisions.md` and keep going.
- Commit often on `demo-stack-setup`. Push nothing.
- Before you report anything as done, run `verify-plus`: tests, assertion-backed screenshots of real runs, a diff audit and a not-verified list. Then have `michael-evidence-reviewer` check the packet.

**Hard limits (unchanged from prompt 04):**

- No accounts, sign-ups, trials, new API keys, spending or cloud resources. Use keys only if they're already in `.env`; a backend without its key skips with a message.
- Licence gate before every download, recorded in `data/MANIFEST.md`.
- EDGAR runs only once `EDGAR_USER_AGENT` is set, at 10 requests/second or less.
- Downloads are untrusted, so read them with `python -I`.
- No system-wide installs.
- Stop and ask me before: any single download over 5 GB, keeping total new downloads above 20 GB, and anything that touches Word, the registry or the Windows trust store (the add-in sideload). I'll run those myself.

---

## Part B: `/goal`

Done when the Quantify demo works end to end on this machine, on real data and specialist models, and `verify-plus` proves it with a packet that `michael-evidence-reviewer` passes. That means all of the following:

1. Postgres and pgvector are running. All migrations applied. `load_all` has loaded every downloaded source, including new loaders for CourtListener opinions, ICAT and Contractual Events, plus the EDGAR exhibit-10 sample if `EDGAR_USER_AGENT` is set. The previously skipped DB tests pass.
2. The pipeline runs as `jobs`-table jobs over real contracts:
   1. Parse and segment.
   2. Classify clause type.
   3. Embed.
   4. Group clauses into versioned `clause_pattern` rows.
   5. Link disputes to clauses with evidence spans.
   6. Extract outcomes and amounts with verbatim checks.
   7. Fit the PyMC frequency and severity models.
   8. Write versioned `estimate` rows, each with an interval and its covariates list.
3. Every model job uses a small specialist model by default. Each job's choice is backed by a bake-off on held-out data, with results in `docs/setup/bakeoff-results.md`. The specialists include Qwen3 embedder plus reranker, a fine-tuned encoder classifier, GLiNER2 or NuExtract, and the Kanon models when keyed. A frontier LLM appears only as a baseline or a recorded fallback.
4. `/score` uses the embedder and real `estimate` rows, not the keyword shortcut. The web app shows a real flag, with its interval, covariates, caveats and source counts. The review queue approves, rejects and edits real `attribution` rows in Postgres.
5. The Word add-in builds and has a sideload checklist ready for me. Only the sideload itself is left to me.
6. Every test passes with no new skips. The runbook, decisions, manifest and `.env.example` match reality. Everything is committed on `demo-stack-setup` and nothing is pushed.

Stop early only for a STOP checkpoint in the session prompt, or if Docker won't run.
