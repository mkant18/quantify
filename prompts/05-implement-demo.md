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
- **Typed decisions (yes/no, choice, score on a clause or decision):** these models return a calibrated typed answer instead of free text. Use them for clause presence, clause type, "does this decision turn on this clause", and severity bands.
  - **Laya** (https://laya-ai.com, open weights, said to be Apache 2.0, HF `convaiinnovations/laya`, ModernBERT-large 421M) runs locally. Confirm the licence on the Hugging Face card.
  - **Jev** (TypeSafe, https://typesafe.ai/blog/introducing-system-one-models-and-jev) is API-only and runs when `TYPESAFE_API_KEY` is set. Use the `typesafe-ai` skill.
  - Laya serves the same `POST /v1/systemone` format as Jev, so write one client for both.
- **ScaleDown CDMs** (https://scaledown.ai, API-only, runs when `SCALEDOWN_API_KEY` is set) cover Extract (contract parties, dates, obligations; self-reported 0.612 F1 on CUAD), Classify and Compress. Bake them off against the local extractors and classifiers. The docs and llms.txt give different base URLs, so check which is right.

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

## Part B: `/goal` (self-contained, under 3,500 characters)

Build the Quantify demo end to end on branch demo-stack-setup. Plan: docs/research/15. Start from docs/setup/runbook.md "Start here".

Done when ALL hold, proven by a verify-plus packet that michael-evidence-reviewer passes:
1. Postgres+pgvector up, migrations applied. load_all loads every downloaded source, with new loaders for CourtListener opinions, ICAT and Contractual Events, plus EDGAR ex-10 if EDGAR_USER_AGENT is set. DB tests pass.
2. jobs-table pipeline on real contracts: segment, classify, embed, group into versioned clause_pattern rows, link disputes to clauses with evidence spans, extract outcomes and amounts (each number verbatim in source), fit PyMC frequency and severity, write versioned estimate rows with interval and covariates.
3. Each job defaults to a small specialist model chosen by a held-out bake-off logged in docs/setup/bakeoff-results.md. Frontier LLMs are a baseline or recorded fallback only. Candidates:
   - embed/rerank: Qwen3-Embedding-0.6B, BGE-M3, bge-reranker-v2-m3, Qwen3-Reranker
   - segment: Kanon 2 Enricher vs the rules splitter
   - classify: fine-tuned RoBERTa-large or DeBERTa, Legal-BERT, Lawma 8B, Kanon universal classifier
   - extract: GLiNER2, NuExtract, ScaleDown Extract, small JSON decoder
   - explain: Saul-7B-Instruct or small Qwen, template fallback
   - typed decisions (clause presence/type, dispute-clause link, severity band): Laya (local) and Jev (one /v1/systemone client)
   - ScaleDown Extract/Classify/Compress vs the local models
   Keyed models run only if their key is already in .env (ISAACUS, TYPESAFE, SCALEDOWN); otherwise skip with a message.
4. /score uses the embedder and real estimate rows. The web app shows a real flag with interval, covariates, caveats and source counts. The review queue approves, rejects and edits real attribution rows.
5. Word add-in builds, with a sideload checklist for Michael.
6. All tests pass, no new skips. Runbook, decisions, MANIFEST and .env.example match reality. Committed, nothing pushed.

How to work: TDD; lean-worker helpers (sonnet for code, haiku for data), one writer per file set; review their diffs. Log judgement calls in docs/setup/decisions.md, including each model's licence checked at source.

Limits:
- No accounts, sign-ups, new keys, spending or cloud. Use only keys already in .env.
- Licence gate before every download, recorded in data/MANIFEST.md.
- Read downloads with python -I. EDGAR at 10 requests/second or less.
- No system-wide installs.

STOP and ask before: any single download over 5 GB; new downloads above 20 GB in total; anything touching Word, the registry or the Windows trust store. Also stop if Docker won't start. Don't substitute another database.
