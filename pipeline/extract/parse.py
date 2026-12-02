"""Document -> ordered clauses. parse() uses Docling (PDF/DOCX/HTML); split_clauses() is the naive splitter."""
import re
from pathlib import Path

# "1. Term", "2.1 Fees", "Section 3 - Notices", "ARTICLE IV" at line start
HEADING = re.compile(r"^\s*(?:#+\s*)?((?:section|article)\s+[\dIVXivx]+[.\-:)]?|\d+(?:\.\d+)*[.)]?)\s+(\S.*)$", re.I)


def split_clauses(text: str) -> list[dict]:
    """shortcut: one clause per numbered heading line, no nesting, no unnumbered headings; upgrade if the bake-off needs it."""
    starts, pos = [], 0
    for line in text.splitlines(keepends=True):
        if len(line) < 120 and HEADING.match(line.rstrip("\r\n")):
            starts.append((pos, line.strip().lstrip("# ").strip()))
        pos += len(line)
    if not starts:
        return [{"position": 0, "heading": None, "text": text.strip(), "start": 0, "end": len(text)}] if text.strip() else []
    return [
        {"position": i, "heading": head, "text": text[s:e].strip(), "start": s, "end": e}
        for i, (s, head) in enumerate(starts)
        for e in [starts[i + 1][0] if i + 1 < len(starts) else len(text)]
    ]


def parse(path) -> list[dict]:
    from docling.document_converter import DocumentConverter  # slow import; first run downloads layout models

    md = DocumentConverter().convert(str(Path(path))).document.export_to_markdown()
    return split_clauses(md)
