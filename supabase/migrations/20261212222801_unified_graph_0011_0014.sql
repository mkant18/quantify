-- Brings hosted from pipeline migration 0010 to 0014 (PR #33). Hosted tracks pipeline migrations in public.schema_migrations;
-- the inserts below record them there so pipeline.db.export_supabase sees 0014 and applies nothing itself.
-- Also enables RLS on the four tables these migrations create and grants the temporary data-load login
-- (quantify_migrator, dropped after the load) the data privileges the export needs. Ownership stays with postgres.

-- 0011_spend_attempt.sql

-- Physical provider attempts. Keep legacy spend_event for the pre-cutover receipts.
CREATE TABLE spend_attempt (
    run_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    route text NOT NULL,
    stage text NOT NULL,
    provider text NOT NULL,
    model text NOT NULL,
    deployment text,
    admitted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'accounted', 'unknown', 'not_sent')),
    reason text CHECK (reason IN ('usage', 'provider_status', 'malformed_response', 'usage_unavailable',
                                 'transport_timeout', 'transport_error', 'stage_closed', 'accounting_unavailable')),
    input_tokens bigint CHECK (input_tokens >= 0),
    output_tokens bigint CHECK (output_tokens >= 0),
    cost_usd numeric CHECK (cost_usd >= 0 AND cost_usd < 'Infinity'::numeric),
    cost_basis text CHECK (cost_basis IN ('reported', 'list_price', 'partial', 'unpriced')),
    has_receipt boolean NOT NULL DEFAULT false,
    PRIMARY KEY (run_id, attempt_id),
    CHECK ((state = 'pending') = (finished_at IS NULL)),
    CHECK ((state = 'pending') = (reason IS NULL)),
    CHECK (state <> 'accounted' OR (has_receipt AND cost_usd IS NOT NULL AND cost_basis IN ('reported', 'list_price'))),
    CHECK (state <> 'not_sent' OR NOT has_receipt),
    CHECK (NOT has_receipt OR cost_basis IS NOT NULL)
);
CREATE INDEX spend_attempt_run_state ON spend_attempt (run_id, state);
CREATE INDEX spend_attempt_at ON spend_attempt (admitted_at);
ALTER TABLE spend_attempt ENABLE ROW LEVEL SECURITY;

CREATE VIEW spend_attempt_status WITH (security_invoker = true) AS
SELECT run_id, attempt_id, route, stage, provider, model, deployment, admitted_at, finished_at,
       CASE WHEN state = 'pending' AND admitted_at < statement_timestamp() - interval '5 minutes'
            THEN 'unknown' ELSE state END AS state,
       CASE WHEN state = 'pending' AND admitted_at < statement_timestamp() - interval '5 minutes'
            THEN 'completion_unobserved' ELSE reason END AS reason,
       input_tokens, output_tokens, cost_usd, cost_basis, has_receipt
FROM spend_attempt;

CREATE VIEW spend_attempt_activity WITH (security_invoker = true) AS
SELECT run_id, stage, count(*) FILTER (WHERE state <> 'not_sent') AS attempts,
       count(*) FILTER (WHERE state = 'pending') AS pending_attempts,
       count(*) FILTER (WHERE state = 'unknown') AS unknown_attempts,
       count(*) FILTER (WHERE state = 'not_sent') AS not_sent
FROM spend_attempt_status GROUP BY run_id, stage;

-- A ledger-backed run writes only to spend_attempt. Project the known parts of its receipts into the historical columns.
CREATE VIEW spend_usage WITH (security_invoker = true) AS
SELECT run_id, at, route, provider, model, calls, input_tokens, output_tokens, cost_usd, cost_basis, deployment
FROM spend_event
UNION ALL
SELECT run_id, admitted_at AS at, route, provider, model, 1 AS calls, coalesce(input_tokens, 0), coalesce(output_tokens, 0),
       coalesce(cost_usd, 0), cost_basis, deployment
FROM spend_attempt WHERE has_receipt;

CREATE OR REPLACE VIEW spend_run WITH (security_invoker = true) AS
SELECT run_id, min(at) AS at, min(route) AS route, sum(calls) AS calls, sum(input_tokens) AS input_tokens,
       sum(output_tokens) AS output_tokens, sum(cost_usd) AS cost_usd,
       string_agg(DISTINCT cost_basis, ',') AS cost_basis, min(deployment) AS deployment
FROM spend_usage GROUP BY run_id;

CREATE OR REPLACE VIEW spend_daily WITH (security_invoker = true) AS
SELECT (at AT TIME ZONE 'UTC')::date AS day, provider, model, count(DISTINCT run_id) AS runs, sum(calls) AS calls,
       sum(input_tokens) AS input_tokens, sum(output_tokens) AS output_tokens, sum(cost_usd) AS cost_usd,
       string_agg(DISTINCT cost_basis, ',') AS cost_basis
FROM spend_usage GROUP BY 1, 2, 3;

INSERT INTO schema_migrations (name) VALUES ('0011_spend_attempt.sql');

-- 0012_defect_feedback.sql

-- Human overrides of detector findings. This is the production regression store and is deliberately separate from
-- `docs/evidence/recursive-improvement/regressions.jsonl` (frozen `dev-fast`, Gate Rule 7): attribution reviews update
-- the provenance graph, while these rows feed an independent production regression suite.
CREATE TABLE IF NOT EXISTS defect_feedback (
    id bigserial PRIMARY KEY,
    run_id text,
    clause_instance_id bigint REFERENCES clause_instance(id),
    rule_id text NOT NULL,
    verdict_before text NOT NULL,
    verdict_after text NOT NULL CHECK (verdict_after IN ('accepted','false_positive','missed_defect','wrong_span')),
    reviewer text NOT NULL,
    notes text,
    created_at timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_defect_feedback_rule_id ON defect_feedback(rule_id);
CREATE INDEX IF NOT EXISTS idx_defect_feedback_verdict_after ON defect_feedback(verdict_after);

INSERT INTO schema_migrations (name) VALUES ('0012_defect_feedback.sql');

-- 0012_graph_invariants.sql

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

INSERT INTO schema_migrations (name) VALUES ('0012_graph_invariants.sql');

-- 0013_unified_graph_invariants.sql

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

INSERT INTO schema_migrations (name) VALUES ('0013_unified_graph_invariants.sql');

-- 0014_denominator_partial_history.sql

-- Partial dispute history (public-record litigation research done, private disputes unobservable) is at-risk and counted in
-- n_full_contract; n_history_partial says how many of those contracts' "undisputed" status means only "no public match".
ALTER TABLE pattern_denominator ADD COLUMN IF NOT EXISTS n_history_partial int NOT NULL DEFAULT 0;
ALTER TABLE pattern_denominator DROP CONSTRAINT IF EXISTS pattern_denominator_partial_check;
ALTER TABLE pattern_denominator ADD CONSTRAINT pattern_denominator_partial_check
  CHECK (n_history_partial >= 0 AND n_history_partial <= n_full_contract);

INSERT INTO schema_migrations (name) VALUES ('0014_denominator_partial_history.sql');

ALTER TABLE defect_feedback ENABLE ROW LEVEL SECURITY;

ALTER TABLE embed_cache ENABLE ROW LEVEL SECURITY;

ALTER TABLE ingest_audit ENABLE ROW LEVEL SECURITY;

ALTER TABLE pattern_denominator ENABLE ROW LEVEL SECURITY;

-- The one-off data-load login existed only on hosted during the 2026-12-12 load (dropped afterwards):
-- grant only where it exists, so this migration replays on a fresh database (db reset, branches).
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'quantify_migrator') THEN
    GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public TO quantify_migrator;
    GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO quantify_migrator;
  END IF;
END $$;