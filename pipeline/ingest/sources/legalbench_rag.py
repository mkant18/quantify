"""LegalBench-RAG (zeroentropy-ai/legalbenchrag). Not downloaded: blocked on licence separation.

Why blocked:
- The repo is MIT (LICENSE read at https://api.github.com/repos/zeroentropy-ai/legalbenchrag/contents/LICENSE),
  but it contains code only. The benchmark JSON and corpus live on a Dropbox folder linked from the README.
- The benchmark is built from ContractNLI (blocked), CUAD (its own CC BY 4.0 licence, pending), MAUD and PrivacyQA.
  The README asks users to agree to each source's usage policy. The MIT repo licence does not cover those texts.
- The query and answer files cannot be cleanly separated from the blocked corpora, so nothing is fetched.

Unblock only with a separated benchmark file whose licence is confirmed at source. The repo's code is never run.
Run: .venv/Scripts/python -I -m pipeline.ingest.sources.legalbench_rag --dry-run
"""
from __future__ import annotations

import argparse

BLOCKER = (
    "legalbench_rag is blocked: benchmark data is MIT code plus source corpora with their own terms "
    "(ContractNLI blocked, CUAD pending). See the docstring."
)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the status; no network")
    args = ap.parse_args(argv)
    if args.dry_run:
        print(BLOCKER)
        return
    raise SystemExit(BLOCKER + " Not downloading.")


if __name__ == "__main__":
    main()
