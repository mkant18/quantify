"""ASBCA / CBCA decisions: raw/<board>/metadata.csv (+ PDFs alongside) -> source + dispute.
Decision text is parsed later by pipeline.extract.parse; the contract is not public, so no contract row.
Tolerated column names: docket|docket_no|case_no, date|decision_date, url|pdf_url, path|pdf|file."""
import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_source

LICENCE = "US government work (public domain)"


def _pick(row: dict, names: tuple[str, ...]):
    for n in names:
        v = row.get(n)
        if v is not None and not pd.isna(v) and str(v).strip():
            return str(v).strip()
    return None


def build_row(board: str, row: dict) -> tuple[dict, dict] | None:
    """-> (source kwargs, dispute dict), or None if the row has no docket."""
    row = {k.lower().strip(): v for k, v in row.items()}
    docket = _pick(row, ("docket", "docket_no", "case_no", "asbca_no", "cbca_no"))
    if not docket:
        return None
    ref = _pick(row, ("url", "pdf_url", "path", "pdf", "file")) or f"{board}:{docket}"
    date = pd.to_datetime(_pick(row, ("date", "decision_date")), errors="coerce")
    return ({"kind": board, "ref": ref},
            {"forum": board.upper(), "docket": docket, "terminated_date": None if pd.isna(date) else date.date()})


def make_loader(board: str):
    def load(conn) -> int:
        path = config.raw_dir(board) / "metadata.csv"
        if not path.exists():
            return skip(board)
        n = 0
        for r in pd.read_csv(path, dtype=str).to_dict("records"):
            built = build_row(board, r)
            if not built:
                continue
            src, d = built
            sid = upsert_source(conn, src["kind"], src["ref"], licence=LICENCE)
            conn.execute(
                """INSERT INTO dispute (source_id, forum, docket, terminated_date) VALUES (%s,%s,%s,%s)
                   ON CONFLICT (forum, docket) DO UPDATE SET terminated_date = EXCLUDED.terminated_date,
                     source_id = EXCLUDED.source_id""",
                (sid, d["forum"], d["docket"], d["terminated_date"]))
            n += 1
        return n
    return load


load_asbca = make_loader("asbca")
load_cbca = make_loader("cbca")
