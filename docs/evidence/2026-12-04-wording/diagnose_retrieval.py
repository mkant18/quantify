"""Read-only Qwen retrieval representation matrix for existing wording probes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from eval.api_eval import configure, isolated_connection  # noqa: E402


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=EVIDENCE_DIR / "dev-matrix.json")
    args = parser.parse_args()

    configure(ROOT)
    from api.repo import PgRepo
    from pipeline.link import patterns

    query_path = ROOT / "eval" / "new_queries.json"
    dev_path = ROOT / "eval" / "wording_dev.json"
    overlay_path = ROOT / "eval" / "wording_label_overlay.json"
    source_queries = json.loads(query_path.read_text(encoding="utf-8"))["queries"]
    dev_queries = json.loads(dev_path.read_text(encoding="utf-8"))["queries"]
    overlay = json.loads(overlay_path.read_text(encoding="utf-8")).get("quarantined", {})
    queries = source_queries + dev_queries

    conn = isolated_connection()
    try:
        repo = PgRepo(conn)
        embedder = repo._get_embedder()
        refs = repo._published_analogies()
        missing = [ref for ref in refs if ref.get("embedding") is None]
        if missing:
            vectors = np.asarray(
                repo._embed(embedder, [patterns.normalise(ref["text"]) for ref in missing]),
                dtype=np.float32,
            )
            for ref, vector in zip(missing, vectors, strict=True):
                ref["embedding"] = vector

        rows = conn.execute(
            """SELECT e.clause_id,e.record,e.verification
               FROM public.analogous_litigation_evidence e
               WHERE e.verification->>'disposition'='publish' ORDER BY e.clause_id"""
        ).fetchall()
        records = {(record["case_key"], clause_id): record for clause_id, record, _ in rows}

        def source_document(ref: dict) -> str:
            record = records[(ref["case_key"], ref["clause_id"])]
            quote = record.get("clause_quote") or ref["text"]
            return (
                f"Issue: {record.get('issue', '')}\n"
                f"Reviewed similarity basis: {record.get('similarity_basis', '')}\n"
                f"Reference clause: {quote}"
            )

        basis_vectors = repo._embed(
            embedder,
            [patterns.normalise(records[(ref["case_key"], ref["clause_id"])].get("similarity_basis", "")) for ref in refs],
        )
        composite_vectors = repo._embed(
            embedder,
            [patterns.normalise(source_document(ref)) for ref in refs],
        )

        reference_rows = []
        for ref in refs:
            record = records[(ref["case_key"], ref["clause_id"])]
            reference_rows.append({
                "case_key": ref["case_key"],
                "clause_id": ref["clause_id"],
                "clause_type": ref["clause_type"],
                "stored_clause_vector": ref not in missing,
                "basis_sha256": hashlib.sha256(
                    record.get("similarity_basis", "").encode("utf-8")
                ).hexdigest(),
                "composite_sha256": hashlib.sha256(source_document(ref).encode("utf-8")).hexdigest(),
            })

        matrices = []
        representations = (
            "clause_document_query",
            "clause_prompted_query",
            "basis_document_query",
            "basis_prompted_query",
            "composite_document_query",
            "composite_prompted_query",
        )
        for query in queries:
            text = patterns.normalise(query["text"])
            document_query = repo._embed(embedder, [text])[0]
            prompted_query = np.asarray(embedder.embed([text], kind="query"), dtype=np.float32)[0]
            expected_ids = {
                clause_id
                for ids in query.get("expected_reference_clause_ids", {}).values()
                for clause_id in ids
            }
            expected_cases = set(query.get("expected_reference_clause_ids", {}))
            forbidden_cases = set(query.get("forbidden_case_keys", []))
            scores = []
            for index, ref in enumerate(refs):
                score = {
                    "case_key": ref["case_key"],
                    "clause_id": ref["clause_id"],
                    "clause_type": ref["clause_type"],
                    "expected": ref["clause_id"] in expected_ids,
                    "forbidden": ref["case_key"] in forbidden_cases,
                    "stored_clause_vector": ref not in missing,
                }
                for name, query_vector, reference_vector in (
                    ("clause_document_query", document_query, ref["embedding"]),
                    ("clause_prompted_query", prompted_query, ref["embedding"]),
                    ("basis_document_query", document_query, basis_vectors[index]),
                    ("basis_prompted_query", prompted_query, basis_vectors[index]),
                    ("composite_document_query", document_query, composite_vectors[index]),
                    ("composite_prompted_query", prompted_query, composite_vectors[index]),
                ):
                    score[name] = round(float(query_vector @ reference_vector), 6)
                scores.append(score)

            rankings = {}
            for name in representations:
                ordered = sorted(scores, key=lambda row: (-row[name], row["case_key"], row["clause_id"]))

                def case_top(rows_to_rank: list[dict]) -> list[dict]:
                    out, seen = [], set()
                    for row in rows_to_rank:
                        if row["case_key"] in seen:
                            continue
                        seen.add(row["case_key"])
                        out.append({
                            "case_key": row["case_key"],
                            "clause_id": row["clause_id"],
                            "clause_type": row["clause_type"],
                            "cosine": row[name],
                            "expected": row["expected"],
                            "forbidden": row["forbidden"],
                        })
                    return out

                typed = [row for row in ordered if row["clause_type"] == query["clause_type"]]
                rankings[name] = {
                    "all_types_top5": case_top(ordered)[:5],
                    "expected_type_top5": case_top(typed)[:5],
                    "expected_case_best_cosine": max(
                        (row[name] for row in scores if row["case_key"] in expected_cases), default=None
                    ),
                    "forbidden_case_best_cosine": max(
                        (row[name] for row in scores if row["case_key"] in forbidden_cases), default=None
                    ),
                }

            matrices.append({
                "id": query["id"],
                "source_set": "original_new_queries" if query in source_queries else "new_development",
                "clause_type": query["clause_type"],
                "polarity": query.get("polarity", "positive" if expected_cases else "hard_negative"),
                "judgment": query.get("judgment"),
                "quarantined": query["id"] in overlay,
                "quarantine_reason": overlay.get(query["id"]),
                "expected_case_keys": sorted(expected_cases),
                "expected_reference_clause_ids": sorted(expected_ids),
                "forbidden_case_keys": sorted(forbidden_cases),
                "scores": scores,
                "rankings": rankings,
            })

        valid_positive = [
            row for row in matrices
            if row["polarity"] == "positive" and not row["quarantined"]
        ]
        valid_negative = [
            row for row in matrices
            if row["polarity"] == "hard_negative" and not row["quarantined"]
        ]
        separation = {}
        for name in representations:
            positive = [row["rankings"][name]["expected_case_best_cosine"] for row in valid_positive]
            negative = [row["rankings"][name]["forbidden_case_best_cosine"] for row in valid_negative]
            separation[name] = {
                "valid_positive_count": len(positive),
                "valid_negative_count": len(negative),
                "positive_expected_case_cosines": positive,
                "negative_forbidden_case_cosines": negative,
                "minimum_positive": min(positive) if positive else None,
                "maximum_negative": max(negative) if negative else None,
                "min_positive_minus_max_negative": min(positive) - max(negative) if positive and negative else None,
                "positives_above_0_72": sum(score >= 0.72 for score in positive),
                "negatives_below_0_72": sum(score < 0.72 for score in negative),
            }

        result = {
            "purpose": "Local read-only ranking comparison. All original and development rows retained; quarantined labels excluded only from separation aggregates.",
            "query_model": "Qwen/Qwen3-Embedding-0.6B local",
            "query_files": {
                "new_queries_sha256": digest(query_path),
                "wording_dev_sha256": digest(dev_path),
                "label_overlay_sha256": digest(overlay_path),
            },
            "query_modes": {
                "document": "Current PgRepo._embed behavior; Local.embed default kind=doc.",
                "query": "Installed Qwen prompt via Local.embed(kind=query).",
            },
            "reference_representations": {
                "clause": "Published clause text and stored vector, or same local on-demand embedding.",
                "basis": "Published similarity_basis embedded in document mode.",
                "composite": "Published issue + similarity_basis + clause_quote embedded in document mode.",
            },
            "retrieval_cutoff": 0.72,
            "permanent_db_transaction_read_only": conn.execute("SHOW transaction_read_only").fetchone()[0] == "on",
            "published_reference_count": len(rows),
            "stored_clause_vector_count": len(refs) - len(missing),
            "in_memory_clause_vector_count": len(missing),
            "queries": matrices,
            "separation_valid_labels_only": separation,
            "references": reference_rows,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"output": str(args.output), "queries": len(matrices), "positive": len(valid_positive),
                          "valid_negative": len(valid_negative), "quarantined": sum(row["quarantined"] for row in matrices),
                          "read_only": result["permanent_db_transaction_read_only"], "separation": separation}, indent=2))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
