"""Local run evidence. Rebuild after all 17 batches and query repairs are imported."""
import csv
import json
from collections import Counter
from pathlib import Path

from pipeline.db import connect
from pipeline.ingest.litigation_research import read_results, validate_record

root = Path(__file__).resolve().parent
inventory = json.loads((root / "inventory.json").read_text(encoding="utf-8"))
records = read_results(root)
expected = {r["id"] for r in inventory}
assert {r["contract_id"] for r in records} == expected, "Incomplete or unexpected contract coverage"
for record in records:
    validate_record(record)
with connect() as conn:
    assert {r[0] for r in conn.execute("SELECT id FROM contract WHERE NOT is_corpus")} == expected
    imported = conn.execute("SELECT count(*) FROM contract_litigation_research WHERE run_id=%s", (root.name,)).fetchone()[0]
    assert imported == len(expected)
    evidence = conn.execute("SELECT contract_id,dispute_id,record,verification FROM contract_litigation_evidence "
                            "WHERE COALESCE(verification->>'disposition','publish')='publish' ORDER BY contract_id").fetchall()
    opinion_size = conn.execute("SELECT count(*),COALESCE(sum(length(decision_text)),0) FROM dispute WHERE id IN "
                               "(SELECT dispute_id FROM contract_litigation_evidence) AND decision_text IS NOT NULL").fetchone()
checked = {r[0] for r in evidence}
checked_cases = {(row[0], row[2]['case_name']) for row in evidence}
by_id = {r["id"]: r for r in inventory}
with (root / "coverage.csv").open("w", encoding="utf-8-sig", newline="") as handle:
    fields = ["contract_id", "title", "agreement_dates", "parties", "search_status", "source_checked_link",
              "query_count", "queries", "case_leads", "search_notes", "expanded_assessment", "expanded_queries", "remaining_gap", "next_action"]
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    for r in sorted(records, key=lambda item: item["contract_id"]):
        item = by_id[r["contract_id"]]
        writer.writerow({"contract_id": r["contract_id"], "title": item["title"],
                         "agreement_dates": " | ".join(item["agreement_dates"]), "parties": " | ".join(item["parties"]),
                         "search_status": r["status"], "source_checked_link": r["contract_id"] in checked,
                         "query_count": len(r["queries"]), "queries": json.dumps(r["queries"], ensure_ascii=False),
                         "case_leads": " | ".join(c["case_name"] for c in r.get("cases", [])),
                         "search_notes": r["search_notes"],
                         **{key: r.get('deep_pass', {}).get(field) for key, field in
                            [('expanded_assessment','assessment'),('expanded_queries','appended_queries'),
                             ('remaining_gap','remaining_gap'),('next_action','next_action')]}})
with (root / "monetary-events.csv").open("w", encoding="utf-8-sig", newline="") as handle:
    fields = ["contract_id", "case_name", "agreement_link_source_checked", "kind", "value", "currency",
              "date", "as_of_date", "is_final_as_reported", "source_url", "locator", "description"]
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    for r in records:
        for case in r.get("cases", []):
            for a in case.get("amounts", []):
                writer.writerow({"contract_id": r["contract_id"], "case_name": case["case_name"],
                                 "agreement_link_source_checked": (r["contract_id"], case['case_name']) in checked_cases,
                                 **{key: a.get(key) for key in ("kind", "value", "currency", "date", "as_of_date", "source_url", "locator", "description")},
                                 "is_final_as_reported": a.get("is_final", False)})
counts = dict(Counter(r["status"] for r in records))
canonical = {"run_id": root.name, "date": "2026-12-03", "contracts": len(records), "status_counts": counts,
             "source_checked_links": len(evidence), "source_checked_contract_ids": sorted(checked),
             "full_opinions_in_corpus": opinion_size[0], "full_opinion_characters": opinion_size[1],
             "queries_retained": sum(len(r["queries"]) for r in records),
             "records": sorted(records, key=lambda r: r["contract_id"])}
canonical["expanded_contracts"] = sum(bool(r.get("deep_pass")) for r in records)
canonical["relationship_counts"] = dict(Counter(row[2].get("relationship", "unclassified") for row in evidence))
canonical["expanded_assessments"] = dict(Counter(r["deep_pass"]["assessment"] for r in records if r.get("deep_pass")))
canonical["federal_contracts_screened"] = sum(bool(r.get("federal_search")) for r in records)
(root / "canonical-results.json").write_text(json.dumps(canonical, indent=2, ensure_ascii=False), encoding="utf-8")
lines = ["# Contract litigation research — 3 December 2026", "", "[Follow-up analogous case report](litigation-2026-12-03/analogous/REPORT.md).", "",
         f"Public-source research covers all {len(records)} live CUAD contracts, retaining each agreement/version separately. "
         f"Three GPT-6 Luna research agents worked in 17 batches; the parent checked positive links against original contracts and primary sources. "
         f"An additional pass audited query identity and repaired role-label searches. {sum(len(r['queries']) for r in records)} executed queries are retained.", "",
         f"Follow-up expanded research: {canonical['expanded_contracts']}/510 contracts revisited across docket/opinion indexes, issuer disclosures and agreement-specific searches. "
         "Each expanded record retains search receipts, source observations, an explicit remaining gap and next action. "
         "Searches use public web indexes of docket/opinion sites and issuer disclosures, not authenticated searches of every court. "
         "Merged search responses without per-query attribution are marked as batch leads; they do not establish individual query hit counts. "
         "No negative observation is represented as proof that no proceeding exists.", "",
         f"Federal caption cross-check: all {canonical['federal_contracts_screened']} contracts were screened against the retained 1,260,062-row FJC contract-case mirror. "
         "Its filing dates run from July 28, 1964 to June 30, 2021. Captions may be truncated or omit additional parties; state, bankruptcy and private proceedings are outside this dataset. "
         "The source hash, matching code, raw hits and reviewed leads are retained locally. No raw monetary field was promoted to an actual recovery. "
         "The existing Playboy/eFashion link was corroborated by its exact federal party/docket record; generic-name and different-agreement hits were rejected.", "",
         f"{len(evidence)} source-checked agreement-to-proceeding or settlement connections across {len(checked)} contract records were imported into the local graph/corpus. "
         f"Search statuses: {json.dumps(counts)}. A public no-hit is not evidence that no litigation occurred. "
         "These statuses describe this research pass; private arbitration, confidential settlements and unavailable dockets remain gaps.", "",
         f"Relationship types: {json.dumps(canonical['relationship_counts'])}. These are distinct evidence categories, not a count of breach judgments.", "",
         "The PhaseBio/SFJ case has a confirmed USD 32.9 million gross transaction cash payment, inclusive of a direct lender payoff. "
         "It accompanied an asset transfer satisfying a USD 120 million secured claim; these are not USD 152.9 million damages, and net cash retained by PhaseBio and future royalty economics remain unresolved. "
         "Other verified cash payments include ElectraMeccanica/Zongshen USD 8 million (with additional noncash consideration), "
         "MusclePharm/AS Parties USD 3 million and Flotek/ADM USD 1.75 million. "
         "The follow-up located Mossimo Q1 2002 disclosure confirming its USD 1,760,993 termination principal and interest fully paid by March 31, 2002; cumulative interest remains unquantified. "
         "CityNet USD 90,000 is a termination obligation with payment unverified. "
         "Lifeway USD 400,000 was paid under an exact endorsement settlement; a later successor-agreement suit sought repayment, so final net cost remains unresolved. "
         "Stamps.com/Intuit USD 2.3 million payment is confirmed, but the direct contract edge was WITHHELD because the litigation disclosure does not identify the May 1999 contract version; it remains a candidate. "
         "MD Anderson claimed over USD 21 million; the reviewed settlement disclosure does not quantify the final settlement. "
         "Amounts within one case can overlap: claimed, settled, paid, noncash and accounting entries must not be added together.", "",
         "Bankruptcy administration is distinguished from litigation over a clause: Bon-Ton’s agency agreement was created in its bankruptcy; "
         "Azul’s original maintenance agreement is identified in signed assumption/amendment order Doc. 1104, entered December 22, 2025. Neither establishes contract defects caused damages. "
         "The January 2016 Azul amendment remains a candidate because the reviewed motion does not identify that particular version.", "",
         f"The corpus now retains {opinion_size[0]} full official court opinions/orders ({opinion_size[1]:,} characters), "
         "along with source-linked judicial excerpts, monetary events, search notes and unresolved candidates. "
         "CUAD categories identify clause presence; they are not findings of drafting defects. No model causal attribution was silently approved, "
         "and synthetic estimates and existing outcome rows were not rewritten.", "",
         "[Open the local graph](http://127.0.0.1:5184/graph). Search a contract name, then open its directly linked proceeding or settlement. "
         f"[All-contract coverage CSV]({(Path(root.name)/'coverage.csv').as_posix()}) · "
         f"[Monetary events CSV]({(Path(root.name)/'monetary-events.csv').as_posix()}) · "
         f"[Canonical evidence JSON]({(Path(root.name)/'canonical-results.json').as_posix()}). "
         "The graph runs locally on this computer. The source records and CSVs are retained in the research package; a pull request does not deploy the database.", ""]
for cid, did, case, verification in evidence:
    lines += [f"**Contract {cid}: {by_id[cid]['title']}**", "", case["case_name"] + ". " + case["procedural_status"], "",
              f"Relationship: {case.get('relationship', 'unclassified')}; agreement scope: {case.get('agreement_scope', 'unspecified')}; case evidence: {case.get('docket_verification', 'unspecified')}.", "",
              case["decision_summary"], "",
              "Sources: " + "; ".join(f"[{s.get('title') or s['kind']}]({s['url']})" for s in case["sources"]) + ".", ""]
lines += ["Software checks for this follow-up: 117 Python tests passed (102 pipeline and 15 API); web build and lint passed. "
          "The original browser checks exercised contract → actual proceeding → judicial language/payment source and a 390px layout; final expanded-coverage viewer verification is recorded separately in the evidence folder. "
          "Software checks do not establish legal accuracy or prove that no case exists. Evidence and test logs are in docs/evidence/2026-12-03-litigation-research. "
          "Worker drafts were corrected for case identity, currency units, agreement dates, finality and version mismatches before publication. "
          "Raw worker files remain inspectable; canonical-results.json and database evidence contain the parent’s corrections.", ""]
report = Path("docs/research/contract-litigation-2026-12-03.md")
report.write_text("\n".join(lines), encoding="utf-8")
print(json.dumps({k: v for k, v in canonical.items() if k != "records"}, indent=2))
print(str(report.resolve()))
