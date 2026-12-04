# Release queries and their results (2026-12-04 UTC)

The author's record of what was run against hosted Supabase (project `jjmpgzvhypoxgrejvelg`, through the Supabase
connector's `execute_sql`, as role `postgres`) and against production (`curl`). Results are copied from the session.
Every query here except the migration itself is read-only and can be run again.

## Before the migration

`list_tables` (public): `schema_migrations`, `source`, `contract`, `contract_relation`, `clause_instance`,
`clause_pattern`, `clause_pattern_member`, `dispute`, `dispute_contract`, `attribution`, `outcome`, `estimate`, `flag`,
`jobs`, `dispute_severity`, `corpus_stats`, `spend_event`. No `run_trace`.

```sql
select * from public.schema_migrations order by 1;
```

`0001_init.sql`, `0002_dispute_text.sql`, `0003_estimate_detail.sql`, `0004_dispute_severity.sql`,
`0005_corpus_stats.sql`, `0008_spend_event.sql`.

## Step 1: the migration (the only write)

```sql
BEGIN;
-- the full, unchanged text of pipeline/db/migrations/0009_run_trace.sql
INSERT INTO schema_migrations (name) VALUES ('0009_run_trace.sql');
COMMIT;
```

## Step 1: confirmed at the destination

```sql
select 'column' as kind, column_name as name, data_type || case when is_nullable='NO' then ' not null' else '' end || coalesce(' default ' || column_default, '') as detail from information_schema.columns where table_schema='public' and table_name='run_trace'
union all select 'index', indexname, indexdef from pg_indexes where schemaname='public' and tablename='run_trace'
union all select 'rls', c.relname, 'enabled=' || c.relrowsecurity::text || ' forced=' || c.relforcerowsecurity::text from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relname='run_trace'
union all select 'policy_count', 'run_trace', count(*)::text from pg_policies where schemaname='public' and tablename='run_trace'
union all select 'grant', grantee, string_agg(privilege_type, ',' order by privilege_type) from information_schema.role_table_grants where table_schema='public' and table_name='run_trace' group by grantee
union all select 'migration_row', name, applied_at::text from public.schema_migrations where name='0009_run_trace.sql'
union all select 'row_count', 'run_trace', count(*)::text from public.run_trace;
```

| kind | name | detail |
|---|---|---|
| column | run_id | uuid not null |
| column | at | timestamp with time zone not null default now() |
| column | route | text not null |
| column | contract_id | uuid |
| column | part | integer |
| column | parts | integer |
| column | outcome | text not null |
| column | clauses | integer not null |
| column | flagged | integer not null |
| column | ms_total | integer not null |
| column | deployment | text |
| column | trace | jsonb not null |
| index | run_trace_pkey | CREATE UNIQUE INDEX run_trace_pkey ON public.run_trace USING btree (run_id) |
| index | run_trace_at | CREATE INDEX run_trace_at ON public.run_trace USING btree (at) |
| index | run_trace_contract | CREATE INDEX run_trace_contract ON public.run_trace USING btree (contract_id) |
| rls | run_trace | enabled=true forced=false |
| policy_count | run_trace | 0 |
| grant | anon, authenticated, postgres, service_role (one row each) | DELETE,INSERT,REFERENCES,SELECT,TRIGGER,TRUNCATE,UPDATE |
| migration_row | 0009_run_trace.sql | 2026-12-04 01:17:10.767553+00 |
| row_count | run_trace | 0 |

The grants are the Supabase defaults; `spend_event` has the same four rows.

## Step 2: production

```
curl -s https://quantify-demo-one.vercel.app/api/health      (three times after the deploy, once more at about 01:25)
{"status":"ok","repo":"postgres","write_gated":true,"type_model":{"bundled":true,"canary_ok":true,"canary":"Cap On Liability","score":0.875},"embeddings":"hosted"}   HTTP 200

curl -s https://quantify-demo-one.vercel.app/ | grep -o 'assets/index-[A-Za-z0-9_-]*\.js'
assets/index-BuM3Ie9y.js
```

That bundle contains, once each: "Flagged for a closer look", "Names, dates and amounts", "The figures show a pattern
across contracts, not that this clause causes disputes or losses." `vercel inspect` on the production URL at about
01:25: id `dpl_5XKv1eSDhxTRipUEsPe835zuAgAS`, target production, status Ready.

## Step 3: the stored row of the one live run

```sql
with r as (select * from public.run_trace where run_id = 'bb973c74-f051-4fea-9463-2e9812990e9f')
select (select count(*) from public.run_trace) as rows_in_table,
  r.run_id, r.at, r.route, r.outcome, r.clauses, r.flagged, r.part, r.parts, r.contract_id is not null as has_contract_id, r.ms_total, r.deployment,
  r.trace->>'path' as path, r.trace->>'fallback_reason' as fallback_reason, r.trace->>'schema' as schema,
  length(r.trace::text) as trace_chars,
  (select jsonb_agg(k) from jsonb_object_keys(r.trace) k) as top_keys,
  (select jsonb_agg(distinct k) from jsonb_array_elements(r.trace->'clauses') c, jsonb_object_keys(c) k) as clause_keys,
  (select jsonb_agg(c->'outcome') from jsonb_array_elements(r.trace->'clauses') c) as outcomes,
  r.trace::text ~* '(Agreement|Change of Control of Company|Counterparty|beneficial ownership|Acme|Beta LLC|aggregate liability|cafeteria|lunch|weekdays|250,000|January|twenty percent|voting equity|board of directors|prepaid fees|sole discretion|Term\.|Liability\.|postgres|password|sk-|Bearer|api[_-]?key|token)' as text_or_secret_found,
  (select jsonb_agg(jsonb_build_object('provider', provider, 'model', model, 'calls', calls, 'cost_usd', cost_usd, 'basis', cost_basis)) from public.spend_event s where s.run_id = r.run_id) as spend_rows
from r;
```

- rows_in_table 1; at 2026-12-04 01:20:06.238504+00; route `/analyze`; outcome `ok`; clauses 4; flagged 2; part 1; parts 1;
  has_contract_id true; ms_total 4007; deployment `dpl_5XKv1eSDhxTRipUEsPe835zuAgAS`
- path `embedding`; fallback_reason null; schema 1; trace_chars 4267
- top_keys: path, error, input, route, models, run_id, schema, clauses, outcome, contract, ms_total, run_steps,
  thresholds, fallback_reason
- clause_keys: chars, end, outcome, position, sha256, start, steps, words
- outcomes: position 0 not flagged, `crosscheck_rejected`; position 1 flagged, `embedding`, Change Of Control, pattern
  154; position 2 flagged, `embedding`, Cap On Liability, pattern 31; position 3 not flagged, `below_floor_any_type`
- **text_or_secret_found: false** (19 words and phrases from the contract and 6 secret markers, case-insensitive)
- spend_rows: openrouter `scaledown/extract` 1 call $0.00002244 (reported); typesafe `jev-1.14.0` 3 calls $0.00008501
  (list price); vercel-ai-gateway `alibaba/qwen3-embedding-0.6b` 1 call $0.00000169 (list price)

```sql
begin; set local role anon; select 'anon' as role, count(*) as rows_visible from public.run_trace; rollback;
```

role anon, rows_visible 0 (with the one row above in the table).

## Step 4: production after the redeploy (01:43 UTC)

```
vercel inspect https://quantify-demo-one.vercel.app
id dpl_CsAgocGkkhBz8qp4HxVEFXCCaLAA   target production   status Ready   url https://quantify-demo-plt1xce3r-mk-e590.vercel.app

curl -s https://quantify-demo-one.vercel.app/api/health      (three times)
{"status":"ok","repo":"postgres","write_gated":true,"type_model":{"bundled":true,"canary_ok":true,"canary":"Cap On Liability","score":0.875},"embeddings":"hosted"}   HTTP 200

curl -s https://quantify-demo-one.vercel.app/ | grep -o 'assets/index-[A-Za-z0-9_-]*\.js'
assets/index-BuM3Ie9y.js

curl -s -o /dev/null -w "%{http_code}" https://quantify-demo-one.vercel.app/api/pattern/999999999
404
```

## Step 5: production after the second redeploy (02:07 UTC)

```
vercel inspect https://quantify-demo-one.vercel.app
id dpl_AsrNBtpjaeu7PPcqZ5RGptKosqZE   target production   status Ready   url https://quantify-demo-hle829shi-mk-e590.vercel.app

curl -s https://quantify-demo-one.vercel.app/api/health      (three times)
{"status":"ok","repo":"postgres","write_gated":true,"type_model":{"bundled":true,"canary_ok":true,"canary":"Cap On Liability","score":0.875},"embeddings":"hosted"}   HTTP 200

curl -s https://quantify-demo-one.vercel.app/ | grep -o 'assets/index-[A-Za-z0-9_-]*[.]js'
assets/index-BTbJtNKW.js
```

That bundle contains, once each: "Each flagged clause below shows a confidence level and the reason for it." and "The
dispute and loss figures for flagged clauses are made up: we invented them to show how the tool will work, and they
are not based on real disputes. Do not rely on them for any decision."
