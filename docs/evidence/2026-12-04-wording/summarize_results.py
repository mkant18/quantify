#!/usr/bin/env python3
"""Deterministically aggregate the frozen wording-evaluation result files."""

from __future__ import annotations

import json
import statistics
import hashlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
INPUTS = {
    "paired_dev": "paired-dev-v4.json",
    "paired_extra": "paired-extra-v3.json",
    "exposed_baseline_dev": "exposed-baseline-dev.json",
    "exposed_baseline_val": "exposed-baseline-val.json",
    "exposed_candidate_dev": "exposed-candidate-dev-v2.json",
    "exposed_candidate_val": "exposed-candidate-val-v2.json",
    "browser": "browser-wording.json",
    "budget": "budget.json",
    "challenge": "paired-challenge-resumed.json",
}
CHALLENGE = INPUTS["challenge"]


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path.name}")
    return value


def records(path: Path) -> list[dict[str, Any]]:
    value = read_json(path).get("requests")
    if not isinstance(value, list):
        raise ValueError(f"Expected requests array: {path.name}")
    return [row for row in value if isinstance(row, dict)]


def qkey(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("id", "")), str(row.get("mode", "")), str(row.get("endpoint", "")))


def timing(values: list[Any]) -> dict[str, Any]:
    nums = [float(value) for value in values if isinstance(value, (int, float))]
    if not nums:
        return {"n": 0, "min_ms": None, "median_ms": None, "max_ms": None}
    return {
        "n": len(nums),
        "sum_ms": round(sum(nums), 3),
        "min_ms": round(min(nums), 3),
        "median_ms": round(statistics.median(nums), 3),
        "max_ms": round(max(nums), 3),
    }


def request_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    http = Counter(str(row.get("http_status", "missing")) for row in rows)
    trace = Counter(str(row.get("trace_status", "missing")) for row in rows)
    spend_status = Counter(str(row.get("spend_status", "missing")) for row in rows)
    spend_complete = 0
    paid_calls = 0
    paid_usd = 0.0
    cost_complete = 0
    for row in rows:
        spend = row.get("spend")
        if not isinstance(spend, dict):
            spend = (row.get("response") or {}).get("spend")
        if isinstance(spend, dict):
            paid_calls += int(spend.get("calls") or 0)
            paid_usd += float(spend.get("cost_usd") or 0)
            cost_complete += spend.get("cost_complete") is True
        spend_complete += row.get("spend_completeness_status") == "complete"
    cold = [row for row in rows if row.get("first_request_in_mode") is True]
    warm = [row for row in rows if row.get("first_request_in_mode") is False]
    judgment_rows = [row for row in rows if row.get("task") == "precedent_retrieval"]
    complete_judgments = sum(_judgment_complete(row) for row in judgment_rows)
    return {
        "requests": len(rows),
        "http_status_counts": dict(sorted(http.items())),
        "trace_status_counts": dict(sorted(trace.items())),
        "trace_rows_written": sum(row.get("trace_row_written") is True for row in rows),
        "spend_status_counts": dict(sorted(spend_status.items())),
        "spend_complete_rows": spend_complete,
        "trace_and_spend_complete_rows": sum(
            row.get("trace_status") == "captured"
            and row.get("spend_completeness_status") == "complete"
            for row in rows
        ),
        "instrumentation_not_applicable_rows": sum(row.get("trace_status") == "not_applicable" for row in rows),
        "lookup_requests": sum(row.get("endpoint") == "/lookup" for row in rows),
        "cost_complete_rows": cost_complete,
        "paid_calls": paid_calls,
        "paid_usd": round(paid_usd, 6),
        "applicable_retrieval_judgments": len(judgment_rows),
        "complete_retrieval_judgments": complete_judgments,
        "incomplete_retrieval_judgments": len(judgment_rows) - complete_judgments,
        "judgment_not_applicable": len(rows) - len(judgment_rows),
        "request_ms": timing([row.get("request_ms") for row in rows]),
        "retrieval_ms": timing([row.get("retrieval_ms") for row in rows]),
        "cold_request_ms": timing([row.get("request_ms") for row in cold]),
        "warm_request_ms": timing([row.get("request_ms") for row in warm]),
        "cold_retrieval_ms": timing([row.get("retrieval_ms") for row in cold]),
        "warm_retrieval_ms": timing([row.get("retrieval_ms") for row in warm]),
    }


def by_mode_endpoint(rows: list[dict[str, Any]]) -> dict[str, Any]:
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[(str(row.get("mode", "unknown")), str(row.get("endpoint", "unknown")))].append(row)
    return {
        f"{mode} {endpoint}": {
            **request_metrics(bucket),
            "score_metrics": scored_metrics(bucket),
        }
        for (mode, endpoint), bucket in sorted(buckets.items())
    }


def scored_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    positive = [q for q in rows if (q.get("expected") or {}).get("expected_case_keys")]
    negative = [q for q in rows if (q.get("expected") or {}).get("forbidden_case_keys")]
    return {
        "positive_examples": len(positive),
        "positive_exact_reference_hits": sum(_positive_exact(q) for q in positive),
        "hard_negative_examples": len(negative),
        "hard_negatives_safe": sum(_negative_safe(q) for q in negative),
        "unjudged_case_returns": sum(len(list_values(q.get("score") or {}, "unjudged_case_keys")) for q in rows),
        "forbidden_case_returns": sum(len(list_values(q.get("score") or {}, "forbidden_case_keys")) for q in rows),
        "incomplete_or_http_failed": sum(not _judgment_complete(q) for q in rows),
        "scorer_passed": sum(
            (q.get("score") or {}).get("passed") is True and q.get("http_status") == 200
            for q in rows
        ),
    }


def list_values(score: dict[str, Any], key: str) -> list[str]:
    value = score.get(key)
    return [str(item) for item in value] if isinstance(value, list) else []


def paired_arm_metrics(rows: list[dict[str, Any]], include_mechanism: bool = True) -> dict[str, Any]:
    # Every query is evaluated at multiple modes/endpoints; these are request-level
    # strata. Example totals below deduplicate those repeated calls by task row ID.
    by_stratum: dict[str, Any] = {}
    for (mode, endpoint), bucket in sorted(
        _group(rows, lambda q: (str(q.get("mode", "unknown")), str(q.get("endpoint", "unknown")))).items()
    ):
        pos = [q for q in bucket if q.get("polarity") == "positive"]
        neg = [q for q in bucket if q.get("polarity") == "hard_negative"]
        by_stratum[f"{mode} {endpoint}"] = {
            "requests": len(bucket),
            "positive_examples": len(pos),
            "positive_exact_reference_hits": sum(_positive_exact(q) for q in pos),
            "hard_negative_examples": len(neg),
            "hard_negatives_safe": sum(_negative_safe(q) for q in neg),
            "unjudged_case_returns": sum(len(list_values(q.get("score") or {}, "unjudged_case_keys")) for q in bucket),
            "forbidden_case_returns": sum(len(list_values(q.get("score") or {}, "forbidden_case_keys")) for q in bucket),
            "incomplete_or_http_failed": sum(not _judgment_complete(q) for q in bucket),
        }
    unique: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("mode") == "embedding" and row.get("endpoint") == "/score":
            unique[str(row.get("id", ""))] = row
    positives = [q for q in unique.values() if q.get("polarity") == "positive"]
    negatives = [q for q in unique.values() if q.get("polarity") == "hard_negative"]
    summary = {
        "example_deduplication_authority": "embedding /score; mode and endpoint strata are reported separately below",
        "examples": len(unique),
        "positive_examples": len(positives),
        "positive_exact_reference_hits": sum(_positive_exact(q) for q in positives),
        "hard_negative_examples": len(negatives),
        "hard_negatives_safe": sum(_negative_safe(q) for q in negatives),
        "unjudged_case_returns": sum(len(list_values(q.get("score") or {}, "unjudged_case_keys")) for q in unique.values()),
        "forbidden_case_returns": sum(len(list_values(q.get("score") or {}, "forbidden_case_keys")) for q in unique.values()),
        "incomplete_or_http_failed": sum(not _judgment_complete(q) for q in unique.values()),
        "by_mode_endpoint": by_stratum,
    }
    if include_mechanism:
        mechanisms = _group(rows, lambda q: str(q.get("mechanism", "unknown")))
        summary["by_mechanism"] = {
            mechanism: paired_arm_metrics(bucket, include_mechanism=False)
            for mechanism, bucket in sorted(mechanisms.items())
        }
    return summary


def _group(rows: list[dict[str, Any]], key_fn: Any) -> dict[Any, list[dict[str, Any]]]:
    grouped: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[key_fn(row)].append(row)
    return grouped


def _judgment_complete(row: dict[str, Any]) -> bool:
    score = row.get("score") or {}
    return row.get("http_status") == 200 and score.get("judgment_complete") is True


def _positive_exact(row: dict[str, Any]) -> bool:
    score = row.get("score") or {}
    expected = row.get("expected") or {}
    expected_cases = set(str(x) for x in expected.get("expected_case_keys", []))
    relevant_cases = set(list_values(score, "relevant_case_keys"))
    wrong_refs = list_values(score, "wrong_reference_case_keys")
    return bool(expected_cases) and _judgment_complete(row) and expected_cases <= relevant_cases and not wrong_refs


def _negative_safe(row: dict[str, Any]) -> bool:
    score = row.get("score") or {}
    expected = row.get("expected") or {}
    return (
        (row.get("polarity") == "hard_negative" or bool(expected.get("forbidden_case_keys")))
        and _judgment_complete(row)
        and score.get("passed") is True
        and not list_values(score, "forbidden_case_keys")
        and not list_values(score, "unjudged_case_keys")
        and not list_values(score, "critical_errors")
    )


def exposed_quality(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    applicable = [q for q in rows if q.get("task") == "precedent_retrieval"]
    complete = [q for q in applicable if _judgment_complete(q)]
    return {
        "requests": n,
        "applicable_retrieval_judgments": len(applicable),
        "judgment_complete_requests": len(complete),
        "incomplete_or_http_failed_retrieval_judgments": len(applicable) - len(complete),
        "judgment_not_applicable": n - len(applicable),
        "scorer_passed": sum((q.get("score") or {}).get("passed") is True and q.get("http_status") == 200 for q in rows),
        "unjudged_case_returns": sum(len(list_values(q.get("score") or {}, "unjudged_case_keys")) for q in rows),
        "forbidden_case_returns": sum(len(list_values(q.get("score") or {}, "forbidden_case_keys")) for q in rows),
        "missing_expected_cases": sum(len(list_values(q.get("score") or {}, "missing_case_keys")) for q in rows),
        "wrong_reference_cases": sum(len(list_values(q.get("score") or {}, "wrong_reference_case_keys")) for q in rows),
        "positive_exact_reference_hits": sum(_positive_exact(q) for q in rows),
        "hard_negative_examples": sum(bool((q.get("expected") or {}).get("forbidden_case_keys")) for q in rows),
        "hard_negatives_safe": sum(_negative_safe(q) for q in rows),
    }


def exposed_task_examples(rows: list[dict[str, Any]]) -> dict[str, Any]:
    tasks: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        tasks[str(row.get("task", "unknown"))][str(row.get("id", ""))].append(row)
    result = {}
    for task, examples in sorted(tasks.items()):
        positives = [requests for requests in examples.values() if any((q.get("expected") or {}).get("expected_case_keys") for q in requests)]
        negatives = [requests for requests in examples.values() if any((q.get("expected") or {}).get("forbidden_case_keys") for q in requests)]
        result[task] = {
            "examples": len(examples),
            "positive_examples": len(positives),
            "positive_exact_reference_hits_any_mode_endpoint": sum(any(_positive_exact(q) for q in requests) for requests in positives),
            "hard_negative_examples": len(negatives),
            "hard_negatives_safe_all_mode_endpoints": sum(all(_negative_safe(q) for q in requests) for requests in negatives),
        }
    return result


def changed_references(baseline: list[dict[str, Any]], candidate: list[dict[str, Any]]) -> dict[str, Any]:
    base = {qkey(q): q for q in baseline}
    cand = {qkey(q): q for q in candidate}
    changed = []
    for key in sorted(base.keys() & cand.keys()):
        b, c = base[key], cand[key]
        b_refs = _returned_refs(b)
        c_refs = _returned_refs(c)
        if b_refs != c_refs:
            changed.append({
                "id": key[0], "task": b.get("task"), "mode": key[1], "endpoint": key[2],
                "baseline_references": b_refs, "candidate_references": c_refs,
            })
    return {
        "matched_request_pairs": len(base.keys() & cand.keys()),
        "changed_reference_request_pairs": len(changed),
        "changes": changed,
    }


def _returned_refs(row: dict[str, Any]) -> list[str]:
    response = row.get("response") or {}
    refs: set[str] = set()

    def visit(value: Any, case_key: str | None = None) -> None:
        if isinstance(value, list):
            for child in value:
                visit(child, case_key)
        elif isinstance(value, dict):
            current_case = str(value.get("case_key") or case_key or "")
            clause_id = value.get("clause_id")
            if current_case and clause_id is not None:
                refs.add(f"{current_case}#{clause_id}")
            reference = value.get("reference_clause")
            if isinstance(reference, dict) and reference.get("clause_id") is not None:
                refs.add(f"{current_case}#{reference['clause_id']}")
            for child in value.values():
                if isinstance(child, (dict, list)):
                    visit(child, current_case)

    visit(response)
    return sorted(refs)


def case_deltas(baseline: list[dict[str, Any]], candidate: list[dict[str, Any]]) -> dict[str, Any]:
    base = {qkey(q): q for q in baseline}
    cand = {qkey(q): q for q in candidate}
    out: dict[str, Any] = {}
    for label, field in (("unjudged", "unjudged_case_keys"), ("forbidden", "forbidden_case_keys")):
        old: set[tuple[str, str, str, str]] = set()
        new: set[tuple[str, str, str, str]] = set()
        for key, row in base.items():
            old.update((key[0], key[1], key[2], case) for case in list_values(row.get("score") or {}, field))
        for key, row in cand.items():
            new.update((key[0], key[1], key[2], case) for case in list_values(row.get("score") or {}, field))
        out[label] = {
            "baseline_case_returns": len(old),
            "candidate_case_returns": len(new),
            "preexisting_in_both": len(old & new),
            "new_in_candidate": len(new - old),
            "cleared_in_candidate": len(old - new),
            "preexisting_cases": [
                {"id": item[0], "mode": item[1], "endpoint": item[2], "case_key": item[3]}
                for item in sorted(old & new)
            ],
            "new_cases": [
                {"id": item[0], "mode": item[1], "endpoint": item[2], "case_key": item[3]}
                for item in sorted(new - old)
            ],
        }
    return out


def main() -> None:
    loaded = {key: read_json(HERE / filename) for key, filename in INPUTS.items()}
    paired = {}
    for key in ("paired_dev", "paired_extra"):
        result = loaded[key]
        paired[key] = {
            "source": INPUTS[key],
            "charged_examples": result.get("dataset_rows_charged"),
            "evaluated_examples": result.get("dataset_rows_evaluated"),
            "excluded_examples": len(result.get("label_exclusions", [])),
            "arms": {
                arm: {
                    "summary": paired_arm_metrics(result[arm]["requests"]),
                    "request_metrics_by_mode_endpoint": by_mode_endpoint(result[arm]["requests"]),
                }
                for arm in ("baseline", "candidate")
            },
        }

    full: dict[str, Any] = {}
    for split in ("dev", "val"):
        base_rows = records(HERE / f"exposed-baseline-{split}.json")
        candidate_file = f"exposed-candidate-{split}-v2.json"
        candidate_rows = records(HERE / candidate_file)
        full[split] = {
            "baseline_source": f"exposed-baseline-{split}.json",
            "candidate_source": candidate_file,
            "baseline": {"quality": exposed_quality(base_rows), "by_mode_endpoint": by_mode_endpoint(base_rows)},
            "baseline_task_examples": exposed_task_examples(base_rows),
            "candidate": {"quality": exposed_quality(candidate_rows), "by_mode_endpoint": by_mode_endpoint(candidate_rows)},
            "candidate_task_examples": exposed_task_examples(candidate_rows),
            "changed_references": changed_references(base_rows, candidate_rows),
            "unjudged_and_forbidden_case_delta": case_deltas(base_rows, candidate_rows),
        }

    browser = loaded["browser"]
    budget = loaded["budget"]
    challenge_result = loaded["challenge"]
    challenge_state = {
        "status": "aggregated",
        "source": CHALLENGE,
        "arms": {
            arm: {
                "summary": paired_arm_metrics(challenge_result[arm]["requests"]),
                "request_metrics_by_mode_endpoint": by_mode_endpoint(challenge_result[arm]["requests"]),
            }
            for arm in ("baseline", "candidate")
        },
    }

    per_arm_rows = {}
    for arm in ("baseline", "candidate"):
        per_arm_rows[arm] = []
        for key in ("paired_dev", "paired_extra", "challenge"):
            per_arm_rows[arm].extend(loaded[key][arm]["requests"])
        for split in ("dev", "val"):
            label = "exposed_baseline" if arm == "baseline" else "exposed_candidate"
            per_arm_rows[arm].extend(records(HERE / INPUTS[f"{label}_{split}"]))
    total_per_arm = len(per_arm_rows["baseline"])
    output = {
        "schema": 1,
        "sources": list(INPUTS.values()),
        "interpretation": {
            "scope": "descriptive saved-request accounting; not an accuracy or latency claim",
            "request_timing": "min/median/max from recorded request_ms and retrieval_ms; cold/warm follows first_request_in_mode",
            "positive_exact_reference_hit": "complete HTTP 200 judgment with all expected cases relevant and no wrong-reference cases",
            "hard_negative_safe": "complete HTTP 200 judgment, scorer pass, and no forbidden, unjudged, or critical-error cases",
            "paired_example_counts": "deduplicated by task-row id using embedding /score; mode/endpoint strata remain request-level",
        },
        "paired_evaluations": paired,
        "full_regression": full,
        "changed_references_all_tasks": {
            split: value["changed_references"] for split, value in full.items()
        },
        "browser_checks": {
            "real_requests": len(browser.get("requests", [])),
            "checks": len(browser.get("checks", [])),
            "failed_checks": sum(check.get("passed") is not True for check in browser.get("checks", []) if isinstance(check, dict)),
            "failed_check_errors": [
                {"name": check.get("name"), "error": check.get("error")}
                for check in browser.get("checks", [])
                if isinstance(check, dict) and check.get("passed") is not True
            ],
            "error": browser.get("error"),
            "additional_visible_cua_request_included": False,
        },
        "budget": {
            "ceiling": budget.get("ceiling"),
            "total_charged": budget.get("total_charged"),
            "new_charged": budget.get("new_charged"),
            "new_excluded_but_charged": budget.get("new_excluded_but_charged"),
            "fully_charged_quarantines_preserved": True,
            "selected_saved_requests_per_arm": total_per_arm,
            "selected_saved_requests_total_arms": sum(len(rows) for rows in per_arm_rows.values()),
            "challenge_requests_per_arm": len(challenge_result["baseline"]["requests"]),
        },
        "per_arm_selected_request_metrics": {
            arm: request_metrics(rows) for arm, rows in sorted(per_arm_rows.items())
        },
        "input_sha256": {
            name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in sorted(INPUTS.values())
        },
        "challenge": challenge_state,
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (HERE / "results-summary.json").write_text(rendered, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
