"""Civilian Board of Contract Appeals: re-scrape CDA decisions from cbca.gov.

Government-work basis: U.S. federal board decisions are works of the U.S. Government, which
17 U.S.C. §105 leaves outside copyright (https://www.law.cornell.edu/uscode/text/17/105).
The board's own listing is the source; the Hugging Face scrape (CBCA_3P, tagged CC BY-NC) is not used.

robots.txt (https://www.cbca.gov/robots.txt) disallows /cbca and /z_cbca only; the listing
(/decisions/) and the PDFs (/files/decisions/) are allowed. fetch.download checks this per URL.

  uv run python -I -m pipeline.ingest.sources.cbca --dry-run
  uv run python -I -m pipeline.ingest.sources.cbca --limit 300     # default: 300 most recent
  uv run python -I -m pipeline.ingest.sources.cbca --full          # every listed CDA decision
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "cbca"
MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Works of the U.S. Government are outside copyright (17 U.S.C. 105); decisions are re-scraped from cbca.gov, "
                    "not from the CC BY-NC Hugging Face scrape.",
    licence_url="https://www.law.cornell.edu/uscode/text/17/105",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=1 << 30,
    streamable=True,
    has_verbatim_clauses=False,
)
LISTING = "https://www.cbca.gov/decisions/cda-cases.html"
BUDGET_BYTES = MANIFEST_SPEC.byte_budget_bytes
PER_SECOND = 1.0  # fetch.get/download default; kept explicit for the polite-fetch requirement


def parse_listing(html: str) -> list[dict]:
    """One dict per decision row. Rows are keyed on PDF URL because a docket can appear twice."""
    soup = BeautifulSoup(html, "html.parser")
    seen, out = set(), []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 5:
            continue
        a = tds[2].find("a")
        if not a or not a.get("href"):
            continue
        url = quote(urljoin(LISTING, a["href"].strip()), safe=":/?=&%()'!,@+")
        if url in seen:
            continue
        seen.add(url)
        date = datetime.strptime(tds[0].get_text(strip=True), "%m/%d/%Y").date()
        dockets = re.findall(r"\d+", tds[1].get_text(" ", strip=True))  # "CBCA 8370, 8412" lists two
        out.append({
            "decision_date": date.isoformat(),
            "docket_number": dockets[0] if dockets else "",
            "dockets": ";".join(dockets),
            "case_name": a.get_text(" ", strip=True),
            "judge": tds[3].get_text(strip=True),
            "decision_type": tds[4].get_text(strip=True),
            "url": url,
        })
    return sorted(out, key=lambda r: (r["decision_date"], r["docket_number"]), reverse=True)


def local_name(rec: dict) -> str:
    """CBCA<docket>_<date>_<type>_<hash of URL>.pdf: readable, and unique per URL."""
    digest = hashlib.sha1(rec["url"].encode()).hexdigest()[:8]
    return f"CBCA{rec['docket_number']}_{rec['decision_date']}_{rec['decision_type'].upper()}_{digest}.pdf"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=300, help="most recent N decisions (default 300)")
    ap.add_argument("--full", action="store_true", help="every decision on the listing")
    ap.add_argument("--dry-run", action="store_true", help="print the planned URLs; download nothing")
    args = ap.parse_args(argv)

    html = fetch.get(LISTING, per_second=PER_SECOND).text
    rows = parse_listing(html)
    print(f"listing: {len(rows)} decision rows on {LISTING}")
    if not args.full:
        rows = rows[: args.limit]
    if args.dry_run:
        for r in rows[:10]:
            print(r["decision_date"], r["docket_number"], local_name(r), r["url"], sep="  ")
        print(f"would fetch {len(rows)} PDFs")
        return 0

    out = config.raw_dir(SOURCE)
    budget = fetch.Budget(BUDGET_BYTES)
    meta = []
    for r in rows:
        dest = out / local_name(r)
        if not dest.exists():
            fetch.download(r["url"], dest, per_second=PER_SECOND, budget=budget)
            with open(dest, "rb") as f:
                magic = f.read(4)
            if magic != b"%PDF":
                dest.unlink()
                raise SystemExit(f"not a PDF, removed: {r['url']}")
        meta.append({**r, "file": dest.name, "bytes": dest.stat().st_size})

    with open(out / "metadata.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(meta[0].keys()))
        w.writeheader()
        w.writerows(meta)
    total = sum(m["bytes"] for m in meta)
    print(f"wrote {len(meta)} PDFs, {total:,} bytes, plus metadata.csv in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
