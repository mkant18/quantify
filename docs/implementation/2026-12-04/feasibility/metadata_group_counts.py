"""Count conservative CUAD metadata groups without emitting record mappings."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import zipfile
import unicodedata
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
FRAME = ROOT / "docs/research/litigation-2026-12-03/coverage.csv"
IDENTITIES = ROOT / "docs/research/litigation-2026-12-03/contract-identities.json"
MANIFEST = ROOT / "eval/manifest.json"
CUAD_ZIP = Path("M:/Coding_Projects/quantify/data/raw/cuad/data.zip")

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
CATEGORIES = {
    "exclusivity": "Exclusivity",
    "liquidated_damages": "Liquidated Damages",
    "revenue_profit_sharing": "Revenue/Profit Sharing",
    "revenue_or_profit_sharing": "Revenue/Profit Sharing",
    "anti_assignment": "Anti-Assignment",
    "non_transferable_license": "Non-Transferable License",
}


class SelectiveJsonReader:
    """JSON reader that decodes keys and explicitly allowed identifier strings only."""

    def __init__(self, stream):
        self.stream = stream
        self.buffer = bytearray()
        self.position = 0

    def _fill(self):
        if self.position >= len(self.buffer):
            self.buffer = bytearray(self.stream.read(65536))
            self.position = 0

    def peek(self) -> int:
        self._fill()
        return self.buffer[self.position] if self.position < len(self.buffer) else -1

    def get(self) -> int:
        value = self.peek()
        if value >= 0:
            self.position += 1
        return value

    def ws(self):
        while self.peek() in (9, 10, 13, 32):
            self.get()

    def expect(self, expected: bytes):
        self.ws()
        for value in expected:
            if self.get() != value:
                raise ValueError("Malformed CUAD JSON structure")

    def string(self, decode: bool) -> str | None:
        self.ws()
        if self.get() != 34:
            raise ValueError("Expected JSON string")
        content = bytearray() if decode else None
        escaped = False
        while True:
            value = self.get()
            if value < 0:
                raise ValueError("Truncated JSON string")
            if content is not None and not (value == 34 and not escaped):
                content.append(value)
            if escaped:
                escaped = False
            elif value == 92:
                escaped = True
            elif value == 34:
                break
        if content is None:
            return None
        return json.loads(b'"' + content + b'"')

    def skip_value(self):
        self.ws()
        value = self.peek()
        if value == 34:
            self.string(False)
        elif value == 123:
            self.get()
            self.ws()
            if self.peek() == 125:
                self.get()
                return
            while True:
                self.string(False)
                self.expect(b":")
                self.skip_value()
                self.ws()
                separator = self.get()
                if separator == 125:
                    break
                if separator != 44:
                    raise ValueError("Malformed JSON object")
        elif value == 91:
            self.get()
            self.ws()
            if self.peek() == 93:
                self.get()
                return
            while True:
                self.skip_value()
                self.ws()
                separator = self.get()
                if separator == 93:
                    break
                if separator != 44:
                    raise ValueError("Malformed JSON array")
        else:
            while self.peek() not in (-1, 9, 10, 13, 32, 44, 93, 125):
                self.get()

    def nonempty_array(self) -> bool:
        self.expect(b"[")
        self.ws()
        if self.peek() == 93:
            self.get()
            return False
        self.skip_value()
        while True:
            self.ws()
            separator = self.get()
            if separator == 93:
                return True
            if separator != 44:
                raise ValueError("Malformed answers array")
            self.skip_value()

    def qas(self, out: dict[str, set[str]]):
        self.expect(b"[")
        self.ws()
        if self.peek() == 93:
            self.get()
            return
        while True:
            self.qa(out)
            self.ws()
            separator = self.get()
            if separator == 93:
                return
            if separator != 44:
                raise ValueError("Malformed qas array")

    def qa(self, out: dict[str, set[str]]):
        self.expect(b"{")
        qid = None
        answer_present = False
        self.ws()
        if self.peek() == 125:
            self.get()
            return
        while True:
            key = self.string(True)
            self.expect(b":")
            if key == "id":
                qid = self.string(True)
            elif key == "answers":
                answer_present = self.nonempty_array()
            else:
                self.skip_value()
            self.ws()
            separator = self.get()
            if separator == 125:
                break
            if separator != 44:
                raise ValueError("Malformed question object")
        if qid and answer_present:
            category = re.sub(r"[^a-z0-9]+", "_", qid.rsplit("_", 1)[-1].casefold()).strip("_")
            if category in CATEGORIES:
                out.setdefault(CATEGORIES[category], set()).add("present")

    def paragraphs(self, out: dict[str, set[str]]):
        self.expect(b"[")
        self.ws()
        if self.peek() == 93:
            self.get()
            return
        while True:
            self.expect(b"{")
            self.ws()
            if self.peek() == 125:
                self.get()
            else:
                while True:
                    key = self.string(True)
                    self.expect(b":")
                    if key == "qas":
                        self.qas(out)
                    else:
                        self.skip_value()
                    self.ws()
                    separator = self.get()
                    if separator == 125:
                        break
                    if separator != 44:
                        raise ValueError("Malformed paragraph object")
            self.ws()
            separator = self.get()
            if separator == 93:
                return
            if separator != 44:
                raise ValueError("Malformed paragraphs array")

    def document(self, out: dict[str, set[str]]) -> tuple[str | None, dict[str, set[str]]]:
        self.expect(b"{")
        title = None
        categories: dict[str, set[str]] = {}
        self.ws()
        if self.peek() == 125:
            self.get()
            return title, categories
        while True:
            key = self.string(True)
            self.expect(b":")
            if key == "title":
                title = self.string(True)
            elif key == "paragraphs":
                self.paragraphs(categories)
            else:
                self.skip_value()
            self.ws()
            separator = self.get()
            if separator == 125:
                break
            if separator != 44:
                raise ValueError("Malformed document object")
        return title, categories

    def documents(self, callback):
        self.expect(b"{")
        self.ws()
        if self.peek() == 125:
            self.get()
            return
        while True:
            key = self.string(True)
            self.expect(b":")
            if key == "data":
                self.expect(b"[")
                self.ws()
                if self.peek() == 93:
                    self.get()
                else:
                    while True:
                        title, categories = self.document({})
                        callback(title, categories)
                        self.ws()
                        separator = self.get()
                        if separator == 93:
                            break
                        if separator != 44:
                            raise ValueError("Malformed document list")
            else:
                self.skip_value()
            self.ws()
            separator = self.get()
            if separator == 125:
                return
            if separator != 44:
                raise ValueError("Malformed root object")


def category_presence_by_contract(identities: list[dict]) -> tuple[dict[int, set[str]], int, int]:
    external_to_id = {
        row["external_id"]: row["id"]
        for row in identities
        if isinstance(row.get("id"), int) and isinstance(row.get("external_id"), str)
    }
    presence: dict[int, set[str]] = defaultdict(set)
    documents_seen = 0
    unmatched_titles = 0

    def consume(title: str | None, categories: dict[str, set[str]]):
        nonlocal documents_seen, unmatched_titles
        documents_seen += 1
        contract_id = external_to_id.get(title) if title else None
        if contract_id is None:
            unmatched_titles += 1
            return
        for category in categories:
            presence[contract_id].add(category)

    with zipfile.ZipFile(CUAD_ZIP) as archive:
        with archive.open("CUADv1.json") as stream:
            SelectiveJsonReader(stream).documents(consume)
    return presence, documents_seen, unmatched_titles


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_source_contract_ids(value: object) -> set[int]:
    """Read only numeric source_ref.contract_id values from the evaluation manifest."""
    result: set[int] = set()
    if isinstance(value, dict):
        source_ref = value.get("source_ref")
        if isinstance(source_ref, dict):
            contract_id = source_ref.get("contract_id")
            if isinstance(contract_id, int) and not isinstance(contract_id, bool):
                result.add(contract_id)
        for child in value.values():
            result.update(collect_source_contract_ids(child))
    elif isinstance(value, list):
        for child in value:
            result.update(collect_source_contract_ids(child))
    return result


def normalize_party(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    tokens = re.findall(r"[a-z0-9]+", value)
    tokens = [token for token in tokens if token not in SUFFIXES]
    return " ".join(sorted(tokens))


def title_type(title: str) -> str:
    markers = [name for name, pattern in TYPE_MARKERS if pattern.search(title)]
    return "+".join(markers) if markers else "unknown"


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    historical_ids = collect_source_contract_ids(manifest)
    identities = json.loads(IDENTITIES.read_text(encoding="utf-8"))
    frame_ids = {row["id"] for row in identities if isinstance(row.get("id"), int)}
    category_presence, archive_documents, unmatched_titles = category_presence_by_contract(identities)

    # Deliberately access only these four approved columns; other CSV fields are ignored.
    with FRAME.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        records = []
        for row in rows:
            contract_id = int(row["contract_id"])
            title = row["title"] or ""
            agreement_dates = row["agreement_dates"] or ""
            parties = row["parties"] or ""
            records.append((contract_id, title, agreement_dates, parties))

    # Merge agreements with the same normalized parties and agreement-type marker.
    # Missing parties or type remain grouped conservatively; no text similarity is used.
    family_members: dict[tuple[str, str], list[int]] = defaultdict(list)
    for contract_id, title, _dates, parties in records:
        party_key = normalize_party(parties) or "unknown-party"
        type_key = title_type(title)
        family_members[(party_key, type_key)].append(contract_id)

    all_groups = list(family_members.values())
    historical_groups = [group for group in all_groups if set(group) & historical_ids]
    eligible_groups = [group for group in all_groups if not set(group) & historical_ids]
    historical_frame_ids = historical_ids & frame_ids
    excluded_frame_records = {contract_id for group in historical_groups for contract_id in group}
    unknown_metadata = sum(
        1 for _contract_id, title, _dates, parties in records if not title or not parties
    )
    eligible_ids = {contract_id for group in eligible_groups for contract_id in group}
    group_for_record = {
        contract_id: index
        for index, group in enumerate(eligible_groups)
        for contract_id in group
    }
    presence_rows = {}
    for category in (*CATEGORIES.values(), "Transfer union"):
        if category == "Transfer union":
            category_ids = {
                contract_id for contract_id, categories in category_presence.items()
                if categories & {"Anti-Assignment", "Non-Transferable License"}
            }
        else:
            category_ids = {
                contract_id for contract_id, categories in category_presence.items()
                if category in categories
            }
        eligible_category_ids = category_ids & eligible_ids
        presence_rows[category] = {
            "candidate_groups_with_presence": len({group_for_record[contract_id] for contract_id in eligible_category_ids}),
            "candidate_records_with_presence": len(eligible_category_ids),
        }

    print(json.dumps({
        "frame_records": len(records),
        "identity_ids": len(frame_ids),
        "historical_source_ref_ids": len(historical_ids),
        "historical_ids_in_frame": len(historical_frame_ids),
        "candidate_groups_before_exclusion": len(all_groups),
        "groups_excluded_by_historical_link": len(historical_groups),
        "records_excluded_with_historical_groups": len(excluded_frame_records),
        "candidate_groups_after_exclusion": len(eligible_groups),
        "candidate_records_after_exclusion": len(records) - len(excluded_frame_records),
        "records_with_missing_title_or_parties": unknown_metadata,
        "archive_documents": archive_documents,
        "archive_titles_unmatched_to_identity": unmatched_titles,
        "annotation_presence": presence_rows,
        "grouping_rule": "same normalized full party metadata plus title-derived agreement-type markers; all group members excluded if any member is historical",
        "input_sha256": {
            "coverage_csv": sha256(FRAME),
            "contract_identities_json": sha256(IDENTITIES),
            "eval_manifest_json": sha256(MANIFEST),
            "raw_cuad_zip": sha256(CUAD_ZIP),
        },
    }, sort_keys=True))


if __name__ == "__main__":
    main()
