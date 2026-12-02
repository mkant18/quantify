-- Money-at-stake band per dispute, judged by a model (pipeline.link.severity). Append-only: the newest row per dispute is current.
CREATE TABLE IF NOT EXISTS dispute_severity (
  id          bigserial PRIMARY KEY,
  dispute_id  bigint NOT NULL REFERENCES dispute(id),
  band        smallint NOT NULL CHECK (band BETWEEN 0 AND 3),
  score       real NOT NULL,
  confidence  real NOT NULL,
  model       text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS dispute_severity_dispute_idx ON dispute_severity (dispute_id, id DESC);
