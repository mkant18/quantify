"""EDGAR EX-10 exhibits: raw/edgar_ex10/exhibits.csv (cik, company, form, filing_date, exhibit_type, url, path)
-> source (the exhibit URL) + contract + clause_instance via pipeline.extract.parse. One contract per exhibit.
Files saved under raw/edgar_ex10/<cik>/<accession>/ that exhibits.csv does not list (orphans) are loaded too, with the URL
rebuilt from the EDGAR archive layout and the exhibit type read from the file name. EX-101.* rows are XBRL taxonomy and
instance files, not agreements: rejected as xbrl_exhibit. clause_type comes from deterministic heading / opening-words rules."""
import logging
import re
from collections import Counter
from pathlib import Path

import pandas as pd

from pipeline import config
from pipeline.extract.parse import parse
from pipeline.ingest.loaders.common import LoadResult, skip, tag_clause_type, upsert_clauses, upsert_contract, upsert_source

log = logging.getLogger("loader")
SOURCE_KIND = "edgar_ex10"
SUPPORTED_SUFFIXES = {".htm", ".html", ".txt", ".pdf", ".docx"}
EDGAR_ARCHIVE = "https://www.sec.gov/Archives/edgar/data"
FILE_EXHIBIT = re.compile(r"ex-?10[_.\-]?(\d+)", re.I)


def external_id(row: dict) -> str:
    """cik/accession/file from the saved path (raw/edgar_ex10/<cik>/<accession>/<file>); falls back to the URL."""
    p = Path(str(row.get("path") or ""))
    return "/".join(p.parts[-3:]) if len(p.parts) >= 3 else str(row["url"])


def exhibit_path(row: dict, root: Path) -> Path:
    """The saved file: the recorded path, else the same cik/accession/file under the current raw directory."""
    p = Path(str(row.get("path") or ""))
    return p if p.exists() else root.joinpath(*p.parts[-3:]) if len(p.parts) >= 3 else p


def orphan_rows(root: Path, listed: set[Path], companies: dict[str, str]) -> list[dict]:
    """Supported files under <cik>/<accession>/ that exhibits.csv does not list, as exhibit rows."""
    rows = []
    for p in sorted(root.glob("*/*/*")):
        if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES and p.resolve() not in listed:
            cik, accession = p.parts[-3], p.parts[-2]
            m = FILE_EXHIBIT.search(p.name)
            rows.append({"cik": cik, "company": companies.get(cik), "path": str(p), "exhibit_type": f"EX-10.{m.group(1)}" if m else "EX-10",
                         "url": f"{EDGAR_ARCHIVE}/{cik}/{accession.replace('-', '')}/{p.name}"})
    return rows


def load(conn) -> LoadResult:
    root = config.raw_dir("edgar_ex10")
    csv = root / "exhibits.csv"
    if not csv.exists():
        return skip(SOURCE_KIND)
    listed = pd.read_csv(csv, dtype=str).to_dict("records")
    known = {exhibit_path(r, root).resolve() for r in listed}
    companies = {str(r["cik"]): r.get("company") for r in listed if isinstance(r.get("company"), str)}
    orphans = orphan_rows(root, known, companies)
    log.info("edgar_ex10: %d orphan files recovered", len(orphans))
    rejected, n, n_clauses, n_typed = Counter(), 0, 0, 0
    for r in listed + orphans:
        p = exhibit_path(r, root)
        ex_type = str(r.get("exhibit_type") or "")
        if ex_type.startswith("EX-101"):
            rejected["xbrl_exhibit"] += 1
        elif ex_type and not (ex_type == "EX-10" or ex_type.startswith("EX-10.")):
            rejected["not_ex10_exhibit"] += 1
        elif not p.exists():
            rejected["missing_file"] += 1
        elif p.suffix.lower() not in SUPPORTED_SUFFIXES:
            rejected["unsupported_format"] += 1
        else:
            clauses = [{**c, "clause_type": tag_clause_type(c.get("heading"), c["text"])} for c in parse(str(p))]
            if not clauses:
                rejected["no_clauses"] += 1
                continue
            sid = upsert_source(conn, SOURCE_KIND, r["url"], licence="SEC public filing", reliability="exhibit type from EDGAR index")
            cid = upsert_contract(conn, sid, external_id({**r, "path": str(p)}), title=r.get("company"))
            n_clauses += upsert_clauses(conn, cid, clauses)
            n_typed += sum(c["clause_type"] is not None for c in clauses)
            n += 1
    log.info("edgar_ex10: %d clauses, %d typed", n_clauses, n_typed)
    return LoadResult.checked(SOURCE_KIND, len(listed) + len(orphans), n, rejected)
