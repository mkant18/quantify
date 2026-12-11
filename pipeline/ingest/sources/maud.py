"""MAUD (Merger Agreement Understanding Dataset, theatticusproject/maud, CC BY 4.0).

152 public merger agreements with ~39,000 deal-point annotations (including Material Adverse Effect,
Knowledge, Fiduciary Out, and Termination clauses). Serves both as real non-corpus contracts for
Risk 7 denominators and as tune-only clause-QA/retrieval material.

Run:
    uv run python -m pipeline.ingest.sources.maud --dry-run
    uv run python -m pipeline.ingest.sources.maud --self-test
    uv run python -m pipeline.ingest.sources.maud
"""
from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download

from pipeline import config
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "maud"
REPO_ID = "theatticusproject/maud"

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Creative Commons Attribution 4.0 International (CC BY 4.0); HF card tag: license:cc-by-4.0.",
    licence_url="https://huggingface.co/datasets/theatticusproject/maud",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=200 << 20,
    streamable=False,
    has_verbatim_clauses=False,
)


def pull() -> Path:
    dest = config.raw_dir(SOURCE)
    snapshot_download(
        repo_id=REPO_ID,
        repo_type="dataset",
        local_dir=str(dest),
        allow_patterns=["MAUD_v1/MAUD_*.csv", "MAUD_v1/contracts/*.txt", "README*"],
    )
    return dest


def self_test() -> None:
    assert MANIFEST_SPEC.commercial_status == "pass"
    assert MANIFEST_SPEC.source_id == "maud"
    print("maud self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"would download {REPO_ID} into {config.RAW_DIR / SOURCE}")
        return
    d = pull()
    contracts = list((d / "MAUD_v1" / "contracts").glob("*.txt")) if (d / "MAUD_v1" / "contracts").exists() else []
    print(f"maud: {len(contracts)} contracts stored in {d}")


if __name__ == "__main__":
    main()
