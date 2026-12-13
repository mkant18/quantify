"""FJC Integrated Database, civil files: keep contract nature-of-suit cases.

Where the data comes from:
- FJC's own download pages live under /research/idb/ and /sites/default/files/idb, both
  disallowed by https://www.fjc.gov/robots.txt (plus Crawl-delay: 30). This script does not
  fetch them; the dry-run prints the robots status.
- Default: CourtListener's bulk copy of the IDB (bulk-data/fjc-integrated-database-*.csv.bz2,
  about 280 MB, all case types). CourtListener bulk is Public Domain Mark 1.0 per
  https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data . The main session
  cleared the FJC/CourtListener licence gate.

Contract codes: the codebook was not reachable (its path is robots-disallowed). The 1xx
CONTRACT column is taken from the JS 44 civil cover sheet at https://www.uscourts.gov/sites/default/files/js044.pdf
and must be checked against the codebook before any figure is quoted.

  .venv/Scripts/python.exe -I -m pipeline.ingest.sources.fjc_idb --dry-run
  .venv/Scripts/python.exe -I -m pipeline.ingest.sources.fjc_idb --limit 1000   # test slice
  .venv/Scripts/python.exe -I -m pipeline.ingest.sources.fjc_idb                # full filter
"""
from __future__ import annotations

import argparse
import bz2
import csv
import re
import sys
from pathlib import Path

import pandas as pd

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec
from pipeline.ingest.sources import courtlistener as cl

SOURCE = "fjc_idb"
MIRROR_PREFIX = "bulk-data/fjc-integrated-database-"
CONTRACT_CODES = cl.CONTRACT_CODES  # JS 44 CONTRACT column, same list as the CourtListener filter
BUDGET_BYTES = 1 << 30
OUT = "contract_cases.parquet"

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="CourtListener bulk data: 'free of known copyright restrictions' (Public Domain Mark 1.0). FJC page: produced and published at U.S. taxpayer expense. FJC's own download pages are robots-disallowed and are not fetched.",
    licence_url="https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data",
    accessed_date="2026-12-02",
    commercial_status="pass",
    byte_budget_bytes=1 << 30,
    has_verbatim_clauses=False,
)


def mirror_url() -> tuple[str, int]:
    pat = re.compile(rf"{re.escape(MIRROR_PREFIX)}\d{{4}}-\d{{2}}-\d{{2}}\.csv\.bz2$")
    keys = [k for k in cl.list_keys(MIRROR_PREFIX) if pat.search(k[0])]
    if not keys:
        raise SystemExit("no fjc-integrated-database file found on the CourtListener bucket")
    key, size = max(keys)
    return f"{cl.BUCKET}/{key}", size


def is_civil_contract(row: dict) -> bool:
    """Civil cases carry a nature_of_suit code and no nature_of_offense (criminal field)."""
    nos = (row.get("nature_of_suit") or "").strip()
    return nos in CONTRACT_CODES and not (row.get("nature_of_offense") or "").strip()


def filter_contract(path: Path, limit: int | None) -> pd.DataFrame:
    rows = []
    with bz2.open(path, "rt", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if "nature_of_suit" not in (reader.fieldnames or []) or "nature_of_offense" not in (reader.fieldnames or []):
            raise SystemExit("unexpected header: nature_of_suit / nature_of_offense missing")
        for row in reader:
            if is_civil_contract(row):
                rows.append(row)
                if limit and len(rows) >= limit:
                    break
    return pd.DataFrame(rows, columns=reader.fieldnames)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=None, help="stop after N matching cases (test slice)")
    ap.add_argument("--full", action="store_true", help="filter the whole file (default; kept for symmetry)")
    ap.add_argument("--dry-run", action="store_true", help="list the file and robots status; download nothing")
    args = ap.parse_args(argv)

    url, size = mirror_url()
    print(f"source: {url}  {size:,} bytes ({size / 2**30:.3f} GiB)")
    print(f"robots.txt allows the CourtListener bucket: {fetch.allowed(url)}")
    print("robots.txt disallows FJC download paths: " + str(not fetch.allowed("https://www.fjc.gov/research/idb/")))
    if args.dry_run:
        return 0

    out = config.raw_dir(SOURCE)
    dest = out / Path(url).name
    dataset = out / OUT
    if dataset.exists() and not args.limit:
        print(f"already written: {dataset}")
        return 0
    budget = fetch.Budget(BUDGET_BYTES)
    fetch.download(url, dest, per_second=1.0, budget=budget)
    df = filter_contract(dest, args.limit)
    target = dataset if not args.limit else out / f"contract_cases_test{args.limit}.parquet"
    tmp = target.with_name(target.name + ".part")
    df.to_parquet(tmp, index=False)
    tmp.rename(target)
    print(f"wrote {len(df):,} contract cases to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
