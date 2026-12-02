-- Counts, caveats and data provenance that travel with each estimate (shown next to the interval in /score).
ALTER TABLE estimate ADD COLUMN IF NOT EXISTS detail jsonb NOT NULL DEFAULT '{}';
