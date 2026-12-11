"""Build an exposure ledger over the historical manifest and derive labels from retained reviews."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from functools import cache
from itertools import combinations
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = EVAL_DIR / "manifest.json"
COHORT_PATH = EVAL_DIR / "cohort.json"
NEW_QUERIES_PATH = EVAL_DIR / "new_queries.json"
FULL_CONTRACTS_PATH = EVAL_DIR / "full_contracts.json"
RESEARCH_DIR = EVAL_DIR.parent / "docs" / "research" / "litigation-2026-12-03"
RESEARCH_FILES = (
    "contract-identities.json",
    "canonical-results.json",
    "verified-matches.json",
    "analogous/curated-cases.json",
    "analogous/verified-matches.json",
    "analogous/rejected-links.json",
)
LANES = {
    "clause_typing_and_matching": "clause_typing",
    "precedent_retrieval": "indexed_precedent_lookup",
    "contract_evidence_distinction": "indexed_contract_lookup",
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _sha_crlf_canonical(path):
    """SHA-256 of a text file with CRLF line endings, whatever git autocrlf checked out.

    eval/manifest.json carries no `-text` attribute, so it is LF on Linux and CRLF on
    Windows, while the ledger recorded the Windows (CRLF) hash. Canonicalising to CRLF
    keeps one hash on both platforms; any real content change still alters it."""
    return _sha(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def _words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def _filing_exhibit(external_id):
    # Match the CUAD source filing and exhibit, including split exhibit copies
    # and amendment/new suffixes, without equating other exhibits in the filing.
    patterns = (r"^(.+?_EX-[^_]+_[0-9]+)_EX-", r"^(.+?-EX-[0-9]+(?:\.[A-Z0-9()]+)*)-")
    for pattern in patterns:
        match = re.match(pattern, external_id, re.IGNORECASE)
        if match:
            return match[1].casefold()
    return None


class Groups:
    def __init__(self):
        self.parents = {}
        self.evidence = Counter()

    def root(self, key):
        parent = self.parents.setdefault(key, key)
        if parent != key:
            self.parents[key] = self.root(parent)
        return self.parents[key]

    def join(self, left, right, evidence):
        first, second = sorted((self.root(left), self.root(right)))
        if first != second:
            self.parents[second] = first
            self.evidence[evidence] += 1


@cache
def _research():
    identities, canonical, exact, analogies, reviews, rejected = (
        _read(RESEARCH_DIR / name) for name in RESEARCH_FILES
    )
    return identities, canonical["records"], exact, analogies, reviews, rejected


def _group_rows(rows):
    groups = Groups()
    identities, canonical, _, analogies, _, rejected = _research()
    for identity in identities:
        exhibit = _filing_exhibit(identity["external_id"])
        if exhibit:
            groups.join(f"contract:{identity['id']}", f"filing:{exhibit}", "filing_exhibit")
    for record in canonical:
        contract = f"contract:{record['contract_id']}"
        for case in record["cases"]:
            name = " ".join(_words(case["case_name"]))
            groups.join(contract, f"case_name:{name}", "canonical_case_name")
            if case.get("docket") and case.get("court"):
                docket = " ".join(_words(f"{case['court']} {case['docket']}"))
                groups.join(contract, f"docket:{docket}", "canonical_docket")
    for case in analogies:
        key = f"case:{case['case_key']}"
        groups.join(key, f"case_name:{' '.join(_words(case['case_name']))}", "curated_case_name")
        for link in case["links"]:
            groups.join(key, f"clause:{link['clause_id']}", "curated_case_link")
            groups.join(key, f"contract:{link['contract_id']}", "curated_contract_link")
    for review in rejected:
        for cid in review.get("clause_ids") or [review["clause_id"]]:
            groups.join(f"case:{review['case_key']}", f"clause:{cid}", "rejected_comparison")

    shingles = {}
    for row in rows:
        key, source = row["id"], row["source_ref"]
        groups.join(key, f"historical:{row['group_id']}", "historical_group")
        for name in ("contract", "clause"):
            if (value := source.get(f"{name}_id")) is not None:
                groups.join(key, f"{name}:{value}", f"{name}_identity")
        groups.join(key, f"hash:{row['source_hash']}", "identical_source_hash")
        if constructed := source.get("constructed_id"):
            family = constructed.split("_", 1)[0]
            if family in {"fm", "cap"}:
                family = "force_majeure_liability_boundary"
            groups.join(key, f"construction:{family}", "constructed_family")
        if "text" in row["input"]:
            words = _words(row["input"]["text"])
            if words:
                normalized = _sha(" ".join(words).encode("utf-8"))
                groups.join(key, f"normalized:{normalized}", "normalized_text")
            shingles[key] = set(zip(words, words[1:], words[2:], words[3:], words[4:]))

    for (left, a), (right, b) in combinations(shingles.items(), 2):
        smaller = min(len(a), len(b))
        if smaller < 16 or groups.root(left) == groups.root(right):
            continue
        common = len(a & b)
        if common / (len(a) + len(b) - common) >= 0.8 or (
            smaller >= 30 and common / smaller >= 0.95
        ):
            groups.join(left, right, "near_duplicate_text")

    by_root = defaultdict(list)
    for row in rows:
        by_root[groups.root(row["id"])].append(row)
    return sorted(by_root.values(), key=lambda members: members[0]["id"]), dict(groups.evidence)


def _dedup_key(row):
    if row["task"] == "contract_evidence_distinction":
        return row["task"], row["input"]["contract_id"]
    return row["task"], row["source_hash"]


def build_cohort():
    historical = _read(MANIFEST_PATH)
    rows = sorted(historical["examples"], key=lambda row: row["id"])
    if len(rows) != len({row["id"] for row in rows}) or len(rows) > historical["max_allowed"]:
        raise ValueError("Invalid historical IDs or semantic-example cap")
    groups, merge_operations = _group_rows(rows)
    entries = []
    for members in groups:
        group_id = f"group:{members[0]['id']}"
        exposure = sorted({row["split"] for row in members})
        split = "quarantine" if "test" in exposure and len(exposure) > 1 else (
            "dev" if "dev" in exposure else exposure[0]
        )
        canonical = {}
        for row in sorted(members, key=lambda row: (row["split"] != split, row["id"])):
            canonical.setdefault(_dedup_key(row), row["id"])
        for row in members:
            retained = canonical[_dedup_key(row)]
            entries.append({
                "id": row["id"],
                "group_id": group_id,
                "original_split": row["split"],
                "effective_split": split,
                "original_group_splits": exposure,
                "evaluation_lane": LANES[row["task"]],
                "canonical_id": retained,
            })
    entries.sort(key=lambda entry: entry["id"])
    active = [e for e in entries if e["effective_split"] != "quarantine" and e["id"] == e["canonical_id"]]
    new_queries = _new_queries(rows, entries)
    compositions = _read(FULL_CONTRACTS_PATH)["compositions"]
    for composition in compositions:
        originals = {r["id"]: r for r in rows}
        if any(originals[s["id"]]["split"] != "dev" for s in composition["sections"]):
            raise ValueError("Full-contract development compositions require exposed development rows")
    total = len(rows) + len(new_queries) + len(compositions)
    if total > historical["max_allowed"]:
        raise ValueError("The semantic-example cap includes repeats and new compositions")
    active_counts = Counter(e["effective_split"] for e in active)
    active_counts.update(row["split"] for row in new_queries)
    return {
        "version": 2,
        "historical_manifest_sha256": _sha_crlf_canonical(MANIFEST_PATH),
        "research_sha256": {name: _sha((RESEARCH_DIR / name).read_bytes()) for name in RESEARCH_FILES},
        "semantic_examples_charged": total,
        "semantic_examples_limit": historical["max_allowed"],
        "original_semantic_examples": len(rows),
        "new_semantic_examples": len(new_queries) + len(compositions),
        "new_query_sha256": _sha(NEW_QUERIES_PATH.read_bytes()),
        "full_contract_sha256": _sha(FULL_CONTRACTS_PATH.read_bytes()),
        "new_query_counts": dict(Counter(row["split"] for row in new_queries)),
        "full_contract_integration_only_ids": [row["id"] for row in compositions],
        "group_count": len(groups),
        "original_split_counts": dict(Counter(e["original_split"] for e in entries)),
        "effective_split_counts_including_duplicates": dict(Counter(e["effective_split"] for e in entries)),
        "active_historical_split_counts": dict(Counter(e["effective_split"] for e in active)),
        "active_split_counts": dict(active_counts),
        "active_split_group_counts": dict(sorted(Counter(
            split for split, _ in {(e["effective_split"], e["group_id"]) for e in active}
        ).items())),
        "moved_from_validation_to_dev": [e["id"] for e in entries if e["original_split"] == "val"
                                         and e["effective_split"] == "dev"],
        "quarantined_ids": [e["id"] for e in entries if e["effective_split"] == "quarantine"],
        "duplicate_ids": [e["id"] for e in entries if e["id"] != e["canonical_id"]],
        "group_union_operations": merge_operations,
        "entries": entries,
        "new_query_entries": [
            {key: row[key] for key in ("id", "group_id", "split", "evaluation_lane", "source_hash")}
            for row in new_queries
        ],
    }


@cache
def published_references():
    """Reviewed clause references by case and clause, independent of query labels."""
    _, _, _, analogies, reviews, _ = _research()
    verified = {review["case_key"]: review for review in reviews if review["disposition"] == "publish"}
    references = {}
    for case in analogies:
        key = case["case_key"]
        if key not in verified:
            continue
        review = verified[key]
        serialized = json.dumps(case, sort_keys=True, ensure_ascii=False).encode("utf-8")
        if _sha(serialized) != review["record_sha256"] or case["source_url"] != review["source_url"]:
            raise ValueError(f"Reviewed analogy record changed: {key}")
        for link in case["links"]:
            references[key, link["clause_id"]] = {
                "text": link["clause_quote"],
                "source_urls": sorted({source["url"] for source in case["sources"]}),
                "required_source_url": review["source_url"],
                "limitations": case["limitations"],
                "similarity_basis": link["similarity_basis"],
                "material_differences": link["material_differences"],
                "amounts": case["amounts"],
            }
    return references


def _precedent_labels(duplicates):
    _, _, _, _, _, rejected = _research()
    expected, forbidden, irrelevant = defaultdict(set), set(), set()
    ids = {row["source_ref"]["clause_id"] for row in duplicates}
    for (key, cid), reference in published_references().items():
        if cid not in ids:
            continue
        if _sha(reference["text"].encode("utf-8")) != duplicates[0]["source_hash"]:
            raise ValueError(f"Reviewed reference text differs from its lookup query: {cid}")
        expected[key].add(cid)
    for review in rejected:
        if ids.intersection(review.get("clause_ids") or [review["clause_id"]]):
            key = review["case_key"]
            forbidden.add(key)
            # The Kimble decision comparison was withheld because accrual after
            # patent expiry could not be established from the proposed clause.
            if key != "kimble-marvel-post-patent-royalties":
                irrelevant.add(key)
    if not (expected or forbidden) or expected.keys() & forbidden:
        raise ValueError(f"Missing or conflicting comparison review for {duplicates[0]['id']}")
    return {
        "expected_case_keys": sorted(expected),
        "expected_reference_clause_ids": {key: sorted(ids) for key, ids in sorted(expected.items())},
        "forbidden_case_keys": sorted(forbidden),
        "irrelevant_case_keys": sorted(irrelevant),
        "relationship": "analogous_different_agreement",
    }


def _new_queries(rows, entries):
    historical = {row["id"]: row for row in rows}
    ledger = {entry["id"]: entry for entry in entries}
    references = published_references()
    seen_queries = {
        " ".join(_words(row["input"]["text"])) for row in rows if "text" in row["input"]
    } | {" ".join(_words(ref["text"])) for ref in references.values()}
    seen_ids = set(historical)
    result = []
    for query in _read(NEW_QUERIES_PATH)["queries"]:
        anchor = historical[query["anchor_id"]]
        entry = ledger[anchor["id"]]
        split = entry["effective_split"]
        identity = " ".join(_words(query["text"]))
        if split not in {"dev", "val"} or identity in seen_queries or query["id"] in seen_ids:
            raise ValueError("New wording checks must be distinct and attached to an exposed source family")
        seen_queries.add(identity)
        seen_ids.add(query["id"])
        refs = query["expected_reference_clause_ids"]
        forbidden = query["forbidden_case_keys"]
        scope = [r for r in rows if ledger[r["id"]]["group_id"] == entry["group_id"]
                 and r["task"] == "precedent_retrieval"]
        family_clauses = {r["source_ref"]["clause_id"] for r in scope}
        for key, clause_ids in refs.items():
            if not clause_ids or not set(clause_ids) <= family_clauses or any(
                references[key, cid]["required_source_url"] != query["source_url"] for cid in clause_ids
            ):
                raise ValueError(f"Unverified query reference for {query['id']}")
        rejected_at_anchor = _precedent_labels([anchor])["forbidden_case_keys"]
        if (not set(forbidden) <= set(rejected_at_anchor)
                or not set(query["irrelevant_case_keys"]) <= set(forbidden)):
            raise ValueError(f"Unverified contrast for {query['id']}")
        result.append({
            "id": query["id"],
            "task": "precedent_retrieval",
            "subtask": "new_wording_retrieval",
            "group_id": entry["group_id"],
            "split": split,
            "original_group_splits": entry["original_group_splits"],
            "original_ids": [],
            "evaluation_lane": "new_wording_retrieval",
            "provenance": "constructed_from_reviewed_mechanism",
            "label_status": "constructed_unseen_wording",
            "selection_reason": query["basis"],
            "source_ref": {"anchor_id": anchor["id"], "source_url": query["source_url"]},
            "source_hash": _sha(query["text"].encode("utf-8")),
            "input": {"text": query["text"]},
            "expected": {
                "clause_type": query["clause_type"],
                "expected_case_keys": sorted(refs),
                "expected_reference_clause_ids": refs,
                "forbidden_case_keys": forbidden,
                "irrelevant_case_keys": query["irrelevant_case_keys"],
                "relationship": "analogous_different_agreement",
            },
        })
    return result


def _contract_labels(row):
    _, canonical, exact, _, _, _ = _research()
    cid = row["input"]["contract_id"]
    record = next(r for r in canonical if r["contract_id"] == cid)
    if _sha(json.dumps(record, sort_keys=True).encode("utf-8")) != row["source_hash"]:
        raise ValueError(f"Historical exact-contract source changed: {cid}")
    reviews = [review for review in exact if review["contract_id"] == cid]
    cases = {}
    for review in reviews:
        if review.get("disposition", "publish") != "publish":
            continue
        verified = [
            case for case in record["cases"]
            if case["match_status"] == "verified"
            and case["case_name"] == review.get("case_name", case["case_name"])
            and case["agreement_scope"] == review["agreement_scope"]
            and case["relationship"] == review["relationship"]
            and review["source_url"] in {source["url"] for source in case["sources"]}
        ]
        if len(verified) != 1:
            raise ValueError(f"Exact-contract review must establish one identified case: {cid}")
        case = verified[0]
        cases[case["case_name"]] = {
            "relationship": case["relationship"],
            "agreement_scope": case["agreement_scope"],
            "contract_match_evidence": case["contract_match_evidence"],
            "source_urls": sorted({source["url"] for source in case["sources"]}),
            "required_source_url": review["source_url"],
            "limitations": case["limitations"],
            "amounts": case["amounts"],
            "final_amount_status": case["final_amount_status"],
            "monetary_group": case.get("monetary_group"),
        }
    if cases:
        status = "verified_exact_contract"
    elif record["status"] == "candidate_match":
        status = "candidate_unverified"
    elif record["status"] == "verified_match" and any(r.get("disposition") == "withhold" for r in reviews):
        status = "withheld_or_unverified"
    else:
        status = "unknown"
    return {
        "contract_id": cid,
        "status": status,
        "verified_match": bool(cases),
        "relationships": sorted({case["relationship"] for case in cases.values()}),
        "cases": cases,
        "research_status": record["status"],
        "review_withheld": any(r.get("disposition") == "withhold" for r in reviews),
    }


def load_examples(split):
    """Return only active corrected examples for the requested split."""
    if split not in {"dev", "val", "test"}:
        raise ValueError("Unknown evaluation split")
    ledger = _read(COHORT_PATH)
    if ledger != build_cohort():
        raise ValueError("Cohort ledger changed; regenerate and review grouping before evaluation")
    originals = {row["id"]: row for row in _read(MANIFEST_PATH)["examples"]}
    selected = defaultdict(list)
    for entry in ledger["entries"]:
        if entry["effective_split"] == split:
            selected[entry["canonical_id"]].append(entry)
    rows = []
    for retained, duplicates in sorted(selected.items()):
        entry = next(e for e in duplicates if e["id"] == retained)
        row = {
            **originals[retained],
            "group_id": entry["group_id"],
            "split": split,
            "evaluation_lane": entry["evaluation_lane"],
            "original_ids": [e["id"] for e in duplicates],
            "original_group_splits": entry["original_group_splits"],
        }
        if row["task"] == "precedent_retrieval":
            originals_for_row = [originals[e["id"]] for e in duplicates]
            row["expected"] = _precedent_labels(originals_for_row)
            row["source_ref"] = {
                "clause_id": row["source_ref"]["clause_id"],
                "contract_id": row["source_ref"]["contract_id"],
                "clause_ids": sorted({original["source_ref"]["clause_id"] for original in originals_for_row}),
                "contract_ids": sorted({original["source_ref"]["contract_id"] for original in originals_for_row}),
                "published_case_keys": row["expected"]["expected_case_keys"],
                "forbidden_case_keys": row["expected"]["forbidden_case_keys"],
                "research_files": [
                    "analogous/curated-cases.json",
                    "analogous/verified-matches.json",
                    "analogous/rejected-links.json",
                ],
            }
            row["subtask"] = ("published_analogy" if row["expected"]["expected_case_keys"]
                              else "rejected_or_withheld_analogy")
            row["label_status"] = "research_reviewed" if row["expected"]["expected_case_keys"] else "research_rejected"
            row["selection_reason"] = "Indexed lookup scored from the review of each linked clause"
        if row["task"] == "contract_evidence_distinction":
            row["expected"] = _contract_labels(row)
            row["source_ref"] = {
                **row["source_ref"],
                "research_files": ["canonical-results.json", "verified-matches.json"],
            }
            row["subtask"] = {
                "verified_exact_contract": "verified_exact_contract",
                "candidate_unverified": "candidate_unverified",
                "withheld_or_unverified": "withheld_exact_lead",
                "unknown": "no_public_match_unknown",
            }[row["expected"]["status"]]
            row["label_status"] = (
                "research_unverified" if row["subtask"] == "candidate_unverified" else
                "research_rejected" if row["subtask"] == "withheld_exact_lead" else "research_reviewed"
            )
            row["selection_reason"] = "Exact-agreement evidence graded against canonical search and publication review"
        rows.append(row)
    return rows + [r for r in _new_queries(originals.values(), ledger["entries"]) if r["split"] == split]


if __name__ == "__main__":
    cohort = build_cohort()
    COHORT_PATH.write_text(json.dumps(cohort, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(
        f"Charged {cohort['semantic_examples_charged']}/{cohort['semantic_examples_limit']} examples. "
        f"Active rows {cohort['active_split_counts']}. Quarantined {len(cohort['quarantined_ids'])}."
    )
