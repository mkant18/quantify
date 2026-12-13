import copy

import pytest

from api.litigation import enrich_graph
from pipeline.ingest.analogous_litigation import ingest, record_hash
from pipeline.tests.test_core import db  # noqa: F401


def proposal(db):
    sid = db.execute("INSERT INTO source (kind,ref) VALUES ('cuad','analogy-test') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id,external_id) VALUES (%s,'exact-external-id') RETURNING id", (sid,)).fetchone()[0]
    clause = db.execute("INSERT INTO clause_instance (contract_id,position,text,text_hash,clause_type) "
                        "VALUES (%s,1,'Liability is capped at fees paid.','hash','Cap On Liability') RETURNING id", (cid,)).fetchone()[0]
    url = 'https://court.example/opinion'
    case = {'case_key': 'example-case', 'case_name': 'Different v Parties', 'court': 'Example Court', 'docket': '2020-123',
            'decision_date': '2020-01-01', 'source_url': url, 'sources': [{'url': url, 'kind': 'opinion'}],
            'issue': 'Liability cap interpretation', 'holding': 'Court remanded the damages issue', 'posture': 'Appeal',
            'finality': 'Remand; no final payment established', 'limitations': 'Different words and jurisdiction',
            'queries': ['Different Parties liability cap opinion'], 'judicial_language': [],
            'amounts': [{'value': 500, 'kind': 'claimed', 'status': 'claimed', 'basis': 'Complaint demand, not award', 'currency': 'USD', 'source_url': url}],
            'links': [{'contract_id': cid, 'contract_external_id': 'exact-external-id', 'clause_id': clause,
                       'clause_type': 'Cap On Liability', 'clause_quote': 'Liability is capped at fees paid.',
                       'similarity_basis': 'Both use a fee-based cap', 'material_differences': 'Different carve-outs and governing law'}]}
    return case


def review(case):
    return {'case_key': case['case_key'], 'disposition': 'publish', 'record_sha256': record_hash(case),
            'source_url': case['source_url'], 'checked_at': '2026-12-03', 'source_observation': 'Read cap holding on p 4'}


def test_analogy_is_idempotent_and_never_actual_contract_causation_or_paid_outcome(db):
    case = proposal(db)
    for _ in range(2):
        assert ingest(db, [case], [review(case)]) == {'cases': 1, 'clause_links': 1}
    for table in ('dispute_contract', 'attribution', 'outcome', 'estimate', 'contract_litigation_evidence'):
        assert db.execute(f'SELECT count(*) FROM {table}').fetchone()[0] == 0
    graph = enrich_graph(db, {'nodes': [], 'edges': [], 'meta': {}})
    assert graph['meta']['actual_contract_links'] == 0
    assert graph['meta']['analogous_cases'] == 1
    assert graph['meta']['analogous_clause_links'] == 1
    assert [e['kind'] for e in graph['edges']] == ['analogy']
    node = next(n for n in graph['nodes'] if n['kind'] == 'dispute')
    assert node['analogies'][0]['amounts'][0]['kind'] == 'claimed'
    assert len({n['id'] for n in graph['nodes']}) == len(graph['nodes'])


def test_unreviewed_case_is_not_published_and_changed_case_invalidates_review(db):
    case = proposal(db)
    assert ingest(db, [case], []) == {'cases': 0, 'clause_links': 0}
    checked = review(case)
    case['holding'] = 'Changed conclusion after review'
    with pytest.raises(ValueError, match='content changed'):
        ingest(db, [case], [checked])
    assert db.execute('SELECT count(*) FROM dispute').fetchone()[0] == 0


@pytest.mark.parametrize('field,value', [('contract_external_id', 'other-version'),
                                        ('clause_type', 'Non-Compete'), ('clause_quote', 'Different wording')])
def test_clause_identity_and_exact_text_fail_closed(db, field, value):
    case = proposal(db)
    case['links'][0][field] = value
    with pytest.raises(ValueError, match='clause identity/text mismatch'):
        ingest(db, [case], [review(case)])
    assert db.execute('SELECT count(*) FROM analogous_litigation_evidence').fetchone()[0] == 0


def test_rebuilt_graph_with_new_ids_resolves_links_by_external_id_type_and_exact_text(db):
    case = proposal(db)
    link = case['links'][0]
    # a graph rebuild renumbers contracts and clauses: the reviewed case file keeps the old ids
    sid = db.execute("SELECT source_id FROM contract WHERE id=%s", (link['contract_id'],)).fetchone()[0]
    db.execute("DELETE FROM clause_instance WHERE id=%s", (link['clause_id'],))
    db.execute("DELETE FROM contract WHERE id=%s", (link['contract_id'],))
    new_cid = db.execute("INSERT INTO contract (source_id,external_id) VALUES (%s,'exact-external-id') RETURNING id", (sid,)).fetchone()[0]
    new_clause = db.execute("INSERT INTO clause_instance (contract_id,position,text,text_hash,clause_type) "
                            "VALUES (%s,1,'Liability is capped at fees paid.','hash','Cap On Liability') RETURNING id", (new_cid,)).fetchone()[0]
    assert ingest(db, [case], [review(case)]) == {'cases': 1, 'clause_links': 1}
    row = db.execute("SELECT clause_id, record FROM analogous_litigation_evidence").fetchone()
    assert row[0] == new_clause
    assert (row[1]['clause_id'], row[1]['contract_id']) == (new_clause, new_cid)
    graph = enrich_graph(db, {'nodes': [], 'edges': [], 'meta': {}})
    assert graph['edges'][0]['source'] == f'c:{new_cid}'


def test_stale_id_with_two_identical_clauses_fails_closed(db):
    case = proposal(db)
    link = case['links'][0]
    db.execute("INSERT INTO clause_instance (contract_id,position,text,text_hash,clause_type) "
               "VALUES (%s,2,'Liability is capped at fees paid.','other','Cap On Liability')", (link['contract_id'],))
    link['clause_id'] = -1
    with pytest.raises(ValueError, match='clause identity/text mismatch'):
        ingest(db, [case], [review(case)])
    assert db.execute('SELECT count(*) FROM analogous_litigation_evidence').fetchone()[0] == 0


def test_amount_requires_finite_value_and_source(db):
    case = proposal(db)
    bad = copy.deepcopy(case)
    bad['amounts'][0]['value'] = 'NaN'
    with pytest.raises(ValueError, match='invalid amount'):
        ingest(db, [bad], [review(bad)])
    case['amounts'][0]['source_url'] = 'https://unsupported.example'
    with pytest.raises(ValueError, match='source and currency'):
        ingest(db, [case], [review(case)])


def test_withheld_analogy_preserves_evidence_but_removes_published_edge(db):
    case = proposal(db)
    ingest(db, [case], [review(case)])
    checked = {**review(case), 'disposition': 'withhold', 'source_observation': 'Material wording difference invalidates comparison'}
    ingest(db, [case], [checked])
    assert db.execute('SELECT count(*) FROM analogous_litigation_evidence').fetchone()[0] == 1
    graph = enrich_graph(db, {'nodes': [], 'edges': [], 'meta': {}})
    assert graph['meta']['analogous_clause_links'] == 0
    assert graph['edges'] == []


def test_historical_award_cannot_be_labeled_paid(db):
    case = proposal(db)
    case['amounts'][0].update(kind='awarded', status='reported_paid')
    with pytest.raises(ValueError, match='award is not payment'):
        ingest(db, [case], [review(case)])


def test_revised_clause_selection_withholds_removed_edge_and_retains_history(db):
    case = proposal(db)
    cid = case['links'][0]['contract_id']
    clause = db.execute("INSERT INTO clause_instance (contract_id,position,text,text_hash,clause_type) "
                        "VALUES (%s,2,'Liability is capped at fees paid.','other','Cap On Liability') RETURNING id", (cid,)).fetchone()[0]
    case['links'].append({**case['links'][0], 'clause_id': clause})
    ingest(db, [case], [review(case)])
    case['links'] = case['links'][1:]
    ingest(db, [case], [review(case)])
    assert db.execute('SELECT count(*) FROM analogous_litigation_evidence').fetchone()[0] == 2
    graph = enrich_graph(db, {'nodes': [], 'edges': [], 'meta': {}})
    assert graph['meta']['analogous_clause_links'] == 1
    assert graph['edges'][0]['clause_id'] == clause
