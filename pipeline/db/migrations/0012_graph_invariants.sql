-- 0012_graph_invariants.sql: Deterministic graph provenance, idempotency, and denominator invariants.

-- 1. Evidence grades on attribution (Decision 6 / Overview §7)
ALTER TABLE attribution
  ADD COLUMN IF NOT EXISTS evidence_grade text NOT NULL DEFAULT 'model_inferred'
    CHECK (evidence_grade IN ('court_finding', 'pleaded_by_party', 'model_inferred'));

-- 2. Provenance span bounds integrity
DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'attribution_span_bounds_check'
  ) THEN
    ALTER TABLE attribution
      ADD CONSTRAINT attribution_span_bounds_check CHECK (
        evidence_start IS NULL OR evidence_end IS NULL
        OR (evidence_start >= 0 AND evidence_end > evidence_start)
      );
  END IF;
END $$;

-- 3. Idempotency unique index on attribution so retrying propose/extract never duplicates edges.
-- role is part of the key: the same evidence span may legitimately carry distinct roles (primary vs contributing).
DROP INDEX IF EXISTS attribution_idempotent_idx;
CREATE UNIQUE INDEX IF NOT EXISTS attribution_idempotent_idx
  ON attribution (dispute_id, clause_instance_id, role, created_by, COALESCE(evidence_start, -1), COALESCE(evidence_end, -1));

-- 4. Contract origin and observation window integrity (Risk 7 denominators)
ALTER TABLE contract
  ADD COLUMN IF NOT EXISTS contract_origin text NOT NULL DEFAULT 'full_contract'
    CHECK (contract_origin IN ('full_contract', 'opinion_excerpt', 'clause_corpus'));

DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'contract_observation_window_check'
  ) THEN
    ALTER TABLE contract
      ADD CONSTRAINT contract_observation_window_check CHECK (
        observation_end IS NULL OR observation_start IS NULL OR observation_end >= observation_start
      );
  END IF;
END $$;

-- 5. Auditable per-pattern denominator accounting (Risk 7: total == disputed + undisputed)
CREATE TABLE IF NOT EXISTS pattern_denominator (
  pattern_id                int NOT NULL,
  pattern_version           int NOT NULL,
  disputed_contracts        int NOT NULL CHECK (disputed_contracts >= 0),
  undisputed_contracts      int NOT NULL CHECK (undisputed_contracts >= 0),
  total_observed_contracts  int NOT NULL CHECK (total_observed_contracts = disputed_contracts + undisputed_contracts),
  contract_years_observed   double precision NOT NULL DEFAULT 0 CHECK (contract_years_observed >= 0),
  dedup_dropped_contracts   int NOT NULL DEFAULT 0 CHECK (dedup_dropped_contracts >= 0),
  computed_at               timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (pattern_id, pattern_version),
  FOREIGN KEY (pattern_id, pattern_version) REFERENCES clause_pattern(pattern_id, version)
);
