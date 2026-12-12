"""Loaders for expanded dispute and contract sources: CAP, Swiss entscheidsuche, UK TNA, MAUD, EDGAR litigation."""
from __future__ import annotations

import ast
import json
import logging
from collections import Counter

import pandas as pd

from pipeline import config
from pipeline.extract.parse import split_clauses
from pipeline.ingest.loaders.common import LoadResult, skip, tag_clause_type, upsert_clauses, upsert_contract, upsert_dispute, upsert_source

log = logging.getLogger("loader")

MIN_YEAR, MAX_YEAR = 1800, 2100  # a decision date outside this range is a parse error, not a date
SWISS_PLACEHOLDER_DATE = "2025-01-01"  # entscheidsuche BGE records carry the crawl year, not a decision date


def parse_date(value, *, placeholder: str | None = None):
    """A date from ISO text or epoch milliseconds (digits, as the rcds/swiss_rulings rows store them); None if unparseable or the placeholder."""
    text = str(value if value is not None else "").strip()
    if text.isdigit() and len(text) > 8:  # epoch ms; an 8-digit run is a YYYYMMDD date
        d = pd.to_datetime(int(text), unit="ms", errors="coerce")
    else:
        d = pd.to_datetime(text, errors="coerce")
    if pd.isna(d) or not MIN_YEAR <= d.year <= MAX_YEAR or (placeholder and d.date().isoformat() == placeholder):
        return None
    return d.date()


def parse_dockets(value) -> list[str]:
    """Docket numbers of one record, primary first; a stringified list ("['BGE 151 III 544']") is unpacked."""
    text = str(value if value is not None else "").strip()
    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            parsed = None
        if isinstance(parsed, (list, tuple)):
            return list(dict.fromkeys(str(x).strip() for x in parsed if str(x).strip()))
    return [text] if text else []


def _load_dispute_jsonl(conn, folder: str, filename: str, kind: str, licence: str, *, placeholder_date: str | None = None) -> LoadResult:
    path = config.raw_dir(folder) / filename
    if not path.exists():
        return skip(kind)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return skip(kind)
    rejected, seen, n = Counter(), set(), 0
    for r in rows:
        forum = str(r.get("forum") or kind.upper()).strip()
        docket, *aliases = parse_dockets(r.get("docket")) or [""]
        text = str(r.get("text") or "").strip()
        url = str(r.get("url") or f"{kind}:{docket}").strip()
        if not docket:
            rejected["no_docket"] += 1
        elif not text:
            rejected["empty_text"] += 1
        elif (forum, docket) in seen:
            rejected["duplicate_docket_key"] += 1
        else:
            seen.add((forum, docket))
            sid = upsert_source(conn, kind, url, licence=licence)
            upsert_dispute(conn, sid, forum, docket, terminated_date=parse_date(r.get("decision_date"), placeholder=placeholder_date),
                           decision_text=text, docket_aliases=aliases)
            n += 1
    return LoadResult.checked(kind, len(rows), n, rejected)


def load_cap(conn) -> LoadResult:
    return _load_dispute_jsonl(
        conn, "cap_caselaw", "cap_contract_opinions.jsonl", "cap_caselaw",
        "Public domain US court opinions (Harvard CAP static.case.law)",
    )


def load_swiss(conn) -> LoadResult:
    return _load_dispute_jsonl(
        conn, "swiss_entscheidsuche", "swiss_contract_rulings.jsonl", "swiss_entscheidsuche",
        "Open Swiss court publications (entscheidsuche.ch)", placeholder_date=SWISS_PLACEHOLDER_DATE,
    )


def load_uk_tna(conn) -> LoadResult:
    return _load_dispute_jsonl(
        conn, "uk_tna", "uk_contract_judgments.jsonl", "uk_tna",
        "Open Justice Licence (UK National Archives Find Case Law)",
    )


def load_maud(conn) -> LoadResult:
    """Load MAUD merger agreements as real non-corpus contracts + every segmented clause (no length cap).
    The clause_type comes from deterministic heading / opening-words rules and stays NULL when none fires."""
    d = config.raw_dir("maud") / "MAUD_v1" / "contracts"
    files = sorted(d.glob("*.txt")) if d.exists() else []
    if not files:
        return skip("maud")
    sid = upsert_source(conn, "maud", "https://huggingface.co/datasets/theatticusproject/maud", licence="CC BY 4.0")
    rejected, n, n_clauses, n_typed = Counter(), 0, 0, 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace").strip()
        clauses = [
            {"position": i, "heading": s.get("heading"), "text": s["text"], "start": s.get("start"), "end": s.get("end"),
             "clause_type": tag_clause_type(s.get("heading"), s["text"])}
            for i, s in enumerate(split_clauses(text))
            if s.get("text", "").strip()
        ]
        if not text:
            rejected["empty_text"] += 1
        elif not clauses:
            rejected["no_clauses"] += 1
        else:
            cid = upsert_contract(conn, sid, f.stem, title=f"MAUD Merger Agreement ({f.stem})", history_known="unknown")
            n_clauses += upsert_clauses(conn, cid, clauses)
            n_typed += sum(c["clause_type"] is not None for c in clauses)
            n += 1
    log.info("maud: %d clauses, %d typed", n_clauses, n_typed)
    return LoadResult.checked("maud", len(files), n, rejected)


def load_edgar_litigation(conn) -> LoadResult:
    """Load SEC 8-K/10-K Item 3 litigation disclosures as SEC:EDGAR disputes."""
    path = config.raw_dir("edgar_litigation") / "edgar_litigation.jsonl"
    if not path.exists():
        return skip("edgar_litigation")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return skip("edgar_litigation")
    rejected, seen, n = Counter(), set(), 0
    for r in rows:
        acc = str(r.get("accession") or "").strip()
        passages = r.get("passages") or []
        text = "\n\n".join(str(p.get("text") or "") for p in passages if p.get("text")).strip()
        forum, docket = f"SEC:{r.get('form', '8-K')}", f"cik:{r.get('cik')}:{acc}"
        if not acc:
            rejected["no_accession"] += 1
        elif not text:
            rejected["empty_text"] += 1
        elif (forum, docket) in seen:
            rejected["duplicate_docket_key"] += 1
        else:
            seen.add((forum, docket))
            sid = upsert_source(conn, "edgar_litigation", str(r.get("url") or f"edgar:{acc}"), licence="Public US SEC filing")
            upsert_dispute(conn, sid, forum, docket, filed_date=parse_date(r.get("filing_date")), decision_text=text)
            n += 1
    return LoadResult.checked("edgar_litigation", len(rows), n, rejected)
