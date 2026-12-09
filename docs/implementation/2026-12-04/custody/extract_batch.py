"""Charge selected source candidates, then emit a source-only review packet to stdout."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ARCHIVE = Path("M:/Coding_Projects/quantify/data/raw/cuad/data.zip")
LEDGER = ROOT / "docs/implementation/2026-12-04/new-input-ledger.json"
PREREG_PATH = ROOT / "docs/implementation/2026-12-04/preregistration.md"
PREREG_HASH = "6f2b2a2462e4f0781bbee780d905bbb3df59cac2488fb7ab498f027b41eaca29"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def write_json_atomic(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main() -> None:
    roster = json.loads(sys.stdin.buffer.read())
    if roster.get("roster_id") != "cuad-metadata-frame-20261204-v1":
        raise SystemExit("unexpected sealed roster version")
    if roster.get("source", {}).get("published_reference_inventory_sha256") != "5e66ca66425b1aee66016ef8321d07ac1b8487a252a578b723c916033f7f34f2":
        raise SystemExit("published reference inventory digest mismatch")
    selected = []
    positive_per_mechanism = {"wood": 5, "jmd": 5, "ppg": 5}
    negative_per_mechanism = {"wood": 5, "jmd": 5, "ppg": 5}
    for mechanism in ("wood", "jmd", "ppg"):
        choices = [s for s in roster["slots"] if s["split"] == "development" and s["role"] == "positive_candidate" and s["mechanism"] == mechanism]
        selected.extend(choices[:positive_per_mechanism[mechanism]])
    for mechanism in ("wood", "jmd", "ppg"):
        choices = [s for s in roster["slots"] if s["split"] == "development" and s["role"] == "representative_negative_candidate" and s["mechanism"] == mechanism]
        selected.extend(choices[:negative_per_mechanism[mechanism]])
    runtime_index = len(selected)
    if roster.get("runtime_long_draw_order"):
        selected.append({"slot_id": "D-RUNTIME-LONG-01", "split": "development", "role": "runtime_only_whole_contract", "mechanism": None, "category_candidate": None})
    for mechanism in ("wood", "jmd", "ppg"):
        for role in ("positive_candidate", "representative_negative_candidate", "hard_stress_candidate"):
            choices = [s for s in roster["slots"] if s["split"] == "reserved" and s["role"] == role and s["mechanism"] == mechanism]
            if not choices:
                raise SystemExit("reserved source-screen draw list missing a required stratum")
            selected.append(choices[0])
    if not roster.get("runtime_long_draw_order"):
        raise SystemExit("no eligible long-contract metadata candidate; do not select or author an alternate")
    selected_groups = [s["group_id"] for s in selected if s.get("group_id")]
    if len(set(selected_groups)) != len(selected_groups):
        raise SystemExit("draw list reuses an agreement/template group")

    old = json.loads(LEDGER.read_text(encoding="utf-8"))
    if old.get("additional", {}).get("charged") != 0 or old.get("additional", {}).get("entries"):
        raise SystemExit("new-input ledger changed; reconcile before selection")
    if old.get("historical", {}).get("charged") != 200 or old.get("historical", {}).get("immutable") is not True:
        raise SystemExit("historical ledger invariant mismatch")
    if old.get("additional", {}).get("ceiling") != 200:
        raise SystemExit("new allocation ceiling mismatch")

    # Charge before any selected answer text or whole-contract source text is read.
    now = datetime.now(timezone.utc).isoformat()
    ledger = {
        **old,
        "additional": {
            **old["additional"],
            "remaining": 200 - len(selected),
            "charged": len(selected),
            "entries": [
                {
                    "input_id": f"ni_{i:03d}",
                    "split": item["split"],
                    "status": "charged_pending_blind_source_review",
                    "charged_at_utc": now,
                    "source_details": "custodian-sealed; no public row-level mapping",
                }
                for i, item in enumerate(selected, 1)
            ],
        },
        "combined": {"ceiling": 400, "charged": 200 + len(selected)},
        "last_custodian_update_utc": now,
        "custody_packet_status": "awaiting_two_independent_source_reviews",
    }
    write_json_atomic(LEDGER, ledger)

    # The preregistered runtime-only slot is now charged. Draw its agreement group
    # from the frozen metadata order; no source text was read before this point.
    runtime_candidate = roster["runtime_long_draw_order"][0]
    groups_by_id = {g["group_id"]: g for g in roster["groups"]}
    runtime_group = groups_by_id[runtime_candidate["group_id"]]
    runtime_doc = next(d for d in runtime_group["documents"] if d["contract_id"] == runtime_candidate["contract_id"])
    selected[runtime_index] = {
        "slot_id": "D-RUNTIME-LONG-01",
        "split": "development",
        "role": "runtime_only_whole_contract",
        "mechanism": None,
        "category_candidate": None,
        "group_id": runtime_candidate["group_id"],
        "contract_id": runtime_candidate["contract_id"],
        "source_title": runtime_candidate["source_title"],
    }

    # Only now read the selected semantic source spans.
    with zipfile.ZipFile(ARCHIVE) as archive:
        data = json.loads(archive.read("CUADv1.json"))["data"]
    by_title = {str(item.get("title", "")): item for item in data}
    rng = random.Random(20261204)
    used_hashes: dict[str, str] = {}
    entries = []
    for i, slot in enumerate(selected, 1):
        doc = by_title.get(slot["source_title"])
        if doc is None:
            raise SystemExit("selected metadata title no longer maps to the frozen source archive")
        paragraphs = doc.get("paragraphs", [])
        if not paragraphs:
            raise SystemExit("selected source record has no contract paragraph")
        context = str(paragraphs[0].get("context", ""))
        record = {
            "input_id": f"ni_{i:03d}",
            "slot_id": slot["slot_id"],
            "split": slot["split"],
            "role_candidate": slot["role"],
            "mechanism_candidate": slot["mechanism"],
            "category_metadata_candidate": slot["category_candidate"],
            "source_group_private": slot["group_id"],
            "contract_id_private": slot["contract_id"],
            "source_title_private": slot["source_title"],
            "source": {
                "archive_path": str(ARCHIVE),
                "archive_member": "CUADv1.json",
                "dataset_source": "The Atticus Project CUAD v1; see data/MANIFEST.md for provenance/licence caveat",
                "record_title": str(doc.get("title", "")),
                "primary_source_locator": "requires independent reviewer verification from public filing metadata",
            },
            "judgment_status": "not_reviewed",
            "reviewers": {"one": "pending", "two": "pending", "adjudication": "pending"},
        }
        if slot["role"] == "runtime_only_whole_contract":
            text = context
            record["source_location"] = {"kind": "whole_contract", "char_start": 0, "char_end": len(context)}
            if not 15000 <= len(text) <= 50000:
                raise SystemExit("runtime-only source length outside preregistered range after charge")
            record["runtime_only"] = True
            record["semantic_label"] = "unknown"
            record["metric_eligibility"] = "excluded_from_primary_positive_negative_metrics_and_tuning"
        else:
            category = str(slot["category_candidate"])
            answer_options = []
            for paragraph_index, paragraph in enumerate(paragraphs):
                for question_index, question in enumerate(paragraph.get("qas", [])):
                    qcategory = str(question.get("id", "")).rsplit("__", 1)[-1]
                    if qcategory == category:
                        for answer_index, answer in enumerate(question.get("answers", [])):
                            answer_options.append((paragraph_index, question_index, answer_index, answer))
            if not answer_options:
                raise SystemExit("selected category has no annotated natural source span")
            choice_index = rng.randrange(len(answer_options))
            paragraph_index, question_index, answer_index, answer = answer_options[choice_index]
            text = str(answer.get("text", ""))
            start = int(answer.get("answer_start", 0))
            record["source_location"] = {
                "kind": "CUAD annotated answer span",
                "paragraph_index": paragraph_index,
                "question_index": question_index,
                "answer_index": answer_index,
                "category_metadata": category,
                "char_start": start,
                "char_end": start + len(text),
                "span_matches_context": context[start:start + len(text)] == text,
            }
            left = max(0, start - 1500)
            right = min(len(context), start + len(text) + 1500)
            record["context_for_review_private"] = context[left:right]
            record["review_context_location"] = {"char_start": left, "char_end": right}
        text_bytes = text.encode("utf-8")
        context_hash = sha(context.encode("utf-8"))
        text_hash = sha(text_bytes)
        status = "selected_pending_review"
        if text_hash in used_hashes:
            status = "charged_quarantined_exact_duplicate"
        used_hashes[text_hash] = record["input_id"]
        record["text_sha256"] = text_hash
        record["source_context_sha256"] = context_hash
        record["text_characters"] = len(text)
        record["selection_status"] = status
        record["text_private"] = text
        entries.append(record)

    packet = {
        "schema_version": 1,
        "packet_id": "source-review-01",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "roster_sha256": sha(canonical(roster)),
        "reference_inventory": {
            "path": "docs/implementation/2026-12-04/published-reference-inventory.json",
            "sha256": "5e66ca66425b1aee66016ef8321d07ac1b8487a252a578b723c916033f7f34f2",
            "row_count": 20,
            "withheld_rows_permissible": False,
        },
        "review_protocol": "Each reviewer independently determines supported/irrelevant/unknown against only the 20 published rows; record exact case and clause IDs, source URL/locator, source status, required cases, material similarities/differences, group/template linkage, and confidence. Do not expose outputs/ranks or consult historical query/label files. Runtime-only full contract remains unknown and excluded from retrieval metrics/tuning.",
        "entries": entries,
    }
    sys.stdout.buffer.write(canonical(packet))


if __name__ == "__main__":
    main()
