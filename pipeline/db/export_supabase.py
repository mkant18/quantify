"""Migrate Quantify schema (0001-0014) and the unified graph from local Postgres to Supabase Postgres.

Fits inside Supabase's 500 MB free tier by copying every real contract, the wording-family patterns, centroids and
denominators, pattern-member and attributed clauses, estimates and flags, contract relations, litigation research and
verified contract-to-dispute links, non-FJC disputes (bulk FJC IDB rows are excluded and their counts live in
`corpus_stats`), outcomes, severity bands and ingest_audit.

Full decision text travels only for disputes the exported graph's evidence points into: an attribution, a
dispute_contract edge, or a contract_litigation_evidence / analogous_litigation_evidence row (the opinion-excerpt
clauses' spans index into the text). Every other dispute keeps its metadata and its source URL (source.ref), with
decision_text NULL; the local graph keeps the full text. Truncating text is never done: it would break byte-exact
provenance.

The export never destroys destination data it does not restore. Truncation cascades through foreign keys, so before
anything is truncated the destination is checked: every table reachable from the restored tables by foreign keys must
either be restored by this export or be empty. Otherwise the export refuses.

The default is a dry run: it reads only the local source database, estimates the bytes each table would add to the
destination, and asserts the total is under 500 MB. It never connects to the hosted destination. A real write needs
both --execute and --i-have-explicit-go. The destination comes only from --target or the SUPABASE_POOLER_URL environment
variable (injected by Doppler); no .env file is read. Source and destination must be different databases.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
DEFAULT_SOURCE = os.getenv("DATABASE_URL", "postgresql://quantify:quantify@localhost:5432/quantify")
MAX_EXPORT_BYTES = 500 * 1024 * 1024
REQUIRED_MIGRATIONS = tuple(range(1, 15))
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}

# Disputes that travel: everything except bulk FJC IDB rows, but never a dispute an attribution or a litigation link points at.
LITIGATION_DISPUTE_IDS = (
    "SELECT dispute_id FROM contract_litigation_evidence UNION SELECT dispute_id FROM analogous_litigation_evidence"
)
DISPUTE_FILTER = (
    "(d.forum NOT LIKE 'D:%' AND d.source_id NOT IN (SELECT id FROM source WHERE kind = 'fjc_idb'))"
    " OR d.id IN (SELECT dispute_id FROM attribution)"
    f" OR d.id IN ({LITIGATION_DISPUTE_IDS})"
)
COPIED_DISPUTE_IDS = f"SELECT d.id FROM dispute d WHERE {DISPUTE_FILTER}"
# Disputes whose full decision_text travels: every one that exported graph evidence spans index into.
TEXT_KEPT_DISPUTE_IDS = (
    "SELECT dispute_id FROM attribution UNION SELECT dispute_id FROM dispute_contract UNION " + LITIGATION_DISPUTE_IDS
)

# (table, select, insert, json column indexes), in foreign-key order.
COPY_SPECS: tuple[tuple[str, str, str, tuple[int, ...]], ...] = (
    (
        "source",
        "SELECT id, kind, ref, retrieved_at, licence, reliability FROM source ORDER BY id",
        "INSERT INTO source (id, kind, ref, retrieved_at, licence, reliability) VALUES (%s,%s,%s,%s,%s,%s)",
        (),
    ),
    (
        "contract",
        """SELECT id, source_id, external_id, title, effective_date, term_months, end_date,
                  termination_reason, observation_start, observation_end, history_known,
                  size_band, industry, governing_law, party_type, is_corpus, contract_origin
           FROM contract ORDER BY id""",
        """INSERT INTO contract (id, source_id, external_id, title, effective_date, term_months, end_date,
                  termination_reason, observation_start, observation_end, history_known,
                  size_band, industry, governing_law, party_type, is_corpus, contract_origin)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (),
    ),
    (
        "contract_relation",
        "SELECT from_contract_id, to_contract_id, relation FROM contract_relation ORDER BY from_contract_id, to_contract_id, relation",
        "INSERT INTO contract_relation (from_contract_id, to_contract_id, relation) VALUES (%s,%s,%s)",
        (),
    ),
    (
        "contract_litigation_research",
        "SELECT run_id, contract_id, status, record, imported_at FROM contract_litigation_research ORDER BY run_id, contract_id",
        "INSERT INTO contract_litigation_research (run_id, contract_id, status, record, imported_at) VALUES (%s,%s,%s,%s,%s)",
        (3,),
    ),
    (
        "clause_instance",
        """SELECT DISTINCT c.id, c.contract_id, c.position, c.heading, c.text, c.text_hash,
                           c.span_start, c.span_end, c.clause_type, c.embedding, c.embed_model
           FROM clause_instance c
           WHERE c.id IN (
               SELECT clause_instance_id FROM clause_pattern_member
               UNION
               SELECT clause_instance_id FROM attribution WHERE clause_instance_id IS NOT NULL
               UNION
               SELECT clause_id FROM analogous_litigation_evidence
           )
           ORDER BY c.id""",
        """INSERT INTO clause_instance (id, contract_id, position, heading, text, text_hash,
                  span_start, span_end, clause_type, embedding, embed_model)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (),
    ),
    (
        "clause_pattern",
        "SELECT pattern_id, version, label, clause_type, centroid, embed_model FROM clause_pattern ORDER BY pattern_id, version",
        "INSERT INTO clause_pattern (pattern_id, version, label, clause_type, centroid, embed_model) VALUES (%s,%s,%s,%s,%s,%s)",
        (),
    ),
    (
        "clause_pattern_member",
        "SELECT clause_instance_id, pattern_id, pattern_version, similarity FROM clause_pattern_member",
        "INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity) VALUES (%s,%s,%s,%s)",
        (),
    ),
    (
        "pattern_denominator",
        """SELECT pattern_id, pattern_version, disputed_contracts, undisputed_contracts, total_observed_contracts,
                  contract_years_observed, dedup_dropped_contracts, n_full_contract, n_opinion_excerpt,
                  n_history_unknown, n_history_partial, years_imputed, rate_eligible
           FROM pattern_denominator ORDER BY pattern_id, pattern_version""",
        """INSERT INTO pattern_denominator (pattern_id, pattern_version, disputed_contracts, undisputed_contracts,
                  total_observed_contracts, contract_years_observed, dedup_dropped_contracts, n_full_contract,
                  n_opinion_excerpt, n_history_unknown, n_history_partial, years_imputed, rate_eligible)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (),
    ),
    (
        "estimate",
        """SELECT id, pattern_id, pattern_version, stratum, model_run, metric, mean, lo, hi,
                  interval_level, covariates_adjusted, created_at, detail
           FROM estimate ORDER BY id""",
        """INSERT INTO estimate (id, pattern_id, pattern_version, stratum, model_run, metric, mean, lo, hi,
                  interval_level, covariates_adjusted, created_at, detail)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (3, 12),
    ),
    (
        "flag",
        "SELECT id, draft_text, pattern_id, pattern_version, estimate_id, created_at FROM flag ORDER BY id",
        "INSERT INTO flag (id, draft_text, pattern_id, pattern_version, estimate_id, created_at) VALUES (%s,%s,%s,%s,%s,%s)",
        (),
    ),
    (
        "dispute",
        f"""SELECT d.id, d.source_id, d.forum, d.docket, d.filed_date, d.terminated_date, d.nature_of_suit,
                   CASE WHEN d.id IN ({TEXT_KEPT_DISPUTE_IDS}) THEN d.decision_text END, d.docket_aliases
            FROM dispute d WHERE {DISPUTE_FILTER} ORDER BY d.id""",
        """INSERT INTO dispute (id, source_id, forum, docket, filed_date, terminated_date, nature_of_suit,
                  decision_text, docket_aliases)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (),
    ),
    (
        "dispute_contract",
        f"SELECT dispute_id, contract_id FROM dispute_contract WHERE dispute_id IN ({COPIED_DISPUTE_IDS})",
        "INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s,%s)",
        (),
    ),
    (
        "contract_litigation_evidence",
        "SELECT contract_id, dispute_id, run_id, record, verification, imported_at FROM contract_litigation_evidence ORDER BY contract_id, dispute_id",
        """INSERT INTO contract_litigation_evidence (contract_id, dispute_id, run_id, record, verification, imported_at)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (3, 4),
    ),
    (
        "analogous_litigation_evidence",
        "SELECT dispute_id, clause_id, record, verification, imported_at FROM analogous_litigation_evidence ORDER BY dispute_id, clause_id",
        """INSERT INTO analogous_litigation_evidence (dispute_id, clause_id, record, verification, imported_at)
           VALUES (%s,%s,%s,%s,%s)""",
        (2, 3),
    ),
    (
        "attribution",
        """SELECT id, dispute_id, clause_instance_id, role, judge_type, evidence_text,
                  evidence_start, evidence_end, confidence, created_by, status, created_at, evidence_grade
           FROM attribution ORDER BY id""",
        """INSERT INTO attribution (id, dispute_id, clause_instance_id, role, judge_type, evidence_text,
                  evidence_start, evidence_end, confidence, created_by, status, created_at, evidence_grade)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (),
    ),
    (
        "outcome",
        f"""SELECT id, dispute_id, mode, amount, amount_status, currency, amount_date, basis
            FROM outcome WHERE dispute_id IN ({COPIED_DISPUTE_IDS}) ORDER BY id""",
        "INSERT INTO outcome (id, dispute_id, mode, amount, amount_status, currency, amount_date, basis) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (),
    ),
    (
        "dispute_severity",
        f"SELECT id, dispute_id, band, score, confidence, model, created_at FROM dispute_severity WHERE dispute_id IN ({COPIED_DISPUTE_IDS}) ORDER BY id",
        "INSERT INTO dispute_severity (id, dispute_id, band, score, confidence, model, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (),
    ),
    (
        "ingest_audit",
        "SELECT run_id, source_kind, raw_count, loaded_count, rejected_count, rejection_reasons, recorded_at FROM ingest_audit ORDER BY id",
        "INSERT INTO ingest_audit (run_id, source_kind, raw_count, loaded_count, rejected_count, rejection_reasons, recorded_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (5,),
    ),
)

# Tables this export truncates and rewrites. corpus_stats is not in COPY_SPECS: it is rewritten with the export counts.
RESTORED_TABLES = tuple(spec[0] for spec in COPY_SPECS) + ("corpus_stats",)
SEQUENCE_TABLES = (
    "source", "contract", "clause_instance", "flag", "dispute", "attribution", "estimate", "outcome",
    "dispute_severity", "ingest_audit",
)
RLS_TABLES = (
    "source", "contract", "contract_relation", "clause_instance", "clause_pattern",
    "clause_pattern_member", "dispute", "dispute_contract", "attribution", "outcome",
    "estimate", "flag", "jobs", "dispute_severity", "corpus_stats", "schema_migrations",
    "pattern_denominator", "ingest_audit", "embed_cache", "defect_feedback",
    "contract_litigation_research", "contract_litigation_evidence", "analogous_litigation_evidence",
)
# Every foreign-key edge (parent, child) in the public schema, as the destination reports it.
FK_EDGES_SQL = """
SELECT parent.relname, child.relname
FROM pg_constraint c
JOIN pg_class child ON child.oid = c.conrelid
JOIN pg_class parent ON parent.oid = c.confrelid
JOIN pg_namespace n ON n.oid = child.relnamespace
WHERE c.contype = 'f' AND n.nspname = 'public'
"""


def migration_files() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def check_migrations_cover(names: list[str]) -> None:
    """Raise unless migrations 0001..0014 are all present."""
    prefixes = {int(m.group(1)) for n in names if (m := re.match(r"(\d{4})_", n))}
    missing = [n for n in REQUIRED_MIGRATIONS if n not in prefixes]
    if missing:
        raise SystemExit(f"export must include migrations 0001..{REQUIRED_MIGRATIONS[-1]:04d}; missing prefixes: {missing}")


def _db_identity(url: str) -> tuple[str, str, str]:
    info = conninfo_to_dict(url)
    host = str(info.get("host") or "localhost").lower()
    if host in LOOPBACK_HOSTS:
        host = "localhost"
    port = str(info.get("port") or 5432)
    dbname = str(info.get("dbname") or info.get("user") or "")
    return host, port, dbname


def same_database(a: str, b: str) -> bool:
    """True when two connection URLs name the same host, port and database (loopback spellings are equal)."""
    return _db_identity(a) == _db_identity(b)


def refuse_same_database(src_url: str, dst_url: str) -> None:
    if same_database(src_url, dst_url):
        raise SystemExit("source and target are the same database; refusing to export a database onto itself")


def apply_migrations(dst: psycopg.Connection) -> list[str]:
    # Check before CREATE: even CREATE TABLE IF NOT EXISTS needs CREATE on the schema, which a non-owner login lacks.
    if dst.execute("SELECT to_regclass('schema_migrations')").fetchone()[0] is None:
        dst.execute("CREATE TABLE schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
    applied = {r[0] for r in dst.execute("SELECT name FROM schema_migrations").fetchall()}
    ran = []
    for path in migration_files():
        if path.name in applied:
            continue
        dst.execute(path.read_text(encoding="utf-8"))
        dst.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
        ran.append(path.name)
    dst.commit()
    return ran


def reachable_from(edges: list[tuple[str, str]], roots: tuple[str, ...]) -> set[str]:
    """Tables a TRUNCATE ... CASCADE of `roots` reaches: the roots plus every table that references them, transitively."""
    children: dict[str, set[str]] = {}
    for parent, child in edges:
        children.setdefault(parent, set()).add(child)
    seen = set(roots)
    stack = list(roots)
    while stack:
        for child in children.get(stack.pop(), ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def preflight_destination(dst: psycopg.Connection) -> list[str]:
    """Fail closed before any TRUNCATE: refuse if the cascade would empty a table this export does not restore and that
    holds rows. Returns the empty tables the cascade will also empty (harmless)."""
    edges = [(parent, child) for parent, child in dst.execute(FK_EDGES_SQL).fetchall()]
    unrestored = sorted(reachable_from(edges, RESTORED_TABLES) - set(RESTORED_TABLES))
    holders = {}
    for table in unrestored:
        rows = int(dst.execute(f"SELECT count(*) FROM {_quote_ident(table)}").fetchone()[0])
        if rows:
            holders[table] = rows
    if holders:
        detail = ", ".join(f"{t} ({n} rows)" for t, n in holders.items())
        raise SystemExit(
            "refusing to export: TRUNCATE ... CASCADE would erase rows in tables this export does not restore: "
            f"{detail}. The export refuses to destroy them; move or back them up first."
        )
    return unrestored


def plan_export(src: psycopg.Connection) -> dict:
    """Estimated bytes each table adds to the destination, from the source only: the byte size of the rows the copy
    would select, scaled by the source table's total-to-heap size ratio to account for indexes and TOAST."""
    names = [p.name for p in migration_files()]
    check_migrations_cover(names)
    tables = {}
    for table, select, _insert, _json in COPY_SPECS:
        rows, row_bytes = src.execute(
            f"SELECT count(*), coalesce(sum(pg_column_size(s.*)), 0) FROM ({select}) s"
        ).fetchone()
        total_size, table_size = src.execute(
            "SELECT pg_total_relation_size(%s::regclass), pg_table_size(%s::regclass)", (table, table)
        ).fetchone()
        ratio = max(total_size / table_size, 1.0) if table_size else 1.0
        tables[table] = {"rows": int(rows), "row_bytes": int(row_bytes), "index_ratio": round(ratio, 3), "estimated_bytes": int(row_bytes * ratio)}
    excluded_fjc = src.execute(f"SELECT count(*) FROM dispute d WHERE NOT ({DISPUTE_FILTER})").fetchone()[0]
    text_kept, text_dropped = src.execute(
        f"""SELECT count(*) FILTER (WHERE d.id IN ({TEXT_KEPT_DISPUTE_IDS}) AND d.decision_text IS NOT NULL),
                   count(*) FILTER (WHERE d.id NOT IN ({TEXT_KEPT_DISPUTE_IDS}) AND d.decision_text IS NOT NULL)
            FROM dispute d WHERE {DISPUTE_FILTER}""").fetchone()
    total = sum(t["estimated_bytes"] for t in tables.values())
    return {
        "migrations": names,
        "tables": tables,
        "excluded_fjc_disputes": int(excluded_fjc),
        "disputes_with_full_text": int(text_kept),
        "disputes_metadata_and_url_only": int(text_dropped),
        "total_estimated_bytes": total,
        "max_bytes": MAX_EXPORT_BYTES,
        "within_budget": total < MAX_EXPORT_BYTES,
    }


def _copy_rows(src: psycopg.Connection, dst: psycopg.Connection, select_sql: str, insert_sql: str, json_cols: tuple[int, ...] = ()) -> int:
    rows = src.execute(select_sql).fetchall()
    if not rows:
        return 0
    if json_cols:
        converted = []
        for r in rows:
            lst = list(r)
            for idx in json_cols:
                lst[idx] = Jsonb(lst[idx])
            converted.append(tuple(lst))
        rows = converted
    with dst.cursor() as cur:
        cur.executemany(insert_sql, rows)
    return len(rows)


def migrate_data(src_url: str, dst_url: str) -> dict[str, int]:
    refuse_same_database(src_url, dst_url)
    with psycopg.connect(src_url, connect_timeout=5) as src:
        register_vector(src)
        plan = plan_export(src)
        if not plan["within_budget"]:
            raise SystemExit(f"estimated export {plan['total_estimated_bytes']} bytes exceeds {MAX_EXPORT_BYTES}")
        with psycopg.connect(dst_url, connect_timeout=15) as dst:
            ran = apply_migrations(dst)
            print(f"Applied migrations: {ran or 'none (up to date)'}")
            register_vector(dst)

            # Fail closed before any TRUNCATE: never empty destination rows this export does not restore.
            cascade_empty = preflight_destination(dst)
            print(f"Preflight ok; cascade also empties (already empty): {cascade_empty or 'none'}")

            # Clear in reverse FK order for idempotent re-runs. No RESTART IDENTITY: it needs sequence ownership, and every
            # restored table with a sequence is reset by the setval step below.
            for table, *_ in reversed(COPY_SPECS):
                dst.execute(f"TRUNCATE TABLE {table} CASCADE")
            dst.execute("TRUNCATE TABLE corpus_stats CASCADE")

            counts = {table: _copy_rows(src, dst, select, insert, json_cols) for table, select, insert, json_cols in COPY_SPECS}

            # Full-corpus counts & forum breakdown from source Postgres, including the excluded FJC rows
            full_counts = {
                "contracts": src.execute("SELECT count(*) FROM contract").fetchone()[0],
                "clauses": src.execute("SELECT count(*) FROM clause_instance").fetchone()[0],
                "disputes": src.execute("SELECT count(*) FROM dispute").fetchone()[0],
                "excluded_fjc_disputes": plan["excluded_fjc_disputes"],
            }
            forum_rows = src.execute(
                """SELECT CASE WHEN forum LIKE 'D:%' THEN 'FJC Federal District Courts' ELSE forum END AS grp, count(*)
                   FROM dispute GROUP BY grp ORDER BY count(*) DESC LIMIT 10"""
            ).fetchall()
            dispute_forums = [{"forum": r[0], "count": int(r[1])} for r in forum_rows]

            dst.execute(
                "INSERT INTO corpus_stats (key, value) VALUES (%s, %s), (%s, %s)",
                ("counts", Jsonb(full_counts), "dispute_forums", Jsonb(dispute_forums)),
            )

            # Advance sequences past explicit IDs; an empty table yields next id 1
            for tbl in SEQUENCE_TABLES:
                dst.execute(
                    f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), "
                    f"GREATEST((SELECT max(id) FROM {tbl}), 1), (SELECT max(id) FROM {tbl}) IS NOT NULL)"
                )

            # Lock down PostgREST public exposure via RLS (server connects as postgres role). ALTER TABLE needs ownership, so
            # only tables still lacking RLS are altered: a non-owner login (the hosted migration login) passes when the owner
            # has already enabled it, and fails closed, rolling back the whole load, when a table is still exposed.
            for tbl in RLS_TABLES:
                if not dst.execute("SELECT relrowsecurity FROM pg_class WHERE oid = %s::regclass", (tbl,)).fetchone()[0]:
                    dst.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY")

            dst.commit()
            db_size = dst.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
            print(f"Target Supabase DB size: {db_size}")
            return counts


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=DEFAULT_SOURCE, help="local source database URL (default: DATABASE_URL or the local quantify DB)")
    ap.add_argument(
        "--target",
        default=None,
        help="hosted destination URL; defaults to the SUPABASE_POOLER_URL environment variable (set via Doppler). No .env file is read.",
    )
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="size the export from the local source only (the default)")
    mode.add_argument("--execute", action="store_true", help="write to the hosted destination; requires --i-have-explicit-go")
    ap.add_argument("--i-have-explicit-go", action="store_true", help="the second explicit user go required by --execute")
    args = ap.parse_args(argv)

    if args.execute and not args.i_have_explicit_go:
        raise SystemExit("--execute needs --i-have-explicit-go; refusing to write to the hosted destination")
    if not args.execute:
        with psycopg.connect(args.source, connect_timeout=5) as src:
            register_vector(src)
            plan = plan_export(src)
        print(json.dumps(plan, indent=2))
        if not plan["within_budget"]:
            raise SystemExit(f"estimated export {plan['total_estimated_bytes']} bytes exceeds {MAX_EXPORT_BYTES}")
        return

    target = args.target or os.getenv("SUPABASE_POOLER_URL")
    if not target:
        raise SystemExit("Provide --target or set SUPABASE_POOLER_URL via Doppler (no .env file is read)")
    # Migrations/bulk load use session pooler (:5432) rather than transaction pooler (:6543)
    target = target.replace(":6543/", ":5432/")
    refuse_same_database(args.source, target)
    counts = migrate_data(args.source, target)
    print("Migrated row counts:", json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
