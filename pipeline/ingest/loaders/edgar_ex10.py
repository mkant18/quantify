"""EDGAR EX-10 exhibits: raw/edgar_ex10/exhibits.csv (cik, company, form, filing_date, exhibit_type, url, path)
-> source (the exhibit URL) + contract + clause_instance via pipeline.extract.parse. One contract per exhibit."""
from pathlib import Path

import pandas as pd

from pipeline import config
from pipeline.extract.parse import parse
from pipeline.ingest.loaders.common import skip, upsert_clauses, upsert_contract, upsert_source


def external_id(row: dict) -> str:
    """cik/accession/file from the saved path (raw/edgar_ex10/<cik>/<accession>/<file>); falls back to the URL."""
    p = Path(str(row.get("path") or ""))
    return "/".join(p.parts[-3:]) if len(p.parts) >= 3 else str(row["url"])


SUPPORTED_SUFFIXES = {".htm", ".html", ".txt", ".pdf", ".docx"}


def load(conn) -> int:
    csv = config.raw_dir("edgar_ex10") / "exhibits.csv"
    if not csv.exists():
        return skip("edgar_ex10")
    n = 0
    for r in pd.read_csv(csv, dtype=str).to_dict("records"):
        p = Path(str(r.get("path") or ""))
        if not p.exists() or p.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        ex_type = str(r.get("exhibit_type") or "")
        if ex_type and not (ex_type == "EX-10" or ex_type.startswith("EX-10.")):
            continue
        sid = upsert_source(conn, "edgar_ex10", r["url"], licence="SEC public filing", reliability="exhibit type from EDGAR index")
        cid = upsert_contract(conn, sid, external_id(r), title=r.get("company"))
        n += upsert_clauses(conn, cid, parse(str(p)))
    return n
