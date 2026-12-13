"""SEC EDGAR 8-K (Items 1.01/1.02/2.04) & 10-K (Item 3 Legal Proceedings) contract-litigation miner.

Extracts public litigation disclosures naming material contracts, joinable to EDGAR Exhibit-10
contracts by (cik, agreement_title, execution_date). Public US SEC filings.

Run:
    uv run python -m pipeline.ingest.sources.edgar_litigation --dry-run
    uv run python -m pipeline.ingest.sources.edgar_litigation --self-test
    uv run python -m pipeline.ingest.sources.edgar_litigation --sample 60
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec
from pipeline.ingest.sources import edgar_ex10

SOURCE = "edgar_litigation"

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Public U.S. Securities and Exchange Commission EDGAR filings (sec.gov/os/accessing-edgar-data).",
    licence_url="https://www.sec.gov/os/accessing-edgar-data",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=2 << 30,
    streamable=True,
    has_verbatim_clauses=True,
)
BUDGET = fetch.Budget(MANIFEST_SPEC.byte_budget_bytes)
DOC_HEAD_CHARS = 400_000  # Item 3 sits early in a 10-K; the passage miner reads only this much

LITIGATION_PAT = re.compile(
    r"\b(?:breach of contract|lawsuit|complaint|arbitration|litigation|legal proceedings|"
    r"notice of termination|material breach|indemnification claim|liquidated damages)\b",
    re.I,
)
AGREEMENT_PAT = re.compile(
    r"\b([A-Z][A-Za-z0-9,&\-\s]{2,60}(?:Agreement|Contract|License|Lease|Indenture|Note|Merger Agreement))\b"
)


def extract_litigation_passages(html: str, *, max_passages: int = 5) -> list[dict]:
    """Extract paragraphs from a 10-K/8-K mentioning both litigation and a named agreement."""
    text = BeautifulSoup(html, "lxml").get_text("\n")
    passages: list[dict] = []
    for para in re.split(r"\n{2,}", text):
        p = re.sub(r"\s+", " ", para).strip()
        if len(p) < 120 or len(p) > 4000:
            continue
        if not LITIGATION_PAT.search(p):
            continue
        agreements = sorted(set(m.group(1).strip() for m in AGREEMENT_PAT.finditer(p)))
        if not agreements:
            continue
        passages.append({"text": p, "named_agreements": agreements[:8]})
        if len(passages) >= max_passages:
            break
    return passages


def fetch_head(url: str) -> bytes:
    """The first DOC_HEAD_CHARS decoded bytes of a filing; the rest of a multi-MB 10-K is never downloaded."""
    if not fetch.allowed(url):
        raise PermissionError(f"robots.txt disallows {url}")
    fetch._wait(url, edgar_ex10.RATE)
    head = bytearray()
    with fetch._client() as c, c.stream("GET", url) as r:
        r.raise_for_status()
        for chunk in r.iter_bytes(1 << 16):
            head += chunk
            if len(head) >= DOC_HEAD_CHARS:
                break
    return bytes(head)


def _first_primary_doc(index_html: str, form: str) -> str | None:
    soup = BeautifulSoup(index_html, "lxml")
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 4:
            continue
        doc_type = tds[3].get_text(strip=True)
        link = tds[2].find("a")
        if doc_type == form and link and link.get("href"):
            href = link["href"]
            if href.startswith("/ix?doc="):
                href = href.split("/ix?doc=", 1)[1]
            return href
    return None


def ex10_ciks(exhibits_csv: Path) -> set[str]:
    """CIKs of the companies whose EX-10 exhibits are already stored."""
    with open(exhibits_csv, encoding="utf-8", newline="") as fh:
        return {r["cik"] for r in csv.DictReader(fh)}


def pull(quarters: list[str] | None = None, sample: int = 60, seed: int = 11, ciks: set[str] | None = None) -> Path:
    """Mine up to `sample` disclosures in total; `ciks` restricts the filings to those companies."""
    fetch.require_real_agent()
    dest = config.raw_dir(SOURCE)
    out_path = dest / "edgar_litigation.jsonl"
    seen: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    seen.add(json.loads(line)["accession"])
                except Exception:
                    pass

    filings: list[dict] = []
    for q in quarters or ["2024QTR1"]:
        r = fetch.get(edgar_ex10.master_url(q), per_second=10.0)
        BUDGET.spend(len(r.content))
        filings.extend(f for f in edgar_ex10.parse_master(r.text)
                       if f["form"] in {"10-K", "8-K"} and (ciks is None or f["cik"] in ciks))

    rng = random.Random(seed)
    rng.shuffle(filings)
    kept = len(seen)
    with open(out_path, "a", encoding="utf-8") as fh:
        for f in filings:
            if kept >= sample:
                break
            if f["accession"] in seen:
                continue
            try:
                ir = fetch.get(f["index_url"], per_second=10.0)
                BUDGET.spend(len(ir.content))
                href = _first_primary_doc(ir.text, f["form"])
                if not href:
                    continue
                doc_url = urljoin(edgar_ex10.HOST, href)
                head = fetch_head(doc_url)
                BUDGET.spend(len(head))
                passages = extract_litigation_passages(head.decode("utf-8", errors="replace")[:DOC_HEAD_CHARS])
            except fetch.BudgetExceeded:
                raise
            except Exception:
                continue
            if not passages:
                continue
            rec = {
                "cik": f["cik"],
                "company": f["company"],
                "form": f["form"],
                "filing_date": f["filing_date"],
                "accession": f["accession"],
                "url": doc_url,
                "passages": passages,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            seen.add(f["accession"])
            kept += 1
    return out_path


def self_test() -> None:
    html = (
        "<html><body><p>Item 3. Legal Proceedings.</p>"
        "<p>On March 1, 2024, Supplier filed a complaint alleging breach of contract under the "
        "Master Supply Agreement dated January 10, 2022, seeking $4.5 million in liquidated damages "
        "and indemnification for alleged early termination without notice.</p></body></html>"
    )
    ps = extract_litigation_passages(html)
    assert len(ps) == 1
    assert "Master Supply Agreement" in ps[0]["named_agreements"]
    print("edgar_litigation self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--sample", type=int, default=60)
    ap.add_argument("--quarters", default="2024QTR1")
    ap.add_argument("--ex10-ciks", action="store_true", help="only companies that appear in data/raw/edgar_ex10")
    args = ap.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"would sample up to {args.sample} EDGAR 10-K/8-K litigation disclosures into {config.RAW_DIR / SOURCE}")
        return
    ciks = ex10_ciks(config.RAW_DIR / "edgar_ex10" / "exhibits.csv") if args.ex10_ciks else None
    p = pull(quarters=args.quarters.split(","), sample=args.sample, ciks=ciks)
    lines = sum(1 for l in p.read_text(encoding="utf-8").splitlines() if l.strip()) if p.exists() else 0
    print(f"edgar_litigation: {lines} disclosures stored in {p}")


if __name__ == "__main__":
    main()
