# Implementation Plan: Unified, Verified Contract-to-Dispute Graph Rebuild

## Goal Description

Unify Quantify's two incompatible graphs — the live hosted Supabase demo subset (real Qwen3-Embedding-0.6B vectors; 1,140 sources, 515 contracts, 153 centroids, 18 attributions) and the PR #30 (`3b1cf01`) local Docker expansion (1,766 sources, 1,932 contracts, 92,964 clauses, 2,619 disputes, 271 `hashed-ngram-1024` synthetic patterns, 2,365 `court_finding` attributions) — into **one idempotent, single-vector-space, provenance-verified, honest-denominator US corporate & commercial contract graph**.

### Primary Axis, Invariants, and Single Gate Command

- **Primary Axis:** **Reliability** — truthful byte-exact provenance, one real embedding vector space (hosted `alibaba/qwen3-embedding-0.6b`), honest denominators free of ascertainment bias, zero silent drops, strict Decision 6 licence hygiene, and idempotent rebuilds.
- **Invariants (I1–I9):**
  - **I1 (Manifest & Spec Completeness — hardened):** Every module in `pipeline/ingest/sources/*.py` declares a valid `SourceManifestSpec` (`missing_spec == []`), every DB `source.kind` is documented in `data/MANIFEST.md`, and zero banned shortcut comments exist.
  - **I2 (Byte-Exact Provenance + Clean Pairing):** 100% of non-`none` attributions have non-empty `evidence_text` matching `substring(dispute.decision_text FROM evidence_start + 1 FOR evidence_end - evidence_start)`, valid `clause_instance_id`, and pass quote-pairing hygiene (no mispaired narrative spans).
  - **I3 (Evidence Grade Consistency):** 100% of attributions carry a valid `evidence_grade` (`court_finding`, `pleaded_by_party`, `model_inferred`) consistent with `judge_type`.
  - **I4 (Causal Quarantine):** Zero `analogous_litigation_evidence` rows leak into `dispute_contract` without `contract_litigation_evidence`.
  - **I5 (Denominator Conservation & Origin Honesty — hardened):** Bidirectional `is_corpus = (contract_origin = 'clause_corpus')` enforced by DB `CHECK`; `pattern_denominator` separates `full_contract` (at-risk denominator) from `opinion_excerpt` (case-control numerator) and `history_known = 'unknown'`; dedup operates at contract identity level, never collapsing distinct contracts by clause `text_hash`.
  - **I6 (Zero Dangling Edges):** Zero orphaned `clause_instance`, `clause_pattern_member`, `dispute_contract`, `attribution`, or `outcome` rows.
  - **I7 (Zero Benchmark Leakage):** Exact SHA-256 + 5-gram Jaccard audit against `benchmarks/contracts/inputs/tune-*.jsonl` with `holdout_opened: false` (holdout is never opened).
  - **I8 (Single Vector Space — NEW):** Zero `hashed-ngram-1024` vectors or centroids in the merged DB; 100% of non-null `clause_instance.embedding` and `clause_pattern.centroid` rows record `embed_model = 'alibaba/qwen3-embedding-0.6b'` (Decision 51).
  - **I9 (Complete Record Accounting & Idempotency — NEW):** Every raw record per source is accounted for in `ingest_audit` (`raw_count == loaded_count + rejected_count`, every rejection carrying a structured `reason_code`), and a second consecutive rebuild run changes 0 rows and makes 0 paid API calls.
- **One Gate Command:**
  ```bash
  uv run python -m pipeline.verify.graph_gate --require-postgres --report docs/evidence/2026-12-11-unified-graph/gate_report.json
  ```
  Runs in order and fails closed on any non-zero exit:
  1. Unit tier: `uv run pytest -m "not postgres and not accounting and not legacy_local and not live"` (0 failures, **0 skips**).
  2. `uv run python -m pipeline.verify.graph_invariants --require-postgres` (all invariants **I1–I9** pass).
  3. `uv run python -m pipeline.link.self_test --require-backend postgres` (`synthetic_fallback: false`, accuracy **≥ 11/12**).
  4. `uv run python -m pipeline.link.analogy_probe` (`null_similarity: 0`, matches **≥ 19/20**).
  5. Prints the before-and-after table of nodes, edges, graded links, denominators, and raw-vs-loaded-vs-rejected counts per source.

---

## Adversarially Verified Audit Summary

Nine parallel **Claude Sonnet 5.5** read-only audit subagents inspected all 17 `data/raw/` datasets, loaders, extractors, and denominator logic. Three independent **Claude Sonnet 5.5** adversarial refuter subagents verified every high-stakes claim directly against raw files and code:

| Finding | Adversarial Verdict | Exact Measured Impact |
|---|---|---|
| **ContractNLI NC rows leaked on disk** (`legalbench_rag_clean.jsonl` & `tune_only_corpus.jsonl`) | **CONFIRMED** | 977 rows tagged `CC-BY-NC-SA-4.0` + 95 `.txt` files in `data/raw/legalbench_rag/corpus/en/contractnli/` (Decision 6 breach; upstream site says CC BY 4.0, HF mirror & repo tag NC-SA). |
| **UK TNA Open Justice Licence v2.0 excludes computational analysis** | **CONFIRMED** | OJL v2.0 explicitly excludes *all* computational analysis without a separate licence (`caselawlicence@nationalarchives.gov.uk`). `uk_tna.py` wrongly sets `commercial_status="pass"`. 116 rows on disk. |
| **Swiss `CH_BGer` provenance & date bug** | **CONFIRMED** | 250 `CH_BGer` rows came from `rcds/swiss_rulings` (conflicting CC-BY-SA-4.0 / CC-BY-4.0 metadata), not `entscheidsuche.ch`; 249/250 epoch-ms dates fail `pd.to_datetime` and 1 (`998611200000`) silently parses to year `9986-11-20`. The 7 BGE rows have list-stringified dockets `"['BGE 151 III 544']"` and placeholder date `2025-01-01`. |
| **832 of 2,365 extracted `court_finding` clauses are mispaired straight quotes** | **CONFIRMED** | Typewriter `"…''` quotes in ASBCA (587) & CourtListener (234) capture narrative *between* quotes; 44/44 spot-checked were narrative, not clauses. Must fix **before** widening extraction. |
| **Only 979 of 2,619 disputes have attributions (1,640 have 0)** | **CONFIRMED** | 2,365 attributions come from 979 distinct disputes. Quote gate (`if not extracted: continue`) also drops **1,344** extractable outcomes; `settled` false-positives on "well-settled" in ≥198 docs; `AMOUNT_RE` hardcodes USD (missing £ in 90 UK docs and Fr./CHF in 112 Swiss docs). |
| **`CL:unknown` = 1,200 disputes** | **CONFIRMED** | Both `contract_clusters.parquet` and `contract_dockets.parquet` are absent and no dockets pull exists. **880 of 1,200** already carry US circuit hints in `download_url` (`ca10`: 261, `cafc`: 133, etc.) recoverable at 0 bytes download. |
| **Denominator ascertainment bias & vacuous I5** | **CONFIRMED** | `opinion_excerpt` (979 rows, 100% disputed) mixes into `total_observed_contracts` (e.g., Payment Terms = 318/318 = 100% disputed); `history_known` ignored; `text_hash` dedup erases 285 distinct contracts nondeterministically; nothing ever sets `contract_origin='clause_corpus'`. |
| **All 948 real contracts have 0 dispute links** | **PARTLY CONFIRMED** | `docs/research/litigation-2026-12-03/` has 14 verified links across 12 CUAD contracts (8 court, 2 bankruptcy, 2 settlement, 2 termination, 1 arbitration) ready to import, but `contract-identities.json` hardcodes serial IDs `5..514` (needs remap by `external_id`). |
| **Pattern & clause drops** | **CONFIRMED** | `--max-types 15` wastes 6 slots on one-sided/metadata types and drops **277** attributed disputes (876 opinion clauses) from `provenance_bridge`. MAUD slices `[:120_000]` / `[:80]`, dropping **65.9%** of text (5,392/8,046 segments). EDGAR EX-10 has 222 `EX-101.*` XBRL rows out of 560, 4 orphan `.htm` files, 0 CIK overlap with `edgar_litigation`, and all 16,694 clauses have `clause_type=NULL`. |
| **FJC IDB silent drops & key collisions** | **CONFIRMED** | Missing `escapechar="\\"` drops 2,683 contract rows and mangles 66 (`D:nan`/`D:`). `(forum, docket)` collapses 39,538 re-opened cases. FJC was not loaded into the Dec 11 DB. |
| **WSL `QUANTIFY_DATA_DIR` trap** | **CONFIRMED** | `.env` sets `QUANTIFY_DATA_DIR=M:/Coding_Projects/quantify/data`, which on WSL resolves to a repo-relative `M:` folder holding only `acord` and `alea`. |

---

## Pre-Flight Hosted Embedding Cost Sizing (Decision 51)

Measured offline on `normalise()`d texts from `data/raw/` using a local Qwen3.5-2B tokenizer proxy (+1 EOS/clause) and `chars/4` bracket, priced at Vercel AI Gateway list price **`$0.01 / 1M tokens`** (`alibaba/qwen3-embedding-0.6b`, `pipeline/spend.py:22`):

| Scope | Clauses | Chars | Proxy Tokens (+EOS) | `chars/4` Tokens | Est. Cost (USD) | Batches (64) |
|---|---|---|---|---|---|---|
| **(a) Non-corpus typed** (CUAD + `opinion_clauses`) | 16,188 | 4,487,837 | 984,545 | 1,121,959 | **$0.010 – $0.011** | 253 |
| **(b) All non-corpus** ((a) + EDGAR EX-10 + MAUD uncapped) | 40,928 | 65,335,779 | 14,673,296 | 16,333,944 | **$0.147 – $0.163** | 640 |
| **(b+) Approved: (b) + typed ALEA exemplars** | ~65K–85K | ~85M | ~18M–20M | ~21M–22M | **$0.19 – $0.22** | ~1,100–1,350 |
| **(c) All clauses incl. all corpora** ((b) + ALEA + ACORD + ICAT) | 98,356 | 100,129,213 | 21,643,960 | 25,032,302 | **$0.216 – $0.250** | 1,537 |

> **Oversized clause guard required:** EDGAR EX-10 contains a single 1.2M-token clause and MAUD contains an 88K-token clause (both exceed Qwen3-Embedding's 32K context window). The bulk gateway embedder must cap/chunk inputs at ≤8,192 tokens before calling `EMBED_API_URL`, and cache vectors by `(embed_model, text_hash)` so retries/re-runs cost **$0.00**.

---

## Locked-In Scope & Pilot Focus (User-Approved)

This rebuild targets a **production-quality US corporate & commercial contract pilot** (quality over speed):

- **Jurisdiction scope:** **United States corporate & commercial law only** in the default pilot graph.
  - **UK TNA (116 judgments):** **Excluded** (non-US + OJL v2.0 excludes computational analysis). Mark `uk_tna.py` `commercial_status = "escalate"`.
  - **Swiss (`swiss_entscheidsuche` + `rcds/swiss_rulings`):** **Isolated to a separate optional jurisdiction track** (`--jurisdiction CH`), preserved on disk with clean provenance/date fixes documented for a future Swiss iteration, and excluded from the default US pilot graph.
- **Approved data pulls:**
  - **CourtListener dockets (4.8 GB) + clusters (2.3 GB):** Approved to resolve all 1,200 forums and `filed_date`s cleanly (eliminating `CL:unknown`).
  - **SEC EDGAR (`EDGAR_USER_AGENT` in `.env` only, never committed):** Approved to re-crawl `edgar_litigation` targeting the 205 EX-10 CIKs (closing the 0-overlap gap) and expand clean EX-10.x quarters (filtering out `EX-101.*` XBRL).
  - **CBCA (200 → 300 PDFs) & `contractual_events` (0.9 MB, CC BY 4.0):** Approved.
  - **`harvard-lil/cold-cases` (CC0-1.0, capped 2–3 shards):** Approved with a **broad US civil/commercial contract filter** across **all US federal courts (District, Circuit, Federal Circuit, Court of Federal Claims) and all US state courts** — matching broad contract/commercial terms (breach of contract, agreement, clause, indemnification, limitation of liability, warranty, termination, liquidated damages, merger, lease, license, purchase agreement, subcontract, non-compete, exclusivity) and excluding only clear non-contract domains (criminal, habeas, family/divorce, immigration, social security) so we build a large, high-signal US commercial corpus.
- **Embedding scope (locked in):** **Scope (b+)** — embed all US non-corpus clauses (CUAD + `opinion_clauses` + typed EDGAR EX-10 + uncapped MAUD) **plus** all typed ALEA SEC-filing exemplars (mapped to canonical Title Case, **~$0.19–$0.22** total at `$0.01/1M` tokens), skipping ALEA's 29K untyped `same-diff` rows, for maximum pilot centroid quality while keeping corpus rows strictly out of real-contract denominators.
- **ContractNLI (Decision 6 compliance):** Move the 977 ContractNLI rows + 95 NDA files out of `data/raw/legalbench_rag/` and `tune_only_corpus.jsonl` into `data/quarantine/contractnli/` (preserved on disk, not deleted) so the commercial pilot and `MANIFEST.md` strictly honor Decision 6 with zero loss to corporate contract links.
- **Data preservation & thoroughness:**
  - **Old-graph 18 human-reviewed attributions:** Read-only export from live Supabase before rebuild, merged and deduped by content hash into the unified graph.
  - **FJC IDB re-openings:** Include `date_filed` in the FJC docket key (`f"{office}-{docket_number}@{date_filed}"`) so all **1,258,794** distinct federal civil contract filings (preserving 26,760 distinct dispositions and 3,130 positive awards) are retained locally and summarized into `corpus_stats` for Supabase.
- **Hosted Supabase write (Phase 6):** Strictly gated behind a **second explicit "go"** after reviewing the local `graph_gate` report.

---

## Proposed Changes

### Phase 0 — Branch Hygiene, Plan Commit & Environment Guard (Zero Spend)
- Branch `feat/unified-graph-rebuild` from `main` (never commit to `main`; never commit `data/raw/`, `.env`, or `t3.json`).
- Commit this plan to `docs/plans/2026-12-11-unified-graph-rebuild.md` before any build work.
- **Modify `pipeline/config.py`:** Detect Windows drive-letter `QUANTIFY_DATA_DIR` (e.g. `M:/...`) on POSIX/WSL when `REPO_ROOT / "data"` exists, and log/raise a clear error instead of silently reading an empty `M:` folder.

### Phase 1 — Licence Hygiene, Missing Source Specs & Manifest Repair (Zero Spend)
- **Modify `pipeline/ingest/sources/legalbench_rag.py` & `pipeline/verify/package_tune_only.py`:**
  - Fix `_row_allowed()` to inspect `relevant_passages` and strictly exclude `contractnli`/`privacy_qa` by default; filter out non-commercial rows in `_collect_legalbench_rag()`.
  - Move the 977 ContractNLI rows + 95 files into `data/quarantine/contractnli/` and rebuild clean `legalbench_rag_clean.jsonl` & `tune_only_corpus.jsonl`.
- **Modify `pipeline/ingest/sources/uk_tna.py` & `pipeline/ingest/sources/swiss_entscheidsuche.py`:**
  - Update `uk_tna.py` `MANIFEST_SPEC.commercial_status = "escalate"` (OJL v2.0 exclusion) and exclude from default US rebuild.
  - Separate/relabel the 250 `rcds/swiss_rulings` rows vs the 7 `entscheidsuche.ch` BGE rows and gate behind `--jurisdiction CH`.
- **Modify 11 source modules in `pipeline/ingest/sources/` + `pipeline/ingest/base.py`:**
  - Add frozen `MANIFEST_SPEC: SourceManifestSpec` to all 11 missing modules: `acord.py`, `alea.py`, `asbca.py`, `cbca.py`, `contractual_events.py`, `courtlistener.py`, `cuad.py`, `edgar_ex10.py`, `fjc_idb.py`, `icat.py`, `mleb.py` (plus new `cold_cases.py`).
  - Update `validate_manifest_contract()` in `pipeline/ingest/base.py` so `"ok": not missing_in_manifest and not missing_spec and not banned`.
- **Modify `data/MANIFEST.md`:** Reconcile stale Pending/Blocked/Downloaded tables for EDGAR EX-10, LegalBench-RAG, CBCA, CourtListener, CAP, `contractual_events`, Swiss, UK TNA, and `cold_cases`.

### Phase 2 — Forward-Only Database Migrations (Never Edit Applied Migrations)
Leave both `0012_defect_feedback.sql` and `0012_graph_invariants.sql` untouched so existing DBs never drift.
- **New `pipeline/db/migrations/0013_unified_graph_invariants.sql`:**
  - Idempotently recreate `attribution_idempotent_idx` including `role`.
  - Add `embed_model text` to `clause_instance` and `clause_pattern` (indexed for I8 verification).
  - Backfill `UPDATE contract SET contract_origin = 'clause_corpus' WHERE is_corpus = true;` and add `CHECK (is_corpus = (contract_origin = 'clause_corpus'))`.
  - Add `ingest_audit` table (`id`, `run_id`, `source_kind`, `raw_count`, `loaded_count`, `rejected_count`, `rejection_reasons jsonb`, `recorded_at`) for I9 record accounting.
  - Extend `pattern_denominator` with `n_full_contract int`, `n_opinion_excerpt int`, `n_history_unknown int`, `years_imputed boolean`, `rate_eligible boolean`.
  - Add `docket_aliases text[] DEFAULT '{}'` on `dispute`.
  - Add `embed_cache` table keyed by `(embed_model, text_hash)` for zero-re-spend resume.
- **New migration lint in `pipeline/tests/test_manifest_contract.py`:** Assert every migration file `> 0012` has a unique 4-digit prefix.

### Phase 3 — Approved Data Pulls, Loader Fixes, Record Accounting & Extraction Precision-First
- **Approved data pulls (all US commercial, Decision 6 clean):**
  - Pull CourtListener `contract_dockets.parquet` (4.8 GB) + `contract_clusters.parquet` (2.3 GB).
  - Set `EDGAR_USER_AGENT` in `.env` (never committed), re-crawl `edgar_litigation` targeting the 205 EX-10 CIKs, and pull additional clean EX-10.x quarters (filtering out `EX-101.*` XBRL).
  - Re-pull CBCA to 300 PDFs and `contractual_events` (0.9 MB, CC BY 4.0).
  - Implement `pipeline/ingest/sources/cold_cases.py` + loader for `harvard-lil/cold-cases` (CC0-1.0, 2–3 shards, broad US civil/commercial contract filter across all US federal + state courts).
- **Record accounting (`pipeline/ingest/loaders/common.py` & `load_all.py`):**
  - Every loader returns `LoadResult(source_kind, raw_count, loaded_count, rejected_reasons: dict[str, int])` and writes to `ingest_audit`. Default US build runs US sources only (UK excluded, Swiss behind `--jurisdiction CH`).
- **Loader fixes:**
  - `courtlistener.py`: Join `contract_dockets.parquet` + `contract_clusters.parquet` (with `download_url` circuit-host fallback) to eliminate `CL:unknown` and populate `filed_date`.
  - `fjc_idb.py`: Add `escapechar="\\"` (+2,683 rows, fixes 66 `D:nan`/`D:` rows) and include `date_filed` in the FJC docket key (`f"{office}-{docket_number}@{date_filed}"`) to preserve all 1,258,794 distinct federal contract filings.
  - `boards.py`: Recover 3 usable no-docket ASBCA records from `file_name`; log 2 empty-text rejections; store secondary dockets in `docket_aliases`.
  - `expansion.py`: Remove MAUD `[:120_000]` / `[:80]` truncation (+5,392 segments); set `history_known = 'unknown'`; fix Swiss epoch-ms dates (`unit="ms"`) & BGE list-stringified dockets in the optional `--jurisdiction CH` track.
  - `cuad.py`, `edgar_ex10.py`, `corpora.py`, `icat.py`: Deduplicate exact-duplicate CUAD contract; populate `contract.governing_law` from CUAD Governing Law spans (437 contracts); log 222 EX-101 XBRL rejections & recover 4 orphan `.htm` files; apply deterministic rule-based `clause_type` tagging on EDGAR EX-10 & MAUD; set `contract_origin = 'clause_corpus'` on ALEA/ACORD/ICAT; fix ALEA group-dedup + clean trailing-section regex (stripping `<|eot|>`/`<|assistant|>`) and map ALEA `snake_case` labels to canonical Title Case (skipping untyped `same-diff` in Scope b+).
  - `litigation_research.py`: Add `--remap-by-external-id` so `docs/research/litigation-2026-12-03/` (14 verified links across 12 CUAD contracts) imports cleanly onto any rebuilt DB.
- **Extraction (`pipeline/extract/opinion_clauses.py`) — Precision FIRST, then Recall:**
  1. **Precision first:** Replace naive `"..."` regex with parity-aware quote extraction (handling `"…''` typewriter quotes, rejecting spans starting with `^[\s,.;:)\]]` or containing `(R4, tab`), eliminating the **~832 mispaired narrative attributions**.
  2. **Outcomes & currencies:** Decouple `extract_outcome()` from the quote gate (+1,344 outcomes); anchor `OUTCOME_RULES` to dispositive sections (fixing ≥198 "well-settled" false positives); split ASBCA sustained vs denied; extend `AMOUNT_RE` cleanly with accurate `currency`.
  3. **Targeted recall:** Add indented-blockquote extraction (+63 disputes), FAR/DFARS clause-type rules, and raise `max_per_dispute` from 4 → 8.

### Phase 4 — Honest Denominators, Pattern Selection & Bulk 0.6B Embedder (Zero Spend)
- **Modify `pipeline/stats/denominators.py` & `pipeline/stats/estimates.py`:**
  - Separate `full_contract` (`contract_origin = 'full_contract' AND is_corpus = false`) from `opinion_excerpt` and `history_known = 'unknown'`; set `rate_eligible = false` when not an at-risk census.
  - Dedup by **contract identity / whole-contract hash**, never by clause `text_hash`; add `ORDER BY c.id`.
  - Restrict disputed set to verified `dispute_contract` + `attribution` with `status IN ('approved', 'edited') AND evidence_grade <> 'model_inferred'`.
  - Track `years_imputed` instead of silently substituting `1.0` or `0.0`.
  - Tag `seed_synthetic_estimates()` rows with `detail.is_synthetic = true`, null placeholder counts, and enforce Overview §7.
- **New `pipeline/models/embed_gateway.py`:**
  - Bulk, batched (64), spend-metered (`spend.http_attempt` + `SPEND_CAP_USD`), resumable (`(embed_model, text_hash)` cache) client for hosted `alibaba/qwen3-embedding-0.6b` via `EMBED_API_URL`.
  - Token-length guard (≤8,192 tokens) + `--dry-run-cost` pre-flight estimator.
- **Modify `pipeline/link/patterns.py` & `pipeline/link/build_patterns_offline.py`:**
  - Record `embed_model` on every `clause_instance` and `clause_pattern`; ban `HashedNgramEmbedder` in production rebuilds.
  - Replace `--max-types 15` with two-sidedness-ranked selection covering all 16+ dispute-relevant US corporate clause types.
- **Modify `pipeline/verify/graph_invariants.py`, new `pipeline/verify/graph_gate.py`, new `pipeline/rebuild_graph.py`:**
  - Harden I1 & I5, add I8 & I9, implement single gate command + idempotent end-to-end rebuild orchestrator (including read-only export & content-hash merge of the 18 old-graph human-reviewed attributions from Supabase).

### Phase 5 — Paid Hosted 0.6B Rebuild & Verification (Local Postgres)
1. Start local Postgres/pgvector, apply `0001..0013`.
2. Export 18 human-reviewed attributions read-only from live Supabase.
3. Run `--dry-run-cost` (confirm exact uncached token count and USD cost under `SPEND_CAP_USD=1.00`).
4. Execute `rebuild_graph.py` with hosted `alibaba/qwen3-embedding-0.6b` (Scope b+, cached).
5. Execute `rebuild_graph.py` a **second time** to prove 0 row diffs and 0 paid API calls.
6. Run `uv run python -m pipeline.verify.graph_gate --require-postgres --report docs/evidence/2026-12-11-unified-graph/gate_report.json` and commit evidence.

### Phase 6 — Hosted Supabase Export (**REQUIRES SECOND EXPLICIT USER "GO"**)
- **Modify `pipeline/db/export_supabase.py`:** Export `0001..0013` schema + merged 0.6B graph (excluding bulk FJC rows to fit safely under Supabase's 500 MB free tier, with full counts in `corpus_stats`). Run dry-run size check and **STOP** for Michael's explicit "go" after reviewing the local `graph_gate` report.

---

## Verification Plan

- **Unit tier (0 failures, 0 skips):**
  ```bash
  uv run pytest -m "not postgres and not accounting and not legacy_local and not live"
  ```
- **Unified Postgres gate:**
  ```bash
  uv run python -m pipeline.verify.graph_gate --require-postgres --report docs/evidence/2026-12-11-unified-graph/gate_report.json
  ```
  Must pass: I1–I9 all `true`, `self_test --require-backend postgres` (`synthetic_fallback: false`, accuracy ≥ 11/12), `analogy_probe` (`null_similarity: 0`, matches ≥ 19/20), idempotent rerun (0 diffs, 0 paid calls), and before-and-after table per source.
