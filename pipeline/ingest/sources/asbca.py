"""ASBCA decisions, from the Hugging Face mirror Kmisener/ASBCA_3P (data file only).

Why a mirror: asbca.mil returns HTTP 403 "Access Denied" to scripted requests (Akamai edge),
including /robots.txt. This script does not spoof a user agent or use a headless browser.

Licence basis: the decisions are works of the U.S. Government, outside copyright under
17 U.S.C. §105 (https://www.law.cornell.edu/uscode/text/17/105). The mirror's card tag
"cc-by-4.0" is the uploader's own tag, not the Board's. We use the copy privately and do not
redistribute it.

Only the data file is fetched (asbca_over_3pages.jsonl). No remote code is run.
Each line is parsed as JSON for counting only; nothing from the file is executed.

  .venv/Scripts/python.exe -I -m pipeline.ingest.sources.asbca --dry-run
  .venv/Scripts/python.exe -I -m pipeline.ingest.sources.asbca
"""
from __future__ import annotations

import argparse
import json
import sys

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "asbca"
REPO = "Kmisener/ASBCA_3P"
FILE = "asbca_over_3pages.jsonl"
URL = f"https://huggingface.co/datasets/{REPO}/resolve/main/{FILE}"
BUDGET_BYTES = 200 << 20  # the file is 31.9 MB; the cap is a safety stop

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="U.S. Government work, outside copyright under 17 U.S.C. 105. Copy taken from the Hugging Face mirror Kmisener/ASBCA_3P, whose cc-by-4.0 card tag is the uploader's own, not the Board's. Used privately, not redistributed.",
    licence_url="https://www.law.cornell.edu/uscode/text/17/105",
    accessed_date="2026-12-02",
    commercial_status="pass",
    byte_budget_bytes=200 << 20,
    has_verbatim_clauses=True,
)


def count_rows(path) -> tuple[int, list[str]]:
    n, keys = 0, []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)  # data only; never eval or exec
            if not keys:
                keys = sorted(rec.keys())
            n += 1
    return n, keys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    print(f"source: {URL}")
    print(f"robots.txt allows: {fetch.allowed(URL)}")
    if args.dry_run:
        return 0

    out = config.raw_dir(SOURCE)
    dest = out / FILE
    fetch.download(URL, dest, per_second=1.0, budget=fetch.Budget(BUDGET_BYTES))
    n, keys = count_rows(dest)
    print(f"wrote {dest}  {dest.stat().st_size:,} bytes  {n} decisions  fields: {keys}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
