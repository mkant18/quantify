"""ACORD (theatticusproject/acord, Hugging Face): clause retrieval test set, query-clause ratings.

Licence gate: the dataset card's LICENSE section must say CC BY 4.0 before anything else is fetched.
Downloads: README.md and the single zip. The zip is stored, never extracted or executed.
Run: .venv/Scripts/python -I -m pipeline.ingest.sources.acord [--dry-run | --report]
"""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path
from urllib.parse import quote

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "acord"
REPO = "theatticusproject/acord"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
FILES = ["README.md", "ACORD Dataset & ReadMe.zip"]
LICENCE_MARK = "ACORD is licensed under Creative Commons Attribution 4.0 (CC BY 4.0)"
BUDGET = fetch.Budget(10 << 20)  # 10 MB cap; the zip is about 3 MB

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="ACORD is licensed under Creative Commons Attribution 4.0 (CC BY 4.0), allowing both commercial and non-commercial use (dataset card LICENSE section).",
    licence_url="https://huggingface.co/datasets/theatticusproject/acord",
    accessed_date="2026-12-02",
    commercial_status="pass",
    byte_budget_bytes=10 << 20,
    has_verbatim_clauses=True,
)


def gate(readme: Path) -> None:
    if LICENCE_MARK not in readme.read_text(encoding="utf-8"):
        raise SystemExit(f"Licence gate failed: '{LICENCE_MARK}' not found in {readme}. Not downloading.")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--report", action="store_true", help="list files and members already on disk")
    args = ap.parse_args(argv)
    dest = config.RAW_DIR / SOURCE

    if args.dry_run:
        for f in FILES:
            print(f"would fetch {BASE + quote(f)} -> {dest / f}")
        print("licence gate: README must contain:", LICENCE_MARK)
        return

    if args.report:
        zpath = dest / FILES[1]
        if not zpath.exists():
            raise SystemExit("Nothing on disk yet. Run the script without flags first.")
        with zipfile.ZipFile(zpath) as z:  # read in memory only; nothing is extracted
            for info in z.infolist():
                rows = ""
                if info.filename.endswith((".tsv", ".jsonl")):
                    rows = f"  rows={z.read(info.filename).count(b"\n"):,}"
                print(f"{info.file_size:>12,}  {info.filename}{rows}")
        return

    readme = fetch.download(BASE + quote(FILES[0]), dest / FILES[0], budget=BUDGET)
    gate(readme)
    fetch.download(BASE + quote(FILES[1]), dest / FILES[1], budget=BUDGET)
    print(f"done: {dest} ({fetch.dir_size(dest):,} bytes)")


if __name__ == "__main__":
    main()
