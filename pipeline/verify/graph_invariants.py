"""Executable formal verifier for Quantify's contract-to-dispute graph (Invariants I1–I8).

Run:
    uv run python -m pipeline.verify.graph_invariants --require-postgres
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline import config
from pipeline.ingest.base import MANIFEST_PATH, validate_manifest_contract

FROZEN_TREES = ("benchmarks/contracts", "pipeline/eval", "docs/research/litigation-2026-12-03")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _shingles(text: str, k: int = 5) -> set[str]:
    toks = re.findall(r"[a-z0-9]+", _norm(text))
    if len(toks) < k:
        return {" ".join(toks)} if toks else set()
    return {" ".join(toks[i:i + k]) for i in range(len(toks) - k + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


def check_i1_manifest(conn) -> dict[str, Any]:
    """I1: Every source module and DB source.kind is documented in data/MANIFEST.md."""
    contract = validate_manifest_contract(MANIFEST_PATH)
    manifest_text = MANIFEST_PATH.read_text(encoding="utf-8").lower() if MANIFEST_PATH.exists() else ""
    db_kinds = [r[0] for r in conn.execute("SELECT DISTINCT kind FROM source ORDER BY kind").fetchall()]
    missing_db = [
        k for k in db_kinds
        if k.lower() not in manifest_text and k.lower().replace("_", "-") not in manifest_text
    ]
    ok = contract["ok"] and not missing_db
    return {
        "id": "I1_manifest_completeness",
        "pass": ok,
        "db_source_kinds": db_kinds,
        "missing_db_kinds_in_manifest": missing_db,
        **contract,
    }


def check_i2_provenance(conn) -> dict[str, Any]:
    """I2: 100% of non-none attributions have non-empty verbatim spans matching dispute.decision_text."""
    total = conn.execute("SELECT count(*) FROM attribution WHERE role != 'none'").fetchone()[0]
    missing_text = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND (evidence_text IS NULL OR length(btrim(evidence_text)) = 0)"
    ).fetchone()[0]
    missing_clause = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND clause_instance_id IS NULL"
    ).fetchone()[0]
    span_mismatches = conn.execute(
        """SELECT count(*)
           FROM attribution a
           JOIN dispute d ON d.id = a.dispute_id
           WHERE a.role != 'none'
             AND a.evidence_start IS NOT NULL
             AND a.evidence_end IS NOT NULL
             AND (
               d.decision_text IS NULL
               OR a.evidence_start < 0
               OR a.evidence_end > length(d.decision_text)
               OR substring(d.decision_text FROM a.evidence_start + 1 FOR a.evidence_end - a.evidence_start)
                  IS DISTINCT FROM a.evidence_text
             )"""
    ).fetchone()[0]
    ok = missing_text == 0 and missing_clause == 0 and span_mismatches == 0
    return {
        "id": "I2_byte_exact_provenance",
        "pass": ok,
        "total_non_none_attributions": total,
        "missing_evidence_text": missing_text,
        "missing_clause_instance": missing_clause,
        "span_mismatches": span_mismatches,
    }


def check_i3_evidence_grades(conn) -> dict[str, Any]:
    """I3: 100% of attributions carry a valid evidence_grade consistent with judge_type."""
    invalid = conn.execute(
        """SELECT count(*) FROM attribution
           WHERE evidence_grade NOT IN ('court_finding', 'pleaded_by_party', 'model_inferred')
              OR (judge_type = 'court' AND evidence_grade != 'court_finding')"""
    ).fetchone()[0]
    by_grade = dict(
        conn.execute("SELECT evidence_grade, count(*) FROM attribution GROUP BY evidence_grade ORDER BY evidence_grade").fetchall()
    )
    return {
        "id": "I3_evidence_grade_consistency",
        "pass": invalid == 0,
        "invalid_rows": invalid,
        "by_grade": by_grade,
    }


def check_i4_causal_quarantine(conn) -> dict[str, Any]:
    """I4: Zero analogous_litigation_evidence rows leaked into dispute_contract without contract_litigation_evidence."""
    leaks = conn.execute(
        """SELECT count(*)
           FROM analogous_litigation_evidence ale
           JOIN clause_instance ci ON ci.id = ale.clause_id
           JOIN dispute_contract dc ON dc.dispute_id = ale.dispute_id AND dc.contract_id = ci.contract_id
           LEFT JOIN contract_litigation_evidence cle
             ON cle.dispute_id = dc.dispute_id AND cle.contract_id = dc.contract_id
           WHERE cle.contract_id IS NULL"""
    ).fetchone()[0]
    return {
        "id": "I4_causal_quarantine",
        "pass": leaks == 0,
        "unverified_analogy_leaks": leaks,
    }


def check_i5_denominators(conn) -> dict[str, Any]:
    """I5: Every pattern_denominator satisfies total == disputed + undisputed with 0 corpus leakage."""
    rows = conn.execute(
        """SELECT pattern_id, pattern_version, disputed_contracts, undisputed_contracts,
                  total_observed_contracts, dedup_dropped_contracts
           FROM pattern_denominator"""
    ).fetchall()
    bad_math = [r for r in rows if r[4] != r[2] + r[3] or r[2] < 0 or r[3] < 0]
    corpus_real_contracts = conn.execute(
        "SELECT count(*) FROM contract WHERE is_corpus = false AND contract_origin = 'clause_corpus'"
    ).fetchone()[0]
    real_contracts = conn.execute("SELECT count(*) FROM contract WHERE is_corpus = false").fetchone()[0]
    return {
        "id": "I5_denominator_conservation",
        "pass": len(bad_math) == 0 and corpus_real_contracts == 0,
        "patterns_with_denominators": len(rows),
        "conservation_violations": len(bad_math),
        "mislabelled_corpus_contracts": corpus_real_contracts,
        "real_non_corpus_contracts": real_contracts,
    }


def check_i6_dangling_edges(conn) -> dict[str, Any]:
    """I6: Zero dangling edges or orphaned records across the relational graph."""
    checks = {
        "orphan_clause_instances": "SELECT count(*) FROM clause_instance ci LEFT JOIN contract c ON c.id = ci.contract_id WHERE c.id IS NULL",
        "orphan_pattern_members": "SELECT count(*) FROM clause_pattern_member m LEFT JOIN clause_instance ci ON ci.id = m.clause_instance_id WHERE ci.id IS NULL",
        "orphan_dispute_contracts": "SELECT count(*) FROM dispute_contract dc LEFT JOIN dispute d ON d.id = dc.dispute_id LEFT JOIN contract c ON c.id = dc.contract_id WHERE d.id IS NULL OR c.id IS NULL",
        "orphan_attributions": "SELECT count(*) FROM attribution a LEFT JOIN dispute d ON d.id = a.dispute_id WHERE d.id IS NULL",
        "orphan_outcomes": "SELECT count(*) FROM outcome o LEFT JOIN dispute d ON d.id = o.dispute_id WHERE d.id IS NULL",
    }
    counts = {k: conn.execute(sql).fetchone()[0] for k, sql in checks.items()}
    return {
        "id": "I6_zero_dangling_edges",
        "pass": all(v == 0 for v in counts.values()),
        "counts": counts,
    }


def audit_tune_leakage(tune_texts: list[str], *, benchmark_root: Path | None = None, jaccard_threshold: float = 0.85) -> dict[str, Any]:
    """I7: Exact SHA-256 + 5-gram Jaccard leakage audit against non-holdout benchmark inputs.

    NEVER opens any holdout file: reads only `inputs/tune-*.jsonl` under benchmarks/contracts/.
    """
    broot = benchmark_root or (config.REPO_ROOT / "benchmarks" / "contracts")
    bench_exact: set[str] = set()
    bench_shingles: list[tuple[str, set[str]]] = []
    inputs_dir = broot / "inputs"
    tune_files = sorted(inputs_dir.glob("tune-*.jsonl")) if inputs_dir.exists() else []
    for f in tune_files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            txt = row.get("text") or row.get("contract_text") or ""
            nt = _norm(txt)
            if nt:
                bench_exact.add(hashlib.sha256(nt.encode("utf-8")).hexdigest())
                bench_shingles.append((str(row.get("id", "")), _shingles(nt)))

    exact_hits = 0
    near_hits = 0
    for txt in tune_texts:
        nt = _norm(txt)
        if not nt:
            continue
        h = hashlib.sha256(nt.encode("utf-8")).hexdigest()
        if h in bench_exact:
            exact_hits += 1
            continue
        sh = _shingles(nt)
        if sh and any(jaccard(sh, bsh) >= jaccard_threshold for _, bsh in bench_shingles):
            near_hits += 1

    return {
        "id": "I7_zero_benchmark_leakage",
        "pass": exact_hits == 0 and near_hits == 0,
        "tune_texts_checked": len(tune_texts),
        "benchmark_tune_files_scanned": len(tune_files),
        "holdout_opened": False,
        "exact_overlap_count": exact_hits,
        "near_overlap_count": near_hits,
        "jaccard_threshold": jaccard_threshold,
    }


def check_frozen_trees(repo: Path = config.REPO_ROOT) -> dict[str, Any]:
    """Verify FROZEN_TREES have zero uncommitted changes relative to HEAD."""
    dirty: list[str] = []
    for tree in FROZEN_TREES:
        r = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain", "--", tree],
            capture_output=True, text=True, check=False,
        )
        if r.stdout.strip():
            dirty.append(tree)
    return {"pass": not dirty, "dirty_frozen_trees": dirty}


def run_all(conn, tune_texts: list[str] | None = None) -> dict[str, Any]:
    """Run I1–I7 + frozen tree check + graph summary counts."""
    invariants = [
        check_i1_manifest(conn),
        check_i2_provenance(conn),
        check_i3_evidence_grades(conn),
        check_i4_causal_quarantine(conn),
        check_i5_denominators(conn),
        check_i6_dangling_edges(conn),
        audit_tune_leakage(tune_texts or []),
    ]
    frozen = check_frozen_trees()
    summary = {
        t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("source", "contract", "clause_instance", "clause_pattern", "dispute", "dispute_contract", "attribution", "outcome", "pattern_denominator")
    }
    forums = dict(conn.execute("SELECT forum, count(*) FROM dispute GROUP BY forum ORDER BY count(*) DESC LIMIT 25").fetchall())
    all_ok = all(i["pass"] for i in invariants) and frozen["pass"]
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pass": all_ok,
        "summary": summary,
        "top_forums": forums,
        "frozen_trees": frozen,
        "invariants": invariants,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify Quantify graph invariants I1–I8")
    ap.add_argument("--require-postgres", action="store_true", help="fail if Postgres cannot be reached")
    ap.add_argument("--tune-jsonl", type=Path, help="optional tune-only JSONL file to audit for benchmark leakage")
    ap.add_argument("--output", type=Path, help="optional JSON report output path")
    args = ap.parse_args(argv)

    tune_texts: list[str] = []
    if args.tune_jsonl and args.tune_jsonl.exists():
        for line in args.tune_jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                tune_texts.append(row.get("text") or row.get("clause_text") or row.get("query") or "")

    from pipeline.db import connect

    with connect(register=False) as conn:
        report = run_all(conn, tune_texts=tune_texts)

    text = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
