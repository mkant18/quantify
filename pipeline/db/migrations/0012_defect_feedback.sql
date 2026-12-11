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
