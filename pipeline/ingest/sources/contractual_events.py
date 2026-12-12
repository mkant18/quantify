"""Contractual Events in Court Decisions (Zenodo record 8098312).

Licence gate: the Zenodo record's metadata licence must be cc-by-4.0 before the zip is fetched.
The zip is stored, never extracted or executed.
Run: uv run python -I -m pipeline.ingest.sources.contractual_events [--dry-run | --report]
"""
from __future__ import annotations

import argparse
import zipfile

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "contractual_events"
MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Creative Commons Attribution 4.0 International (CC BY 4.0); Zenodo record 8098312 rights entry cc-by-4.0.",
    licence_url="https://zenodo.org/records/8098312",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=5 << 20,
    streamable=False,
    has_verbatim_clauses=False,
)
RECORD = "https://zenodo.org/records/8098312"  # landing page: /api is disallowed by robots.txt
LICENCE_MARK = '"id": "cc-by-4.0"'  # the record's rights entry, Creative Commons Attribution 4.0 International
FILE_URL = "https://zenodo.org/records/8098312/files/contractual-events-dataset.zip?download=1"  # robots.txt disallows /api
BUDGET = fetch.Budget(MANIFEST_SPEC.byte_budget_bytes)  # the zip is about 0.86 MB


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--report", action="store_true", help="list zip members already on disk")
    args = ap.parse_args(argv)
    dest = config.RAW_DIR / SOURCE / "contractual-events-dataset.zip"

    if args.dry_run:
        print(f"licence gate: {RECORD} must contain {LICENCE_MARK}")
        print(f"would fetch {FILE_URL} -> {dest}")
        return

    if args.report:
        if not dest.exists():
            raise SystemExit("Nothing on disk yet. Run the script without flags first.")
        with zipfile.ZipFile(dest) as z:  # read in memory only; nothing is extracted
            for info in z.infolist():
                print(f"{info.file_size:>12,}  {info.filename}")
        return

    if LICENCE_MARK not in fetch.get(RECORD).text:
        raise SystemExit(f"Licence gate failed: {LICENCE_MARK} not on {RECORD}. Not downloading.")
    fetch.download(FILE_URL, dest, budget=BUDGET)
    print(f"done: {dest} ({dest.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
