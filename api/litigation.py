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
