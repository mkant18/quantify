-- Partial dispute history (public-record litigation research done, private disputes unobservable) is at-risk and counted in
-- n_full_contract; n_history_partial says how many of those contracts' "undisputed" status means only "no public match".
ALTER TABLE pattern_denominator ADD COLUMN IF NOT EXISTS n_history_partial int NOT NULL DEFAULT 0;
ALTER TABLE pattern_denominator DROP CONSTRAINT IF EXISTS pattern_denominator_partial_check;
ALTER TABLE pattern_denominator ADD CONSTRAINT pattern_denominator_partial_check
  CHECK (n_history_partial >= 0 AND n_history_partial <= n_full_contract);
