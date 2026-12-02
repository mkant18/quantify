-- Revised graph from docs/research/05-graph-model-and-stats.md section E, as relational tables.
CREATE EXTENSION IF NOT EXISTS vector;

-- Provenance for every contract, dispute and judgment.
CREATE TABLE source (
  id           bigserial PRIMARY KEY,
  kind         text NOT NULL,            -- fjc_idb, asbca, cbca, alea, acord, edgar_ex10, firm_file ...
  ref          text NOT NULL,            -- url or firm file; natural key with kind
  retrieved_at timestamptz,
  licence      text,
  reliability  text,
  UNIQUE (kind, ref)
);

-- Deal context (size band, industry, governing law, party type) is columns here, not nodes (section E).
-- No jurisdiction/forum/counterparty table: nothing traverses or shares them yet; add one when something does.
CREATE TABLE contract (
  id                 bigserial PRIMARY KEY,
  source_id          bigint NOT NULL REFERENCES source(id),
  external_id        text NOT NULL,      -- natural key within source (accession no., doc id)
  title              text,
  effective_date     date,
  term_months        int,
  end_date           date,
  termination_reason text,
  observation_start  date,               -- window in which a dispute would have been visible to us
  observation_end    date,
  history_known      text NOT NULL DEFAULT 'unknown' CHECK (history_known IN ('yes','no','partial','unknown')),
  size_band          text,
  industry           text,
  governing_law      text,
  party_type         text,
  is_corpus          boolean NOT NULL DEFAULT false,  -- synthetic holder for a clause corpus (ALEA/ACORD), not a real contract
  UNIQUE (source_id, external_id)
);

CREATE TABLE contract_relation (
  from_contract_id bigint NOT NULL REFERENCES contract(id),
  to_contract_id   bigint NOT NULL REFERENCES contract(id),
  relation         text NOT NULL CHECK (relation IN ('amends','child_of')),
  PRIMARY KEY (from_contract_id, to_contract_id, relation)
);

-- Embedding dimension is 1024 (bge-m3 / voyage-law-2 class); nullable until the embed step runs.
CREATE TABLE clause_instance (
  id          bigserial PRIMARY KEY,
  contract_id bigint NOT NULL REFERENCES contract(id),
  position    int NOT NULL,
  heading     text,
  text        text,
  text_hash   text NOT NULL,
  span_start  int,
  span_end    int,
  clause_type text,
  embedding   vector(1024),
  UNIQUE (contract_id, position)
);
CREATE INDEX clause_instance_hash_idx ON clause_instance (text_hash);
CREATE INDEX clause_instance_embedding_idx ON clause_instance USING hnsw (embedding vector_cosine_ops);

CREATE TABLE clause_pattern (
  pattern_id  int NOT NULL,
  version     int NOT NULL,
  label       text NOT NULL,
  clause_type text,
  centroid    vector(1024),
  PRIMARY KEY (pattern_id, version)
);

CREATE TABLE clause_pattern_member (
  clause_instance_id bigint NOT NULL REFERENCES clause_instance(id),
  pattern_id         int NOT NULL,
  pattern_version    int NOT NULL,
  similarity         real NOT NULL,
  PRIMARY KEY (clause_instance_id, pattern_id, pattern_version),
  FOREIGN KEY (pattern_id, pattern_version) REFERENCES clause_pattern(pattern_id, version)
);

CREATE TABLE dispute (
  id              bigserial PRIMARY KEY,
  source_id       bigint NOT NULL REFERENCES source(id),
  forum           text NOT NULL,
  docket          text NOT NULL,
  filed_date      date,
  terminated_date date,
  nature_of_suit  text,
  UNIQUE (forum, docket)
);

CREATE TABLE dispute_contract (
  dispute_id  bigint NOT NULL REFERENCES dispute(id),
  contract_id bigint NOT NULL REFERENCES contract(id),
  PRIMARY KEY (dispute_id, contract_id)
);

-- Also the review queue: status 'proposed' rows are what a reviewer sees.
-- clause_instance_id NULL with role 'none' means "no clause attributable".
CREATE TABLE attribution (
  id                 bigserial PRIMARY KEY,
  dispute_id         bigint NOT NULL REFERENCES dispute(id),
  clause_instance_id bigint REFERENCES clause_instance(id),
  role               text NOT NULL CHECK (role IN ('primary','contributing','mentioned','none')),
  judge_type         text NOT NULL CHECK (judge_type IN ('court','lawyer','model')),
  evidence_text      text,
  evidence_start     int,
  evidence_end       int,
  confidence         real,
  created_by         text NOT NULL,
  status             text NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','approved','rejected','edited')),
  created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX attribution_status_idx ON attribution (status);

CREATE TABLE outcome (
  id            bigserial PRIMARY KEY,
  dispute_id    bigint NOT NULL REFERENCES dispute(id),
  mode          text NOT NULL CHECK (mode IN ('settled','judgment','award','withdrawn','ongoing','unknown')),
  amount        numeric,
  amount_status text NOT NULL CHECK (amount_status IN ('disclosed','undisclosed','non_monetary','estimated','unknown')),
  currency      text,
  amount_date   date,
  basis         text NOT NULL DEFAULT 'awarded' CHECK (basis IN ('claimed','awarded','paid','legal_costs')),
  UNIQUE (dispute_id, basis)
);

-- Derived and versioned: a new model_run adds rows, old rows are never rewritten.
CREATE TABLE estimate (
  id                  bigserial PRIMARY KEY,
  pattern_id          int NOT NULL,
  pattern_version     int NOT NULL,
  stratum             jsonb NOT NULL DEFAULT '{}',
  model_run           text NOT NULL,
  metric              text NOT NULL,
  mean                double precision,
  lo                  double precision,
  hi                  double precision,
  interval_level      real,
  covariates_adjusted text[] NOT NULL DEFAULT '{}',
  created_at          timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (pattern_id, pattern_version) REFERENCES clause_pattern(pattern_id, version)
);

CREATE TABLE flag (
  id              bigserial PRIMARY KEY,
  draft_text      text NOT NULL,
  pattern_id      int,
  pattern_version int,
  estimate_id     bigint REFERENCES estimate(id),
  created_at      timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (pattern_id, pattern_version) REFERENCES clause_pattern(pattern_id, version)
);

CREATE TABLE jobs (
  id         bigserial PRIMARY KEY,
  kind       text NOT NULL,
  payload    jsonb NOT NULL DEFAULT '{}',
  status     text NOT NULL DEFAULT 'queued',
  attempts   int NOT NULL DEFAULT 0,
  error      text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
