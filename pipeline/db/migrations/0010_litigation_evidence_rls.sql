-- Evidence is published through the API. Direct client roles must not rewrite
-- independently reviewed records through the database REST interface.
-- Additive migration also protects installations that already applied 0006/0007.
ALTER TABLE contract_litigation_research ENABLE ROW LEVEL SECURITY;
ALTER TABLE contract_litigation_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE analogous_litigation_evidence ENABLE ROW LEVEL SECURITY;
