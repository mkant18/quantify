import copy

import pytest

from api.litigation import enrich_graph
from pipeline.ingest.litigation_research import ingest, remap_by_external_id, validate_record
from pipeline.tests.test_core import db  # noqa: F401


def observation(cid, status="verified_match"):
    url = "https://court.example/opinion"
    return {"contract_id": cid, "status": status, "queries": ["Alpha Beta supply litigation", "Alpha Beta contract damages"],
            "cases": [{"case_name": "Alpha v Beta", "court": "Trial Court", "docket": "2020-1", "filed_date": None,
                       "match_status": "verified", "contract_match_evidence": "Opinion identifies January 2019 supply agreement",
                       "sources": [{"url": url, "kind": "opinion", "title": "Opinion"}],
                       "judicial_language": [{"quote": "The claim is dismissed.", "source_url": url, "locator": "p 3"}],
                       "amounts": [{"value": "9000000", "currency": "USD", "kind": "claimed", "is_final": False,
                                    "source_url": url}]}]}


def setup_contract(db, external_id):
    sid = db.execute("INSERT INTO source (kind,ref) VALUES ('cuad','research-test') ON CONFLICT (kind,ref) "
                     "DO UPDATE SET kind=EXCLUDED.kind RETURNING id").fetchone()[0]
    return db.execute("INSERT INTO contract (source_id,external_id) VALUES (%s,%s) RETURNING id", (sid, external_id)).fetchone()[0]


def test_direct_client_role_cannot_rewrite_reviewed_evidence(db):
    # Role and grants roll back with the scratch schema; no persistent user changes.
    db.execute("CREATE ROLE quantify_evidence_test_client NOLOGIN")
    db.execute("GRANT USAGE ON SCHEMA scratch TO quantify_evidence_test_client")
    tables = ('contract_litigation_research', 'contract_litigation_evidence', 'analogous_litigation_evidence')
    for table in tables:
        db.execute(f"GRANT ALL ON scratch.{table} TO quantify_evidence_test_client")
    cid = setup_contract(db, "rls-contract")
    record = observation(cid, "candidate_match")
    ingest(db, [record], [], "rls-test")
    db.execute("SET LOCAL ROLE quantify_evidence_test_client")
    for table in tables:
        assert db.execute(f"SELECT count(*) FROM scratch.{table}").fetchone()[0] == 0
        assert db.execute(f"DELETE FROM scratch.{table}").rowcount == 0
    db.execute("RESET ROLE")
    assert db.execute("SELECT count(*) FROM contract_litigation_research").fetchone()[0] == 1


def test_candidate_never_becomes_actual_litigation_and_claim_never_paid(db):
    cid = setup_contract(db, "agreement-v1")
    record = observation(cid, "candidate_match")
    record["cases"][0]["match_status"] = "candidate"
    ingest(db, [record], [], "test")
    assert db.execute("SELECT count(*) FROM contract_litigation_research").fetchone()[0] == 1
    assert db.execute("SELECT count(*) FROM dispute_contract").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM outcome").fetchone()[0] == 0
    assert enrich_graph(db, {"nodes": [], "edges": [], "meta": {}})["edges"] == []


def test_exact_versions_remain_distinct_idempotent_and_no_estimates_required(db):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    cid = setup_contract(db, "agreement-v1")
    other = setup_contract(db, "agreement-v2")
    record = observation(cid)
    review = {"contract_id": cid, "source_url": "https://court.example/opinion", "checked_at": "2026-12-03",
              "identity_evidence": "Compared full contract date and counterparties with opinion p 2"}
    for _ in range(2):
        ingest(db, [record], [review], "test")
    assert db.execute("SELECT contract_id FROM dispute_contract").fetchall() == [(cid,)]
    assert db.execute("SELECT count(*) FROM dispute").fetchone()[0] == 1
    assert db.execute("SELECT count(*) FROM contract_litigation_evidence").fetchone()[0] == 1
    graph = enrich_graph(db, {"nodes": [], "edges": [], "meta": {}})
    assert graph["edges"][0]["source"] == f"c:{cid}"
    assert not any(n["id"] == f"c:{other}" for n in graph["nodes"])
    case = next(n for n in graph["nodes"] if n["kind"] == "dispute")["litigation"][0]
    assert case["amounts"][0]["kind"] == "claimed" and case["amounts"][0]["value"] == "9000000"
    assert db.execute("SELECT count(*) FROM outcome").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM attribution").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM estimate").fetchone()[0] == 0
    main._repo = PgRepo(db)
    response = TestClient(main.app).get("/graph")
    assert response.status_code == 200
    assert any(edge["kind"] == "litigation" for edge in response.json()["edges"])
    assert response.json()["meta"]["disputes_total"] == 1


def test_research_requires_source_traceable_amounts_and_two_negative_queries():
    negative = {"contract_id": 1, "status": "no_public_match_found", "queries": ["one query"], "cases": []}
    with pytest.raises(ValueError, match="two distinct"):
        validate_record(negative)
    record = observation(1)
    record["cases"][0]["amounts"][0]["source_url"] = "https://unsupported.example"
    with pytest.raises(ValueError, match="source and currency"):
        validate_record(record)
    record = observation(1)
    record["cases"][0]["amounts"][0]["value"] = "NaN"
    with pytest.raises(ValueError, match="invalid amount"):
        validate_record(record)


def test_worker_verification_alone_does_not_publish(db):
    cid = setup_contract(db, "agreement-v1")
    record = observation(cid)
    ingest(db, [copy.deepcopy(record)], [], "worker-self-verified")
    assert db.execute("SELECT count(*) FROM dispute_contract").fetchone()[0] == 0
    review = {"contract_id": cid, "source_url": "https://court.example/opinion", "checked_at": "2026-12-03"}
    with pytest.raises(ValueError, match="identity evidence"):
        ingest(db, [record], [review], "worker-self-verified")


def test_withheld_identity_removes_only_reviewed_edge_and_keeps_evidence(db):
    cid = setup_contract(db, "uncertain-version")
    other = setup_contract(db, "identified-version")
    review = {"contract_id": cid, "source_url": "https://court.example/opinion", "checked_at": "2026-12-03",
              "identity_evidence": "Initial identity review"}
    other_review = {**review, "contract_id": other}
    ingest(db, [observation(cid), observation(other)], [review, other_review], "first-pass")
    review.update(disposition="withhold", identity_evidence="Lawsuit disclosure does not identify this version")
    candidate = observation(cid, "candidate_match")
    candidate["cases"][0]["match_status"] = "candidate"
    for _ in range(2):
        ingest(db, [candidate], [review], "second-pass")
    assert db.execute("SELECT contract_id FROM dispute_contract").fetchall() == [(other,)]
    assert db.execute("SELECT count(*) FROM contract_litigation_evidence").fetchone()[0] == 2
    graph = enrich_graph(db, {"nodes": [], "edges": [], "meta": {}})
    assert graph["meta"]["actual_contract_links"] == 1
    assert graph["edges"][0]["source"] == f"c:{other}"


def test_second_pass_requires_receipts_and_never_promotes_proposals(tmp_path):
    import json
    from pipeline.ingest.litigation_research import read_results
    record = observation(1, "no_public_match_found")
    record["cases"] = []
    (tmp_path / "results-01.json").write_text(json.dumps([record]), encoding="utf-8")
    deep = {"contract_id": 1, "appended_queries": ["docket search", "issuer report", "exact agreement"],
            "search_steps": [{"query": q, "channel": "public_index", "observation": "No identified match"}
                             for q in ["docket search", "issuer report", "exact agreement"]],
            "remaining_gap": "Private proceedings not indexed", "next_action": "Obtain docket copy",
            "cases": observation(1)["cases"]}
    target = tmp_path / "deep-results-01.json"
    target.write_text(json.dumps([deep]), encoding="utf-8")
    merged = read_results(tmp_path)[0]
    assert len(merged["queries"]) == 5 and merged["cases"] == []
    deep["search_steps"].pop()
    target.write_text(json.dumps([deep]), encoding="utf-8")
    with pytest.raises(ValueError, match="three searches with receipts"):
        read_results(tmp_path)


def test_review_of_one_case_in_filing_cannot_publish_another_case(db):
    cid = setup_contract(db, "agreement-many-lawsuits")
    record = observation(cid)
    other_case = copy.deepcopy(record["cases"][0])
    other_case.update(case_name="Alpha v Gamma", docket="2020-2")
    record["cases"].append(other_case)
    review = {"contract_id": cid, "source_url": "https://court.example/opinion", "checked_at": "2026-12-03",
              "case_name": "Alpha v Beta", "identity_evidence": "Only this case identifies the agreement"}
    ingest(db, [record], [review], "specific-case-review")
    assert db.execute("SELECT docket FROM dispute").fetchall() == [("2020-1",)]


class FakeConn:
    """Answers the (source kind, external_id) lookup from a dict; records what was asked."""

    def __init__(self, contracts):
        self.contracts, self.asked = contracts, []

    def execute(self, sql, params):
        self.asked.append(params)
        found = self.contracts.get(params)
        return type("Result", (), {"fetchone": lambda _self: None if found is None else (found,)})()


IDENTITIES = [{"id": 5, "external_id": "ALPHA-SUPPLY"}, {"id": 6, "external_id": "BETA-LICENSE"},
              {"id": 7, "external_id": "GAMMA-LEASE"}]


def test_remap_by_external_id_rewrites_ids_and_reports_unresolved():
    conn = FakeConn({("cuad", "ALPHA-SUPPLY"): 901, ("cuad", "BETA-LICENSE"): 902})
    records = [{"contract_id": 5, "status": "verified_match"}, {"contract_id": 6, "status": "no_public_match_found"},
               {"contract_id": 7, "status": "no_public_match_found"}]
    verifications = [{"contract_id": 5, "source_url": "https://court.example/opinion"}]
    new_records, new_verifications, unresolved = remap_by_external_id(conn, IDENTITIES, records, verifications)
    assert [r["contract_id"] for r in new_records] == [901, 902]
    assert new_records[0]["status"] == "verified_match"
    assert new_verifications == [{"contract_id": 901, "source_url": "https://court.example/opinion"}]
    assert unresolved == [7]
    assert records[0]["contract_id"] == 5


def test_remap_refuses_to_drop_a_verified_contract():
    conn = FakeConn({("cuad", "ALPHA-SUPPLY"): 901})
    with pytest.raises(ValueError, match=r"verified contracts not found by external_id: \[6\]"):
        remap_by_external_id(conn, IDENTITIES, [{"contract_id": 5}, {"contract_id": 6}],
                             [{"contract_id": 6, "source_url": "https://court.example/opinion"}])


def test_remap_rejects_a_contract_the_package_never_identified():
    with pytest.raises(ValueError, match="contract 99 has no entry"):
        remap_by_external_id(FakeConn({}), IDENTITIES, [{"contract_id": 99}], [])


def test_searched_contracts_become_partial_history_and_blocked_or_known_ones_do_not(db):
    ids = {s: setup_contract(db, f"hist-{s}") for s in ("candidate_match", "no_public_match_found", "access_blocked", "known")}
    db.execute("UPDATE contract SET history_known = 'unknown' WHERE id = ANY(%s)", (list(ids.values()),))
    db.execute("UPDATE contract SET history_known = 'yes' WHERE id = %s", (ids["known"],))
    records = []
    for status, cid in ids.items():
        r = observation(cid, "no_public_match_found" if status == "known" else status)
        r["cases"] = []
        records.append(r)
    counts = ingest(db, records, [], "hist-test")
    history = dict(db.execute("SELECT id, history_known FROM contract WHERE id = ANY(%s)", (list(ids.values()),)).fetchall())
    assert history[ids["candidate_match"]] == "partial" and history[ids["no_public_match_found"]] == "partial"
    assert history[ids["access_blocked"]] == "unknown"  # a blocked search observed nothing
    assert history[ids["known"]] == "yes"  # never downgraded
    assert counts["history_partial"] == 2
    assert ingest(db, records, [], "hist-test")["history_partial"] == 0  # idempotent
