"""Migrate Quantify schema (0001-0005) and demo subset from local Postgres to Supabase Postgres.

Fits comfortably inside Supabase's 500 MB free tier by copying all CUAD contracts,
wording-family patterns + centroids, pattern-member clauses, estimates, non-FJC
disputes (ASBCA/CourtListener), the 18 review-queue attributions + severity bands,
and precomputed full-corpus summary counts in `corpus_stats`.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
DEFAULT_SOURCE = os.getenv("DATABASE_URL", "postgresql://quantify:quantify@localhost:5432/quantify")


def apply_migrations(dst: psycopg.Connection) -> list[str]:
    dst.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
    )
    applied = {r[0] for r in dst.execute("SELECT name FROM schema_migrations").fetchall()}
    ran = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if path.name in applied:
            continue
        dst.execute(path.read_text(encoding="utf-8"))
        dst.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
        ran.append(path.name)
    dst.commit()
    return ran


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
    with psycopg.connect(src_url, connect_timeout=5) as src, psycopg.connect(dst_url, connect_timeout=15) as dst:
        ran = apply_migrations(dst)
        print(f"Applied migrations: {ran or 'none (up to date)'}")
        register_vector(src)
        register_vector(dst)

        # Clear in reverse FK order for idempotent re-runs
        for tbl in (
            "flag",
            "dispute_severity",
            "attribution",
            "dispute_contract",
            "dispute",
            "estimate",
            "clause_pattern_member",
            "clause_pattern",
            "clause_instance",
            "contract_relation",
            "contract",
            "source",
            "corpus_stats",
        ):
            dst.execute(f"TRUNCATE TABLE {tbl} RESTART IDENTITY CASCADE")

        counts: dict[str, int] = {}

        counts["source"] = _copy_rows(
            src,
            dst,
            "SELECT id, kind, ref, retrieved_at, licence, reliability FROM source ORDER BY id",
            "INSERT INTO source (id, kind, ref, retrieved_at, licence, reliability) VALUES (%s,%s,%s,%s,%s,%s)",
        )
        counts["contract"] = _copy_rows(
            src,
            dst,
            """SELECT id, source_id, external_id, title, effective_date, term_months, end_date,
                      termination_reason, observation_start, observation_end, history_known,
                      size_band, industry, governing_law, party_type, is_corpus
               FROM contract ORDER BY id""",
            """INSERT INTO contract (id, source_id, external_id, title, effective_date, term_months, end_date,
                      termination_reason, observation_start, observation_end, history_known,
                      size_band, industry, governing_law, party_type, is_corpus)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        )
        counts["clause_instance"] = _copy_rows(
            src,
            dst,
            """SELECT DISTINCT c.id, c.contract_id, c.position, c.heading, c.text, c.text_hash,
                               c.span_start, c.span_end, c.clause_type, c.embedding
               FROM clause_instance c
               WHERE c.id IN (
                   SELECT clause_instance_id FROM clause_pattern_member
                   UNION
                   SELECT clause_instance_id FROM attribution WHERE clause_instance_id IS NOT NULL
               )
               ORDER BY c.id""",
            """INSERT INTO clause_instance (id, contract_id, position, heading, text, text_hash,
                      span_start, span_end, clause_type, embedding)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        )
        counts["clause_pattern"] = _copy_rows(
            src,
            dst,
            "SELECT pattern_id, version, label, clause_type, centroid FROM clause_pattern ORDER BY pattern_id, version",
            "INSERT INTO clause_pattern (pattern_id, version, label, clause_type, centroid) VALUES (%s,%s,%s,%s,%s)",
        )
        counts["clause_pattern_member"] = _copy_rows(
            src,
            dst,
            "SELECT clause_instance_id, pattern_id, pattern_version, similarity FROM clause_pattern_member",
            "INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity) VALUES (%s,%s,%s,%s)",
        )
        counts["estimate"] = _copy_rows(
            src,
            dst,
            """SELECT id, pattern_id, pattern_version, stratum, model_run, metric, mean, lo, hi,
                      interval_level, covariates_adjusted, created_at, detail
               FROM estimate ORDER BY id""",
            """INSERT INTO estimate (id, pattern_id, pattern_version, stratum, model_run, metric, mean, lo, hi,
                      interval_level, covariates_adjusted, created_at, detail)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            json_cols=(3, 12),
        )
        counts["dispute"] = _copy_rows(
            src,
            dst,
            """SELECT id, source_id, forum, docket, filed_date, terminated_date, nature_of_suit, decision_text
               FROM dispute
               WHERE forum NOT LIKE 'D:%%'
                  OR id IN (SELECT dispute_id FROM attribution)
               ORDER BY id""",
            """INSERT INTO dispute (id, source_id, forum, docket, filed_date, terminated_date, nature_of_suit, decision_text)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        )
        counts["attribution"] = _copy_rows(
            src,
            dst,
            """SELECT id, dispute_id, clause_instance_id, role, judge_type, evidence_text,
                      evidence_start, evidence_end, confidence, created_by, status, created_at
               FROM attribution ORDER BY id""",
            """INSERT INTO attribution (id, dispute_id, clause_instance_id, role, judge_type, evidence_text,
                      evidence_start, evidence_end, confidence, created_by, status, created_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        )
        counts["dispute_severity"] = _copy_rows(
            src,
            dst,
            "SELECT id, dispute_id, band, score, confidence, model, created_at FROM dispute_severity ORDER BY id",
            "INSERT INTO dispute_severity (id, dispute_id, band, score, confidence, model, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        )

        # Capture full-corpus counts & forum breakdown from source Postgres
        full_counts = {
            "contracts": src.execute("SELECT count(*) FROM contract").fetchone()[0],
            "clauses": src.execute("SELECT count(*) FROM clause_instance").fetchone()[0],
            "disputes": src.execute("SELECT count(*) FROM dispute").fetchone()[0],
        }
        forum_rows = src.execute(
            """SELECT CASE WHEN forum LIKE 'D:%%' THEN 'FJC Federal District Courts' ELSE forum END AS grp, count(*)
               FROM dispute GROUP BY grp ORDER BY count(*) DESC LIMIT 10"""
        ).fetchall()
        dispute_forums = [{"forum": r[0], "count": int(r[1])} for r in forum_rows]

        dst.execute(
            "INSERT INTO corpus_stats (key, value) VALUES (%s, %s), (%s, %s)",
            ("counts", Jsonb(full_counts), "dispute_forums", Jsonb(dispute_forums)),
        )

        # Advance sequences past explicit IDs
        for tbl in ("source", "contract", "clause_instance", "dispute", "attribution", "estimate", "dispute_severity"):
            dst.execute(
                f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE((SELECT max(id) FROM {tbl}), 1), true)"
            )

        # Lock down PostgREST public exposure via RLS (server connects as postgres role)
        for tbl in (
            "source", "contract", "contract_relation", "clause_instance", "clause_pattern",
            "clause_pattern_member", "dispute", "dispute_contract", "attribution", "outcome",
            "estimate", "flag", "jobs", "dispute_severity", "corpus_stats", "schema_migrations",
        ):
            dst.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY")

        dst.commit()
        db_size = dst.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
        print(f"Target Supabase DB size: {db_size}")
        return counts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=DEFAULT_SOURCE)
    ap.add_argument("--target", default=None)
    args = ap.parse_args()
    target = args.target or os.getenv("SUPABASE_POOLER_URL") or dotenv_values(".env.supabase").get("SUPABASE_POOLER_URL")
    if not target:
        raise SystemExit("Provide --target or set SUPABASE_POOLER_URL in .env.supabase")
    # Migrations/bulk load use session pooler (:5432) rather than transaction pooler (:6543)
    target = target.replace(":6543/", ":5432/")
    counts = migrate_data(args.source, target)
    print("Migrated row counts:", json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
