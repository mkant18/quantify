"""Harvard Caselaw Access Project (static.case.law) contract-dispute opinions.

Fetches public-domain US federal and commercial state appellate opinions from static.case.law,
filtering for contract-dispute opinions that quote contract clauses verbatim.

Run:
    uv run python -m pipeline.ingest.sources.cap_caselaw --dry-run
    uv run python -m pipeline.ingest.sources.cap_caselaw --self-test
    uv run python -m pipeline.ingest.sources.cap_caselaw --limit 150
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "cap_caselaw"
BASE = "https://static.case.law"
BUDGET = fetch.Budget(250 << 20)  # 250 MB cap

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Public domain US court opinions mirrored by Harvard Library Innovation Lab (static.case.law).",
    licence_url="https://case.law/",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=250 << 20,
    streamable=True,
    has_verbatim_clauses=True,
)

# Seed commercial-contract landmark opinions + reporter volumes rich in contract disputes
SEED_CASES: tuple[str, ...] = (
    "f2d/601/cases/0609-01.json",      # Bloor v. Falstaff (best efforts)
    "f-supp/593/cases/0515-01.json",   # Jillcy Film v. HBO (exclusivity/good faith)
    "f-supp/481/cases/0365-01.json",   # Thompson v. Liquichimica (efforts)
    "f-supp/645/cases/0506-01.json",   # Kardios v. Perkin-Elmer (efforts)
    "f2d/832/cases/0214-01.json",      # Triple-A Baseball (efforts)
    "f2d/584/cases/1164-01.json",      # Western Geophysical v. Bolt (efforts)
    "f2d/532/cases/0001-01.json",      # Berwind v. Litton (limitation of liability)
    "f-supp/678/cases/0208-01.json",   # Cole Energy v. Ingersoll-Rand (limitation of liability)
    "f-supp-2d/123/cases/0826-01.json",# Caudill Seed v. Prophet 21 (limitation of liability)
    "f2d/635/cases/1081-01.json",      # Chatlos Systems v. NCR (limitation of liability)
    "f-supp/415/cases/0264-01.json",   # Johnson v. Mobil Oil (limitation of liability)
    "ny-2d/74/cases/0487-01.json",     # Hooper Assocs. v. AGS Computers (indemnity)
    "f3d/88/cases/0087-01.json",       # Waltuch v. Conticommodity (indemnity)
    "md/405/cases/0435-01.json",       # Nova Research v. Penske (indemnity)
    "md/380/cases/0285-01.json",       # Atlantic Contracting v. Ulico (indemnity)
)

# High-density commercial contract reporters (2nd Cir, NY Court of Appeals, Delaware/Atlantic, Fed Supp)
VOLUME_SEEDS: tuple[tuple[str, str], ...] = (
    ("f3d", "500"),
    ("f3d", "550"),
    ("f3d", "600"),
    ("ny-2d", "90"),
    ("ny-3d", "10"),
    ("a2d", "800"),
    ("a3d", "50"),
)

CONTRACT_FILTER = re.compile(
    r"\b(?:breach of contract|limitation of liability|liquidated damages|indemnif\w*|"
    r"termination for convenience|best efforts|commercially reasonable efforts|"
    r"non-compete|exclusivity|change of control|material adverse effect|force majeure)\b",
    re.I,
)


def parse_case_json(data: dict, url: str) -> dict | None:
    """Parse one CAP case JSON object into a normalized dispute record."""
    if not isinstance(data, dict):
        return None
    ops = (data.get("casebody") or {}).get("opinions") or []
    text = "\n\n".join(str(o.get("text") or "").strip() for o in ops if isinstance(o, dict) and o.get("text")).strip()
    if not text:
        return None
    court = (data.get("court") or {}).get("name_abbreviation") or (data.get("court") or {}).get("slug") or "unknown"
    cites = [c.get("cite") for c in (data.get("citations") or []) if isinstance(c, dict) and c.get("cite")]
    docket = str(data.get("docket_number") or "").strip() or (cites[0] if cites else f"cap:{data.get('id')}")
    return {
        "id": data.get("id"),
        "forum": f"CAP:{court}",
        "docket": docket,
        "case_name": str(data.get("name_abbreviation") or data.get("name") or "").strip(),
        "decision_date": str(data.get("decision_date") or "").strip() or None,
        "citations": cites,
        "url": url,
        "text": text,
    }


def _fetch_volume_cases(reporter: str, volume: str, max_cases: int) -> list[str]:
    idx_url = f"{BASE}/{reporter}/{volume}/CasesMetadata.json"
    try:
        r = fetch.get(idx_url, per_second=2.0)
        BUDGET.spend(len(r.content))
        items = r.json()
    except Exception:
        return []
    out: list[str] = []
    for item in items:
        fn = item.get("file_name")
        if fn:
            out.append(f"{reporter}/{volume}/cases/{fn}.json")
            if len(out) >= max_cases:
                break
    return out


def pull(limit: int = 120) -> Path:
    dest_dir = config.raw_dir(SOURCE)
    out_path = dest_dir / "cap_contract_opinions.jsonl"
    seen_urls: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    seen_urls.add(json.loads(line)["url"])
                except Exception:
                    pass

    candidates = list(SEED_CASES)
    for rep, vol in VOLUME_SEEDS:
        if len(candidates) >= limit * 3:
            break
        candidates.extend(_fetch_volume_cases(rep, vol, max_cases=60))

    kept = len(seen_urls)
    with open(out_path, "a", encoding="utf-8") as fh:
        for rel in candidates:
            if kept >= limit:
                break
            url = f"{BASE}/{rel}"
            if url in seen_urls:
                continue
            try:
                r = fetch.get(url, per_second=4.0)
                BUDGET.spend(len(r.content))
                rec = parse_case_json(r.json(), url)
            except Exception:
                continue
            if not rec:
                continue
            # Always keep seed landmark cases; filter volume scans by contract terms
            if rel not in SEED_CASES and not CONTRACT_FILTER.search(rec["text"]):
                continue
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            seen_urls.add(url)
            kept += 1
    return out_path


def self_test() -> None:
    sample = {
        "id": 42,
        "name_abbreviation": "Acme v. Beta",
        "docket_number": "No. 24-100",
        "decision_date": "2020-05-01",
        "court": {"name_abbreviation": "2d Cir."},
        "citations": [{"cite": "999 F.3d 1"}],
        "casebody": {"opinions": [{"text": 'Section 8 provides: "Liability shall not exceed fees paid." Judgment affirmed.'}]},
    }
    rec = parse_case_json(sample, "https://static.case.law/f3d/999/cases/0001-01.json")
    assert rec is not None
    assert rec["forum"] == "CAP:2d Cir."
    assert rec["docket"] == "No. 24-100"
    assert "Liability shall not exceed" in rec["text"]
    assert parse_case_json({}, "https://static.case.law/x") is None
    print("cap_caselaw self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--limit", type=int, default=120)
    args = ap.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"would pull up to {args.limit} CAP contract opinions into {config.RAW_DIR / SOURCE}")
        return
    p = pull(limit=args.limit)
    lines = sum(1 for l in p.read_text(encoding="utf-8").splitlines() if l.strip()) if p.exists() else 0
    print(f"cap_caselaw: {lines} opinions stored in {p}")


if __name__ == "__main__":
    main()
