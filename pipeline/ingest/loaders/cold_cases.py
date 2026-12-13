"""harvard-lil/cold-cases opinions -> source + one dispute per opinion.
Input: raw/cold_cases/*.jsonl (shard, id, court, date_filed, url, case_name, nature_of_suit, text), written by
sources/cold_cases.py after its US civil/commercial contract filter.
Row: forum "COLD:<court>", docket "cold:<id>", filed_date = date_filed, nature_of_suit, decision_text = text; the source
ref is the opinion's CourtListener url. The filter is applied again here, so a stricter filter takes effect without a
re-pull. Rejected: non_us, empty_text, filtered_non_contract, and duplicate (a repeated row id, or the same text again)."""
import json
from collections import Counter

import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, text_hash, upsert_dispute, upsert_source
from pipeline.ingest.sources.cold_cases import classify

SOURCE_KIND = "cold_cases"
LICENCE = "CC0 1.0 (harvard-lil/cold-cases)"


def read_records(directory) -> list[dict]:
    return [json.loads(line) for path in sorted(directory.glob("*.jsonl"))
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_rows(records: list[dict]) -> tuple[list[dict], Counter]:
    out, rejected, ids, hashes = [], Counter(), set(), set()
    for r in records:
        reason = classify(court_type=r.get("court_type"), case_name=r.get("case_name"),
                          nature_of_suit=r.get("nature_of_suit"), text=r.get("text"))
        if reason:
            rejected[reason] += 1
            continue
        digest = text_hash(r["text"])
        if r["id"] in ids or digest in hashes:
            rejected["duplicate"] += 1
            continue
        ids.add(r["id"])
        hashes.add(digest)
        date = pd.to_datetime(r.get("date_filed"), errors="coerce")
        out.append({"forum": f"COLD:{r.get('court') or 'unknown'}", "docket": f"cold:{r['id']}", "url": r["url"],
                    "filed_date": None if pd.isna(date) else date.date(),
                    "nature_of_suit": r.get("nature_of_suit") or None, "decision_text": r["text"].strip()})
    return out, rejected


def load(conn) -> LoadResult:
    d = config.raw_dir(SOURCE_KIND)
    records = read_records(d)
    if not records:
        return skip(SOURCE_KIND)
    rows, rejected = build_rows(records)
    for r in rows:
        sid = upsert_source(conn, SOURCE_KIND, r["url"], licence=LICENCE)
        upsert_dispute(conn, sid, r["forum"], r["docket"], filed_date=r["filed_date"],
                       nature_of_suit=r["nature_of_suit"], decision_text=r["decision_text"])
    return LoadResult.checked(SOURCE_KIND, len(records), len(rows), rejected)
