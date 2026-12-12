"""EDGAR exhibit-10 (material contracts) pull for 10-K, 10-Q and 8-K filings.

Method: quarterly master.idx lists filings -> each filing's -index.htm lists its documents ->
documents typed EX-10* are saved under data/raw/edgar_ex10/ with a metadata CSV.
Default sample: 2,000 exhibits (random, seeded). --full keeps every exhibit in the chosen quarters.
Rate: 10 requests/second to sec.gov. The user agent comes from .env via fetch.require_real_agent(),
which refuses the placeholder: that refusal is expected until EDGAR_USER_AGENT is set to a real contact.

Run:
  uv run python -I -m pipeline.ingest.sources.edgar_ex10 --dry-run
  uv run python -I -m pipeline.ingest.sources.edgar_ex10 --self-test   (offline parser checks)
  uv run python -I -m pipeline.ingest.sources.edgar_ex10              (live; needs real agent)
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "edgar_ex10"

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Public U.S. Securities and Exchange Commission EDGAR filings (sec.gov/os/accessing-edgar-data); "
                    "EX-101.* XBRL attachments are filtered out at pull time.",
    licence_url="https://www.sec.gov/os/accessing-edgar-data",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=1 << 30,
    streamable=True,
    has_verbatim_clauses=True,
)
HOST = "https://www.sec.gov/"
FORMS = {"10-K", "10-Q", "8-K"}
DEFAULT_QUARTERS = ["2024QTR1"]
SAMPLE = 2000
RATE = 10.0  # requests per second, SEC fair-access limit
BUDGET = fetch.Budget(MANIFEST_SPEC.byte_budget_bytes)  # index pages and exhibits
CSV_FIELDS = ["cik", "company", "form", "filing_date", "exhibit_type", "url", "path"]


def master_url(quarter: str) -> str:
    """'2024QTR1' -> full-index master.idx URL."""
    year, q = quarter[:4], quarter[-1]
    return f"{HOST}Archives/edgar/full-index/{year}/QTR{q}/master.idx"


def parse_master(text: str) -> list[dict]:
    """Filings of the wanted forms from a master.idx body (pipe-delimited after the dashed rule)."""
    out, started = [], False
    for line in text.splitlines():
        if line.startswith("-----"):
            started = True
            continue
        if not started:
            continue
        parts = line.split("|")
        if len(parts) != 5 or parts[2] not in FORMS:
            continue
        cik, company, form, date, path = parts
        acc = Path(path).stem  # e.g. 0001193125-24-123456
        out.append({"cik": cik, "company": company, "form": form, "filing_date": date,
                    "accession": acc, "index_url": f"{HOST}Archives/edgar/data/{cik}/{acc.replace('-', '')}/{acc}-index.htm"})
    return out


def parse_filing_index(html: str) -> list[dict]:
    """EX-10* documents from a filing's -index.htm: type in column 4, link in column 3."""
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 4:
            continue
        ex_type = tds[3].get_text(strip=True)
        link = tds[2].find("a")
        if (ex_type == "EX-10" or ex_type.startswith("EX-10.")) and link and link.get("href"):
            out.append({"exhibit_type": ex_type, "href": link["href"]})
    return out


def read_done(csv_path: Path) -> set[str]:
    """Accessions that already have at least one exhibit row, so a rerun skips their index page."""
    if not csv_path.exists():
        return set()
    with open(csv_path, encoding="utf-8", newline="") as fh:
        return {r["url"].split("/")[-2] for r in csv.DictReader(fh)}


def self_test() -> None:
    master = (
        "Description: Master Index\n\nCIK|Company Name|Form Type|Date Filed|Filename\n"
        "---------------------------------------------------------------------------\n"
        "320193|APPLE INC|10-K|2024-11-01|edgar/data/320193/0000320193-24-000123.txt\n"
        "1000015|EXAMPLE CO|S-1|2024-01-02|edgar/data/1000015/0001-24-000001.txt\n"
        "1000016|OTHER CO|8-K|2024-02-03|edgar/data/1000016/0001193125-24-000222.txt\n"
    )
    rows = parse_master(master)
    assert [r["form"] for r in rows] == ["10-K", "8-K"], rows  # S-1 dropped
    assert rows[0]["index_url"] == f"{HOST}Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.htm"
    assert master_url("2024QTR3") == f"{HOST}Archives/edgar/full-index/2024/QTR3/master.idx"

    idx = """<table class="tableFile"><tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th></tr>
    <tr><td>1</td><td>10-K</td><td><a href="/Archives/edgar/data/1/x/a.htm">a.htm</a></td><td>10-K</td></tr>
    <tr><td>2</td><td>Material contract</td><td><a href="/Archives/edgar/data/1/x/ex10-1.htm">ex10-1.htm</a></td><td>EX-10.1</td></tr>
    <tr><td>3</td><td>Consent</td><td><a href="/Archives/edgar/data/1/x/ex23.htm">ex23.htm</a></td><td>EX-23</td></tr>
    <tr><td>4</td><td>Credit</td><td><a href="/Archives/edgar/data/1/x/ex10-22.htm">ex10-22.htm</a></td><td>EX-10.22</td></tr>
    </table>"""
    ex = parse_filing_index(idx)
    assert [e["exhibit_type"] for e in ex] == ["EX-10.1", "EX-10.22"], ex
    assert ex[0]["href"] == "/Archives/edgar/data/1/x/ex10-1.htm"
    print("self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the plan; no network")
    ap.add_argument("--self-test", action="store_true", help="offline parser checks; no network")
    ap.add_argument("--full", action="store_true", help="keep every EX-10 in the chosen quarters")
    ap.add_argument("--sample", type=int, default=SAMPLE, help="exhibits to keep when not --full")
    ap.add_argument("--quarters", default=",".join(DEFAULT_QUARTERS), help="e.g. 2024QTR1,2024QTR2")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args(argv)
    quarters = args.quarters.split(",")
    limit = None if args.full else args.sample

    if args.self_test:
        self_test()
        return

    if args.dry_run:
        for q in quarters:
            print(f"would fetch {master_url(q)}")
        print(f"would list {sorted(FORMS)} filings, fetch -index.htm per filing, save EX-10* exhibits")
        print(f"limit: {'all' if limit is None else limit} exhibits, seed {args.seed}, {RATE:g} req/s")
        print("live run refuses the placeholder EDGAR_USER_AGENT (fetch.require_real_agent)")
        return

    fetch.require_real_agent()  # refuses the placeholder: expected until .env has a real contact
    dest = config.raw_dir(SOURCE)
    csv_path = dest / "exhibits.csv"
    done = read_done(csv_path)

    filings = []
    for q in quarters:
        filings += parse_master(fetch.get(master_url(q), per_second=RATE).text)
    random.Random(args.seed).shuffle(filings)

    new_file = not csv_path.exists()
    kept = 0
    with open(csv_path, "a", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=CSV_FIELDS)
        if new_file:
            w.writeheader()
        for f in filings:
            if limit is not None and kept >= limit:
                break
            if f["accession"].replace("-", "") in done:  # URL folders are undashed
                continue
            html = fetch.get(f["index_url"], per_second=RATE).text
            for e in parse_filing_index(html):
                if limit is not None and kept >= limit:
                    break
                url = urljoin(HOST, e["href"])
                local = fetch.download(url, dest / f["cik"] / f["accession"] / Path(urlsplit(url).path).name,
                                       per_second=RATE, budget=BUDGET)
                w.writerow({"cik": f["cik"], "company": f["company"], "form": f["form"],
                            "filing_date": f["filing_date"], "exhibit_type": e["exhibit_type"],
                            "url": url, "path": str(local)})
                kept += 1
    print(f"done: {kept} exhibits this run; metadata {csv_path}")


if __name__ == "__main__":
    main()
