"""Loaders for expanded dispute and contract sources: CAP, Swiss entscheidsuche, UK TNA, MAUD, EDGAR litigation."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from pipeline import config
from pipeline.extract.parse import split_clauses
from pipeline.ingest.loaders.common import skip, upsert_clauses, upsert_contract, upsert_source


def _load_dispute_jsonl(conn, folder: str, filename: str, kind: str, licence: str) -> int:
    path = config.raw_dir(folder) / filename
    if not path.exists():
        return skip(kind)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return skip(kind)
    n = 0
    for r in rows:
        forum = str(r.get("forum") or kind.upper()).strip()
        docket = str(r.get("docket") or "").strip()
        text = str(r.get("text") or "").strip()
        url = str(r.get("url") or f"{kind}:{docket}").strip()
        if not docket or not text:
            continue
        d = pd.to_datetime(r.get("decision_date"), errors="coerce")
        dt = None if pd.isna(d) else d.date()
        sid = upsert_source(conn, kind, url, licence=licence)
        conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, terminated_date, decision_text)
               VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (forum, docket) DO UPDATE SET
                 source_id = EXCLUDED.source_id,
                 terminated_date = COALESCE(EXCLUDED.terminated_date, dispute.terminated_date),
                 decision_text = COALESCE(EXCLUDED.decision_text, dispute.decision_text)""",
            (sid, forum, docket, dt, text),
        )
        n += 1
    return n


def load_cap(conn) -> int:
    return _load_dispute_jsonl(
        conn, "cap_caselaw", "cap_contract_opinions.jsonl", "cap_caselaw",
        "Public domain US court opinions (Harvard CAP static.case.law)",
    )


def load_swiss(conn) -> int:
    return _load_dispute_jsonl(
        conn, "swiss_entscheidsuche", "swiss_contract_rulings.jsonl", "swiss_entscheidsuche",
        "Open Swiss court publications (entscheidsuche.ch)",
    )


def load_uk_tna(conn) -> int:
    return _load_dispute_jsonl(
        conn, "uk_tna", "uk_contract_judgments.jsonl", "uk_tna",
        "Open Justice Licence (UK National Archives Find Case Law)",
    )


def load_maud(conn) -> int:
    """Load MAUD merger agreements as real non-corpus contracts (is_corpus=false) + segmented clauses."""
    d = config.raw_dir("maud") / "MAUD_v1" / "contracts"
    if not d.exists():
        return skip("maud")
    files = sorted(d.glob("*.txt"))
    if not files:
        return skip("maud")
    sid = upsert_source(conn, "maud", "https://huggingface.co/datasets/theatticusproject/maud", licence="CC BY 4.0")
    total_clauses = 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            continue
        cid = upsert_contract(conn, sid, f.stem, title=f"MAUD Merger Agreement ({f.stem})", is_corpus=False)
        conn.execute(
            "UPDATE contract SET contract_origin = 'full_contract', history_known = 'partial' WHERE id = %s",
            (cid,),
        )
        segs = split_clauses(text[:120_000])
        clauses = [
            {"position": i, "heading": s.get("heading"), "text": s["text"], "start": s.get("start"), "end": s.get("end")}
            for i, s in enumerate(segs[:80])
            if s.get("text", "").strip()
        ]
        if clauses:
            total_clauses += upsert_clauses(conn, cid, clauses)
    return total_clauses


def load_edgar_litigation(conn) -> int:
    """Load SEC 8-K/10-K Item 3 litigation disclosures as SEC:EDGAR disputes."""
    path = config.raw_dir("edgar_litigation") / "edgar_litigation.jsonl"
    if not path.exists():
        return skip("edgar_litigation")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return skip("edgar_litigation")
    n = 0
    for r in rows:
        acc = str(r.get("accession") or "").strip()
        passages = r.get("passages") or []
        if not acc or not passages:
            continue
        text = "\n\n".join(str(p.get("text") or "") for p in passages if p.get("text")).strip()
        if not text:
            continue
        d = pd.to_datetime(r.get("filing_date"), errors="coerce")
        dt = None if pd.isna(d) else d.date()
        sid = upsert_source(conn, "edgar_litigation", str(r.get("url") or f"edgar:{acc}"), licence="Public US SEC filing")
        conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, filed_date, decision_text)
               VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (forum, docket) DO UPDATE SET
                 source_id = EXCLUDED.source_id,
                 filed_date = COALESCE(EXCLUDED.filed_date, dispute.filed_date),
                 decision_text = COALESCE(EXCLUDED.decision_text, dispute.decision_text)""",
            (sid, f"SEC:{r.get('form', '8-K')}", f"cik:{r.get('cik')}:{acc}", dt, text),
        )
        n += 1
    return n
