"""ASBCA / CBCA decisions -> source + dispute (the contract is not public, so no contract row).
cbca: raw/cbca/metadata.csv (decision_date, docket_number, url, ...) with PDFs alongside; text is parsed later.
asbca: raw/asbca/*.jsonl (HF mirror: docket_number, decision_date, pdf_url, text) -> text goes to dispute.decision_text.

One dispute row per DECISION (reconsiderations and consolidated appeals share a docket). The stored docket is
"<docket> [<decision date>]", e.g. "ASBCA 58172 [2019-03-01]" ("<docket> [undated]" with no date). If two decisions
still share that key, " #<first 6 hex of sha1(source ref)>" is appended to every one of them, so the key does not
depend on file order. The original docket is recoverable with `docket.split(" [")[0]`.

Other docket numbers of a consolidated decision go to dispute.docket_aliases; a record whose docket field is empty takes its
docket numbers from the leading digits of file_name ("60300, 60302 REDACTED VERSION.pdf"). Records with no decision text are
rejected as empty_text, records with no docket at all as no_docket."""
import hashlib
import json
import re
from collections import Counter

import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, upsert_dispute, upsert_source

LICENCE = "US government work (public domain)"
FILE_DOCKETS = re.compile(r"^\s*(\d{4,6}(?:\s*,\s*\d{4,6})*)\b")


def _pick(row: dict, names: tuple[str, ...]):
    for n in names:
        v = row.get(n)
        if isinstance(v, list):  # some mirror rows list several values; take the first
            v = v[0] if v else None
        if v is not None and not pd.isna(v) and str(v).strip():
            return str(v).strip()
    return None


def _dockets(board: str, row: dict) -> list[str]:
    """Docket numbers of one decision, primary first: the docket field, else the numbers leading file_name."""
    names = ("docket", "docket_number", "docket_no", "case_no", "asbca_no", "cbca_no")
    for n in names:
        v = row.get(n)
        listed = v if isinstance(v, list) else [v]
        found = [str(x).strip() for x in listed if x is not None and not pd.isna(x) and str(x).strip()]
        if found:
            return list(dict.fromkeys(found))
    m = FILE_DOCKETS.match(str(row.get("file_name") or ""))
    return [f"{board.upper()} {n}" for n in re.split(r"\s*,\s*", m.group(1))] if m else []


def build_row(board: str, row: dict) -> tuple[dict, dict] | None:
    """-> (source kwargs, dispute dict), or None if the row has no docket."""
    row = {k.lower().strip(): v for k, v in row.items()}
    docket, *aliases = _dockets(board, row) or [None]
    if not docket:
        return None
    ref = _pick(row, ("pdf_url", "url", "path", "pdf", "file")) or f"{board}:{docket}"
    date = pd.to_datetime(_pick(row, ("date", "decision_date")), errors="coerce")
    text = row.get("text")
    return ({"kind": board, "ref": ref},
            {"forum": board.upper(), "docket": docket, "aliases": aliases, "terminated_date": None if pd.isna(date) else date.date(),
             "decision_text": text if isinstance(text, str) and text.strip() else None})


def decision_key(d: dict) -> str:
    return f"{d['docket']} [{d['terminated_date'] or 'undated'}]"


def _extract_pdf_text(pdf_path) -> str | None:
    """The text of a PDF, None when it has none; raises when the file cannot be read."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        txt = "\n".join(page.get_textpage().get_text_range() for page in doc).strip()
    finally:
        doc.close()
    return txt or None


def read_records(d) -> list[dict] | None:
    if (d / "metadata.csv").exists():
        rows = pd.read_csv(d / "metadata.csv", dtype=str).to_dict("records")
        for r in rows:
            if not str(r.get("text") or "").strip() or pd.isna(r.get("text")):
                pdf_name = r.get("pdf") or r.get("file") or r.get("path")
                if pdf_name:
                    p = d / str(pdf_name)
                    if not p.exists():
                        p = d / "pdfs" / str(pdf_name)
                    if p.exists() and p.suffix.lower() == ".pdf":
                        try:
                            r["text"] = _extract_pdf_text(p)
                        except Exception:
                            r["pdf_error"] = True
        return rows
    files = sorted(d.glob("*.jsonl"))
    if files:
        return [json.loads(line) for f in files for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    return None


def make_loader(board: str):
    def load(conn) -> LoadResult:
        records = read_records(config.raw_dir(board))
        if records is None:
            return skip(board)
        rejected, built = Counter(), []
        for r in records:
            b = build_row(board, r)
            if r.get("pdf_error"):
                rejected["pdf_error"] += 1
            elif b is None:
                rejected["no_docket"] += 1
            elif b[1]["decision_text"] is None:
                rejected["empty_text"] += 1
            else:
                built.append(b)
        keys = [decision_key(d) for _, d in built]
        dup = {k for k, c in Counter(keys).items() if c > 1}
        for (src, d), key in zip(built, keys):
            if key in dup:
                key += " #" + hashlib.sha1(src["ref"].encode()).hexdigest()[:6]
            sid = upsert_source(conn, src["kind"], src["ref"], licence=LICENCE)
            upsert_dispute(conn, sid, d["forum"], key, terminated_date=d["terminated_date"], decision_text=d["decision_text"],
                           docket_aliases=d["aliases"])
        return LoadResult.checked(board, len(records), len(built), rejected)
    return load


load_asbca = make_loader("asbca")
load_cbca = make_loader("cbca")
