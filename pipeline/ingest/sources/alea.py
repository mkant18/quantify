"""alea-institute clause sets (Hugging Face): same-diff, clause-type, clause-presence-yn.

Licence gate: each dataset card's License section must say CC BY 4.0 before its parquet is fetched.
The card also says the underlying filings are public SEC / US records. Parquet is data only; never loaded with trust_remote_code.
Run: .venv/Scripts/python -I -m pipeline.ingest.sources.alea [--dry-run | --report]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "alea"
# repo -> licence line the card must contain (checked against the card, not an HF tag)
SETS = {
    "alea-institute/alea-clause-same-diff": "CC BY 4.0. The underlying filings are public records",
    "alea-institute/alea-clause-type": "CC-BY-4.0. The underlying filings are U.S. public records",
    "alea-institute/alea-clause-presence-yn": "CC BY 4.0. The underlying texts are public SEC filings",
}
PARQUET = "data/train-00000-of-00001.parquet"
BUDGET = fetch.Budget(60 << 20)  # 60 MB cap; the three parquet files total about 42 MB

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="CC BY 4.0 for alea-institute/alea-clause-same-diff, alea-clause-type and alea-clause-presence-yn (dataset card License sections). The card says the underlying filings are public SEC / U.S. records.",
    licence_url="https://huggingface.co/datasets/alea-institute/alea-clause-type",
    accessed_date="2026-12-02",
    commercial_status="pass",
    byte_budget_bytes=60 << 20,
    has_verbatim_clauses=True,
)


def dest_dir(repo: str) -> Path:
    return config.raw_dir(SOURCE) / repo.split("/")[1]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--report", action="store_true", help="print row counts of parquet files on disk")
    args = ap.parse_args(argv)

    if args.dry_run:
        for repo in SETS:
            base = f"https://huggingface.co/datasets/{repo}/resolve/main/"
            print(f"would fetch {base}README.md and {base}{PARQUET} -> {config.RAW_DIR / SOURCE / repo.split('/')[1]}")
        return

    if args.report:
        import pyarrow.parquet as pq  # local import: only the report needs it

        for repo in SETS:
            p = dest_dir(repo) / PARQUET
            if p.exists():
                print(f"{repo}: rows={pq.ParquetFile(p).metadata.num_rows:,}  bytes={p.stat().st_size:,}")
        return

    for repo, mark in SETS.items():
        base = f"https://huggingface.co/datasets/{repo}/resolve/main/"
        d = dest_dir(repo)
        readme = fetch.download(base + "README.md", d / "README.md", budget=BUDGET)
        if mark not in readme.read_text(encoding="utf-8"):
            raise SystemExit(f"Licence gate failed for {repo}: {mark!r} not in its card. Not downloading.")
        fetch.download(base + PARQUET, d / PARQUET, budget=BUDGET)
        print(f"done: {repo} -> {d}")


if __name__ == "__main__":
    main()
