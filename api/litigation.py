"""Actual-contract evidence and reviewed clause analogies retain distinct relationships."""


def enrich_analogies(conn, graph, nodes):
    if conn.execute("SELECT to_regclass('analogous_litigation_evidence')").fetchone()[0] is None:
        return
    rows = conn.execute(
        """SELECT e.dispute_id,e.clause_id,e.record,c.title,c.external_id,s.kind,c.governing_law
           FROM analogous_litigation_evidence e JOIN clause_instance ci ON ci.id=e.clause_id
           JOIN contract c ON c.id=ci.contract_id JOIN source s ON s.id=c.source_id
           WHERE e.verification->>'disposition'='publish' ORDER BY e.dispute_id,e.clause_id""").fetchall()
    for did, clause_id, case, title, ext, source, law in rows:
        cid = case['contract_id']
        ck, dk = f'c:{cid}', f'd:{did}'
        if ck not in nodes:
            nodes[ck] = {'id': ck, 'kind': 'contract', 'label': title or ext,
                         'source': source, 'governing_law': law, 'is_corpus': False}
            graph['nodes'].append(nodes[ck])
        if dk not in nodes:
            nodes[dk] = {'id': dk, 'kind': 'dispute', 'label': case['case_name'], 'forum': case['court']}
            graph['nodes'].append(nodes[dk])
        nodes[dk].setdefault('analogies', []).append(case)
        graph['edges'].append({'source': ck, 'target': dk, 'kind': 'analogy', 'clause_id': clause_id,
                               'status': 'research_reviewed', 'evidence': case['similarity_basis'],
                               'clause_type': case['clause_type']})
    graph['meta']['analogous_cases'] = len({r[0] for r in rows})
    graph['meta']['analogous_clause_links'] = len(rows)
    graph['meta']['analogous_contracts'] = len({r[2]['contract_id'] for r in rows})


def enrich_graph(conn, graph):
    if conn.execute("SELECT to_regclass('contract_litigation_evidence')").fetchone()[0] is None:
        return graph
    nodes = {n["id"]: n for n in graph["nodes"]}
    observations = conn.execute(
        """SELECT r.contract_id,r.record,c.title,c.external_id,s.kind,c.governing_law
           FROM (SELECT DISTINCT ON (contract_id) * FROM contract_litigation_research
                 ORDER BY contract_id,imported_at DESC) r
           JOIN contract c ON c.id=r.contract_id JOIN source s ON s.id=c.source_id
           ORDER BY r.contract_id""").fetchall()
    for cid, record, title, external_id, kind, law in observations:
        key = f"c:{cid}"
        if key not in nodes:
            node = {"id": key, "kind": "contract", "label": title or external_id,
                    "source": kind, "governing_law": law, "is_corpus": False}
            graph["nodes"].append(node)
            nodes[key] = node
        nodes[key]["research"] = {k: record.get(k) for k in ("status", "searched_at", "queries", "search_notes", "deep_pass", "federal_search")}
        # Unverified case leads are inspectable, but never drawn as actual-contract litigation edges.
        nodes[key]["research"]["leads"] = [
            {"case_name": c.get("case_name"), "match_status": c.get("match_status"),
             "identity_evidence": c.get("contract_match_evidence"), "sources": c.get("sources", [])}
            for c in record.get("cases", [])]
    rows = conn.execute(
        """SELECT e.contract_id,e.dispute_id,e.record,c.title,c.external_id,s.kind,c.governing_law,d.forum,e.verification
           FROM contract_litigation_evidence e JOIN contract c ON c.id=e.contract_id
           JOIN source s ON s.id=c.source_id JOIN dispute d ON d.id=e.dispute_id
           WHERE COALESCE(e.verification->>'disposition','publish')='publish'
           ORDER BY e.contract_id,e.dispute_id""").fetchall()
    for cid, did, case, title, external_id, kind, law, forum, verification in rows:
        contract_key, dispute_key = f"c:{cid}", f"d:{did}"
        if contract_key not in nodes:
            node = {"id": contract_key, "kind": "contract", "label": title or external_id,
                    "source": kind, "governing_law": law, "is_corpus": False}
            graph["nodes"].append(node)
            nodes[contract_key] = node
        if dispute_key not in nodes:
            node = {"id": dispute_key, "kind": "dispute", "label": case["case_name"], "forum": forum}
            graph["nodes"].append(node)
            nodes[dispute_key] = node
        nodes[dispute_key].setdefault("litigation", []).append({"contract_id": cid, **case})
        graph["edges"].append({"source": contract_key, "target": dispute_key, "kind": "litigation",
                               "status": "identity_checked", "evidence": case["contract_match_evidence"],
                               "relationship": case.get("relationship"), "agreement_scope": case.get("agreement_scope"),
                               "checked_at": verification["checked_at"]})
    graph["meta"]["actual_contract_links"] = len(rows)
    graph["meta"]["relationship_counts"] = {}
    for row in rows:
        relationship = row[2].get("relationship", "unclassified")
        graph["meta"]["relationship_counts"][relationship] = graph["meta"]["relationship_counts"].get(relationship, 0) + 1
    graph["meta"]["expanded_search_contracts"] = sum(bool(row[1].get("deep_pass")) for row in observations)
    graph["meta"]["federal_contracts_checked"] = sum(bool(row[1].get("federal_search")) for row in observations)
    if rows and not graph["meta"].get("disputes_total"):
        graph["meta"]["disputes_total"] = conn.execute("SELECT count(*) FROM dispute").fetchone()[0]
    graph["meta"]["research_contracts_total"] = conn.execute(
        "SELECT count(*) FROM contract WHERE NOT is_corpus").fetchone()[0]
    graph["meta"]["litigation_research"] = dict(conn.execute(
        """SELECT status,count(*) FROM (
             SELECT DISTINCT ON (contract_id) contract_id,status FROM contract_litigation_research
             ORDER BY contract_id,imported_at DESC) latest GROUP BY status""").fetchall())
    enrich_analogies(conn, graph, nodes)
    return graph


def load_published_analogies(conn) -> list[dict]:
    """Load published analogous clause comparisons with their clause text and stored embedding."""
    if conn.execute("SELECT to_regclass('analogous_litigation_evidence')").fetchone()[0] is None:
        return []
    rows = conn.execute(
        """SELECT e.dispute_id, e.clause_id, e.record, ci.text, ci.embedding::real[],
                  CASE WHEN e.verification->>'source_url' = e.record->>'source_url'
                            AND e.verification->>'checked_at' <> ''
                            AND e.verification->>'source_observation' <> ''
                       THEN e.verification->>'source_url' END,
                  e.verification->>'record_sha256'
           FROM analogous_litigation_evidence e
           JOIN clause_instance ci ON ci.id = e.clause_id
           WHERE e.verification->>'disposition' = 'publish'
           ORDER BY e.dispute_id, e.clause_id"""
    ).fetchall()
    out = []
    for did, cid, rec, text, emb, reviewed_url, reviewed_hash in rows:
        out.append({
            "dispute_id": did,
            "clause_id": cid,
            "case_key": rec.get("case_key"),
            "case_name": rec.get("case_name"),
            "court": rec.get("court"),
            "docket": rec.get("docket"),
            "decision_date": rec.get("decision_date"),
            "clause_type": rec.get("clause_type"),
            "issue": rec.get("issue"),
            "similarity_basis": rec.get("similarity_basis"),
            "clause_quote": rec.get("clause_quote"),
            "material_differences": rec.get("material_differences"),
            "holding": rec.get("holding"),
            "amounts": rec.get("amounts") or [],
            "sources": rec.get("sources") or [],
            "limitations": rec.get("limitations"),
            "text": text,
            "embedding": emb,
            "reference_clause": {"clause_id": cid, "text": text},
            "reviewed_source_url": reviewed_url,
            "reviewed_record_sha256": reviewed_hash,
        })
    return out


def _reviewed_exact_case(record, verification, contract_id):
    from pipeline.ingest.litigation_research import PRIMARY_KINDS, public_url

    if not isinstance(record, dict) or not isinstance(verification, dict):
        return False
    checked_contract_id = verification.get("contract_id")
    if (verification.get("disposition", "publish") != "publish"
            or type(checked_contract_id) is not int or checked_contract_id != contract_id):
        return False
    if record.get("match_status") != "verified":
        return False
    if record.get("agreement_scope") not in (None, "exact_agreement", "amended_agreement_lineage",
                                                "agreement_named_in_complaint"):
        return False
    relationship = record.get("relationship")
    if relationship is not None and (not isinstance(relationship, str) or not relationship.strip()):
        return False
    evidence = (
        verification.get("checked_at"), verification.get("identity_evidence"),
        record.get("case_name"), record.get("court"), record.get("contract_match_evidence"),
    )
    if not all(isinstance(value, str) and value.strip() for value in evidence):
        return False
    for field in ("case_name", "relationship", "agreement_scope"):
        if field in verification and verification[field] != record.get(field):
            return False
    source_url = verification.get("source_url")
    sources = record.get("sources")
    if not isinstance(sources, list):
        return False
    try:
        return public_url(source_url) and any(
            isinstance(source, dict) and isinstance(source.get("kind"), str)
            and source["kind"] in PRIMARY_KINDS and source.get("url") == source_url
            for source in sources
        )
    except ValueError:
        return False


def contract_litigation_summary(conn, contract_id: int) -> dict:
    """Return exact-contract litigation status, preserving verified vs candidate/withheld vs unknown."""
    if conn.execute("SELECT to_regclass('contract_litigation_evidence')").fetchone()[0] is None:
        return {
            "contract_id": contract_id,
            "status": "unknown",
            "verified_match": False,
            "relationships": [],
            "cases": [],
            "safe_to_assume_no_litigation": False,
            "note": "No verified public match found; status is unknown, not 'no litigation' or 'safe'.",
        }
    rows = conn.execute(
        """SELECT e.dispute_id, e.record, e.verification
           FROM contract_litigation_evidence e
           WHERE e.contract_id = %s
           ORDER BY e.dispute_id""",
        (contract_id,),
    ).fetchall()
    cases = [
        {**record, "dispute_id": did, "checked_at": verification["checked_at"]}
        for did, record, verification in rows if _reviewed_exact_case(record, verification, contract_id)
    ]
    if cases:
        rels = sorted({c.get("relationship") for c in cases if c.get("relationship")})
        return {
            "contract_id": contract_id,
            "status": "verified_exact_contract",
            "verified_match": True,
            "relationships": rels,
            "cases": cases,
            "safe_to_assume_no_litigation": False,
        }
    res_row = conn.execute(
        """SELECT status, record FROM contract_litigation_research
           WHERE contract_id = %s ORDER BY imported_at DESC LIMIT 1""",
        (contract_id,),
    ).fetchone()
    if res_row:
        r_status, rec = res_row
        if r_status == "verified_match":
            return {
                "contract_id": contract_id,
                "status": "withheld_or_unverified",
                "verified_match": False,
                "relationships": [],
                "cases": [],
                "safe_to_assume_no_litigation": False,
                "note": "A potential match was withheld or lacks a publication review and remains unverified.",
            }
        if r_status == "candidate_match":
            return {
                "contract_id": contract_id,
                "status": "candidate_unverified",
                "verified_match": False,
                "relationships": [],
                "cases": [],
                "safe_to_assume_no_litigation": False,
                "note": "Unverified candidate lead only; contract identity not confirmed.",
            }
    return {
        "contract_id": contract_id,
        "status": "unknown",
        "verified_match": False,
        "relationships": [],
        "cases": [],
        "safe_to_assume_no_litigation": False,
        "note": "No verified public match found; status is unknown, not 'no litigation' or 'safe'.",
    }
