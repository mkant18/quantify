"""Idempotent end-to-end rebuild of the unified US corporate graph.

migrate -> load_all.run(US) -> opinion clauses -> litigation research import (researched contracts -> history 'partial')
-> embed (hosted 0.6B, cache-first) -> patterns, denominators, estimates -> model review of old-graph attributions (cached)
-> merge the approved ones -> report.

Every run snapshots per-table row counts and content checksums before and after. --check-idempotent runs the whole
pipeline twice and fails unless the second run changed 0 rows and made 0 paid embedding calls.

Run:
    uv run python -m pipeline.rebuild_graph --dry-run-cost
    uv run python -m pipeline.rebuild_graph --check-idempotent --report docs/evidence/2026-12-11-unified-graph/rebuild_report.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline import config, spend
from pipeline.link.review_old_attributions import REVIEWS_PATH, GatewayReviewer
from pipeline.verify.graph_invariants import QUOTE_LEADING_JUNK, QUOTE_NARRATIVE_MARKER

log = logging.getLogger(__name__)

OLD_ATTRIBUTIONS_PATH = config.DATA_DIR / "derived" / "old_graph_attributions.json"
LITIGATION_RESEARCH_DIR = config.REPO_ROOT / "docs" / "research" / "litigation-2026-12-03"
PATTERN_VERSION = 1

# table -> (row expression, FROM clause). Serial ids and timestamps are excluded so that an idempotent rerun hashes equal.
SNAPSHOT_TABLES: dict[str, str] = {
    "source": "(kind, ref, licence)",
    "contract": "(source_id, external_id, title, contract_origin, is_corpus, history_known)",
    "clause_instance": "(contract_id, position, text_hash, clause_type, embed_model, md5(embedding::text))",
    "clause_pattern": "(pattern_id, version, label, clause_type, embed_model, md5(centroid::text))",
    "clause_pattern_member": "(clause_instance_id, pattern_id, pattern_version, similarity::text)",
    "dispute": "(source_id, forum, docket, md5(coalesce(decision_text, '')), docket_aliases::text)",
    "dispute_contract": "(dispute_id, contract_id)",
    "attribution": "(dispute_id, clause_instance_id, role, judge_type, evidence_text, evidence_start, evidence_end, created_by, status, evidence_grade)",
    "outcome": "(dispute_id, mode, amount::text, amount_status, currency, basis)",
    "estimate": "(pattern_id, pattern_version, model_run, metric, mean, lo, hi, interval_level, detail::text)",
    "pattern_denominator": (
        "(pattern_id, pattern_version, disputed_contracts, undisputed_contracts, total_observed_contracts, "
        "contract_years_observed, dedup_dropped_contracts, n_full_contract, n_opinion_excerpt, n_history_unknown, "
        "n_history_partial, years_imputed, rate_eligible)"
    ),
    "ingest_audit": "(run_id, source_kind, raw_count, loaded_count, rejected_count, rejection_reasons::text)",
    "embed_cache": "(embed_model, text_hash, dim)",
}


def snapshot(conn) -> dict[str, dict[str, Any]]:
    """Row count and md5 of the ordered row text for every key table."""
    out = {}
    for table, expr in SNAPSHOT_TABLES.items():
        rows, digest = conn.execute(
            f"SELECT count(*), md5(coalesce(string_agg(r, E'\\n' ORDER BY r), '')) FROM (SELECT {expr}::text AS r FROM {table}) s"
        ).fetchone()
        out[table] = {"rows": rows, "md5": digest}
    return out


def diff_snapshots(before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Tables whose row count or content checksum differ; a table present in only one snapshot is a diff."""
    diffs = []
    for table in sorted(set(before) | set(after)):
        b, a = before.get(table), after.get(table)
        if b != a:
            diffs.append({
                "table": table,
                "rows_before": b["rows"] if b else None,
                "rows_after": a["rows"] if a else None,
                "md5_before": b["md5"] if b else None,
                "md5_after": a["md5"] if a else None,
            })
    return diffs


def attribution_content_hash(dispute_ref: str, clause_text_hash: str, role: str, evidence_text: str) -> str:
    return hashlib.sha256("\x1f".join((dispute_ref, clause_text_hash, role, evidence_text)).encode("utf-8")).hexdigest()


def load_old_attributions(path: Path = OLD_ATTRIBUTIONS_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        log.warning("no old-graph attribution export at %s; merging 0", path)
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _unmatched(row: dict[str, Any], reason: str) -> dict[str, Any]:
    return {"attribution_id": row.get("attribution_id"), "dispute_ref": row.get("dispute_ref"), "reason": reason}


def merge_old_attributions(conn, rows: list[dict[str, Any]], reviews: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Re-attach exported old-graph attributions to the rebuilt graph; every row ends up inserted, present or reported.

    A row is merged only if it resolves deterministically (review_old_attributions.resolve: dispute by (source.kind, docket),
    clause by text_hash, evidence equal to the rebuilt decision_text span byte for byte), passes quote hygiene, AND a review
    model approved it (`reviews`, keyed by content hash). It is inserted with the reviewer's role as judge_type 'model',
    evidence_grade 'model_inferred', status 'proposed' (never promoted), created_by '<original>+review:<model>:<prompt>', and no
    dispute_contract link is created (I4). Earlier merges of these rows that the current reviews do not approve are removed."""
    from pipeline.link.review_old_attributions import PROMPT_VERSION, approved, resolve

    reviews = reviews or {}
    seen: set[str] = set()
    report: dict[str, Any] = {"input": len(rows), "duplicates_in_file": 0, "inserted": 0, "already_present": 0,
                              "removed_stale": 0, "unmatched": []}
    keep: set[tuple] = set()
    origins = sorted({row["created_by"] for row in rows})
    for row in rows:
        digest = attribution_content_hash(row["dispute_ref"], row["clause_text_hash"], row["role"], row["evidence_text"])
        if digest in seen:
            report["duplicates_in_file"] += 1
            continue
        seen.add(digest)
        res = resolve(conn, row)
        if not res["ok"]:
            report["unmatched"].append(_unmatched(row, res["reason"]))
            continue
        text = row["evidence_text"]
        if re.search(QUOTE_LEADING_JUNK, text) or QUOTE_NARRATIVE_MARKER in text:
            report["unmatched"].append(_unmatched(row, "fails_quote_hygiene"))
            continue
        review = reviews.get(digest)
        if review is None:
            report["unmatched"].append(_unmatched(row, "pending_model_review"))
            continue
        if not approved(review):
            report["unmatched"].append(_unmatched(row, "model_rejected"))
            continue
        created_by = f"{row['created_by']}+review:{review['model']}:{PROMPT_VERSION}"
        key = (res["dispute_id"], res["clause_id"], review["role"], row["evidence_start"], row["evidence_end"], created_by)
        keep.add(key)
        cur = conn.execute(
            """INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, evidence_text, evidence_start,
                                      evidence_end, confidence, created_by, status, evidence_grade)
               VALUES (%s,%s,%s,'model',%s,%s,%s,%s,%s,'proposed','model_inferred') ON CONFLICT DO NOTHING""",
            (res["dispute_id"], res["clause_id"], review["role"], text, row["evidence_start"], row["evidence_end"],
             review["confidence"], created_by),
        )
        report["inserted" if cur.rowcount else "already_present"] += 1
    # Remove unreviewed merges (created_by exactly an original tag) and reviewed merges the current verdicts no longer approve.
    for origin in origins:
        stale = conn.execute(
            """SELECT id, dispute_id, clause_instance_id, role, evidence_start, evidence_end, created_by FROM attribution
               WHERE judge_type = 'model' AND (created_by = %s OR created_by LIKE %s)""",
            (origin, origin.replace("%", r"\%").replace("_", r"\_") + "+review:%"),
        ).fetchall()
        drop = [r[0] for r in stale if tuple(r[1:]) not in keep]
        if drop:
            conn.execute("DELETE FROM attribution WHERE id = ANY(%s)", (drop,))
            report["removed_stale"] += len(drop)
    return report


def run_once(conn, args: argparse.Namespace, run_id: str, embedder, reviewer=None) -> dict[str, Any]:
    """One full pass of the pipeline; every stage commits so a halted run resumes from the DB and the embed cache.
    `embedder` is shared by the embed and pattern stages, so one cap and one paid-call count cover both. `reviewer` reviews
    old-graph attributions not yet in the review cache (None: cached verdicts only, unreviewed rows stay out)."""
    from pipeline.extract.opinion_clauses import mine_disputes
    from pipeline.ingest import load_all
    from pipeline.ingest.migrate import migrate
    from pipeline.link.build_patterns_offline import build_all
    from pipeline.link.review_old_attributions import review_old_attributions
    from pipeline.models.embed_gateway import embed_clauses

    stages: dict[str, Any] = {}
    stages["migrate"] = migrate(conn)
    conn.commit()
    results = load_all.run(conn, run_id=run_id, jurisdiction="US")
    conn.commit()
    stages["load"] = {
        r.source_kind: {"raw": r.raw_count, "loaded": r.loaded_count, "rejected": r.rejected_count} for r in results
    }
    stages["opinion_clauses"] = mine_disputes(conn, limit=args.mine_limit)
    conn.commit()
    subprocess.run(
        [sys.executable, "-m", "pipeline.ingest.litigation_research", "--directory", str(args.research_dir), "--remap-by-external-id"],
        cwd=config.REPO_ROOT, check=True,
    )
    stages["embed"] = embed_clauses(conn, embedder)
    conn.commit()
    stages["patterns"] = build_all(conn, embedder, version=PATTERN_VERSION)
    stages["embedder_stats"] = dict(embedder.stats)
    old_rows = load_old_attributions(args.old_attributions)
    review = review_old_attributions(conn, old_rows, reviewer=reviewer, cache_path=args.review_cache)
    stages["old_attribution_review"] = {k: review[k] for k in ("model", "prompt_version", "counts", "paid_calls", "usd", "rows")}
    stages["old_attributions"] = merge_old_attributions(conn, old_rows, review["verdicts"])
    conn.commit()
    return stages


@contextmanager
def metered_run():
    """Run inside spend.run with the Postgres ledger, so every http_attempt reserves against the monthly cap. Yields a factory
    for the run's embedder; each pass gets its own, capped at cap_usd (default SPEND_CAP_USD)."""
    from pipeline.models.embed_gateway import GatewayEmbedder

    with spend.run("rebuild_graph", spend.Ledger.postgres(config.DATABASE_URL)):
        yield lambda conn, cap_usd: GatewayEmbedder(conn, cap_usd=cap_usd)


def default_run_id() -> str:
    return "rebuild-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-id", default=None, help="ingest_audit run id (default: rebuild-<utc timestamp>)")
    ap.add_argument("--report", type=Path, help="JSON report output path")
    ap.add_argument("--dry-run-cost", action="store_true", help="print the embedding cost estimate and exit; no paid call")
    ap.add_argument("--check-idempotent", action="store_true", help="run twice; fail unless the second run changes 0 rows and makes 0 paid calls")
    ap.add_argument("--cap-usd", type=float, default=None, help="embedding spend cap for this run")
    ap.add_argument("--mine-limit", type=int, default=1_000_000)
    ap.add_argument("--research-dir", type=Path, default=LITIGATION_RESEARCH_DIR)
    ap.add_argument("--old-attributions", type=Path, default=OLD_ATTRIBUTIONS_PATH)
    ap.add_argument("--review-cache", type=Path, default=REVIEWS_PATH)
    ap.add_argument("--review-cap-usd", type=float, default=0.75, help="spend cap for the old-attribution review model")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    from pipeline.db import connect

    run_id = args.run_id or default_run_id()
    with connect() as conn:
        if args.dry_run_cost:
            from pipeline.ingest.migrate import migrate
            from pipeline.models.embed_gateway import dry_run_cost

            migrate(conn)
            conn.commit()
            estimate = dry_run_cost(conn)
            print(json.dumps(estimate, indent=2))
            return 0 if estimate["under_cap"] else 1

        from pipeline.ingest.migrate import migrate, missing_indexes

        migrate(conn)  # the snapshot reads columns that a pending migration may add
        conn.commit()
        if missing := missing_indexes(conn):  # fail in seconds, not at the first ON CONFLICT that needs the index
            raise SystemExit(f"schema drift: indexes declared by applied migrations are missing: {missing}; recreate them first")
        report: dict[str, Any] = {"run_id": run_id, "snapshot_before": snapshot(conn)}
        with metered_run() as embedder_for:
            report["first_run"] = run_once(conn, args, run_id, embedder_for(conn, args.cap_usd),
                                           GatewayReviewer(cap_usd=args.review_cap_usd))
            report["snapshot_after"] = snapshot(conn)
            ok = True
            if args.check_idempotent:
                report["second_run"] = run_once(conn, args, run_id, embedder_for(conn, args.cap_usd),
                                                GatewayReviewer(cap_usd=args.review_cap_usd))
                report["snapshot_after_second"] = snapshot(conn)
                report["idempotency_diffs"] = diff_snapshots(report["snapshot_after"], report["snapshot_after_second"])
                report["second_run_paid_calls"] = (report["second_run"]["embedder_stats"]["paid_calls"]
                                                   + report["second_run"]["old_attribution_review"]["paid_calls"])
                ok = not report["idempotency_diffs"] and report["second_run_paid_calls"] == 0
        report["pass"] = ok

    text = json.dumps(report, indent=2, default=str)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
