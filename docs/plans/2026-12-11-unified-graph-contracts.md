# Unified graph rebuild — shared interface contracts (wave 1)

Companion to `docs/plans/2026-12-11-unified-graph-rebuild.md`. Every parallel worker builds against these names so nobody has to edit another worker's file. If a contract here is wrong for the code you find, **do not silently diverge**: implement the closest faithful version and report the delta.

## C0. Environment
- Real raw data lives at `/home/micha/dev/quantify/data/raw/` (877 MB). `.env` sets `QUANTIFY_DATA_DIR=M:/...`, which on WSL is a broken repo-relative folder. Until the config guard lands, **prefix any command that reads data with `QUANTIFY_DATA_DIR=/home/micha/dev/quantify/data`**.
- After the guard lands (`pipeline/config.py`): on POSIX, a Windows drive-letter `QUANTIFY_DATA_DIR` (`^[A-Za-z]:[\\/]`) logs a loud warning and falls back to `REPO_ROOT/data` **only if** `REPO_ROOT/data/raw` exists; otherwise it raises `RuntimeError` naming the variable. Exposed as `config.resolve_data_dir(value: str | None, *, repo_root: Path, is_posix: bool) -> Path` (pure, unit-testable).
- Never print or log credentials. Never open `benchmarks/contracts/` holdout files. Never edit migrations 0001–0012. No paid API calls in phases 0–4.

## C1. Migration `pipeline/db/migrations/0013_unified_graph_invariants.sql` (forward-only, idempotent: re-running it is a no-op)
- `attribution_idempotent_idx`: drop and recreate UNIQUE on `(dispute_id, clause_instance_id, role, created_by, COALESCE(evidence_start,-1), COALESCE(evidence_end,-1))`.
- `clause_instance.embed_model text`, `clause_pattern.embed_model text` (+ btree index on each).
- Backfill `UPDATE contract SET contract_origin='clause_corpus' WHERE is_corpus`, then also `UPDATE contract SET is_corpus=true WHERE contract_origin='clause_corpus'`, then constraint `contract_corpus_origin_check CHECK (is_corpus = (contract_origin = 'clause_corpus'))`.
- `ingest_audit(id bigserial PK, run_id text NOT NULL, source_kind text NOT NULL, raw_count int NOT NULL >=0, loaded_count int NOT NULL >=0, rejected_count int NOT NULL >=0, rejection_reasons jsonb NOT NULL DEFAULT '{}', recorded_at timestamptz NOT NULL DEFAULT now(), CHECK (raw_count = loaded_count + rejected_count), UNIQUE (run_id, source_kind))`.
- `pattern_denominator` add: `n_full_contract int NOT NULL DEFAULT 0`, `n_opinion_excerpt int NOT NULL DEFAULT 0`, `n_history_unknown int NOT NULL DEFAULT 0`, `years_imputed boolean NOT NULL DEFAULT false`, `rate_eligible boolean NOT NULL DEFAULT false`.
- `dispute.docket_aliases text[] NOT NULL DEFAULT '{}'`.
- `embed_cache(embed_model text NOT NULL, text_hash text NOT NULL, dim int NOT NULL, embedding vector(1024) NOT NULL, n_tokens int, created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (embed_model, text_hash))`.

## C2. Record accounting — `pipeline/ingest/loaders/common.py`
```python
@dataclass
class LoadResult:
    source_kind: str
    raw_count: int
    loaded_count: int
    rejected_reasons: dict[str, int]   # reason_code -> count, snake_case codes e.g. "empty_text", "xbrl_exhibit", "exact_duplicate", "non_us_jurisdiction"
    @property
    def rejected_count(self) -> int: ...
    def check(self) -> None: ...        # raises ValueError unless raw_count == loaded_count + rejected_count
def record_audit(conn, run_id: str, result: LoadResult) -> None   # upsert into ingest_audit ON CONFLICT (run_id, source_kind)
```
- Every loader's public `load*(conn)` returns `LoadResult` (never a bare int). Missing data: `LoadResult(kind, 0, 0, {})` with a log line.
- `pipeline/ingest/load_all.py`: `run(conn, *, run_id: str, jurisdiction: str = "US", only: list[str] | None = None) -> list[LoadResult]`; CLI `--jurisdiction {US,CH}` (default US), `--dry-run`, `--run-id`. US default excludes `uk_tna` (escalate) and `swiss_entscheidsuche`; CH runs only Swiss. `US_SOURCES` / `CH_SOURCES` module constants.
- New loader module `pipeline/ingest/loaders/cold_cases.py` exposes `load(conn) -> LoadResult` (source_kind `cold_cases`).

## C3. Hosted embedder — `pipeline/models/embed_gateway.py`
```python
EMBED_MODEL = "alibaba/qwen3-embedding-0.6b"; EMBED_DIM = 1024; BATCH_SIZE = 64; MAX_TOKENS = 8192
def estimate_tokens(text: str) -> int                      # conservative (chars/4 ceiling, +1 EOS)
def truncate_to_tokens(text: str, max_tokens=MAX_TOKENS) -> str
class GatewayEmbedder:
    def __init__(self, conn=None, *, model=EMBED_MODEL, batch_size=BATCH_SIZE, cap_usd: float | None = None, transport=None): ...
    name: str  # == model
    def embed(self, texts: list[str], kind="doc") -> np.ndarray   # unit-norm (n,1024); cache-first by (model, text_hash); misses batched 64 through spend.http_attempt
    stats: dict  # {"cache_hits","cache_misses","paid_calls","tokens","usd"}
def scope_b_plus_query() -> str      # SQL selecting (id, text, text_hash) of clause_instance rows in Scope b+
def dry_run_cost(conn) -> dict       # {"clauses","uncached","tokens","usd","batches","cap_usd","under_cap"} — makes no network call
def embed_clauses(conn, embedder: GatewayEmbedder) -> dict   # fills clause_instance.embedding + embed_model for Scope b+; idempotent
```
- CLI `python -m pipeline.models.embed_gateway --dry-run-cost` and `--embed`.
- Scope b+ = all clauses of non-corpus contracts from US sources (CUAD, opinion clauses from US disputes, EDGAR EX-10, MAUD uncapped, cold_cases, etc.) **plus** ALEA clauses with non-null canonical `clause_type`; untyped ALEA `same-diff`, ACORD, ICAT, UK and Swiss are out.
- `HashedNgramEmbedder` must never write to a DB: any production path that sees it raises. `embed_model` is recorded on every embedded `clause_instance` and `clause_pattern`.

## C4. Rebuild & gate
- `pipeline/rebuild_graph.py` (`python -m pipeline.rebuild_graph`): migrate → `load_all.run(US)` → opinion clause extraction → litigation research import (`--remap-by-external-id`) → `embed_clauses` → pattern build → denominators → estimates → merge old-graph human-reviewed attributions from `data/derived/old_graph_attributions.json` (written by the orchestrator via a read-only Supabase export; merge and dedup by a content hash of `(dispute external ref, clause text_hash, role, evidence_text)`) → write `ingest_audit`. Flags: `--dry-run-cost`, `--run-id`, `--report PATH`. It must be idempotent: a second run changes 0 rows (it compares per-table row counts and content checksums before and after) and makes 0 paid calls (`embedder.stats["paid_calls"] == 0`).
- `pipeline/verify/graph_gate.py`: `--require-postgres --report PATH`. Steps run in order and fail closed: unit tier pytest (0 failures **and 0 skips**), `graph_invariants --require-postgres` I1–I9, `pipeline.link.self_test --require-backend postgres` (synthetic_fallback false, ≥11/12), `pipeline.link.analogy_probe` (null_similarity 0, ≥19/20), then a before-and-after table.
- I8: 0 rows where `embed_model IS DISTINCT FROM 'alibaba/qwen3-embedding-0.6b'` among non-null embeddings and centroids, AND at least 1 embedded row (it cannot pass vacuously).
- I9: every US source has an `ingest_audit` row for the latest run_id with `raw = loaded + rejected` and every rejection has a reason code, AND the audit is non-empty.
- I5: CHECK constraint present, and every `pattern_denominator` row has `n_full_contract + n_opinion_excerpt + n_history_unknown` consistent with its membership; the check fails if there are 0 patterns.

## C5. Old-graph export
- File `data/derived/old_graph_attributions.json`: a list of objects with keys `attribution_id, dispute_ref (source.kind + ':' + dispute.external_id or docket), clause_text, clause_text_hash, role, judge_type, evidence_text, evidence_start, evidence_end, evidence_grade, status, created_by`. The orchestrator produces it; code must tolerate the file being absent (it logs and merges 0).
