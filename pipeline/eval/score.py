"""Strict keyed scoring; no fuzzy label matching or model judge."""
from __future__ import annotations

from collections import Counter, defaultdict

from pipeline.defects import probability
from .common import STATES, clauses, indexed, input_hash
from .validate import valid_span


def overlap(a, b):
    # Require half of each gold span; touching one character is not localization.
    intersection = max(0, min(a["end"], b["end"]) - max(a["start"], b["start"]))
    return intersection >= .5 * (a["end"] - a["start"])


def metrics(counts):
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    result = {**dict(counts), "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}
    for key, numerator, denominator in (("exact_case_accuracy", "exact_cases", "cases"),
                                       ("clean_false_alarm_rate", "clean_false_alarms", "clean_cases"),
                                       ("context_overreach_rate", "context_overreach", "context_cases"),
                                       ("all_defects_found_rate", "all_defects_found", "faulty_cases"),
                                       ("decision_coverage", "answered_decisions", "annotated_decisions")):
        if denominator in counts:
            result[key] = counts[numerator] / counts[denominator] if counts[denominator] else None
    return result


def score(cases, gold_rows, prediction_rows, *, rule_version, rule_hash=None):
    inputs, gold, predictions = map(indexed, (cases, gold_rows, prediction_rows))
    if inputs.keys() != gold.keys() or inputs.keys() != predictions.keys():
        raise ValueError("predictions, selected inputs and gold must have identical IDs")
    total, by_family, by_law, by_rule, by_basis = Counter(), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    details = []
    case_exact = {}
    if any(not isinstance(p.get(k), str) or not p[k].strip()
           for p in prediction_rows for k in ("fingerprint", "prompt_version", "backend")):
        raise ValueError("missing detector/prompt/backend provenance")
    versions = {(p.get("fingerprint"), p.get("prompt_version"), p.get("backend")) for p in prediction_rows}
    if len(versions) > 1:
        raise ValueError("mixed detector/prompt/backend versions in one score run")
    for cid, case in inputs.items():
        pred, expected = predictions[cid], gold[cid]
        if pred["input_sha256"] != input_hash(case) or expected["input_sha256"] != input_hash(case):
            raise ValueError(f"input hash mismatch: {cid}")
        if pred["rule_version"] != rule_version or (rule_hash is not None and pred.get("rule_hash") != rule_hash):
            raise ValueError(f"rule version/hash mismatch: {cid}")
        if pred.get("status") not in {"completed", "error"}:
            raise ValueError(f"invalid execution status: {cid}")
        if pred.get("threshold") != .5:
            raise ValueError(f"unexpected decision threshold: {cid}")
        actual = {}
        parts = {p["id"]: p for p in clauses(case["text"])}
        for finding in pred["findings"]:
            key = finding["rule_id"], finding["clause_id"]
            if key in actual or finding["status"] not in STATES:
                raise ValueError(f"duplicate finding or invalid state: {cid}")
            if finding["clause_id"] not in parts:
                raise ValueError(f"unknown clause location: {cid}")
            p = finding.get("probability")
            if p is not None:
                probability(p)
            if finding["status"] == "present" and (p is None or p < .5):
                raise ValueError(f"present finding without positive probability: {cid}")
            if finding["status"] == "absent" and p is not None and p >= .5:
                raise ValueError(f"absent finding with positive probability: {cid}")
            if not all(valid_span(s, case["text"]) for s in finding.get("evidence", [])):
                raise ValueError(f"invalid evidence offset: {cid}")
            if not all(any(p["start"] <= s["start"] < s["end"] <= p["end"] for p in parts.values()) for s in finding.get("evidence", [])):
                raise ValueError(f"evidence must identify a clause span, not the entire document: {cid}")
            actual[key] = finding
        labels = {(l["rule_id"], l["clause_id"]): l for l in expected["labels"]}
        if len(labels) != len(expected["labels"]):
            raise ValueError(f"duplicate gold labels: {cid}")
        truth = {k for k, l in labels.items() if l["status"] == "present"}
        found = {k for k, l in actual.items() if l["status"] == "present"}
        unsupported = {k for k in truth if actual.get(k, {}).get("status") == "unsupported"}
        grounded = {k for k in truth & found if labels[k]["evidence"] and
                    all(any(overlap(g, p) for p in actual[k]["evidence"]) for g in labels[k]["evidence"])}
        sourced = {k for k in truth if labels[k].get("authority_ids")}
        source_matches = {k for k in sourced & found if set(labels[k]["authority_ids"]) == set(actual[k].get("authority_ids", []))}
        missed = truth - found - unsupported
        extra = found - truth
        expected_complete = all(k in actual and actual[k]["status"] == label["status"] for k, label in labels.items())
        negative_overreach = any(label["status"] == "insufficient_context" and
                                 actual.get(k, {}).get("status") == "absent" for k, label in labels.items())
        c = Counter(tp=len(truth & found), fp=len(extra), fn=len(missed), positive_support=len(truth),
                    unsupported_positives=len(unsupported), grounded_tp=len(grounded),
                    wrong_evidence=len((truth & found) - grounded),
                    sourced_positive_support=len(sourced), source_matched_tp=len(source_matches),
                    wrong_authority=len((sourced & found) - source_matches),
                    cases=1, exact_cases=int(found == truth and expected_complete and truth <= grounded and sourced <= source_matches and pred["status"] == "completed"),
                    annotated_decisions=len(labels), answered_decisions=sum(k in actual and actual[k]["status"] not in {"error", "unsupported"} for k in labels),
                    all_defects_found=int(bool(truth) and truth <= found and pred["status"] == "completed"),
                    all_defects_grounded=int(bool(truth) and truth <= grounded and pred["status"] == "completed"),
                    faulty_cases=int(case["kind"] == "faulty"),
                    clean_cases=int(case["kind"] == "clean"), clean_false_alarms=int(case["kind"] == "clean" and bool(found)),
                    context_cases=int(case["kind"] == "insufficient_context"),
                    context_overreach=int(case["kind"] == "insufficient_context" and (bool(found) or negative_overreach)),
                    context_negative_overreach=int(case["kind"] == "insufficient_context" and negative_overreach),
                    context_correct=int(case["kind"] == "insufficient_context" and not found and all(
                        actual.get(k, {}).get("status") == "insufficient_context" for k, l in labels.items() if l["status"] == "insufficient_context")),
                    execution_errors=int(pred["status"] == "error"),
                    error_decisions=sum(l["status"] == "error" for l in actual.values()),
                    unsupported_decisions=sum(l["status"] == "unsupported" for l in actual.values()),
                    abstentions=sum(l["status"] == "insufficient_context" for l in actual.values()))
        for dest in (total, by_family[case["family"]], by_law[case["jurisdiction"]], by_basis[expected.get("primary_basis", "unspecified")]):
            dest.update(c)
        case_exact[cid] = bool(c["exact_cases"])
        for key in truth | found:
            by_rule[key[0]].update(tp=int(key in truth & found), fp=int(key in extra), fn=int(key in missed),
                                     positive_support=int(key in truth), unsupported_positives=int(key in unsupported))
        details.append({"id": cid, "missed": sorted(missed), "extra": sorted(extra), "unsupported": sorted(unsupported),
                        "wrong_evidence": sorted((truth & found) - grounded), "execution_status": pred["status"]})
    summary = metrics(total)
    summary["full_corpus_recall"] = total["tp"] / total["positive_support"] if total["positive_support"] else None
    summary["grounded_recall"] = total["grounded_tp"] / total["positive_support"] if total["positive_support"] else None
    summary["legal_source_recall"] = total["source_matched_tp"] / total["sourced_positive_support"] if total["sourced_positive_support"] else None
    summary["macro_f1"] = sum(m["f1"] for m in map(metrics, by_rule.values()) if m["f1"] is not None) / max(1, sum(metrics(c)["f1"] is not None for c in by_rule.values()))
    scenario_cases = defaultdict(list)
    for case in cases:
        scenario_cases[case["scenario_id"]].append(case)
    pairs = []
    for members in scenario_cases.values():
        faulty = [c for c in members if c["kind"] == "faulty"]
        clean = [c for c in members if c["kind"] == "clean"]
        for control in clean:
            if faulty:
                pairs.append({"faulty_ids": [c["id"] for c in faulty], "clean_id": control["id"],
                              "correct": case_exact[control["id"]] and all(case_exact[c["id"]] for c in faulty)})
    pair_summary = {"pairs": len(pairs), "correct": sum(p["correct"] for p in pairs),
                    "accuracy": sum(p["correct"] for p in pairs) / len(pairs) if pairs else None,
                    "details": pairs}
    return {"summary": summary, "by_family": {k: metrics(v) for k, v in by_family.items()},
            "by_jurisdiction": {k: metrics(v) for k, v in by_law.items()},
            "by_rule": {k: metrics(v) for k, v in by_rule.items()}, "details": details,
            "by_primary_basis": {k: metrics(v) for k, v in by_basis.items()},
            "repaired_pairs": pair_summary,
            "classification": "Not scored as defect detection", "legal_application": "See legal rule IDs; source-backed synthetic labels, not lawyer certification"}
