-- Run trace: one row per API run (pipeline/trace.py), the schema-1 decision record keyed by the spend run_id. It never holds
-- contract text, only fingerprints, counts, labels and exception classes. Rows older than 30 days are deleted on write.
-- No foreign key to spend_event: a run with no paid calls writes no spend row.
CREATE TABLE IF NOT EXISTS run_trace (
  run_id      uuid PRIMARY KEY,
  at          timestamptz NOT NULL DEFAULT now(),
  route       text NOT NULL,                 -- /score, /analyze, /specialists
  contract_id uuid,                          -- browser-made id shared by the parts of one contract
  part        int,
  parts       int,
  outcome     text NOT NULL,                 -- ok, model_unavailable, error
  clauses     int NOT NULL,
  flagged     int NOT NULL,
  ms_total    int NOT NULL,
  deployment  text,
  trace       jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS run_trace_at ON run_trace (at);
CREATE INDEX IF NOT EXISTS run_trace_contract ON run_trace (contract_id);
ALTER TABLE run_trace ENABLE ROW LEVEL SECURITY;  -- no policies: anon and authenticated read nothing; the API role bypasses RLS
