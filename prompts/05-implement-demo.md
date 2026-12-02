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
  - **Jev** (TypeSafe, https://typesafe.ai/blog/introducing-system-one-models-and-jev) is API-only and runs when `TYPESAFE_API_KEY` is set (Michael's key is in Doppler at grok_bot/dev `JEV_KEY`). Use the `typesafe-ai` skill.
  - Laya serves the same `POST /v1/systemone` format as Jev, so write one client for both.
- **ScaleDown CDMs** go through OpenRouter (`OPENROUTER_API_KEY`). `scaledown/extract` and `scaledown/summarize` use chat completions. `scaledown/classify-1` uses `POST /api/alpha/decisions` with noul, choice or score questions. Extract targets contract parties, dates and obligations (self-reported 0.612 F1 on CUAD). Bake them off against the local extractors and classifiers.

Pull any local weights through `HF_HOME`, under the licence gate below. Record each model's licence in `docs/setup/decisions.md`. Legal-BERT's CC BY-SA and any Lawma, Saul or NuExtract terms get checked at the source before use.

**How to work:**

- Follow the runbook's "Start here" list in order. Step 1 is Postgres: if Docker still won't start after my reboot, tell me straight away. Don't work around it with a second database.
- Use test-driven development for new logic.
- Dispatch coding helpers as `lean-worker` (sonnet for code, haiku for data chores), one writer per file set, and review their diffs yourself.
- Record each judgement call in `docs/setup/decisions.md` and keep going.
- Commit often on `demo-stack-setup`. Push nothing.
- Before you report anything as done, run `verify-plus`: tests, assertion-backed screenshots of real runs, a diff audit and a not-verified list. Then have `michael-evidence-reviewer` check the packet.

**Hard limits (unchanged from prompt 04):**

- No accounts, sign-ups, trials, new API keys or cloud resources. The one exception is the `quantify` Doppler project (see the goal). The only spending allowed is metered API calls on keys in Doppler or `.env`. A backend without its key skips with a message.
- Licence gate before every download, recorded in `data/MANIFEST.md`.
- EDGAR runs only once `EDGAR_USER_AGENT` is set, at 10 requests/second or less.
- Downloads are untrusted, so read them with `python -I`.
- No system-wide installs.
- Stop and ask me before: any single download over 5 GB, keeping total new downloads above 20 GB, and anything that touches Word, the registry or the Windows trust store (the add-in sideload). I'll run those myself.

---

## Part B: `/goal` (self-contained, under 3,500 characters)

Build the Quantify demo end to end on branch demo-stack-setup (plan: docs/research/15; start at the runbook's "Start here"). Secrets: create Doppler project quantify (config dev). Copy values unprinted (doppler secrets get ... --plain | doppler secrets set ...): grok_bot/dev JEV_KEY becomes TYPESAFE_API_KEY, and carrier-ops/dev OPENROUTER_API_KEY. Run keyed code under doppler run -p quantify -c dev. .env holds non-secrets only.

Done only when a verify-plus packet proves ALL of the following and michael-evidence-reviewer passes it:

1. Postgres and pgvector are running, with migrations applied. load_all loads every downloaded source, with new loaders for CourtListener opinions, ICAT and Contractual Events, plus EDGAR ex-10 if EDGAR_USER_AGENT is set. DB tests pass.
2. A jobs-table pipeline runs over real contracts and decisions:
   1. Parse.
   2. Segment.
   3. Classify clause type.
   4. Embed.
   5. Group into versioned clause_pattern rows.
   6. Link disputes to clauses with evidence spans.
   7. Extract outcomes and amounts, each number verbatim in its source.
   8. Fit PyMC frequency and severity.
   9. Write versioned estimate rows with interval and covariates.
3. Specialist models first. Every job defaults to the smallest task-specific model that wins a held-out bake-off. Results go in docs/setup/bakeoff-results.md. A frontier LLM is only a baseline or a logged fallback. Candidates:
   - Encoders: fine-tuned RoBERTa-large, DeBERTa or Legal-BERT on LEDGAR and CUAD; GLiNER2.
   - Retrieval: Qwen3-Embedding-0.6B, BGE-M3, bge-reranker-v2-m3, Qwen3-Reranker; Kanon 2 embedder and reranker if ISAACUS_API_KEY is set.
   - Typed decisions (clause presence and type, dispute-to-clause link, severity band): Laya runs locally (HF convaiinnovations/laya, confirm the Apache 2.0 licence). Jev via TYPESAFE_API_KEY. Both use one /v1/systemone client.
   - ScaleDown via OPENROUTER_API_KEY: scaledown/extract and scaledown/summarize (chat completions) and scaledown/classify-1 (/api/alpha/decisions).
   - Small LMs: Lawma 8B, Saul-7B, NuExtract, small Qwen (quantize to fit 16 GB).
   - Kanon 2 Enricher for segmentation, against the rules splitter.
   - Scanned PDFs: Docling OCR.
   Keyed models run only if their key exists. Otherwise skip with a message.
4. /score uses the winning embedder and real estimate rows. The web app shows a real flag with interval, covariates, caveats and source counts. The review queue approves, rejects and edits real attribution rows.
5. The Word add-in builds, with a sideload checklist for Michael.
6. All tests pass with no new skips. runbook, decisions, data/MANIFEST.md and .env.example match reality. Everything is committed, with nothing pushed.

Method:
- Do TDD.
- Use lean-worker helpers (sonnet for code, haiku for data), one writer per file set. Review their diffs.
- Log judgement calls and each model's licence, checked at source, in docs/setup/decisions.md. Then keep going.

Limits:
- No accounts, sign-ups or cloud resources. The only new key allowed is the quantify Doppler project. Spending is limited to metered API calls.
- Licence gate before every download, recorded in MANIFEST.
- Read downloaded data with python -I.
- EDGAR at 10 requests/second or less.
- No system-wide installs.

STOP and ask before:
- any single download over 5 GB
- new downloads totalling over 20 GB
- anything touching Word, the registry or the Windows trust store

Also stop if Docker won't start, and don't swap in another database.
