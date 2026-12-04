"""Build a metadata-only CUAD frame and deterministic disjoint source draw list."""
from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import sys
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FRAME = ROOT / "docs/research/litigation-2026-12-03/coverage.csv"
IDENTITIES = ROOT / "docs/research/litigation-2026-12-03/contract-identities.json"
MANIFEST = ROOT / "eval/manifest.json"
ARCHIVE = Path("M:/Coding_Projects/quantify/data/raw/cuad/data.zip")
REFERENCE_INVENTORY = ROOT / "docs/implementation/2026-12-04/published-reference-inventory.json"
REFERENCE_DIGEST = "5e66ca66425b1aee66016ef8321d07ac1b8487a252a578b723c916033f7f34f2"
SEED = 20261204

TYPE_MARKERS = (
    ("confidentiality", re.compile(r"\b(non[- ]?disclosure|confidentiality|nda)\b", re.I)),
    ("employment", re.compile(r"\b(employment|executive|severance)\b", re.I)),
    ("license", re.compile(r"\b(license|licence|software|patent|trademark)\b", re.I)),
    ("supply", re.compile(r"\b(supply|supplier|purchase|purchasing|procurement)\b", re.I)),
    ("distribution", re.compile(r"\b(distribution|distributor|reseller)\b", re.I)),
    ("services", re.compile(r"\b(service|services|consulting|consultant)\b", re.I)),
    ("lease", re.compile(r"\b(lease|rental|tenancy)\b", re.I)),
    ("credit", re.compile(r"\b(credit|loan|lending|promissory)\b", re.I)),
    ("merger", re.compile(r"\b(merger|acquisition|stock purchase|asset purchase)\b", re.I)),
    ("research", re.compile(r"\b(research|clinical|collaboration|alliance)\b", re.I)),
    ("development", re.compile(r"\b(development|manufacturing|production)\b", re.I)),
    ("marketing", re.compile(r"\b(marketing|advertising|promotion|endorsement)\b", re.I)),
    ("franchise", re.compile(r"\b(franchise|franchising)\b", re.I)),
    ("insurance", re.compile(r"\b(insurance|underwriting|reinsurance)\b", re.I)),
    ("partnership", re.compile(r"\b(partnership|joint venture|operating agreement)\b", re.I)),
)
SUFFIXES = {"inc", "incorporated", "corp", "corporation", "co", "company", "llc", "lp", "llp", "ltd", "limited", "plc"}
TARGET_CATEGORIES = {"Exclusivity", "Liquidated Damages", "Anti-Assignment", "Non-Transferable License"}
MECHANISMS = {
    "wood": ["Exclusivity"],
    "jmd": ["Liquidated Damages"],
    "ppg": ["Anti-Assignment", "Non-Transferable License"],
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_party(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    tokens = re.findall(r"[a-z0-9]+", value)
    tokens = [token for token in tokens if token not in SUFFIXES]
    return " ".join(sorted(tokens))


def title_type(title: str) -> str:
    markers = [name for name, pattern in TYPE_MARKERS if pattern.search(title)]
    return "+".join(markers) if markers else "unknown"


def historical_ids() -> set[int]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    examples = manifest.get("examples", [])
    return {
        x["source_ref"]["contract_id"]
        for x in examples
        if isinstance(x.get("source_ref"), dict)
        and isinstance(x["source_ref"].get("contract_id"), int)
        and not isinstance(x["source_ref"].get("contract_id"), bool)
    }


def build() -> dict:
    identities = json.loads(IDENTITIES.read_text(encoding="utf-8"))
    title_to_id = {str(row["external_id"]): int(row["id"]) for row in identities}
    with FRAME.open("r", encoding="utf-8-sig", newline="") as stream:
        records = {
            int(row["contract_id"]): {
                "title": row["title"] or "",
                "date": row["agreement_dates"] or "",
                "parties": row["parties"] or "",
            }
            for row in csv.DictReader(stream)
        }
    old = historical_ids()
    docs: dict[int, dict] = {}
    with zipfile.ZipFile(ARCHIVE) as archive:
        raw = json.loads(archive.read("CUADv1.json"))
    for document in raw.get("data", []):
        title = str(document.get("title", ""))
        contract_id = title_to_id.get(title)
        if contract_id is None or contract_id not in records:
            continue
        answers: dict[str, int] = defaultdict(int)
        for paragraph in document.get("paragraphs", []):
            for question in paragraph.get("qas", []):
                category = str(question.get("id", "")).rsplit("__", 1)[-1]
                count = len(question.get("answers", []))
                if count:
                    answers[category] += count
        context_lengths = [len(p.get("context", "")) for p in document.get("paragraphs", [])]
        docs[contract_id] = {
            **records[contract_id],
            "contract_id": contract_id,
            "answer_counts": dict(answers),
            "context_lengths": context_lengths,
        }

    families: dict[tuple[str, str], list[int]] = defaultdict(list)
    for contract_id, doc in docs.items():
        party = normalize_party(doc["parties"]) or "unknown-party"
        marker = title_type(doc["title"])
        families[(party, marker)].append(contract_id)

    grouped: dict[str, dict] = {}
    for family_key, member_ids in families.items():
        key_text = "\0".join(family_key)
        gid = hashlib.sha256(key_text.encode("utf-8")).hexdigest()[:20]
        member_docs = [docs[i] for i in sorted(member_ids)]
        grouped[gid] = {
            "group_id": gid,
            "grouping_key_private": list(family_key),
            "contract_ids": sorted(member_ids),
            "historical_link": bool(set(member_ids) & old),
            "documents": member_docs,
            "categories": sorted({c for d in member_docs for c in d["answer_counts"]}),
        }
    eligible = [g for g in grouped.values() if not g["historical_link"]]
    rng = random.Random(SEED)
    available = {g["group_id"]: g for g in eligible}
    taken: set[str] = set()
    slots: list[dict] = []

    def matching_groups(categories: list[str]) -> list[dict]:
        return [g for g in eligible if g["group_id"] not in taken and any(c in g["categories"] for c in categories)]

    def pick(slot_id: str, split: str, role: str, mechanism: str, categories: list[str]) -> bool:
        pool = matching_groups(categories)
        pool.sort(key=lambda g: g["group_id"])
        rng.shuffle(pool)
        for group in pool:
            candidates = [
                (doc, category)
                for doc in group["documents"]
                for category in categories
                if doc["answer_counts"].get(category, 0) > 0
            ]
            if not candidates:
                continue
            doc, category = candidates[rng.randrange(len(candidates))]
            taken.add(group["group_id"])
            slots.append({
                "slot_id": slot_id,
                "split": split,
                "role": role,
                "mechanism": mechanism,
                "category_candidate": category,
                "group_id": group["group_id"],
                "contract_id": doc["contract_id"],
                "source_title": doc["title"],
            })
            return True
        return False

    deficits = []
    for mechanism, categories in MECHANISMS.items():
        for i in range(1, 11):
            if not pick(f"D-P-{mechanism.upper()}-{i:02d}", "development", "positive_candidate", mechanism, categories):
                deficits.append(f"development positive {mechanism} {i}")
        for i in range(1, 16):
            if not pick(f"R-P-{mechanism.upper()}-{i:02d}", "reserved", "positive_candidate", mechanism, categories):
                deficits.append(f"reserved positive {mechanism} {i}")

    def available_categories(group: dict) -> list[str]:
        return sorted({c for d in group["documents"] for c in d["answer_counts"]})

    leftover = [g for g in eligible if g["group_id"] not in taken and available_categories(g)]
    leftover.sort(key=lambda g: g["group_id"])
    rng.shuffle(leftover)
    dev_negative_count = 29  # one development slot is reserved for the runtime-only full contract.
    for i in range(dev_negative_count):
        if i >= len(leftover):
            deficits.append(f"development representative candidate {i + 1}")
            break
        group = leftover[i]
        categories = available_categories(group)
        doc_candidates = [d for d in group["documents"] if any(d["answer_counts"].get(c, 0) for c in categories)]
        doc = doc_candidates[rng.randrange(len(doc_candidates))]
        category = [c for c in categories if doc["answer_counts"].get(c, 0)]
        selected_category = category[rng.randrange(len(category))]
        taken.add(group["group_id"])
        slots.append({"slot_id": f"D-N-REP-{i + 1:02d}", "split": "development", "role": "representative_negative_candidate", "mechanism": ("wood", "jmd", "ppg")[i % 3], "category_candidate": selected_category, "group_id": group["group_id"], "contract_id": doc["contract_id"], "source_title": doc["title"]})

    leftover = [g for g in eligible if g["group_id"] not in taken and available_categories(g)]
    leftover.sort(key=lambda g: g["group_id"])
    rng.shuffle(leftover)
    for i in range(30):
        if i >= len(leftover):
            deficits.append(f"reserved representative candidate {i + 1}")
            break
        group = leftover[i]
        categories = available_categories(group)
        doc_candidates = [d for d in group["documents"] if any(d["answer_counts"].get(c, 0) for c in categories)]
        doc = doc_candidates[rng.randrange(len(doc_candidates))]
        category = [c for c in categories if doc["answer_counts"].get(c, 0)]
        selected_category = category[rng.randrange(len(category))]
        taken.add(group["group_id"])
        slots.append({"slot_id": f"R-N-REP-{i + 1:02d}", "split": "reserved", "role": "representative_negative_candidate", "mechanism": ("wood", "jmd", "ppg")[i % 3], "category_candidate": selected_category, "group_id": group["group_id"], "contract_id": doc["contract_id"], "source_title": doc["title"]})

    for mechanism, categories in MECHANISMS.items():
        for i in range(1, 6):
            if not pick(f"R-N-STRESS-{mechanism.upper()}-{i:02d}", "reserved", "hard_stress_candidate", mechanism, categories):
                deficits.append(f"reserved stress candidate {mechanism} {i}")

    long_candidates = []
    for group in eligible:
        if group["group_id"] in taken:
            continue
        for doc in group["documents"]:
            if any(15000 <= length <= 50000 for length in doc["context_lengths"]):
                long_candidates.append((group, doc))
    long_candidates.sort(key=lambda x: (x[0]["group_id"], x[1]["contract_id"]))
    rng.shuffle(long_candidates)
    # Freeze only the ordered metadata draw list. The runtime-only slot is charged
    # before the custodian selects any one agreement from this list.
    long_draw_order = [
        {"group_id": group["group_id"], "contract_id": doc["contract_id"], "source_title": doc["title"], "context_length": doc["context_lengths"][0] if doc["context_lengths"] else 0}
        for group, doc in long_candidates
    ]

    counts = {
        "frame_records": len(docs),
        "historical_contract_ids": len(old),
        "candidate_records": sum(len(g["contract_ids"]) for g in eligible),
        "candidate_groups": len(eligible),
        "candidate_groups_by_category": {
            c: sum(c in g["categories"] for g in eligible)
            for c in ["Exclusivity", "Liquidated Damages", "Revenue/Profit Sharing", "Anti-Assignment", "Non-Transferable License"]
        },
        "candidate_transfer_union_groups": sum(any(c in g["categories"] for c in MECHANISMS["ppg"]) for g in eligible),
        "draw_counts": {
            "development_positive": sum(s["role"] == "positive_candidate" and s["split"] == "development" for s in slots),
            "reserved_positive": sum(s["role"] == "positive_candidate" and s["split"] == "reserved" for s in slots),
            "development_representative_candidates": sum(s["role"] == "representative_negative_candidate" and s["split"] == "development" for s in slots),
            "reserved_representative_candidates": sum(s["role"] == "representative_negative_candidate" and s["split"] == "reserved" for s in slots),
            "reserved_hard_stress_candidates": sum(s["role"] == "hard_stress_candidate" for s in slots),
            "runtime_only_long_contract_candidates": len(long_draw_order),
        },
        "deficits": deficits,
    }
    payload = {
        "schema_version": 1,
        "roster_id": "cuad-metadata-frame-20261204-v1",
        "seed": SEED,
        "source": {
            "archive_path": str(ARCHIVE),
            "archive_sha256": sha256(ARCHIVE),
            "coverage_sha256": sha256(FRAME),
            "identities_sha256": sha256(IDENTITIES),
            "historical_manifest_sha256": sha256(MANIFEST),
            "published_reference_inventory_path": str(REFERENCE_INVENTORY),
            "published_reference_inventory_sha256": REFERENCE_DIGEST,
        },
        "group_rule": "same normalized full-party metadata plus title-derived broad agreement-type markers; all family members excluded if any member has historical source_ref.contract_id; reviewer near-duplicate/template check remains mandatory",
        "groups": eligible,
        "slots": slots,
        "runtime_long_draw_order": long_draw_order,
        "summary": counts,
    }
    return payload


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(build(), ensure_ascii=False, separators=(",", ":")))
