"""Document -> ordered clauses.

parse_bytes() reads .txt/.md, .docx (python-docx), .pdf (pypdfium2) and .html (BeautifulSoup) offline and deterministically;
Docling is only a fallback for PDFs without a text layer. split_clauses() is the numbered-heading splitter;
extract_definitions() and build_context_batches() keep defined terms, governing law and order-of-precedence wording
attached to every server-side batch of clauses.
"""
import bisect
import io
import re
from functools import lru_cache
from pathlib import Path

# "1. Term", "2.1 Fees", "Section 3 - Notices", "ARTICLE IV" at line start. A bare number is 1-3 digits ("2020 Revenue" is a year).
HEADING = re.compile(r"^\s*(?:#+\s*)?((?:section|article)\s+[\dIVXivx]+[.\-:)]?|\d{1,3}(?:\.\d+)*[.)]?)\s+(\S.*)$", re.I)
# EDGAR text often runs sections together on one line: "...agreed. 2.3 If the seller..." / "... order. 5. PACKING: ..."
# A numbered heading also starts a clause right after a sentence end. 1-2 digit parts, so "in 2019. 2020 Revenue" is not one.
INLINE = re.compile(r"(?:(?<=[.;:] )|(?<=[.;:]  ))((?i:section|article)\s+\d{1,3}(?:\.\d{1,2})*[.:]?|\d{1,2}(?:\.\d{1,2})+\.?|\d{1,2}[.)])"
                    r"\s+(?=[A-Z(\"])")
# Pre-compiled heading strip regex for _head() (avoid per-call compile)
_HEAD_SPLIT = re.compile(r"[.:\n]")
_NUMBER = re.compile(r"(?:(?:section|article)\s+)?([\dIVXivx]+(?:\.\d+)*)", re.I)

PREAMBLE_HEADING = "Preamble / Recitals"
PREAMBLE_MIN_CHARS = 40
_SENTENCE_PUNCT = re.compile(r"[.;!?](?:\s|$)")
_RECITAL = re.compile(r"\b(?:recitals?|whereas|now,?\s+therefore)\b", re.I)

TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
HTML_EXTENSIONS = {".html", ".htm"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | HTML_EXTENSIONS | {".docx", ".pdf"}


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


def _section_number(token: str) -> str | None:
    """'2.3)' -> '2.3', 'Section 3 -' -> '3', 'ARTICLE IV:' -> 'IV'."""
    m = _NUMBER.search(token)
    if not m:
        return None
    return m.group(1).upper() if m.group(1).isalpha() else m.group(1)


def _is_substantive_preamble(preamble: str) -> bool:
    """Recital / preamble wording that earns its own clause: recital keywords, or a sentence of at least 40 characters.
    A bare title (no sentence punctuation) does not: "Intro" is dropped, a long title stays attached to the first clause."""
    return bool(_RECITAL.search(preamble)) or (len(preamble) >= PREAMBLE_MIN_CHARS and bool(_SENTENCE_PUNCT.search(preamble)))


def _is_title_only(clause_text: str, heading: str) -> bool:
    """A numbered line that is only a title ("1. Confidential Information"), as PDF / DOCX layouts print section headings."""
    flat = re.sub(r"\s+", " ", clause_text).strip().lstrip("# ").rstrip(".: ")
    return "\n" not in clause_text.strip() and flat == heading.rstrip(".: ")


def split_clauses(text: str, *, merge_titles: bool = False) -> list[dict]:
    """One clause per numbered heading, at a line start or inline after a sentence end. Without numbered headings, blank lines delimit paragraphs.

    Every clause satisfies text[c["start"]:c["end"]].strip() == c["text"]. Substantive recitals / preamble before the first
    numbered heading come back as a leading "Preamble / Recitals" clause; a short title ("Intro") is not a clause and a long
    title without a sentence stays attached to the first clause, so no wording is lost silently.
    merge_titles=True (used for PDF / DOCX / HTML, which print a section title on its own line) folds a title-only
    heading such as "1. Term" into the sub-clause "1.1 ..." that follows it.
    """
    starts, pos = {}, 0  # offset -> (heading, section number)
    for line in text.splitlines(keepends=True):
        m = HEADING.match(line.rstrip(chr(13) + chr(10)))
        if m:
            at = pos + m.start(1)
            starts[at] = (_head(text, at, pos + m.end(1)), _section_number(m.group(1)))
        pos += len(line)
    # sorted positions give an O(log n) proximity check for inline matches instead of a scan through all starts
    existing_positions = sorted(starts)
    for m in INLINE.finditer(text):
        p = m.start(1)
        idx = bisect.bisect_left(existing_positions, p)
        too_close = ((idx < len(existing_positions) and abs(existing_positions[idx] - p) < 3)
                     or (idx > 0 and abs(existing_positions[idx - 1] - p) < 3))
        if not too_close:
            starts[p] = (_head(text, p, m.end(1)), _section_number(m.group(1)))
            bisect.insort(existing_positions, p)
    ordered = sorted(starts.items())
    starts_at = [at for at, _ in ordered]
    if not ordered:
        paras = [m for m in re.finditer(r"[^\n](?:[^\n]|\n(?!\s*\n))*", text) if m.group(0).strip()]
        if len(paras) > 1:
            return [
                {
                    "position": i,
                    "heading": m.group(0).split(".", 1)[0].strip()[:80] if "." in m.group(0)[:85] else None,
                    "section_number": None,
                    "text": m.group(0).strip(),
                    "start": m.start(),
                    "end": m.end(),
                }
                for i, m in enumerate(paras)
            ]
        return ([{"position": 0, "heading": None, "section_number": None, "text": text.strip(), "start": 0, "end": len(text)}]
                if text.strip() else [])
    first = ordered[0][0]
    preamble = text[:first].strip()
    spans = []  # (start, end, heading, section_number, heading offset), contiguous
    if preamble and _is_substantive_preamble(preamble):
        spans.append((0, first, PREAMBLE_HEADING, None, 0))
    elif not preamble or len(preamble) >= PREAMBLE_MIN_CHARS:
        ordered[0] = (0, ordered[0][1])  # leading whitespace (or a long untitled preamble) belongs to the first clause
    for i, (s, (head, number)) in enumerate(ordered):
        spans.append((s, ordered[i + 1][0] if i + 1 < len(ordered) else len(text), head, number, starts_at[i]))
    if merge_titles:
        merged, i = [], 0
        while i < len(spans):
            s, e, head, number, at = spans[i]
            if (number and i + 1 < len(spans) and (spans[i + 1][3] or "").startswith(number + ".")
                    and _is_title_only(text[at:e], head)):
                e = spans[i + 1][1]
                i += 1
            merged.append((s, e, head, number, at))
            i += 1
        spans = merged
    return [{"position": i, "heading": head, "section_number": number, "text": text[s:e].strip(), "start": s, "end": e}
            for i, (s, e, head, number, _) in enumerate(spans)]


# ------------------------------------------------------------------------------------------------ definitions & context
_QUOTE = "\"“”"
_DEF_MEANS = re.compile(
    rf"[{_QUOTE}]([^{_QUOTE}\n]{{2,80}})[{_QUOTE}]\s*(?:\([^)\n]{{0,60}}\)\s*)?"
    r"(?:shall\s+mean|means|shall\s+have\s+the\s+meaning|has\s+the\s+meaning|have\s+the\s+meaning|refers\s+to|is\s+defined\s+as)\b[:,]?\s*", re.I)
_DEF_INLINE = re.compile(rf"\((?:[^)\n{_QUOTE}]{{0,25}})?[{_QUOTE}]([^{_QUOTE}\n]{{2,60}})[{_QUOTE}]\)")
_SENTENCE_END = re.compile(r"[.;](?=\s+[\"“(A-Z]|\s*$)")
_DEF_CAP = 500

_KINDS = {
    "governing_law": (re.compile(r"governing\s+law|choice\s+of\s+law|applicable\s+law"),
                      re.compile(r"governed\s+by[^.]{0,80}\blaws?\b|governing\s+law|laws\s+of\s+the\s+(?:state|commonwealth|province)", re.I)),
    "order_of_precedence": (re.compile(r"precedence|conflict\s+between|inconsisten", re.I),
                            re.compile(r"order\s+of\s+precedence|(?:in\s+the\s+event\s+of|if\s+there\s+is)\s+(?:any\s+|a\s+)?(?:conflict|inconsisten)"
                                       r"|conflict\s+between|prevail|take\s+precedence", re.I)),
    "definitions": (re.compile(r"definition|interpretation", re.I), re.compile(r"the\s+following\s+(?:capitalized\s+)?terms", re.I)),
}
_KIND_PRIORITY = ("governing_law", "order_of_precedence", "definitions")


def _definition_after(text: str, at: int) -> str:
    rest = text[at:].split("\n", 1)[0]
    m = _SENTENCE_END.search(rest)
    return re.sub(r"\s+", " ", (rest[:m.start()] if m else rest)).strip(" ;.")[:_DEF_CAP]


def extract_definitions(clauses: list[dict]) -> list[dict]:
    """Defined terms found anywhere in the clauses: '"Term" means ...' and inline '(the "Term")'.
    First definition of a term wins. Each entry is {"term", "definition", "clause_position"}."""
    out, seen = [], set()
    for c in clauses:
        text = c["text"]
        for m in _DEF_MEANS.finditer(text):
            term = m.group(1).strip()
            definition = _definition_after(text, m.end())
            if definition and term.lower() not in seen:
                seen.add(term.lower())
                out.append({"term": term, "definition": definition, "clause_position": c["position"]})
        for m in _DEF_INLINE.finditer(text):
            term = m.group(1).strip()
            if term.lower() in seen:
                continue
            before = text[:m.start()].rstrip().rsplit("\n", 1)[-1]
            cut = max((x.end() for x in _SENTENCE_END.finditer(before) if x.end() < len(before)), default=0)  # "Acme Corp. (the "X")": the dot is an abbreviation
            definition = re.sub(r"\s+", " ", before[cut:]).strip()[-_DEF_CAP:]
            if definition and definition.lower() != term.lower():
                seen.add(term.lower())
                out.append({"term": term, "definition": definition, "clause_position": c["position"]})
    return out


def context_kinds(clause: dict) -> list[str]:
    """Which key-context roles a clause plays: governing_law, order_of_precedence and / or definitions."""
    heading, text = clause.get("heading") or "", clause["text"]
    lead = text[:300]
    kinds = []
    for kind in _KIND_PRIORITY:
        head_re, lead_re = _KINDS[kind]
        if head_re.search(heading.lower()) or lead_re.search(lead):
            kinds.append(kind)
    if "definitions" not in kinds:
        first = _DEF_MEANS.search(text)
        if first and (first.start() <= 40 or len(_DEF_MEANS.findall(text)) >= 3):  # a clause that opens with '"Term" means ...'
            kinds.append("definitions")
    return kinds


def build_context_batches(clauses: list[dict], *, max_chars: int = 12000) -> list[dict]:
    """Greedy batches of consecutive clauses, each carrying the definitions / governing-law / order-of-precedence clauses
    it does not already contain. Returns {"batch_index", "clauses", "shared_context_clauses", "chars"} dicts.

    The shared context is capped at half of max_chars (a clause that would overflow it is cut and marked "truncated"), so
    chars stays <= max_chars unless a single clause is larger than the space left, which gets a batch of its own."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if not clauses:
        return []
    ranked = sorted(((min(_KIND_PRIORITY.index(k) for k in kinds), c["position"], c)
                     for c in clauses if (kinds := context_kinds(c))), key=lambda t: t[:2])
    shared, used, budget = [], 0, max_chars // 2
    for _, _, c in ranked:
        room = budget - used
        if len(c["text"]) <= room:
            shared.append(c)
        elif room >= 200:
            shared.append({**c, "text": c["text"][:room], "truncated": True})
        else:
            continue
        used += len(shared[-1]["text"])
    shared.sort(key=lambda c: c["position"])
    body_budget = max(max_chars - used, 1)
    groups, current, size = [], [], 0
    for c in clauses:
        n = len(c["text"])
        if current and size + n > body_budget:
            groups.append(current)
            current, size = [], 0
        current.append(c)
        size += n
    groups.append(current)
    batches = []
    for i, group in enumerate(groups):
        have = {c["position"] for c in group}
        extra = [c for c in shared if c["position"] not in have]
        batches.append({"batch_index": i, "clauses": group, "shared_context_clauses": extra,
                        "chars": sum(len(c["text"]) for c in group) + sum(len(c["text"]) for c in extra)})
    return batches


# ------------------------------------------------------------------------------------------------ byte parsers
def _decode_text(data: bytes, warnings: list[str]) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        warnings.append("non_utf8_bytes_replaced")
        return data.decode("utf-8", errors="replace")


def _docx_blocks(parent, document, warnings: list[str]) -> list[str]:
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks = []
    for el in parent.iterchildren():
        if el.tag == qn("w:p"):
            para = Paragraph(el, document)
            if "docx_auto_numbering_not_rendered" not in warnings and el.pPr is not None and el.pPr.numPr is not None:
                warnings.append("docx_auto_numbering_not_rendered")
            if para.text.strip():
                blocks.append(para.text.strip())
        elif el.tag == qn("w:tbl"):
            rows = _docx_table_rows(Table(el, document), warnings)
            if rows:
                blocks.append("\n".join(rows))
        elif el.tag == qn("w:sdt"):  # content controls wrap ordinary paragraphs / tables
            content = el.find(qn("w:sdtContent"))
            if content is not None:
                blocks.extend(_docx_blocks(content, document, warnings))
    return blocks


def _docx_table_rows(table, warnings: list[str]) -> list[str]:
    rows = []
    for row in table.rows:
        cells, seen = [], set()
        for cell in row.cells:
            if id(cell._tc) in seen:  # merged cells repeat the same underlying cell
                continue
            seen.add(id(cell._tc))
            cells.append(re.sub(r"\s+", " ", cell.text).strip())
        if any(cells):
            rows.append(" | ".join(cells))
        for cell in row.cells:
            for nested in cell.tables:
                rows.extend(_docx_table_rows(nested, warnings))
    return rows


def _parse_docx(data: bytes, warnings: list[str]) -> str:
    import docx

    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001 - bad zip / xml
        raise ValueError(f"Could not read DOCX: {type(exc).__name__}: {str(exc)[:160]}") from exc
    return "\n\n".join(_docx_blocks(document.element.body, document, warnings))


_SENTENCE_CLOSE = ".;:!?\"”"
_LOWER_OR_BARE_NUMBER = re.compile(r"^(?:[a-z]|\d{1,3}\s+[a-z(])")


def _normalize_pdf_text(raw: str) -> str:
    """PDF text comes line-wrapped. Join a wrapped line to the previous one only when the previous line has no sentence end and the
    line continues in lower case (or with a bare number such as "12 months"), so a wrapped figure never looks like a heading."""
    lines = [ln.rstrip() for ln in raw.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "").split("\n")]
    out = []
    for line in lines:
        stripped = line.strip()
        if out and stripped and out[-1] and out[-1][-1] not in _SENTENCE_CLOSE and _LOWER_OR_BARE_NUMBER.match(stripped):
            out[-1] = f"{out[-1]} {stripped}"
        else:
            out.append(stripped)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _pdf_via_docling(data: bytes) -> str:
    import tempfile

    from docling.document_converter import DocumentConverter  # slow import; may fetch OCR / layout models

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "input.pdf"
        path.write_bytes(data)
        return DocumentConverter().convert(str(path)).document.export_to_markdown()


def _parse_pdf(data: bytes, warnings: list[str]) -> tuple[str, str]:
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
        try:
            pages = [pdf[i].get_textpage().get_text_range() for i in range(len(pdf))]
        finally:
            pdf.close()
    except Exception as exc:  # noqa: BLE001 - pdfium raises its own error types
        raise ValueError(f"Could not read PDF: {type(exc).__name__}: {str(exc)[:160]}") from exc
    text = "\n\n".join(p for p in (_normalize_pdf_text(p) for p in pages) if p)
    if text.strip():
        return text, "pypdfium2"
    warnings.append("pdf_no_text_layer")
    try:
        md = _pdf_via_docling(data)
    except Exception as exc:  # noqa: BLE001 - offline / models missing: report, do not crash
        warnings.append(f"pdf_ocr_fallback_unavailable: {type(exc).__name__}: {str(exc)[:120]}")
        return "", "pypdfium2"
    return md, "docling"


_SKIP_TAGS = {"script", "style", "head", "noscript", "template", "title"}
_BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "main", "aside", "nav", "ul", "ol", "li", "table", "thead", "tbody",
               "tfoot", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "dl", "dt", "dd", "figure", "figcaption",
               "form", "fieldset", "address", "body", "html"}


def _html_walk(el, out: list[str]) -> None:
    from bs4 import NavigableString, Tag

    buf: list[str] = []

    def flush():
        value = re.sub(r"\s+", " ", "".join(buf)).strip()
        buf.clear()
        if value:
            out.append(value)

    for child in el.children:
        if isinstance(child, NavigableString):
            if type(child) is NavigableString:  # comments, doctype, CDATA are subclasses
                buf.append(str(child))
            continue
        if not isinstance(child, Tag) or child.name in _SKIP_TAGS:
            continue
        if child.name == "tr":
            flush()
            cells = []
            for cell in child.find_all(["td", "th"], recursive=False):
                parts: list[str] = []
                _html_walk(cell, parts)
                cells.append(" ".join(parts))
            if any(cells):
                out.append(" | ".join(cells))
        elif child.name == "pre":
            flush()
            value = child.get_text().strip("\n")
            if value.strip():
                out.append(value)
        elif child.name in _BLOCK_TAGS or child.find(list(_BLOCK_TAGS)):
            flush()
            _html_walk(child, out)
        else:
            buf.append(child.get_text(""))
            if child.name == "br":
                buf.append(" ")
    flush()


def _parse_html(data: bytes) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(data, "html.parser")
    for br in soup.find_all("br"):
        br.replace_with(" ")
    out: list[str] = []
    _html_walk(soup.body or soup, out)
    return "\n\n".join(out)


def parse_bytes(data: bytes, filename: str) -> dict:
    """Bytes of a contract file -> {"text", "clauses", "definitions", "parser", "warnings"}. Offline and deterministic for every
    supported type; clause offsets address the returned "text". Raises ValueError for an unsupported or unreadable file."""
    ext = Path(filename).suffix.lower()
    warnings: list[str] = []
    if ext in TEXT_EXTENSIONS:
        text, parser = _decode_text(data, warnings), "text"
    elif ext == ".docx":
        text, parser = _parse_docx(data, warnings), "python-docx"
    elif ext == ".pdf":
        text, parser = _parse_pdf(data, warnings)
    elif ext in HTML_EXTENSIONS:
        text, parser = _parse_html(data), "bs4"
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    clauses = split_clauses(text, merge_titles=ext not in TEXT_EXTENSIONS)
    return {"text": text, "clauses": clauses, "definitions": extract_definitions(clauses), "parser": parser, "warnings": warnings}


def parse(path) -> list[dict]:
    """Clauses of a file on disk; no model download, no network."""
    return parse_bytes(Path(path).read_bytes(), str(path))["clauses"]
