"""Retain every search; publish only independently checked exact-agreement matches.

python -m pipeline.ingest.litigation_research --directory data/research/litigation-2026-12-03
Add --remap-by-external-id on a rebuilt database: the package's contract ids are serial ids of one old build, so
contract-identities.json (id -> external_id) is used to find each contract by (source kind, external_id) instead.
The directory's verified-matches.json is a separate evidence review, not worker self-certification.
No inferred losses, synthetic estimates, claimed amounts or confidential settlements become paid outcomes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from psycopg.types.json import Jsonb

from pipeline.ingest.loaders.common import upsert_source

STATUSES = {"verified_match", "candidate_match", "no_public_match_found", "access_blocked"}
PRIMARY_KINDS = {"opinion", "docket", "court_order", "sec_filing", "party_filing"}
AMOUNT_KINDS = {"claimed", "awarded", "settled", "paid", "legal_costs", "contract_value", "cap",
                "settlement_component", "provision", "accounting_gain", "accounting_charge"}
AMOUNT_KINDS |= {"termination_fee", "judicially_reported"}


def public_url(value):
    if not isinstance(value, str):
        return False
    u = urlsplit(value)
    return u.scheme in {"http", "https"} and bool(u.hostname) and not u.username and not u.password


def validate_record(record):
    if not isinstance(record.get("contract_id"), int) or record.get("status") not in STATUSES:
        raise ValueError("contract id and explicit search status required")
    if not record.get("queries") or not all(isinstance(q, str) and q.strip() for q in record["queries"]):
        raise ValueError("executed queries required")
    if record["status"] == "no_public_match_found" and len(set(record["queries"])) < 2:
        raise ValueError("a negative search observation requires two distinct searches")
    for case in record.get("cases", []):
        urls = {s["url"] for s in case.get("sources", []) if public_url(s.get("url"))}
        for amount in case.get("amounts", []):
            try:
                number = Decimal(str(amount["value"]))
            except (InvalidOperation, KeyError):
                raise ValueError("invalid amount") from None
            if not number.is_finite() or number < 0 or amount.get("kind") not in AMOUNT_KINDS:
                raise ValueError("invalid amount or basis")
            if amount.get("source_url") not in urls or not amount.get("currency"):
                raise ValueError("every monetary event needs its source and currency")
        for quote in case.get("judicial_language", []):
            if not quote.get("quote") or quote.get("source_url") not in urls or not quote.get("locator"):
                raise ValueError("judicial quotations require source and locator")


def ingest(conn, records, verifications, run_id, directory=Path('.')):
    """Caller owns the transaction. Reruns upsert observations without duplicating cases or edges."""
    for record in records:
        validate_record(record)
    checked = {(v["contract_id"], v["source_url"]): v for v in verifications}
    counts = {"researched": 0, "published_links": 0, "withheld_links": 0}
    for record in records:
        cid = record["contract_id"]
        contract = conn.execute("SELECT is_corpus FROM contract WHERE id=%s", (cid,)).fetchone()
        if not contract or contract[0]:
            raise ValueError(f"not a real contract: {cid}")
        conn.execute(
            """INSERT INTO contract_litigation_research (run_id,contract_id,status,record) VALUES (%s,%s,%s,%s)
               ON CONFLICT (run_id,contract_id) DO UPDATE SET status=EXCLUDED.status,
               record=EXCLUDED.record, imported_at=now()""",
            (run_id, cid, record["status"], Jsonb(record)))
        counts["researched"] += 1
        for review in verifications:
            if review["contract_id"] != cid or review.get("disposition") != "withhold":
                continue
            if not review.get("identity_evidence") or not review.get("checked_at"):
                raise ValueError("withholding a link requires a recorded review")
            withdrawn = conn.execute(
                """UPDATE contract_litigation_evidence SET verification=%s,imported_at=now()
                   WHERE contract_id=%s AND verification->>'source_url'=%s RETURNING dispute_id""",
                (Jsonb(review), cid, review["source_url"])).fetchall()
            for (did,) in withdrawn:
                conn.execute("DELETE FROM dispute_contract WHERE contract_id=%s AND dispute_id=%s", (cid, did))
            counts["withheld_links"] += len(withdrawn)
        for case in record.get("cases", []):
            sources = case.get("sources", [])
            verified = next(((s, checked[(cid, s["url"])]) for s in sources
                             if (cid, s.get("url")) in checked and s.get("kind") in PRIMARY_KINDS
                             and checked[(cid, s["url"])].get("case_name", case["case_name"]) == case["case_name"]
                             and checked[(cid, s["url"])].get("disposition") != "withhold"), None)
            if not verified:
                continue
            source, review = verified
            if not public_url(source["url"]) or not review.get("identity_evidence") or not review.get("checked_at"):
                raise ValueError("independent verification needs primary source, identity evidence and date")
            if case.get("match_status") != "verified" or not case.get("court") or not case.get("contract_match_evidence"):
                raise ValueError("only identified exact-agreement cases can be published")
            sid = upsert_source(conn, "contract_litigation_research", source["url"],
                                reliability="primary-source agreement identity checked; model interpretations unreviewed")
            docket = case.get("docket") or "source:" + hashlib.sha256(source["url"].encode()).hexdigest()[:24]
            decision_text = None
            if review.get("source_text_path"):
                content = (directory / review["source_text_path"]).read_bytes()
                if hashlib.sha256(content).hexdigest() != review.get("source_text_sha256"):
                    raise ValueError("verified source text hash changed")
                decision_text = content.decode("utf-8")
            did = conn.execute(
                """INSERT INTO dispute (source_id,forum,docket,filed_date,decision_text) VALUES (%s,%s,%s,%s,%s)
                   ON CONFLICT (forum,docket) DO UPDATE SET filed_date=COALESCE(dispute.filed_date,EXCLUDED.filed_date),
                   decision_text=COALESCE(dispute.decision_text,EXCLUDED.decision_text)
                   RETURNING id""", (sid, case["court"], docket, case.get("filed_date"), decision_text)).fetchone()[0]
            conn.execute("INSERT INTO dispute_contract VALUES (%s,%s) ON CONFLICT DO NOTHING", (did, cid))
            conn.execute(
                """INSERT INTO contract_litigation_evidence (contract_id,dispute_id,run_id,record,verification)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT (contract_id,dispute_id) DO UPDATE
                   SET run_id=EXCLUDED.run_id,record=EXCLUDED.record,verification=EXCLUDED.verification,imported_at=now()""",
                (cid, did, run_id, Jsonb(case), Jsonb(review)))
            # Evidence is retained verbatim in JSONB; causal attribution requires the existing review workflow.
            # No worker-proposed attribution is silently approved, and no event overwrites existing outcome rows.
            counts["published_links"] += 1
    counts["history_partial"] = mark_partial_history(conn, [r["contract_id"] for r in records if r["status"] in SEARCHED])
    return counts


# A completed public-record search (match or not) makes a contract's dispute history partially known: what the public
# record shows is observed, private arbitrations and confidential settlements are not. access_blocked stays unknown.
SEARCHED = ("verified_match", "candidate_match", "no_public_match_found")


def mark_partial_history(conn, contract_ids) -> int:
    """Set history_known = 'partial' on researched full contracts whose history was 'unknown'; never downgrades 'yes'/'no'."""
    if not contract_ids:
        return 0
    return conn.execute(
        """UPDATE contract SET history_known = 'partial'
           WHERE id = ANY(%s) AND contract_origin = 'full_contract' AND history_known = 'unknown'""",
        (list(contract_ids),)).rowcount


def remap_by_external_id(conn, identities, records, verifications, source_kind="cuad"):
    """Rewrite package contract ids to this database's ids, matched on (source kind, external_id).

    Returns (records, verifications, unresolved). A contract absent from the database is left out of records and
    listed in unresolved; one that carries a verification must resolve, or the import would drop a checked link.
    """
    external = {item["id"]: item["external_id"] for item in identities}
    resolved, unresolved = {}, []
    for old in sorted({r["contract_id"] for r in records} | {v["contract_id"] for v in verifications}):
        if old not in external:
            raise ValueError(f"contract {old} has no entry in contract-identities.json")
        row = conn.execute(
            """SELECT c.id FROM contract c JOIN source s ON s.id=c.source_id
               WHERE s.kind=%s AND c.external_id=%s AND NOT c.is_corpus""", (source_kind, external[old])).fetchone()
        if row:
            resolved[old] = row[0]
        else:
            unresolved.append(old)
    missing_checked = sorted({v["contract_id"] for v in verifications} & set(unresolved))
    if missing_checked:
        raise ValueError(f"verified contracts not found by external_id: {missing_checked}")
    return ([{**r, "contract_id": resolved[r["contract_id"]]} for r in records if r["contract_id"] in resolved],
            [{**v, "contract_id": resolved[v["contract_id"]]} for v in verifications],
            unresolved)


def read_results(directory):
    records = [r for path in sorted(directory.glob("results-*.json"))
               for r in json.loads(path.read_text(encoding="utf-8-sig"))]
    ids = [r["contract_id"] for r in records]
    if len(ids) != len(set(ids)):
        raise ValueError("a contract occurs in more than one batch")
    repairs_file = directory / "query-repairs.json"
    if repairs_file.exists():
        by_id = {r["contract_id"]: r for r in records}
        for repair in json.loads(repairs_file.read_text(encoding="utf-8")):
            record = by_id[repair["contract_id"]]
            record["queries"] = list(dict.fromkeys(record["queries"] + repair["appended_queries"]))
            record["query_repair"] = repair
            for field in ("status", "cases", "search_notes"):
                if field in repair:
                    record[field] = repair[field]
    corrections = directory / "curated-cases.json"
    if corrections.exists():
        checked_cases = {r["contract_id"]: r for r in json.loads(corrections.read_text(encoding="utf-8"))}
        for record in records:
            if record["contract_id"] in checked_cases:
                correction = checked_cases[record["contract_id"]]
                for field in ("cases", "status", "search_notes"):
                    if field in correction:
                        record[field] = correction[field]
                record["curation"] = "Primary sources independently checked; worker original retained in results batch"
    by_id = {r["contract_id"]: r for r in records}
    federal_checks = directory / "federal-docket-checks.json"
    if federal_checks.exists():
        for check in json.loads(federal_checks.read_text(encoding="utf-8")):
            by_id[check["contract_id"]]["federal_search"] = check
    deep_ids = set()
    for path in sorted(directory.glob("deep-results-*.json")):
        if not re.fullmatch(r"deep-results-\d{2}\.json", path.name):
            continue
        for deep in json.loads(path.read_text(encoding="utf-8-sig")):
            cid = deep["contract_id"]
            if cid not in by_id or cid in deep_ids:
                raise ValueError("unexpected or duplicate second-pass contract")
            deep_ids.add(cid)
            steps = deep.get("search_steps", [])
            queries = deep.get("appended_queries", [])
            if len(set(queries)) < 3 or not set(queries).issubset({s.get("query") for s in steps}):
                raise ValueError(f"second-pass contract {cid} requires three searches with receipts")
            if any(not s.get("channel") or not s.get("observation") for s in steps):
                raise ValueError("search receipts require channel and observed result")
            urls = [url for step in steps for url in step.get("result_urls", [])]
            urls += [s.get("url") for s in deep.get("sources_examined", [])]
            if any(not public_url(url) for url in urls):
                raise ValueError(f"second-pass contract {cid}: search receipts require public source URLs")
            if not deep.get("remaining_gap") or not deep.get("next_action"):
                raise ValueError("second-pass observations require explicit gaps and next action")
            record = by_id[cid]
            record["queries"] = list(dict.fromkeys(record["queries"] + queries))
            record["deep_pass"] = deep
            # Worker proposals remain evidence leads until separately curated and checked.
    deep_corrections = directory / "deep-curated-cases.json"
    if deep_corrections.exists():
        for correction in json.loads(deep_corrections.read_text(encoding="utf-8")):
            record = by_id[correction["contract_id"]]
            for field in ("cases", "status", "search_notes"):
                if field in correction:
                    record[field] = correction[field]
            record["curation"] = "Second-pass primary-source identity review; original observations retained"
    return records


def main(argv=None):
    from pipeline.db import connect
    from pipeline.ingest.migrate import migrate
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--directory", type=Path, required=True)
    ap.add_argument("--remap-by-external-id", action="store_true",
                    help="resolve contracts by (source kind, external_id) instead of the package's serial ids")
    args = ap.parse_args(argv)
    records = read_results(args.directory)
    verification_file = args.directory / "verified-matches.json"
    verifications = json.loads(verification_file.read_text(encoding="utf-8")) if verification_file.exists() else []
    with connect() as conn:
        migrate(conn)
        identities = args.directory / 'contract-identities.json'
        if args.remap_by_external_id:
            records, verifications, unresolved = remap_by_external_id(
                conn, json.loads(identities.read_text(encoding='utf-8')), records, verifications)
            print(json.dumps({"unresolved_contracts": unresolved}))
        elif identities.exists():
            for item in json.loads(identities.read_text(encoding='utf-8')):
                actual = conn.execute('SELECT external_id FROM contract WHERE id=%s AND NOT is_corpus', (item['id'],)).fetchone()
                if actual != (item['external_id'],):
                    raise ValueError(f"contract identity differs from research package: {item['id']}")
        print(json.dumps(ingest(conn, records, verifications, args.directory.name, args.directory)))


if __name__ == "__main__":
    main()
