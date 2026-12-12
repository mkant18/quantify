"""Executable formal verifier for Quantify's contract-to-dispute graph (Invariants I1–I9).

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

EXPECTED_EMBED_MODEL = "alibaba/qwen3-embedding-0.6b"
QUOTE_LEADING_JUNK = r"^[\s,.;:)\]]"
QUOTE_NARRATIVE_MARKER = "(R4, tab"
CORPUS_ORIGIN_CONSTRAINT = "contract_corpus_origin_check"

# Source kinds written by extractors and research loaders rather than by load_all; they are US-only by construction.
DERIVED_US_KINDS = frozenset({"opinion_excerpt_extractor", "contract_litigation_research", "analogous_litigation_research"})

DEFAULT_TUNE_JSONL = config.DATA_DIR / "derived" / "tune_only" / "tune_only_corpus.jsonl"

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


def _vacuous(n: int) -> dict[str, Any]:
    return {"reason": "vacuous"} if n == 0 else {}


def check_i1_manifest(conn) -> dict[str, Any]:
    """I1: valid module specs, no banned comments, and every DB source.kind is a US source (load_all.US_SOURCES or a
    derived US kind) that data/MANIFEST.md also documents. A manifest mention alone never admits a non-US kind."""
    from pipeline.ingest.load_all import US_SOURCES

    contract = validate_manifest_contract(MANIFEST_PATH)
    manifest_text = MANIFEST_PATH.read_text(encoding="utf-8").lower() if MANIFEST_PATH.exists() else ""
    db_kinds = [r[0] for r in conn.execute("SELECT DISTINCT kind FROM source ORDER BY kind").fetchall()]
    allowed = set(US_SOURCES) | DERIVED_US_KINDS
    disallowed = [k for k in db_kinds if k not in allowed]
    missing_db = [
        k for k in db_kinds
        if k not in DERIVED_US_KINDS and k.lower() not in manifest_text and k.lower().replace("_", "-") not in manifest_text
    ]
    ok = (
        contract["ok"] and contract["missing_spec"] == [] and not contract["banned_comments"]
        and not missing_db and not disallowed
    )
    return {
        "id": "I1_manifest_completeness",
        "pass": ok,
        "db_source_kinds": db_kinds,
        "missing_db_kinds_in_manifest": missing_db,
        "disallowed_source_kinds": disallowed,
        **contract,
    }


def check_i2_provenance(conn) -> dict[str, Any]:
    """I2: 100% of non-none attributions have non-empty verbatim spans matching dispute.decision_text, and no court-finding
    span carries residue (footnote bleed, trailing page number, citation fragment, case parenthetical, statute text)."""
    total = conn.execute("SELECT count(*) FROM attribution WHERE role != 'none'").fetchone()[0]
    missing_text = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND (evidence_text IS NULL OR length(btrim(evidence_text)) = 0)"
    ).fetchone()[0]
    missing_clause = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND clause_instance_id IS NULL"
    ).fetchone()[0]
    null_spans = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND (evidence_start IS NULL OR evidence_end IS NULL)"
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
    leading_junk = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND evidence_text ~ %s", (QUOTE_LEADING_JUNK,)
    ).fetchone()[0]
    narrative_spans = conn.execute(
        "SELECT count(*) FROM attribution WHERE role != 'none' AND position(%s in evidence_text) > 0",
        (QUOTE_NARRATIVE_MARKER,),
    ).fetchone()[0]
    hygiene_violations = leading_junk + narrative_spans
    residue_spans, residue_by_reason, residue_first_ids = _span_residue(conn)
    ok = (
        total > 0 and missing_text == 0 and missing_clause == 0 and null_spans == 0
        and span_mismatches == 0 and hygiene_violations == 0 and residue_spans == 0
    )
    return {
        "id": "I2_byte_exact_provenance",
        "pass": ok,
        **_vacuous(total),
        "total_non_none_attributions": total,
        "leading_punctuation_spans": leading_junk,
        "narrative_marker_spans": narrative_spans,
        "missing_evidence_text": missing_text,
        "missing_clause_instance": missing_clause,
        "null_span_attributions": null_spans,
        "span_mismatches": span_mismatches,
        "residue_spans": residue_spans,
        "residue_by_reason": residue_by_reason,
        "residue_first_attribution_ids": residue_first_ids,
    }


RESIDUE_SQL = """SELECT id, evidence_text FROM attribution
                 WHERE role != 'none' AND evidence_grade = 'court_finding' ORDER BY id"""
RESIDUE_FETCH = 500


def _span_residue(conn) -> tuple[int, dict[str, int], list[int]]:
    """Run the pure residue rule over every court-finding span: (count, count by reason, first offending ids in id order).
    Rows are read in fetchmany batches, so the rule never needs the whole table in one Python list at a time."""
    from pipeline.extract.opinion_clauses import span_residue_reason

    by_reason: dict[str, int] = {}
    first_ids: list[int] = []
    spans = 0
    cursor = conn.execute(RESIDUE_SQL)
    while batch := cursor.fetchmany(RESIDUE_FETCH):
        for attribution_id, text in batch:
            reason = span_residue_reason(text)
            if reason is None:
                continue
            spans += 1
            by_reason[reason] = by_reason.get(reason, 0) + 1
            if len(first_ids) < 5:
                first_ids.append(attribution_id)
    return spans, dict(sorted(by_reason.items())), first_ids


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
    total = sum(by_grade.values())
    return {
        "id": "I3_evidence_grade_consistency",
        "pass": total > 0 and invalid == 0,
        **_vacuous(total),
        "total_attributions": total,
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


def _differs(stored, expected) -> bool:
    if isinstance(expected, float):
        return abs(float(stored) - expected) > 1e-9
    return stored != expected


# (tally key, index in the pattern_denominator SELECT below): every stored column a fresh recount must reproduce.
STORED_TO_TALLY = (
    ("disputed_contracts", 2), ("undisputed_contracts", 3), ("total_observed_contracts", 4), ("n_full_contract", 5),
    ("n_opinion_excerpt", 6), ("n_history_unknown", 7), ("n_history_partial", 8), ("dedup_dropped_contracts", 9),
    ("contract_years_observed", 10), ("years_imputed", 11), ("rate_eligible", 12),
)


def check_i5_denominators(conn) -> dict[str, Any]:
    """I5: every pattern_denominator row equals a fresh recount by stats.denominators.tally over the verified disputed set
    (the same definition compute_denominators writes), the origin buckets partition each pattern's contracts, rate_eligible
    follows the exposure rule (at-risk full contracts AND measured years > 0, so zero exposure never rates), the graph holds
    real non-corpus contracts, and is_corpus/origin agree under a CHECK."""
    from pipeline.stats import denominators as d

    rows = conn.execute(
        """SELECT pattern_id, pattern_version, disputed_contracts, undisputed_contracts, total_observed_contracts,
                  n_full_contract, n_opinion_excerpt, n_history_unknown, n_history_partial, dedup_dropped_contracts,
                  contract_years_observed, years_imputed, rate_eligible
           FROM pattern_denominator ORDER BY pattern_id, pattern_version"""
    ).fetchall()
    disputed = {r[0] for r in conn.execute(d.DISPUTED_SQL).fetchall()}
    fingerprints = dict(conn.execute(d.FINGERPRINT_SQL).fetchall())
    bad_math = [r for r in rows if r[4] != r[2] + r[3] or r[2] < 0 or r[3] < 0 or r[4] != r[5] or not 0 <= r[8] <= r[5]]
    rate_rule = [r for r in rows if bool(r[12]) != (r[5] >= 1 and r[10] > 0)]
    imputed_zero_rate = [r for r in rows if r[12] and r[11] and r[10] == 0]
    members = {
        (r[0], r[1]): r[2]
        for r in conn.execute(
            """SELECT m.pattern_id, m.pattern_version, count(DISTINCT c.id)
               FROM clause_pattern_member m
               JOIN clause_instance ci ON ci.id = m.clause_instance_id
               JOIN contract c ON c.id = ci.contract_id
               WHERE c.is_corpus = false
               GROUP BY m.pattern_id, m.pattern_version"""
        ).fetchall()
    }
    memberless_patterns = conn.execute(
        """SELECT count(*) FROM clause_pattern p
           WHERE NOT EXISTS (SELECT 1 FROM clause_pattern_member m
                             WHERE m.pattern_id = p.pattern_id AND m.pattern_version = p.version)"""
    ).fetchone()[0]
    recount_mismatch: list[tuple] = []
    bad_split: list[tuple] = []
    for row in rows:
        pid, ver = row[0], row[1]
        fresh = d.tally(conn.execute(d.MEMBER_SQL, (pid, ver)).fetchall(), disputed, fingerprints)
        if any(_differs(row[idx], fresh[key]) for key, idx in STORED_TO_TALLY):
            recount_mismatch.append((pid, ver))
        real = members.get((pid, ver), 0)
        if min(row[5], row[6], row[7]) < 0 or row[5] + row[6] + row[7] + row[9] != real:
            bad_split.append((pid, ver))
    corpus_real_contracts = conn.execute(
        "SELECT count(*) FROM contract WHERE is_corpus = false AND contract_origin = 'clause_corpus'"
    ).fetchone()[0]
    origin_split_violations = conn.execute(
        "SELECT count(*) FROM contract WHERE is_corpus IS DISTINCT FROM (contract_origin = 'clause_corpus')"
    ).fetchone()[0]
    constraint_present = conn.execute(
        "SELECT count(*) FROM pg_constraint WHERE conname = %s", (CORPUS_ORIGIN_CONSTRAINT,)
    ).fetchone()[0] > 0
    real_contracts = conn.execute("SELECT count(*) FROM contract WHERE is_corpus = false").fetchone()[0]
    ok = (
        len(rows) > 0 and real_contracts > 0 and memberless_patterns == 0 and not bad_math and not bad_split
        and not recount_mismatch and not rate_rule and not imputed_zero_rate and corpus_real_contracts == 0
        and origin_split_violations == 0 and constraint_present
    )
    reason = "vacuous" if not rows else ("no_real_contracts" if real_contracts == 0 else None)
    return {
        "id": "I5_denominator_conservation",
        "pass": ok,
        **({"reason": reason} if reason else {}),
        "patterns_with_denominators": len(rows),
        "memberless_patterns": memberless_patterns,
        "conservation_violations": len(bad_math),
        "origin_split_violations": len(bad_split),
        "recount_mismatch_patterns": len(recount_mismatch),
        "recount_mismatch_first": recount_mismatch[:5],
        "rate_eligibility_violations": len(rate_rule),
        "rate_without_exposure_violations": len(imputed_zero_rate),
        "mislabelled_corpus_contracts": corpus_real_contracts,
        "is_corpus_origin_disagreements": origin_split_violations,
        "corpus_origin_check_present": constraint_present,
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


def check_i8_single_vector_space(conn) -> dict[str, Any]:
    """I8: every stored embedding and centroid was produced by the hosted 0.6B embedder, and at least one exists."""
    embedded_clauses = conn.execute("SELECT count(*) FROM clause_instance WHERE embedding IS NOT NULL").fetchone()[0]
    embedded_centroids = conn.execute("SELECT count(*) FROM clause_pattern WHERE centroid IS NOT NULL").fetchone()[0]
    foreign_clauses = conn.execute(
        "SELECT count(*) FROM clause_instance WHERE embedding IS NOT NULL AND embed_model IS DISTINCT FROM %s",
        (EXPECTED_EMBED_MODEL,),
    ).fetchone()[0]
    foreign_centroids = conn.execute(
        "SELECT count(*) FROM clause_pattern WHERE centroid IS NOT NULL AND embed_model IS DISTINCT FROM %s",
        (EXPECTED_EMBED_MODEL,),
    ).fetchone()[0]
    from pipeline.models.embed_gateway import scope_b_plus_query

    scope_clauses = conn.execute(f"SELECT count(*) FROM ({scope_b_plus_query()}) s").fetchone()[0]
    scope_embedded = conn.execute(
        f"""SELECT count(*) FROM ({scope_b_plus_query()}) s JOIN clause_instance ci ON ci.id = s.id
            WHERE ci.embedding IS NOT NULL AND ci.embed_model = %s""",
        (EXPECTED_EMBED_MODEL,),
    ).fetchone()[0]
    untagged_centroids = conn.execute(
        "SELECT count(*) FROM clause_pattern WHERE centroid IS NULL OR embed_model IS NULL"
    ).fetchone()[0]
    embedded = embedded_clauses + embedded_centroids
    return {
        "id": "I8_single_vector_space",
        "pass": (
            embedded > 0 and foreign_clauses == 0 and foreign_centroids == 0
            and scope_embedded == scope_clauses and untagged_centroids == 0
        ),
        **_vacuous(embedded),
        "expected_embed_model": EXPECTED_EMBED_MODEL,
        "embedded_clauses": embedded_clauses,
        "embedded_centroids": embedded_centroids,
        "foreign_model_clauses": foreign_clauses,
        "foreign_model_centroids": foreign_centroids,
        "scope_b_plus_clauses": scope_clauses,
        "scope_b_plus_embedded": scope_embedded,
        "centroids_without_vector_or_model": untagged_centroids,
    }


def check_i9_record_accounting(conn) -> dict[str, Any]:
    """I9: every US source has an ingest_audit row in the latest run with raw == loaded + rejected, reasoned rejections,
    loaded_count equal to the distinct contracts plus disputes stored under that source.kind (each loader fills one of the
    two tables, so the sum is its record count; clause corpora tie out at clause level instead), and raw_count > 0 unless
    load_all.EMPTY_ALLOWED excuses the source."""
    from pipeline.ingest.load_all import EMPTY_ALLOWED, US_SOURCES

    latest = conn.execute("SELECT run_id FROM ingest_audit ORDER BY recorded_at DESC, id DESC LIMIT 1").fetchone()
    if latest is None:
        return {"id": "I9_record_accounting", "pass": False, "reason": "vacuous", "run_id": None}
    run_id = latest[0]
    audited = {
        r[0]: r[1:]
        for r in conn.execute(
            "SELECT source_kind, raw_count, loaded_count, rejected_count, rejection_reasons FROM ingest_audit WHERE run_id = %s",
            (run_id,),
        ).fetchall()
    }
    stored: dict[str, int] = {}
    for table in ("contract", "dispute"):
        for kind, n in conn.execute(
            f"SELECT s.kind, count(DISTINCT t.id) FROM {table} t JOIN source s ON s.id = t.source_id GROUP BY s.kind"
        ).fetchall():
            stored[kind] = stored.get(kind, 0) + n
    # Clause corpora (ALEA, ACORD) load each record as one or more clause rows under a corpus holder contract, so their
    # tie-out is at clause level: every loaded record left at least one clause row behind.
    corpus_clauses = dict(conn.execute(
        """SELECT s.kind, count(ci.id) FROM source s JOIN contract c ON c.source_id = s.id
           LEFT JOIN clause_instance ci ON ci.contract_id = c.id
           GROUP BY s.kind HAVING bool_and(c.contract_origin = 'clause_corpus')"""
    ).fetchall())
    missing = sorted(set(US_SOURCES) - set(audited))

    def tied(kind: str, loaded: int) -> bool:
        if kind in corpus_clauses:
            return loaded > 0 and corpus_clauses[kind] >= loaded
        return loaded == stored.get(kind, 0)

    untied = sorted(k for k, (_, loaded, _, _) in audited.items() if k in US_SOURCES and not tied(k, loaded))
    empty = sorted(k for k, (raw, _, _, _) in audited.items() if k in US_SOURCES and raw == 0 and k not in EMPTY_ALLOWED)
    unbalanced = sorted(k for k, (raw, loaded, rejected, _) in audited.items() if raw != loaded + rejected)
    unreasoned = sorted(
        k for k, (_, _, rejected, reasons) in audited.items()
        if sum((reasons or {}).values()) != rejected or any(not code for code in (reasons or {}))
    )
    return {
        "id": "I9_record_accounting",
        "pass": not missing and not unbalanced and not unreasoned and not untied and not empty,
        "run_id": run_id,
        "sources_audited": len(audited),
        "missing_us_sources": missing,
        "unbalanced_sources": unbalanced,
        "unreasoned_rejections": unreasoned,
        "loaded_count_not_in_graph": untied,
        "empty_sources_not_allowed": empty,
    }


def audit_tune_leakage(tune_texts: list[str], *, benchmark_root: Path | None = None, jaccard_threshold: float = 0.85, expected: bool = False) -> dict[str, Any]:
    """I7: Exact SHA-256 + 5-gram Jaccard leakage audit against non-holdout benchmark inputs.

    With expected=True (a tune file is in play) auditing zero texts is vacuous and fails.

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
    checked = 0
    for txt in tune_texts:
        nt = _norm(txt)
        if not nt:
            continue
        checked += 1
        h = hashlib.sha256(nt.encode("utf-8")).hexdigest()
        if h in bench_exact:
            exact_hits += 1
            continue
        sh = _shingles(nt)
        if sh and any(jaccard(sh, bsh) >= jaccard_threshold for _, bsh in bench_shingles):
            near_hits += 1

    return {
        "id": "I7_zero_benchmark_leakage",
        "pass": exact_hits == 0 and near_hits == 0 and not (expected and checked == 0),
        **(_vacuous(checked) if expected else {}),
        "tune_texts_checked": checked,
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


def run_all(conn, tune_texts: list[str] | None = None, *, tune_expected: bool = False) -> dict[str, Any]:
    """Run I1–I9 + frozen tree check + graph summary counts."""
    invariants = [
        check_i1_manifest(conn),
        check_i2_provenance(conn),
        check_i3_evidence_grades(conn),
        check_i4_causal_quarantine(conn),
        check_i5_denominators(conn),
        check_i6_dangling_edges(conn),
        check_i8_single_vector_space(conn),
        check_i9_record_accounting(conn),
        audit_tune_leakage(tune_texts or [], expected=tune_expected),
    ]
    frozen = check_frozen_trees()
    summary = {
        t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("source", "contract", "clause_instance", "clause_pattern", "dispute", "dispute_contract", "attribution", "outcome", "pattern_denominator", "ingest_audit")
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
    ap = argparse.ArgumentParser(description="Verify Quantify graph invariants I1–I9")
    ap.add_argument("--require-postgres", action="store_true", help="fail if Postgres cannot be reached")
    ap.add_argument("--tune-jsonl", type=Path, help="tune-only JSONL to audit for benchmark leakage (default: the packaged tune-only corpus, which must exist)")
    ap.add_argument("--output", type=Path, help="optional JSON report output path")
    args = ap.parse_args(argv)

    tune_path = args.tune_jsonl or DEFAULT_TUNE_JSONL
    tune_expected = True  # fail closed: a missing tune corpus leaves I7 vacuous
    tune_texts: list[str] = []
    if tune_path.exists():
        for line in tune_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                tune_texts.append(row.get("text") or row.get("clause_text") or row.get("query") or "")

    from pipeline.db import connect

    with connect(register=False) as conn:
        report = run_all(conn, tune_texts=tune_texts, tune_expected=tune_expected)

    text = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
