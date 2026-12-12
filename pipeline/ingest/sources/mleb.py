"""MLEB, contractual-clause-retrieval subset only (isaacus/contractual-clause-retrieval, Hugging Face).

Licence gate: the card's License section must say CC BY 4.0 before the files are fetched.
The other MLEB subsets (consumer-contracts-qa CC BY-NC, legal-rag-bench CC BY-NC-SA, scalr) are not fetched here.
Files are JSON Lines data only; they are never executed.
Run: .venv/Scripts/python -I -m pipeline.ingest.sources.mleb [--dry-run | --report]
"""
from __future__ import annotations

import argparse

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "mleb"
REPO = "isaacus/contractual-clause-retrieval"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
FILES = ["README.md", "corpus.jsonl", "default.jsonl", "queries.jsonl"]
LICENCE_MARK = "This dataset is licensed under [CC BY 4.0]"
BUDGET = fetch.Budget(5 << 20)  # 5 MB cap; the four files total under 100 KB

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="CC BY 4.0 (card License section): 'allows for both non-commercial and commercial use of this dataset as long as appropriate attribution is made to it.' Only the contractual-clause-retrieval subset is fetched.",
    licence_url="https://huggingface.co/datasets/isaacus/contractual-clause-retrieval",
    accessed_date="2026-12-02",
    commercial_status="pass",
    byte_budget_bytes=5 << 20,
    has_verbatim_clauses=True,
)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--report", action="store_true", help="print line counts of JSONL files on disk")
    args = ap.parse_args(argv)
    dest = config.RAW_DIR / SOURCE

    if args.dry_run:
        for f in FILES:
            print(f"would fetch {BASE + f} -> {dest / f}")
        print("licence gate: README must contain", repr(LICENCE_MARK))
        return

    if args.report:
        for f in FILES[1:]:
            p = dest / f
            if p.exists():
                with open(p, encoding="utf-8") as fh:
                    rows = sum(1 for line in fh if line.strip())
                print(f"{f}: rows={rows:,}  bytes={p.stat().st_size:,}")
        return

    readme = fetch.download(BASE + "README.md", dest / "README.md", budget=BUDGET)
    if LICENCE_MARK not in readme.read_text(encoding="utf-8"):
        raise SystemExit(f"Licence gate failed: {LICENCE_MARK!r} not in the MLEB card. Not downloading.")
    for f in FILES[1:]:
        fetch.download(BASE + f, dest / f, budget=BUDGET)
    print(f"done: {dest} ({fetch.dir_size(dest):,} bytes)")


if __name__ == "__main__":
    main()
