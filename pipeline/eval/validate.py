"""Offline corpus integrity and acceptance gates; never invokes a model."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import re

from pipeline.defects import DefectInput
from .common import ROOT, clauses, indexed, input_hash, load_rows, read_json

FAMILIES = {"coc": 200, **dict.fromkeys(("liability", "termination", "payment", "indemnity", "warranty",
                                        "confidentiality_ip", "restrictions", "disputes"), 100)}
QUOTAS = {("tune", "faulty"): 1000, ("tune", "clean"): 150, ("tune", "insufficient_context"): 100,
          ("holdout", "faulty"): 250, ("holdout", "clean"): 36, ("holdout", "insufficient_context"): 24}


def valid_span(span, text):
    return (isinstance(span, dict) and type(span.get("start")) is int and type(span.get("end")) is int
            and 0 <= span["start"] < span["end"] <= len(text))


def near_duplicates(inputs):
    """Surface cosmetic variants; semantic independence still needs content review."""
    rows = []
    for case in inputs:
        words = re.findall(r"[a-z]+|#", re.sub(r"\d+", "#", case["text"].casefold()))
        shingles = {tuple(words[i:i + 5]) for i in range(max(0, len(words) - 4))}
        rows.append((case, shingles))
    matches = []
    for i, (a, left) in enumerate(rows):
        if not left:
            continue
        for b, right in rows[i + 1:]:
            if a["scenario_id"] == b["scenario_id"] or not right:
                continue
            if min(len(left), len(right)) / max(len(left), len(right)) < .85:
                continue
            similarity = len(left & right) / len(left | right)
            if similarity >= .85:
                matches.append({"ids": [a["id"], b["id"]], "similarity": round(similarity, 3),
                                "cross_split": a["split"] != b["split"]})
    return matches


def validate(root: Path = ROOT, *, require_complete=True) -> dict:
    errors, warnings = [], []
    inputs = indexed(load_rows(root, "inputs"))
    gold = indexed(load_rows(root, "gold"))
    reviews = indexed(load_rows(root, "reviews"))
    registry = read_json(root / "rules.json")
    manifest = read_json(root / "manifest.json")
    if manifest.get("rule_version") != registry["version"]:
        errors.append("manifest rule version differs from registry")
    rules = indexed(registry["rules"])
    source_catalogue = read_json(root / "authorities.json")
    authorities = indexed(source_catalogue["authorities"])
    if source_catalogue.get("version") != registry["version"]:
        errors.append("authority catalogue version differs from registry")
    frozen = manifest.get("frozen_holdout_sha256", {})
    holdout_files = {p for files in manifest.get("split_files", {}).get("holdout", {}).values() for p in files}
    if holdout_files and set(frozen) != holdout_files:
        errors.append("frozen holdout hashes must cover exactly the holdout shards")
    for path, expected_hash in frozen.items():
        if path not in holdout_files:
            continue
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != expected_hash:
            errors.append(f"frozen holdout hash differs: {path}")
    if inputs.keys() != gold.keys() or inputs.keys() != reviews.keys():
        errors.append("inputs, gold and accepted review IDs must match exactly")
    for split in ("tune", "holdout"):
        expected = {cid for cid, case in inputs.items() if case["split"] == split}
        for kind in ("inputs", "gold", "reviews"):
            try:
                if set(indexed(load_rows(root, kind, split=split))) != expected:
                    errors.append(f"split shard IDs differ: {split}/{kind}")
            except (KeyError, ValueError, TypeError) as exc:
                errors.append(f"invalid split shard mapping: {split}/{kind}: {exc}")
    for rule in rules.values():
        if not all(rule.get(k) for k in ("question", "reason", "applicability", "context_requirements", "families")):
            errors.append(f"incomplete rule {rule['id']}")
        if rule["basis"] == "legal" and not rule.get("authority_ids"):
            errors.append(f"legal rule lacks authority {rule['id']}")
        if not set(rule.get("authority_ids", [])) <= authorities.keys():
            errors.append(f"unknown rule authority {rule['id']}")
    for authority in authorities.values():
        if not all(authority.get(k) for k in ("jurisdiction", "url", "pinpoint", "rule_summary", "applicability", "exceptions",
                                             "effective_version", "original_effective_date", "effective_date_source",
                                             "effective_date_basis", "applicable_as_of", "accessed_on")):
            errors.append(f"incomplete authority {authority['id']}")
    counts, faulty_families, legal = Counter(), Counter(), Counter()
    multiple, paired_controls = Counter(), Counter()
    scenario_cases = defaultdict(list)
    scenarios, hashes, faulty_per_scenario = defaultdict(set), defaultdict(list), Counter()
    for cid, case in inputs.items():
        try:
            DefectInput.model_validate({k: case[k] for k in ("text", "client_side", "brief", "jurisdiction", "facts")})
            assert case["jurisdiction"] in {"NY", "DE"}
            assert case["family"] in FAMILIES and (case["split"], case["kind"]) in QUOTAS
            expected_hash = input_hash(case)
            hashes[expected_hash].append(cid)
            scenarios[case["scenario_id"]].add(case["split"])
            scenario_cases[case["scenario_id"]].append(case)
            counts[case["split"], case["kind"]] += 1
            labels = gold[cid]["labels"]
            assert labels, "gold labels empty"
            assert gold[cid]["input_sha256"] == expected_hash, "gold hash mismatch"
            assert gold[cid]["primary_basis"] in {"legal", "drafting", "brief"}
            parts = {p["id"]: p for p in clauses(case["text"])}
            seen = set()
            for label in labels:
                key = label["rule_id"], label["clause_id"]
                assert key not in seen, "duplicate gold rule/clause"
                seen.add(key)
                assert label["rule_id"] in rules and label["clause_id"] in parts
                assert label["status"] in {"present", "absent", "insufficient_context"}
                assert label["reason"] and isinstance(label["repair"], str)
                assert all(valid_span(s, case["text"]) for s in label["evidence"]), "invalid evidence offsets"
                assert all(any(p["start"] <= s["start"] < s["end"] <= p["end"] for p in parts.values())
                           for s in label["evidence"]), "evidence crosses paragraph boundaries"
                assert set(label["authority_ids"]) <= authorities.keys()
                assert set(label["authority_ids"]) <= set(rules[label["rule_id"]].get("authority_ids", [])), "authority outside rule"
                assert all(authorities[a]["jurisdiction"] == case["jurisdiction"] for a in label["authority_ids"]), "authority jurisdiction differs"
                if label["status"] == "present":
                    assert label["evidence"] and label["repair"], "positive needs evidence and repair"
                    if rules[label["rule_id"]]["basis"] == "legal":
                        assert label["authority_ids"], "legal positive needs source"
            positives = [l for l in labels if l["status"] == "present"]
            if case["kind"] == "faulty":
                assert positives, "faulty example has no defect"
                faulty_per_scenario[case["scenario_id"]] += 1
                if len(positives) >= 2:
                    multiple[case["split"]] += 1
                faulty_families[case["split"], case["family"]] += 1
                if gold[cid]["primary_basis"] == "legal":
                    assert any(rules[l["rule_id"]]["basis"] == "legal" for l in positives)
                    legal[case["split"], case["jurisdiction"]] += 1
            elif case["kind"] == "clean":
                assert all(l["status"] == "absent" for l in labels), "clean example is not clean"
            else:
                assert not positives and any(l["status"] == "insufficient_context" for l in labels)
            review = reviews[cid]
            assert review["input_sha256"] == expected_hash and review["decision"] == "accepted"
            assert review["reviewer"] and review["independent_labels"] and review["checks"]
            label_keys = lambda rows: sorted((l["rule_id"], l["clause_id"], l["status"]) for l in rows)
            assert label_keys(review["independent_labels"]) == label_keys(labels), "accepted review labels differ from gold"
        except (KeyError, AssertionError, ValueError, TypeError) as exc:
            errors.append(f"{cid}: {exc}")
    if any(len(s) != 1 for s in scenarios.values()):
        errors.append("scenario family crosses tuning/holdout boundary")
    if any(n > 2 for n in faulty_per_scenario.values()):
        errors.append("more than two faulty variants in one scenario")
    for members in scenario_cases.values():
        if any(c["kind"] == "faulty" for c in members):
            for c in members:
                if c["kind"] == "clean":
                    paired_controls[c["split"]] += 1
    for ids in hashes.values():
        if len(ids) > 1:
            errors.append(f"identical model-visible inputs: {ids}")
    similar = near_duplicates(list(inputs.values()))
    for pair in similar:
        if pair["cross_split"]:
            errors.append(f"near-duplicate clauses across splits: {pair['ids']}")
        else:
            warnings.append(f"review scenario independence for near-duplicate clauses: {pair['ids']}")
    declared = manifest.get("counts", {})
    if declared.get("total") != len(inputs) or any(declared.get(split, {}).get(kind, 0) != n for (split, kind), n in counts.items()):
        errors.append("manifest counts differ from actual records")
    if require_complete:
        if counts != Counter(QUOTAS):
            errors.append(f"case quotas differ: {dict(counts)}")
        for family, n in FAMILIES.items():
            for split, expected in (("tune", n), ("holdout", n // 4)):
                if faulty_families[split, family] != expected:
                    errors.append(f"faulty family quota: {split}/{family}")
        if legal != Counter({("tune", "NY"): 125, ("tune", "DE"): 125, ("holdout", "NY"): 30, ("holdout", "DE"): 30}):
            errors.append(f"legal quotas differ: {dict(legal)}")
        for split, minimum in (("tune", 500), ("holdout", 125)):
            count = sum(scenarios[s] == {split} for s in faulty_per_scenario)
            if count < minimum:
                errors.append(f"too few distinct faulty scenarios in {split}: {count}")
        for split, multi_minimum, pair_minimum in (("tune", 200, 50), ("holdout", 50, 10)):
            if multiple[split] < multi_minimum:
                errors.append(f"too few multiple-defect cases in {split}: {multiple[split]}")
            if paired_controls[split] < pair_minimum:
                errors.append(f"too few repaired clean pairs in {split}: {paired_controls[split]}")
    size = sum(p.stat().st_size for p in root.rglob("*") if p.is_file() and "staging" not in p.relative_to(root).parts and not any(x.startswith(".") for x in p.relative_to(root).parts))
    if size >= 15 * 1024 * 1024:
        errors.append("corpus exceeds 15 MiB")
    return {"ok": not errors, "records": len(inputs), "bytes": size, "counts": {f"{a}/{b}": n for (a, b), n in sorted(counts.items())},
            "errors": errors, "warnings": warnings, "near_duplicate_pairs": similar,
            "multiple_defect_cases": dict(multiple), "paired_clean_controls": dict(paired_controls),
            "limits": "Mechanical checks do not certify independent scenario conception or legal correctness; see review ledger."}
