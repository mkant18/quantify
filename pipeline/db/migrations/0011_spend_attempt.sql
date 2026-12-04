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
