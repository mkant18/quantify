-- Public-source searches are observations, never proof that an unobserved dispute did not occur.
CREATE TABLE contract_litigation_research (
  run_id text NOT NULL,
  contract_id bigint NOT NULL REFERENCES contract(id),
  status text NOT NULL CHECK (status IN ('verified_match','candidate_match','no_public_match_found','access_blocked')),
  record jsonb NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (run_id, contract_id)
);

-- Only independently checked agreement identities enter the actual-contract graph.
-- Monetary events stay in the source record: demands, awards, settlements, payments and fees differ.
CREATE TABLE contract_litigation_evidence (
  contract_id bigint NOT NULL REFERENCES contract(id),
  dispute_id bigint NOT NULL REFERENCES dispute(id),
  run_id text NOT NULL,
  record jsonb NOT NULL,
  verification jsonb NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (contract_id, dispute_id)
);
