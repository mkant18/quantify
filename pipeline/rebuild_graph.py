"""Idempotent end-to-end rebuild of the unified US corporate graph.

migrate -> load_all.run(US) -> opinion clauses -> litigation research import -> embed (hosted 0.6B, cache-first)
-> patterns, denominators, estimates -> merge old-graph attributions -> report.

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
        "years_imputed, rate_eligible)"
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


def merge_old_attributions(conn, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Re-attach exported old-graph attributions to the rebuilt graph; every row ends up inserted, present or reported.

    A dispute is matched by (source.kind, docket), a clause by text_hash, and the evidence must equal the rebuilt
    decision_text span byte for byte. Status and evidence_grade are copied, never promoted, and no dispute_contract
    link is created (I4)."""
    seen: set[str] = set()
    report: dict[str, Any] = {"input": len(rows), "duplicates_in_file": 0, "inserted": 0, "already_present": 0, "unmatched": []}
    for row in rows:
        digest = attribution_content_hash(row["dispute_ref"], row["clause_text_hash"], row["role"], row["evidence_text"])
        if digest in seen:
            report["duplicates_in_file"] += 1
            continue
        seen.add(digest)
        kind, _, docket = row["dispute_ref"].partition(":")
        if not docket:
            report["unmatched"].append(_unmatched(row, "malformed_dispute_ref"))
            continue
        disputes = conn.execute(
            """SELECT d.id, d.decision_text FROM dispute d JOIN source s ON s.id = d.source_id
               WHERE s.kind = %s AND (d.docket = %s OR %s = ANY(d.docket_aliases))
                 AND (%s::text IS NULL OR d.forum = %s)""",
            (kind, docket, docket, row.get("forum"), row.get("forum")),
        ).fetchall()
        if len(disputes) != 1:
            report["unmatched"].append(_unmatched(row, "dispute_not_found" if not disputes else "ambiguous_dispute"))
            continue
        dispute_id, decision_text = disputes[0]
        clauses = conn.execute(
            """SELECT ci.id, ci.clause_type FROM clause_instance ci JOIN contract c ON c.id = ci.contract_id
               WHERE ci.text_hash = %s AND NOT c.is_corpus ORDER BY ci.id""",
            (row["clause_text_hash"],),
        ).fetchall()
        if row.get("clause_type") and len(clauses) > 1:
            clauses = [c for c in clauses if c[1] == row["clause_type"]] or clauses
        if len(clauses) != 1:
            report["unmatched"].append(_unmatched(row, "clause_not_found" if not clauses else "ambiguous_clause"))
            continue
        clause_id = clauses[0][0]
        start, end, text = row.get("evidence_start"), row.get("evidence_end"), row["evidence_text"]
        if decision_text is None or start is None or end is None or decision_text[start:end] != text:
            report["unmatched"].append(_unmatched(row, "evidence_span_mismatch"))
            continue
        if re.search(QUOTE_LEADING_JUNK, text) or QUOTE_NARRATIVE_MARKER in text:
            report["unmatched"].append(_unmatched(row, "fails_quote_hygiene"))
            continue
        present = conn.execute(
            "SELECT 1 FROM attribution WHERE dispute_id = %s AND clause_instance_id = %s AND role = %s AND evidence_text = %s",
            (dispute_id, clause_id, row["role"], text),
        ).fetchone()
        if present:
            report["already_present"] += 1
            continue
        cur = conn.execute(
            """INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, evidence_text, evidence_start,
                                      evidence_end, confidence, created_by, status, evidence_grade)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (dispute_id, clause_id, row["role"], row["judge_type"], text, start, end, row.get("confidence"),
             row["created_by"], row["status"], row["evidence_grade"]),
        )
        report["inserted" if cur.rowcount else "already_present"] += 1
    return report


def run_once(conn, args: argparse.Namespace, run_id: str, embedder) -> dict[str, Any]:
    """One full pass of the pipeline; every stage commits so a halted run resumes from the DB and the embed cache.
    `embedder` is shared by the embed and pattern stages, so one cap and one paid-call count cover both."""
    from pipeline.extract.opinion_clauses import mine_disputes
    from pipeline.ingest import load_all
    from pipeline.ingest.migrate import migrate
    from pipeline.link.build_patterns_offline import build_all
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
    stages["old_attributions"] = merge_old_attributions(conn, load_old_attributions(args.old_attributions))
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

        report: dict[str, Any] = {"run_id": run_id, "snapshot_before": snapshot(conn)}
        with metered_run() as embedder_for:
            report["first_run"] = run_once(conn, args, run_id, embedder_for(conn, args.cap_usd))
            report["snapshot_after"] = snapshot(conn)
            ok = True
            if args.check_idempotent:
                report["second_run"] = run_once(conn, args, run_id, embedder_for(conn, args.cap_usd))
                report["snapshot_after_second"] = snapshot(conn)
                report["idempotency_diffs"] = diff_snapshots(report["snapshot_after"], report["snapshot_after_second"])
                report["second_run_paid_calls"] = report["second_run"]["embedder_stats"]["paid_calls"]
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
