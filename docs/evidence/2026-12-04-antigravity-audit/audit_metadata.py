"""Read-only audit: metadata and saved dev/validation only; never score final test."""
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
manifest_path = ROOT / "eval/manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
examples = manifest["examples"]
result = {"manifest": {k: v for k, v in manifest.items() if k != "examples"},
          "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest()}
for key in ("id", "source_hash"):
    groups = collections.defaultdict(list)
    for ex in examples:
        groups[ex[key]].append(ex)
    result[key + "_duplicates"] = [
        {"count": len(rows), "ids": [r["id"] for r in rows],
         "splits": sorted({r["split"] for r in rows}),
         "tasks": sorted({r["task"] for r in rows})}
        for rows in groups.values() if len(rows) > 1
    ]
for key in ("group_id", "contract_id", "clause_id"):
    groups = collections.defaultdict(list)
    for ex in examples:
        value = ex.get("source_ref", {}).get(key) if key != "group_id" else ex[key]
        if value is not None:
            groups[str(value)].append(ex)
    result[key + "_cross_split"] = [
        {"key": value, "splits": sorted({r["split"] for r in rows}), "count": len(rows)}
        for value, rows in groups.items() if len({r["split"] for r in rows}) > 1
    ]
result["saved_results"] = {}
for path in sorted((ROOT / "eval/results").glob("*.json")):
    if path.stem.endswith("_test"):
        continue
    data = json.loads(path.read_text(encoding="utf-8"))
    result["saved_results"][path.name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                          "summary": data["summary"]}
    if data["tag"] == "cand_b":
        failures = []
        for row in data["examples"]:
            if row["subtask"] == "verified_exact_contract":
                missing = set(row["expected"]["relationships"]) - set(row["output"].get("relationships", []))
                if missing or row["output"].get("verified_match") is not True:
                    failures.append({"id": row["id"], "missing_relationships": sorted(missing)})
        result["saved_results"][path.name]["exact_relationship_failures"] = failures
        result["saved_results"][path.name]["retrieval_rows"] = [
            {"id": row["id"], "expected": row["expected"].get("expected_case_keys"),
             "returned": row["output"]["precedent_case_keys"]}
            for row in data["examples"] if row["subtask"] == "published_analogy"
        ]
result["final_test_result_files"] = [p.name for p in (ROOT / "eval/results").glob("*_test.json")]
result["final_test_executed_by_audit"] = False
result["final_test_answers_emitted_by_audit"] = False
(OUT / "metadata.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "saved_results"}, indent=2))
