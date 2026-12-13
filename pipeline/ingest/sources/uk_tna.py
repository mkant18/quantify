"""UK National Archives Find Case Law (caselaw.nationalarchives.gov.uk) commercial contract judgments.

Uses the official Atom feed and LegalDocML / Akoma Ntoso XML endpoints under the Open Justice Licence.

Run:
    uv run python -m pipeline.ingest.sources.uk_tna --dry-run
    uv run python -m pipeline.ingest.sources.uk_tna --self-test
    uv run python -m pipeline.ingest.sources.uk_tna --limit 80
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "uk_tna"
ATOM_URL = "https://caselaw.nationalarchives.gov.uk/atom.xml"
BUDGET = fetch.Budget(150 << 20)  # 150 MB cap

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt=(
        "UK National Archives Find Case Law: Open Justice Licence v2.0. It excludes computational analysis "
        "without a separate licence from The National Archives. Escalated: contact "
        "caselawlicence@nationalarchives.gov.uk before any analysis or redistribution."
    ),
    licence_url="https://caselaw.nationalarchives.gov.uk/open-justice-licence",
    accessed_date="2026-12-11",
    commercial_status="escalate",
    byte_budget_bytes=150 << 20,
    streamable=True,
    has_verbatim_clauses=True,
)

QUERIES: tuple[str, ...] = (
    '"breach of contract"',
    '"limitation of liability"',
    '"liquidated damages"',
    '"indemnity clause"',
    '"termination for convenience"',
)


def parse_atom_entries(xml_text: str) -> list[dict]:
    """Extract judgment metadata and XML links from a TNA Atom feed page."""
    soup = BeautifulSoup(xml_text, "xml")
    out = []
    for entry in soup.find_all("entry"):
        title = entry.find("title").get_text(strip=True) if entry.find("title") else ""
        uri_el = entry.find("id")
        uri = uri_el.get_text(strip=True) if uri_el else ""
        updated = entry.find("updated").get_text(strip=True)[:10] if entry.find("updated") else None
        xml_link = None
        for link in entry.find_all("link"):
            if link.get("type") == "application/akn+xml" or (link.get("href") or "").endswith("/data.xml"):
                xml_link = link.get("href")
                break
        if not xml_link and uri.startswith("https://caselaw.nationalarchives.gov.uk/"):
            xml_link = uri.rstrip("/") + "/data.xml"
        if title and xml_link:
            out.append({"title": title, "uri": uri, "date": updated, "xml_url": xml_link})
    return out


def parse_akn_xml(xml_text: str) -> str:
    """Extract readable judgment prose from Akoma Ntoso XML."""
    soup = BeautifulSoup(xml_text, "xml")
    body = soup.find("judgmentBody") or soup.find("body") or soup
    text = body.get_text("\n")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def pull(limit: int = 80) -> Path:
    dest_dir = config.raw_dir(SOURCE)
    out_path = dest_dir / "uk_contract_judgments.jsonl"
    seen: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    seen.add(json.loads(line)["url"])
                except Exception:
                    pass

    kept = len(seen)
    with open(out_path, "a", encoding="utf-8") as fh:
        for q in QUERIES:
            if kept >= limit:
                break
            try:
                r = fetch.get(ATOM_URL, params={"query": q, "per_page": 25}, per_second=1.5)
                BUDGET.spend(len(r.content))
                entries = parse_atom_entries(r.text)
            except Exception:
                continue
            for e in entries:
                if kept >= limit:
                    break
                if e["xml_url"] in seen:
                    continue
                try:
                    xr = fetch.get(e["xml_url"], per_second=2.0)
                    BUDGET.spend(len(xr.content))
                    text = parse_akn_xml(xr.text)
                except Exception:
                    continue
                if len(text) < 200:
                    continue
                slug = e["uri"].replace("https://caselaw.nationalarchives.gov.uk/", "").strip("/") or e["title"][:80]
                court = slug.split("/")[0].upper() if "/" in slug else "TNA"
                rec = {
                    "forum": f"UK:{court}",
                    "docket": slug,
                    "case_name": e["title"],
                    "decision_date": e["date"],
                    "url": e["xml_url"],
                    "text": text,
                }
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                seen.add(e["xml_url"])
                kept += 1
    return out_path


def self_test() -> None:
    atom = """<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>https://caselaw.nationalarchives.gov.uk/ewhc/comm/2024/100</id>
        <title>Alpha Ltd v Beta plc</title>
        <updated>2024-05-01T00:00:00Z</updated>
        <link type="application/akn+xml" href="https://caselaw.nationalarchives.gov.uk/ewhc/comm/2024/100/data.xml"/>
      </entry>
    </feed>"""
    entries = parse_atom_entries(atom)
    assert len(entries) == 1
    assert entries[0]["xml_url"].endswith("/data.xml")
    akn = '<akomaNtoso><judgment><judgmentBody><p>Clause 12 states: "Liability is capped at £100,000."</p></judgmentBody></judgment></akomaNtoso>'
    txt = parse_akn_xml(akn)
    assert "Liability is capped" in txt
    print("uk_tna self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--limit", type=int, default=80)
    args = ap.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"would pull up to {args.limit} UK TNA contract judgments into {config.RAW_DIR / SOURCE}")
        return
    p = pull(limit=args.limit)
    lines = sum(1 for l in p.read_text(encoding="utf-8").splitlines() if l.strip()) if p.exists() else 0
    print(f"uk_tna: {lines} judgments stored in {p}")


if __name__ == "__main__":
    main()
