from __future__ import annotations

import hashlib
import json
import re
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "benchmarks" / "contracts"
VISIBLE = ("text", "client_side", "brief", "jurisdiction", "facts")
STATES = {"present", "absent", "insufficient_context", "unsupported", "error"}


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def model_input(case: dict) -> dict:
    return {key: case[key] for key in VISIBLE}


def input_hash(case: dict) -> str:
    return digest(model_input(case))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_json(path: Path, value):
    """Publish cache/manifests only after a complete write in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as f:
            temporary = Path(f.name)
            f.write(canonical(value))
            f.flush()
            os.fsync(f.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def indexed(rows: list[dict]) -> dict[str, dict]:
    result = {}
    for row in rows:
        if not isinstance(row.get("id"), str) or not row["id"] or row["id"] in result:
            raise ValueError("missing or duplicate record ID")
        result[row["id"]] = row
    return result


def clauses(text: str) -> list[dict]:
    """Stable paragraphs, retaining original Unicode character offsets."""
    out = []
    boundaries = [(m.start(), m.end()) for m in re.finditer(r"\r?\n[ \t]*\r?\n", text)] + [(len(text), len(text))]
    cursor = 0
    for end, following in boundaries:
        raw = text[cursor:end]
        value = raw.strip()
        if value:
            start = cursor + len(raw) - len(raw.lstrip())
            out.append({"id": f"c{len(out)+1}", "start": start, "end": start + len(value), "text": value})
        cursor = following
    return out


def load_rows(root: Path, kind: str) -> list[dict]:
    manifest = read_json(root / "manifest.json")
    rows = []
    for name in manifest["files"][kind]:
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("manifest path escapes corpus")
        rows.extend(read_jsonl(path))
    indexed(rows)
    return rows
