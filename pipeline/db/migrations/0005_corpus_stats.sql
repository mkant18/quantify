-- Optional summary counts for hosted deployments that migrate a subset of bulk FJC rows.
CREATE TABLE IF NOT EXISTS corpus_stats (
  key   text PRIMARY KEY,
  value jsonb NOT NULL
);
