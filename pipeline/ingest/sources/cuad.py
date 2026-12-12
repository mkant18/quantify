"""CUAD (Contract Understanding Atticus Dataset) data.zip from TheAtticusProject/cuad on GitHub.

Licence gate: the Atticus CUAD page must show "CC BY 4.0" (https://www.atticusprojectai.org/cuad)
before anything is fetched. The repo has no LICENSE file; the site and the HF datasheet are the
licence statements. The site does not say whether CC BY covers the underlying EDGAR contract texts.
Only data.zip is stored. The repo's scripts (scrape.py, train.py, evaluate.py, run.sh) are never run.
Run: .venv/Scripts/python -I -m pipeline.ingest.sources.cuad [--dry-run | --report]
"""
from __future__ import annotations

import argparse
import json
import zipfile

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "cuad"
GATE_URL = "https://www.atticusprojectai.org/cuad"
LICENCE_MARK = "CC BY 4.0"
DATA_URL = "https://raw.githubusercontent.com/TheAtticusProject/cuad/main/data.zip"
BUDGET = fetch.Budget(40 << 20)  # 40 MB cap; data.zip is about 18 MB

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="CC BY 4.0 (CUAD dataset card LICENSE section): free for commercial and non-commercial use. The card makes no representation about the licence status of the underlying EDGAR contracts.",
    licence_url="https://www.atticusprojectai.org/cuad",
    accessed_date="2026-12-02",
    commercial_status="pass",
    byte_budget_bytes=40 << 20,
    has_verbatim_clauses=True,
)


def gate() -> None:
    text = fetch.get(GATE_URL).text
    if LICENCE_MARK not in text:
        raise SystemExit(f"Licence gate failed: '{LICENCE_MARK}' not on {GATE_URL}. Not downloading.")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--report", action="store_true", help="list data.zip members already on disk")
    args = ap.parse_args(argv)
    dest = config.RAW_DIR / SOURCE / "data.zip"

    if args.dry_run:
        print(f"licence gate: {GATE_URL} must contain {LICENCE_MARK!r}")
        print(f"would fetch {DATA_URL} -> {dest}")
        return

    if args.report:
        if not dest.exists():
            raise SystemExit("Nothing on disk yet. Run the script without flags first.")
        with zipfile.ZipFile(dest) as z:  # read in memory only; nothing is extracted
            for info in z.infolist():
                rows = ""
                if info.filename.endswith(".json"):  # SQuAD-style: one entry per contract under "data"
                    rows = f"  contracts={len(json.loads(z.read(info.filename)).get('data', [])):,}"
                print(f"{info.file_size:>12,}  {info.filename}{rows}")
        return

    gate()
    fetch.download(DATA_URL, dest, budget=BUDGET)
    print(f"done: {dest} ({dest.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
