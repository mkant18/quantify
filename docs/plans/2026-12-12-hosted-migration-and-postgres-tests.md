# Hosted migration (0014 + slim export) and Postgres tests

Date: 2026-12-12. Branch: `feat/unified-graph-rebuild` (PR #33).

## Goal

Move the hosted Supabase graph from migration 0013 to 0014 and replace its contents with the rebuilt unified graph (slim export),
with every step proven on a real Postgres before it touches the hosted database.

## Invariants

1. Nothing writes to the hosted database without the user's explicit go **and** `SUPABASE_POOLER_URL` in Doppler
   (`export_supabase --execute --i-have-explicit-go` is the only write path). The URL is never written to a file, a `.env`
   or a log: it is injected into one command at a time from Doppler.
2. Provenance survives the export: every exported attribution's evidence is byte-exact against the exported `decision_text` (I2),
   and no model-judged attribution is approved.
3. Every hosted public table has row-level security enabled.

Blast radius: the hosted write truncates and reloads the exported tables (`migrate_data`), so it is destructive to hosted data.
Reversible only through the backup taken in step 2. Everything before step 3 is local or read-only.

## Done locally (this PR)

- **Postgres tests:** 70/70 Postgres and accounting tests pass, 0 skipped (graph tier on `quantify-pg` in scratch schemas,
  accounting tier on a separate `quantify_acct_test` database). CI's `python-postgres` job runs the same tier on every push.
- **Rehearsal:** a throwaway local database pre-seeded with migrations 0001..0013 got the real export three times. Run 1
  applied only 0014 and every table copied. Runs 2 and 3 applied nothing and produced identical counts. Every check below
  matched the source. See `docs/evidence/2026-12-11-unified-graph/hosted_migration_rehearsal.json`.
- **RLS gap closed:** the rehearsal showed `defect_feedback` (migration 0012) was the only public table without RLS. It is
  now in `RLS_TABLES`. After the fix the rehearsal reports no table without RLS.
- **Denominators current:** recomputing with the dedup-history fix changes 0 of 266 patterns, so no rebuild is needed before export.

## Hosted runbook (needs the user's go)

0. **Preflight (local):**
   ```
   ./scripts/test-postgres.sh                                   # Postgres tier green
   uv run python -m pipeline.db.export_supabase --dry-run       # within_budget: true
   ```
1. **User supplies the URL in Doppler:** the secret `SUPABASE_POOLER_URL` (session pooler, port 5432) goes in Doppler project
   `quantify`, config `dev`. No `.env` file is edited. Inject only this one secret per command, never a blanket `doppler run`:
   ```
   pooler() { doppler secrets get SUPABASE_POOLER_URL --plain -p quantify -c dev; }
   ```
2. **Back up hosted (read-only on hosted):**
   ```
   pg_dump "$(pooler)" -Fc -f data/backups/hosted-pre-0014-$(date +%F).dump
   psql "$(pooler)" -Atc "SELECT max(name) FROM schema_migrations"   # expect 0013_unified_graph_invariants.sql
   ```
   Stop if hosted is not at 0013. The rehearsal assumed that starting state.
3. **Migrate and load (the write):**
   ```
   SUPABASE_POOLER_URL="$(pooler)" uv run python -m pipeline.db.export_supabase --execute --i-have-explicit-go
   ```
   Expect `Applied migrations: ['0014_denominator_partial_history.sql']` and the row counts in the rehearsal evidence.
4. **Verification gate (on hosted). Run the queries below with `psql "$(pooler)"`, and every value must equal the rehearsal column:**

   | check | query | expected |
   |---|---|---|
   | constraint | `SELECT conname FROM pg_constraint WHERE conname='pattern_denominator_partial_check'` | 1 row |
   | partial | `SELECT sum(n_history_partial), count(*) FILTER (WHERE n_history_partial > n_full_contract) FROM pattern_denominator` | `2022 \| 0` |
   | attributions | `SELECT md5(string_agg(t::text,'\|' ORDER BY id)) FROM attribution t` | `a31b07bf…83d2` |
   | I2 byte-exact | evidence span = `substr(decision_text, start+1, end-start)` | `1969 \| 0` |
   | no model approvals | `SELECT count(*) FROM attribution WHERE judge_type='model' AND status='approved'` | `0` |
   | slim text | `SELECT count(*) FILTER (WHERE decision_text IS NOT NULL), count(*) FILTER (WHERE decision_text IS NULL) FROM dispute` | `1598 \| 19992` |
   | RLS | public tables with `NOT relrowsecurity` | none |

5. **Rollback** if any check fails:
   `pg_restore --clean --if-exists -d "$(pooler)" data/backups/hosted-pre-0014-<date>.dump`.
   Then rerun the step-4 queries against the pre-migration values.

## Open

- The 18 old hosted attributions are wiped by the reload. They are preserved in `data/derived/old_graph_attributions.json`
  and the step-2 dump. All 18 were rejected by review, so none enter the rebuilt graph.
- Every at-risk contract's history is `partial` (2022 of 2022), so every hosted rate is a lower bound.
