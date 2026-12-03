-- Clause analogies are research judgments, never evidence that the CUAD party litigated.
-- Keep these out of dispute_contract, attribution, outcome and estimate.
CREATE TABLE analogous_litigation_evidence (
  dispute_id bigint NOT NULL REFERENCES dispute(id),
  clause_id bigint NOT NULL REFERENCES clause_instance(id),
  record jsonb NOT NULL,
  verification jsonb NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (dispute_id, clause_id)
);
