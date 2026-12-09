"""Document -> ordered clauses. parse() uses Docling (PDF/DOCX/HTML); split_clauses() is the naive splitter."""
import re
from functools import lru_cache
from pathlib import Path

# "1. Term", "2.1 Fees", "Section 3 - Notices", "ARTICLE IV" at line start
HEADING = re.compile(r"^\s*(?:#+\s*)?((?:section|article)\s+[\dIVXivx]+[.\-:)]?|\d+(?:\.\d+)*[.)]?)\s+(\S.*)$", re.I)
# EDGAR text often runs sections together on one line: "...agreed. 2.3 If the seller..." / "... order. 5. PACKING: ..."
# A numbered heading also starts a clause right after a sentence end. 1-2 digit parts, so "in 2019. 2020 Revenue" is not one.
INLINE = re.compile(r"(?:(?<=[.;:] )|(?<=[.;:]  ))((?i:section|article)\s+\d{1,3}(?:\.\d{1,2})*[.:]?|\d{1,2}(?:\.\d{1,2})+\.?|\d{1,2}[.)])"
                    r"\s+(?=[A-Z(\"])")
# Pre-compiled heading strip regex for _head() (avoid per-call compile)
_HEAD_SPLIT = re.compile(r"[.:\n]")


@lru_cache(maxsize=256)
def _head_cached(text: str, at: int, token_end: int) -> str:
    """Heading label: the number token plus the words up to the first '.', ':' or line end (max 80 chars).
    
    Cached: same (text, at, token_end) triples repeat across cases with shared boilerplate.
    """
    rest = _HEAD_SPLIT.split(text[token_end:token_end + 80].lstrip(), maxsplit=1)[0]
    return re.sub(r"\s+", " ", f"{text[at:token_end]} {rest}").strip().lstrip("# ").strip()


def _head(text: str, at: int, token_end: int) -> str:
    """Wrapper that delegates to cached version."""
    return _head_cached(text, at, token_end)


def split_clauses(text: str) -> list[dict]:
    """One clause per numbered heading, at a line start or inline after a sentence end. Without numbered headings, blank lines delimit paragraphs.
    
    Perf: uses a set-based dedup check instead of linear scan through starts dict.
    """
    starts, pos = {}, 0
    for line in text.splitlines(keepends=True):
        m = HEADING.match(line.rstrip(chr(13) + chr(10)))
        if m:
            at = pos + m.start(1)
            starts[at] = _head(text, at, pos + m.end(1))
        pos += len(line)
    # Perf: build a sorted list of existing positions for O(log n) proximity check
    # instead of O(n) linear scan through all starts for each inline match
    existing_positions = sorted(starts.keys())
    for m in INLINE.finditer(text):
        p = m.start(1)
        # Binary search for nearest position; only add if far enough from all existing
        import bisect
        idx = bisect.bisect_left(existing_positions, p)
        # Check neighbors (positions are sorted, so only nearby ones matter)
        too_close = False
        if idx < len(existing_positions) and abs(existing_positions[idx] - p) < 3:
            too_close = True
        if idx > 0 and abs(existing_positions[idx - 1] - p) < 3:
            too_close = True
        if not too_close:
            starts[p] = _head(text, p, m.end(1))
            existing_positions.append(p)
            existing_positions.sort()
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
