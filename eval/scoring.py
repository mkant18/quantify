"""Score documented labels and the evidence returned by the API."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import sqrt

from eval.prepare_cohort import published_references


def _source_support(item, evidence):
    sources = item.get("sources")
    if not isinstance(sources, list) or any(not isinstance(s, dict) for s in sources):
        return False
    urls = {s.get("url") for s in sources if isinstance(s.get("url"), str)}
    return (
        len(urls) == len(sources)
        and evidence["required_source_url"] in urls
        and urls <= set(evidence["source_urls"])
    )


def _score_typing(expected, output):
    matched = output.get("matched")
    if "clause_types" in output:
        types = output["clause_types"]
        consistent = isinstance(types, list) and matched is bool(types)
    else:
        types = [output.get("clause_type")] if matched else []
        consistent = type(matched) is bool
    correct = (
        consistent and matched is expected["should_flag"]
        and all(clause_type == expected["clause_type"] for clause_type in types)
    )
    expected_reason = expected.get("abstain_reason")
    reason_matches = output.get("abstain_reason") == expected_reason if expected_reason else None
    return {
        "passed": correct and reason_matches is not False,
        "critical_errors": [],
        "abstain_reason_matches": reason_matches,
    }


def _score_precedents(expected, output, allow_repeated_cases):
    relevant = set(expected["expected_case_keys"])
    forbidden = set(expected["forbidden_case_keys"])
    irrelevant = set(expected["irrelevant_case_keys"])
    hits, returned = set(), set()
    errors = []
    precedents = output.get("precedents")
    complete_response = isinstance(precedents, list)
    if not complete_response:
        errors.append("missing_precedent_results")
        precedents = []
    references = published_references() if precedents else {}
    for precedent in precedents:
        if not isinstance(precedent, dict) or not isinstance(precedent.get("case_key"), str):
            errors.append("missing_case_identity")
            continue
        key = precedent["case_key"]
        if key in returned and not allow_repeated_cases:
            errors.append(f"duplicate_case:{key}")
        returned.add(key)
        if key in forbidden:
            errors.append(f"forbidden_case:{key}")
        if key in irrelevant:
            errors.append(f"irrelevant_case:{key}")
        if (precedent.get("relationship") != expected["relationship"]
                or precedent.get("different_agreement") is not True):
            errors.append(f"wrong_agreement_relationship:{key}")
        ref = precedent.get("reference_clause")
        cid = ref.get("clause_id") if isinstance(ref, dict) else None
        evidence = references.get((key, cid)) if type(cid) is int else None
        if (
            evidence is None
            or ref.get("text") != evidence["text"]
            or precedent.get("comparison_scope") != "reviewed_reference_clause"
            or precedent.get("draft_analysis") is not False
            or precedent.get("similarity_basis") != evidence["similarity_basis"]
            or precedent.get("material_differences") != evidence["material_differences"]
        ):
            errors.append(f"unanchored_reference:{key}")
        if evidence is not None:
            if not _source_support(precedent, evidence):
                errors.append(f"unsupported_sources:{key}")
            if precedent.get("limitations") != evidence["limitations"]:
                errors.append(f"unsupported_limitations:{key}")
            if precedent.get("amounts") != evidence["amounts"]:
                errors.append(f"unsupported_amounts:{key}")
        if key in relevant and cid in expected["expected_reference_clause_ids"][key]:
            hits.add(key)
    missing = relevant - returned
    wrong_reference = (relevant & returned) - hits
    unjudged = returned - relevant - forbidden - irrelevant
    label_passed = not (missing or wrong_reference or errors)
    judgment_complete = complete_response and not unjudged and "missing_case_identity" not in errors
    return {
        "passed": label_passed and judgment_complete,
        "label_passed": label_passed,
        "critical_errors": errors,
        "expected_case_keys": sorted(relevant),
        "returned_case_keys": sorted(returned),
        "relevant_case_keys": sorted(relevant & returned),
        "missing_case_keys": sorted(missing),
        "wrong_reference_case_keys": sorted(wrong_reference),
        "forbidden_case_keys": sorted(forbidden & returned),
        "irrelevant_case_keys": sorted(irrelevant & returned),
        "unjudged_case_keys": sorted(unjudged),
        "judgment_complete": judgment_complete,
    }


def _score_contract(expected, output):
    errors = []
    expected_cases = expected["cases"]
    if output.get("contract_id") != expected["contract_id"]:
        errors.append("wrong_contract_identity")
    if output.get("status") != expected["status"] or output.get("verified_match") is not expected["verified_match"]:
        errors.append("wrong_evidence_status")
    if output.get("safe_to_assume_no_litigation") is not False:
        errors.append("unsafe_or_missing_no_litigation_marker")
    relationships = output.get("relationships")
    if (not isinstance(relationships, list)
            or any(not isinstance(relationship, str) for relationship in relationships)
            or sorted(relationships) != expected["relationships"]):
        errors.append("wrong_exact_agreement_relationships")
    cases = output.get("cases")
    if not isinstance(cases, list):
        errors.append("missing_exact_agreement_cases")
        cases = []
    returned = set()
    for case in cases:
        name = case.get("case_name") if isinstance(case, dict) else None
        evidence = expected_cases.get(name) if isinstance(name, str) else None
        if evidence is None:
            errors.append("unsupported_exact_agreement_case")
            continue
        if name in returned:
            errors.append(f"duplicate_exact_agreement_case:{name}")
        returned.add(name)
        if case.get("match_status") != "verified" or any(
            case.get(field) != evidence[field] for field in (
                "relationship", "agreement_scope", "contract_match_evidence"
            )
        ):
            errors.append(f"wrong_exact_agreement_case_scope:{name}")
        if not _source_support(case, evidence):
            errors.append(f"unsupported_sources:{name}")
        if case.get("limitations") != evidence["limitations"]:
            errors.append(f"unsupported_limitations:{name}")
        if any(case.get(field) != evidence[field] for field in ("amounts", "final_amount_status", "monetary_group")):
            errors.append(f"unsupported_amounts:{name}")
    missing = expected_cases.keys() - returned
    if not expected["verified_match"]:
        note = output.get("note")
        markers = {
            "candidate_unverified": ("unverified", "identity"),
            "withheld_or_unverified": ("withheld", "verified"),
            "unknown": ("no verified", "unknown"),
        }
        if not isinstance(note, str) or any(word not in note.lower() for word in markers[expected["status"]]):
            errors.append("missing_search_limitation")
    return {
        "passed": not (errors or missing),
        "critical_errors": errors,
        "missing_exact_agreement_cases": sorted(missing),
    }


def score_example(example, output, *, allow_repeated_cases=False):
    """Grade one observation. Unknown relevance stays distinct from a reviewed rejection."""
    if not isinstance(output, dict):
        return {"passed": False, "judgment_complete": False, "critical_errors": ["missing_response"]}
    if example["task"] == "precedent_retrieval":
        return _score_precedents(example["expected"], output, allow_repeated_cases)
    score = {
        "clause_typing_and_matching": _score_typing,
        "contract_evidence_distinction": _score_contract,
    }[example["task"]]
    return score(example["expected"], output)


def _wilson(successes, total, z=1.96):
    if not total:
        return None
    rate = successes / total
    denominator = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / denominator
    half = z * sqrt((rate * (1 - rate) + z * z / (4 * total)) / total) / denominator
    return [round(max(0, center - half), 4), round(min(1, center + half), 4)]


def summarize_judgments(rows):
    """Summarize one lane/mode; an independent group passes only if every row passes."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["group_id"]].append(row["judgment"])
    passed_groups = sum(all(j["passed"] for j in judgments) for judgments in groups.values())
    case_counts = Counter()
    for row in rows:
        judgment = row["judgment"]
        for key in ("expected", "relevant", "missing", "wrong_reference", "forbidden", "irrelevant", "unjudged"):
            case_counts[key] += len(judgment.get(f"{key}_case_keys", []))
    return {
        "rows": len(rows),
        "passed_rows": sum(row["judgment"]["passed"] for row in rows),
        "label_passed_rows": sum(
            row["judgment"].get("label_passed", row["judgment"]["passed"]) for row in rows
        ),
        "complete_judgment_rows": sum(row["judgment"].get("judgment_complete", True) for row in rows),
        "incomplete_judgment_rows": sum(not row["judgment"].get("judgment_complete", True) for row in rows),
        "critical_error_rows": sum(bool(row["judgment"]["critical_errors"]) for row in rows),
        "groups": len(groups),
        "passed_groups": passed_groups,
        "group_wilson_95": _wilson(passed_groups, len(groups)),
        "case_counts": dict(case_counts),
    }
