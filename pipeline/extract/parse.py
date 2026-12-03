"""Document -> ordered clauses. parse() uses Docling (PDF/DOCX/HTML); split_clauses() is the naive splitter."""
import re
from pathlib import Path

# "1. Term", "2.1 Fees", "Section 3 - Notices", "ARTICLE IV" at line start
HEADING = re.compile(r"^\s*(?:#+\s*)?((?:section|article)\s+[\dIVXivx]+[.\-:)]?|\d+(?:\.\d+)*[.)]?)\s+(\S.*)$", re.I)
# EDGAR text often runs sections together on one line: "...agreed. 2.3 If the seller..." / "... order. 5. PACKING: ..."
# A numbered heading also starts a clause right after a sentence end. 1-2 digit parts, so "in 2019. 2020 Revenue" is not one.
INLINE = re.compile(r"(?:(?<=[.;:] )|(?<=[.;:]  ))((?i:section|article)\s+\d{1,3}(?:\.\d{1,2})*[.:]?|\d{1,2}(?:\.\d{1,2})+\.?|\d{1,2}[.)])"
                    r"\s+(?=[A-Z(\"])")


def _head(text: str, at: int, token_end: int) -> str:
    """Heading label: the number token plus the words up to the first '.', ':' or line end (max 80 chars)."""
    rest = re.split(r"[.:\n]", text[token_end:token_end + 80].lstrip(), maxsplit=1)[0]
    return re.sub(r"\s+", " ", f"{text[at:token_end]} {rest}").strip().lstrip("# ").strip()


def split_clauses(text: str) -> list[dict]:
    """One clause per numbered heading, at a line start or inline after a sentence end. Without numbered headings, blank lines delimit paragraphs."""
    starts, pos = {}, 0
    for line in text.splitlines(keepends=True):
        m = HEADING.match(line.rstrip("\r\n"))
        if m:
            at = pos + m.start(1)
            starts[at] = _head(text, at, pos + m.end(1))
        pos += len(line)
    for m in INLINE.finditer(text):
        if not any(abs(m.start(1) - s) < 3 for s in starts):
            starts[m.start(1)] = _head(text, m.start(1), m.end(1))
    starts = sorted(starts.items())
    if starts and text[:starts[0][0]].strip() == "":
        starts[0] = (0, starts[0][1])  # leading whitespace belongs to the first clause
    if not starts:
        paras = [m for m in re.finditer(r"[^\n](?:[^\n]|\n(?!\s*\n))*", text) if m.group(0).strip()]
        if len(paras) > 1:
            return [
                {
                    "position": i,
                    "heading": m.group(0).split(".", 1)[0].strip()[:80] if "." in m.group(0)[:85] else None,
                    "text": m.group(0).strip(),
                    "start": m.start(),
                    "end": m.end(),
                }
                for i, m in enumerate(paras)
            ]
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
