"""Paired descriptive comparison; resample source groups, never repeated HTTP calls."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import random
import statistics


def interval(values):
    values = sorted(values)
    return [round(values[int((len(values) - 1) * p)], 4) for p in (.025, .975)]


def compare(baseline, candidate):
    if baseline["tag"] != "baseline" or candidate["tag"] != "candidate" or baseline["split"] != candidate["split"]:
        raise ValueError("Expected a matched baseline/candidate split pair")
    if not all(run["provenance"].get("permanent_index_unchanged") is True for run in (baseline, candidate)):
        raise ValueError("Permanent index drift or missing verification")
    for key in ("configuration", "index", "models", "runner_sha256", "evaluator_sha256"):
        if baseline["provenance"][key] != candidate["provenance"][key]:
            raise ValueError(f"Mismatched comparison condition: {key}")
    b = {(r["id"], r["mode"], r["endpoint"]): r for r in baseline["requests"]}
    c = {(r["id"], r["mode"], r["endpoint"]): r for r in candidate["requests"]}
    if b.keys() != c.keys() or len(b) != len(baseline["requests"]) or len(c) != len(candidate["requests"]):
        raise ValueError("Request cohort is not one-to-one")
    lanes = defaultdict(list)
    for key in b:
        if b[key]["lane"] != c[key]["lane"] or b[key]["task"] != c[key]["task"]:
            raise ValueError("Evaluation lane or task mismatch")
        lanes[(b[key]["lane"], key[1], key[2])].append((b[key], c[key]))
    report = []
    for (lane, mode, endpoint), pairs in sorted(lanes.items()):
        groups = defaultdict(list)
        for before, after in pairs:
            if before["group_id"] != after["group_id"] or before["expected"] != after["expected"]:
                raise ValueError("Group or reference label mismatch")
            groups[before["group_id"]].append((int(before["score"]["passed"]), int(after["score"]["passed"])))
        before_rates = [statistics.mean(x[0] for x in values) for values in groups.values()]
        after_rates = [statistics.mean(x[1] for x in values) for values in groups.values()]
        deltas = [a - b for a, b in zip(after_rates, before_rates)]
        rng = random.Random(20261204)
        boot = [statistics.mean(rng.choices(deltas, k=len(deltas))) for _ in range(5000)]
        item = {"lane": lane, "mode": mode, "endpoint": endpoint, "examples": len(pairs), "groups": len(groups),
                "baseline_pass": sum(x[0]["score"]["passed"] for x in pairs),
                "candidate_pass": sum(x[1]["score"]["passed"] for x in pairs),
                "baseline_group_mean": round(statistics.mean(before_rates), 4),
                "candidate_group_mean": round(statistics.mean(after_rates), 4),
                "paired_group_delta": round(statistics.mean(deltas), 4),
                "paired_cluster_bootstrap_95": interval(boot),
                "warning": "Small purposive groups; interval is descriptive, not a population accuracy guarantee."}
        for tag, index in (("baseline", 0), ("candidate", 1)):
            rows = [p[index] for p in pairs]
            judgments = [r["score"] for r in rows]
            relevant = sum(len(j.get("relevant_case_keys", [])) for j in judgments)
            returned = sum(len(j.get("returned_case_keys", [])) for j in judgments)
            unjudged = sum(len(j.get("unjudged_case_keys", [])) for j in judgments)
            item[tag] = {
                "http_errors": [r["id"] for r in rows if r["http_status"] != 200],
                "critical_errors": {r["id"]: r["score"]["critical_errors"] for r in rows if r["score"]["critical_errors"]},
                "failures": [r["id"] for r in rows if not r["score"]["passed"]],
                "incomplete_judgment_rows": [r["id"] for r in rows if r["score"].get("judgment_complete") is False],
                "retrieved_cases": returned, "judged_relevant": relevant, "unjudged_cases": unjudged,
                "precision_bounds": [round(relevant / returned, 4), round((relevant + unjudged) / returned, 4)] if returned else None,
                "request_ms_median": round(statistics.median(r["request_ms"] for r in rows), 2),
                "request_ms_max": round(max(r["request_ms"] for r in rows), 2),
                "retrieval_ms_total": sum(r["retrieval_ms"] or 0 for r in rows),
                "steady_request_ms_median": (round(statistics.median(r["request_ms"] for r in rows
                    if not r.get("first_request_in_mode")), 2) if any(not r.get("first_request_in_mode") for r in rows) else None),
                "cold_or_first_request_ms": [r["request_ms"] for r in rows if r.get("first_request_in_mode")],
                "paid_spend_usd": sum((r.get("spend") or {}).get("cost_usd", 0) for r in rows),
                "paid_calls": sum((r.get("spend") or {}).get("calls", 0) for r in rows),
                "unmetered_responses": sum(r.get("spend") is None for r in rows),
                "spend_completeness": {state: sum(r.get("spend_completeness_status") == state for r in rows)
                    for state in ("complete", "incomplete", "legacy_unreported", "not_applicable", "missing")},
                "missing_spend_observations": sum(r.get("spend_status") == "missing" for r in rows),
            }
        report.append(item)
    return {"split": candidate["split"], "conditions_matched": True, "lanes": report,
            "limits": "Indexed lookup is integration; four new wording probes are dependent constructed tests. No actual litigation risk inferred."}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("baseline")
    p.add_argument("candidate")
    p.add_argument("output")
    a = p.parse_args()
    result = compare(json.loads(Path(a.baseline).read_text()), json.loads(Path(a.candidate).read_text()))
    Path(a.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    for row in result["lanes"]:
        print(row["lane"], row["mode"], row["endpoint"], f"{row['baseline_pass']} -> {row['candidate_pass']} / {row['examples']}",
              "groups", row["groups"], "critical", len(row["candidate"]["critical_errors"]))
