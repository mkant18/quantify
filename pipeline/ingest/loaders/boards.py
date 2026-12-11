"""ASBCA / CBCA decisions -> source + dispute (the contract is not public, so no contract row).
cbca: raw/cbca/metadata.csv (decision_date, docket_number, url, ...) with PDFs alongside; text is parsed later.
asbca: raw/asbca/*.jsonl (HF mirror: docket_number, decision_date, pdf_url, text) -> text goes to dispute.decision_text.

One dispute row per DECISION (reconsiderations and consolidated appeals share a docket). The stored docket is
"<docket> [<decision date>]", e.g. "ASBCA 58172 [2019-03-01]" ("<docket> [undated]" with no date). If two decisions
still share that key, " #<first 6 hex of sha1(source ref)>" is appended to every one of them, so the key does not
depend on file order. The original docket is recoverable with `docket.split(" [")[0]`."""
import hashlib
import json
from collections import Counter

import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_source

LICENCE = "US government work (public domain)"


def _pick(row: dict, names: tuple[str, ...]):
    for n in names:
        v = row.get(n)
        if isinstance(v, list):  # some mirror rows list several values; take the first
            v = v[0] if v else None
        if v is not None and not pd.isna(v) and str(v).strip():
            return str(v).strip()
    return None


def build_row(board: str, row: dict) -> tuple[dict, dict] | None:
    """-> (source kwargs, dispute dict), or None if the row has no docket."""
    row = {k.lower().strip(): v for k, v in row.items()}
    docket = _pick(row, ("docket", "docket_number", "docket_no", "case_no", "asbca_no", "cbca_no"))
    if not docket:
        return None
    ref = _pick(row, ("pdf_url", "url", "path", "pdf", "file")) or f"{board}:{docket}"
    date = pd.to_datetime(_pick(row, ("date", "decision_date")), errors="coerce")
    text = row.get("text")
    return ({"kind": board, "ref": ref},
            {"forum": board.upper(), "docket": docket, "terminated_date": None if pd.isna(date) else date.date(),
             "decision_text": text if isinstance(text, str) and text.strip() else None})


def decision_key(d: dict) -> str:
    return f"{d['docket']} [{d['terminated_date'] or 'undated'}]"


def _extract_pdf_text(pdf_path) -> str | None:
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(pdf_path))
        parts = []
        for page in doc:
            tp = page.get_textpage()
            parts.append(tp.get_text_range())
        doc.close()
        txt = "\n".join(parts).strip()
        return txt if txt else None
    except Exception:
        return None


def read_records(d) -> list[dict] | None:
    if (d / "metadata.csv").exists():
        rows = pd.read_csv(d / "metadata.csv", dtype=str).to_dict("records")
        for r in rows:
            if not r.get("text"):
                pdf_name = r.get("pdf") or r.get("file") or r.get("path")
                if pdf_name:
                    p = d / str(pdf_name)
                    if not p.exists():
                        p = d / "pdfs" / str(pdf_name)
                    if p.exists() and p.suffix.lower() == ".pdf":
                        r["text"] = _extract_pdf_text(p)
        return rows
    files = sorted(d.glob("*.jsonl"))
    if files:
        return [json.loads(line) for f in files for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    return None


def make_loader(board: str):
    def load(conn) -> int:
        records = read_records(config.raw_dir(board))
        if records is None:
            return skip(board)
        built = [b for b in (build_row(board, r) for r in records) if b]
        keys = [decision_key(d) for _, d in built]
        dup = {k for k, c in Counter(keys).items() if c > 1}
        n = 0
        for (src, d), key in zip(built, keys):
            if key in dup:
                key += " #" + hashlib.sha1(src["ref"].encode()).hexdigest()[:6]
            sid = upsert_source(conn, src["kind"], src["ref"], licence=LICENCE)
            conn.execute(
                """INSERT INTO dispute (source_id, forum, docket, terminated_date, decision_text) VALUES (%s,%s,%s,%s,%s)
                   ON CONFLICT (forum, docket) DO UPDATE SET terminated_date = EXCLUDED.terminated_date,
                     source_id = EXCLUDED.source_id, decision_text = COALESCE(EXCLUDED.decision_text, dispute.decision_text)""",
                (sid, d["forum"], key, d["terminated_date"], d["decision_text"]))
            n += 1
        return n
    return load


load_asbca = make_loader("asbca")
load_cbca = make_loader("cbca")
