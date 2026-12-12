"""ICAT (schematise/ICAT-version1, Hugging Face): Indian contract clauses in adjudicated judgments.

Licence: CC BY-SA 4.0 (share-alike applies to anything built from it). Gate: the card's licence field
must read cc-by-sa-4.0 before the data files are fetched. The card has no separate LICENSE file.
Files are stored, never opened as code. The judgment PDFs are untrusted data.
Run: .venv/Scripts/python -I -m pipeline.ingest.sources.icat [--dry-run | --report]
"""
from __future__ import annotations

import argparse
import csv
from urllib.parse import quote

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "icat"
REPO = "schematise/ICAT-version1"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
FILES = [
    "README.md",
    "train.csv",
    "CombinedDatasheet.ods",
    "PDFs.zip",
    "Competition.pdf",
    "Revised Annotation Process Guidelines.pdf",
]
LICENCE_MARK = "license: cc-by-sa-4.0"
BUDGET = fetch.Budget(150 << 20)  # 150 MB cap; PDFs.zip is about 82 MB

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="CC BY-SA 4.0 (card licence field cc-by-sa-4.0; the card has no LICENSE file). Share-alike applies to any derived work.",
    licence_url="https://huggingface.co/datasets/schematise/ICAT-version1",
    accessed_date="2026-12-02",
    commercial_status="share_alike",
    byte_budget_bytes=150 << 20,
    has_verbatim_clauses=True,
)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--report", action="store_true", help="print row counts of CSV files on disk")
    args = ap.parse_args(argv)
    dest = config.RAW_DIR / SOURCE

    if args.dry_run:
        for f in FILES:
            print(f"would fetch {BASE + quote(f)} -> {dest / f}")
        print("licence gate: README must contain", repr(LICENCE_MARK))
        return

    if args.report:
        p = dest / "train.csv"
        if not p.exists():
            raise SystemExit("Nothing on disk yet. Run the script without flags first.")
        with open(p, encoding="utf-8", newline="") as fh:
            rows = sum(1 for _ in csv.reader(fh)) - 1  # csv-aware, so quoted newlines count once; minus header
        print(f"train.csv: rows={rows:,}  bytes={p.stat().st_size:,}")
        return

    readme = fetch.download(BASE + "README.md", dest / "README.md", budget=BUDGET)
    if LICENCE_MARK not in readme.read_text(encoding="utf-8"):
        raise SystemExit(f"Licence gate failed: {LICENCE_MARK!r} not in the ICAT card. Not downloading.")
    for f in FILES[1:]:
        fetch.download(BASE + quote(f), dest / f, budget=BUDGET)
    print(f"done: {dest} ({fetch.dir_size(dest):,} bytes)")


if __name__ == "__main__":
    main()
