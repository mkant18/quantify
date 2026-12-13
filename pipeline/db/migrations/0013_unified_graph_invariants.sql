-- 0013_unified_graph_invariants.sql: invariants for the unified US corporate graph rebuild (forward-only, idempotent).

-- 1. Attribution idempotency key (role and evidence span are part of the key).
DROP INDEX IF EXISTS attribution_idempotent_idx;
CREATE UNIQUE INDEX attribution_idempotent_idx
  ON attribution (dispute_id, clause_instance_id, role, created_by, COALESCE(evidence_start, -1), COALESCE(evidence_end, -1));

-- 2. Which embedder produced each stored vector.
ALTER TABLE clause_instance ADD COLUMN IF NOT EXISTS embed_model text;
ALTER TABLE clause_pattern ADD COLUMN IF NOT EXISTS embed_model text;
CREATE INDEX IF NOT EXISTS clause_instance_embed_model_idx ON clause_instance (embed_model);
CREATE INDEX IF NOT EXISTS clause_pattern_embed_model_idx ON clause_pattern (embed_model);

-- 3. is_corpus and contract_origin are one fact: backfill both directions, then enforce it.
UPDATE contract SET contract_origin = 'clause_corpus' WHERE is_corpus AND contract_origin <> 'clause_corpus';
UPDATE contract SET is_corpus = true WHERE contract_origin = 'clause_corpus' AND NOT is_corpus;
DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'contract_corpus_origin_check'
  ) THEN
    ALTER TABLE contract
      ADD CONSTRAINT contract_corpus_origin_check CHECK (is_corpus = (contract_origin = 'clause_corpus'));
  END IF;
END $$;

-- 4. Per-run, per-source record accounting: raw == loaded + rejected.
CREATE TABLE IF NOT EXISTS ingest_audit (
  id                 bigserial PRIMARY KEY,
  run_id             text NOT NULL,
  source_kind        text NOT NULL,
  raw_count          int NOT NULL CHECK (raw_count >= 0),
  loaded_count       int NOT NULL CHECK (loaded_count >= 0),
  rejected_count     int NOT NULL CHECK (rejected_count >= 0),
  rejection_reasons  jsonb NOT NULL DEFAULT '{}',
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  CHECK (raw_count = loaded_count + rejected_count),
  UNIQUE (run_id, source_kind)
);

-- 5. Denominator provenance mix and rate eligibility.
ALTER TABLE pattern_denominator
  ADD COLUMN IF NOT EXISTS n_full_contract int NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS n_opinion_excerpt int NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS n_history_unknown int NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS years_imputed boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS rate_eligible boolean NOT NULL DEFAULT false;

-- 6. Alternate docket numbers for one dispute.
ALTER TABLE dispute ADD COLUMN IF NOT EXISTS docket_aliases text[] NOT NULL DEFAULT '{}';

-- 7. Content-addressed embedding cache, keyed by model and text hash.
CREATE TABLE IF NOT EXISTS embed_cache (
  embed_model  text NOT NULL,
  text_hash    text NOT NULL,
  dim          int NOT NULL,
  embedding    vector(1024) NOT NULL,
  n_tokens     int,
  created_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (embed_model, text_hash)
);
