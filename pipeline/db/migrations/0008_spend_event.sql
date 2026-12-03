-- Spend log: one row per paid provider and model per API run (pipeline/spend.py). Numbered 0008 because 0006 and 0007 are
-- taken by litigation-research work in progress elsewhere.
CREATE TABLE IF NOT EXISTS spend_event (
  id            bigserial PRIMARY KEY,
  run_id        uuid NOT NULL,
  at            timestamptz NOT NULL DEFAULT now(),
  route         text NOT NULL,                 -- /score, /analyze, /specialists
  provider      text NOT NULL,                 -- vercel-ai-gateway, typesafe, openrouter
  model         text NOT NULL,
  calls         int NOT NULL,
  input_tokens  bigint NOT NULL DEFAULT 0,
  output_tokens bigint NOT NULL DEFAULT 0,
  cost_usd      numeric(14, 8) NOT NULL,
  cost_basis    text NOT NULL CHECK (cost_basis IN ('reported', 'list_price', 'partial', 'unpriced')),
  deployment    text
);
CREATE INDEX IF NOT EXISTS spend_event_at ON spend_event (at);
CREATE INDEX IF NOT EXISTS spend_event_run ON spend_event (run_id);
ALTER TABLE spend_event ENABLE ROW LEVEL SECURITY;  -- no policies: anon and authenticated read nothing; the API role bypasses RLS

CREATE OR REPLACE VIEW spend_run WITH (security_invoker = true) AS
SELECT run_id, min(at) AS at, min(route) AS route, sum(calls) AS calls, sum(input_tokens) AS input_tokens,
       sum(output_tokens) AS output_tokens, sum(cost_usd) AS cost_usd,
       string_agg(DISTINCT cost_basis, ',') AS cost_basis, min(deployment) AS deployment
FROM spend_event GROUP BY run_id;

-- Days in UTC, the same calendar the monthly cap uses.
CREATE OR REPLACE VIEW spend_daily WITH (security_invoker = true) AS
SELECT (at AT TIME ZONE 'UTC')::date AS day, provider, model, count(DISTINCT run_id) AS runs, sum(calls) AS calls,
       sum(input_tokens) AS input_tokens, sum(output_tokens) AS output_tokens, sum(cost_usd) AS cost_usd,
       string_agg(DISTINCT cost_basis, ',') AS cost_basis
FROM spend_event GROUP BY 1, 2, 3;
