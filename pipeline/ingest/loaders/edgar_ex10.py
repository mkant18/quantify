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


def load(conn) -> int:
    csv = config.raw_dir("edgar_ex10") / "exhibits.csv"
    if not csv.exists():
        return skip("edgar_ex10")
    n = 0
    for r in pd.read_csv(csv, dtype=str).to_dict("records"):
        if not Path(str(r.get("path"))).exists():
            continue
        sid = upsert_source(conn, "edgar_ex10", r["url"], licence="SEC public filing", reliability="exhibit type from EDGAR index")
        cid = upsert_contract(conn, sid, external_id(r), title=r.get("company"))
        n += upsert_clauses(conn, cid, parse(r["path"]))
    return n
