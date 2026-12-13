"""Assemble and formally verify Quantify's separate tune-only training/eval corpus.

Packages:
- Licence-segregated LegalBench-RAG (CUAD/MAUD CC BY 4.0 clean core)
- MAUD deal-point QA pairs (CC BY 4.0)
- ACORD / MLEB clause-retrieval queries (CC BY 4.0)

Deduplicates by normalized SHA-256 across overlapping sources and runs deterministic
I7 benchmark-leakage verification (exact SHA-256 + 5-gram Jaccard) against
benchmarks/contracts/inputs/tune-*.jsonl (NEVER opening holdout files).

Run:
    uv run python -m pipeline.verify.package_tune_only
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pipeline import config
from pipeline.ingest.sources.legalbench_rag import CLEAN_SUBCORPORA, _row_allowed
from pipeline.verify.graph_invariants import _norm, audit_tune_leakage


def _is_commercial(row: dict) -> bool:
    """Only rows whose labelled subcorpus AND every file/doc/corpus reference (any depth) are allowlisted CC BY pass.

    Uses the same fail-closed classifier as the ingester: a quarantined marker anywhere in a ref rejects the row,
    and a row with no identifiable reference is not commercial.
    """
    if "NC" in str(row.get("licence") or "").upper():
        return False
    return row.get("subcorpus") in CLEAN_SUBCORPORA and _row_allowed(row, CLEAN_SUBCORPORA)[0]


def _collect_legalbench_rag() -> tuple[list[dict], int]:
    """Commercial LegalBench-RAG queries, and the number of rows dropped as non-commercial or unlabelled."""
    p = config.RAW_DIR / "legalbench_rag" / "legalbench_rag_clean.jsonl"
    if not p.exists():
        return [], 0
    out, dropped = [], 0
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        q = str(r.get("query") or "").strip()
        if not q:
            continue
        if not _is_commercial(r):
            dropped += 1
            continue
        out.append({
            "source": "legalbench_rag",
            "subcorpus": r["subcorpus"],
            "licence": r.get("licence", "CC-BY-4.0"),
            "task": "clause_retrieval",
            "text": q,
        })
    return out, dropped


def _collect_maud(max_rows: int = 4000) -> list[dict]:
    out = []
    for split in ("MAUD_train.csv", "MAUD_dev.csv"):
        p = config.RAW_DIR / "maud" / "MAUD_v1" / split
        if not p.exists():
            continue
        with open(p, encoding="utf-8", errors="replace", newline="") as fh:
            for row in csv.DictReader(fh):
                txt = str(row.get("text") or row.get("context") or "").strip()
                q = str(row.get("question") or row.get("data_point") or "").strip()
                ans = str(row.get("answer") or row.get("label") or "").strip()
                if txt:
                    out.append({
                        "source": "maud",
                        "subcorpus": split.replace(".csv", "").lower(),
                        "licence": "CC-BY-4.0",
                        "task": "deal_point_qa",
                        "question": q,
                        "answer": ans,
                        "text": txt[:2000],
                    })
                if len(out) >= max_rows:
                    return out
    return out


def _collect_mleb() -> list[dict]:
    d = config.RAW_DIR / "mleb"
    if not d.exists():
        return []
    out = []
    for f in sorted(d.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            txt = str(r.get("text") or r.get("query") or r.get("clause") or "").strip()
            if txt:
                out.append({
                    "source": "mleb",
                    "subcorpus": f.stem,
                    "licence": "CC-BY-4.0",
                    "task": "clause_retrieval",
                    "text": txt[:2000],
                })
    return out


def build_package(out_dir: Path | None = None) -> dict:
    dest = out_dir or (config.DATA_DIR / "derived" / "tune_only")
    dest.mkdir(parents=True, exist_ok=True)
    legalbench, legalbench_dropped = _collect_legalbench_rag()
    raw_items = legalbench + _collect_maud() + _collect_mleb()

    # Exact SHA-256 deduplication across overlapping sources (e.g., LegalBench-RAG CUAD vs MAUD)
    seen: set[str] = set()
    deduped: list[dict] = []
    dup_dropped = 0
    for item in raw_items:
        h = hashlib.sha256(_norm(item["text"]).encode("utf-8")).hexdigest()
        if h in seen:
            dup_dropped += 1
            continue
        seen.add(h)
        item["text_sha256"] = h
        deduped.append(item)

    # Audit against benchmarks/contracts/ non-holdout tune shards
    audit = audit_tune_leakage([i["text"] for i in deduped])

    corpus_path = dest / "tune_only_corpus.jsonl"
    with open(corpus_path, "w", encoding="utf-8") as fh:
        for item in deduped:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    by_source: dict[str, int] = {}
    for item in deduped:
        by_source[item["source"]] = by_source.get(item["source"], 0) + 1

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "corpus_path": str(corpus_path),
        "raw_total": len(raw_items),
        "dedup_dropped": dup_dropped,
        "legalbench_rag_dropped_noncommercial": legalbench_dropped,
        "packaged_total": len(deduped),
        "by_source": by_source,
        "leakage_audit": audit,
    }
    report_path = dest / "leakage_audit.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path)
    args = ap.parse_args(argv)
    report = build_package(args.out_dir)
    print(json.dumps(report, indent=2))
    return 0 if report["leakage_audit"]["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
