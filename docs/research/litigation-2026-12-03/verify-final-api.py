"""Read-only checks of the final live graph and retained source evidence."""
import json
from collections import Counter
from pathlib import Path

import httpx

from pipeline.db import connect

root = Path(__file__).resolve().parent
out = Path('docs/evidence/2026-12-03-litigation-research')
audit = json.loads((root / 'expanded-query-audit.json').read_text(encoding='utf-8'))
assert audit['expanded_records'] == 510
assert audit['receipt_gates'] == {'pass': 510}
assert not audit['duplicates'] and not audit['unexpected_ids']
graph = httpx.get('http://127.0.0.1:8012/graph', timeout=90).raise_for_status().json()
nodes = {n['id']: n for n in graph['nodes']}
assert len(nodes) == len(graph['nodes'])
assert all(e['source'] in nodes and e['target'] in nodes for e in graph['edges'])
inventory = json.loads((root / 'inventory.json').read_text(encoding='utf-8'))
contracts = [nodes[f"c:{r['id']}"] for r in inventory]
assert len(contracts) == 510
assert all(c['research']['deep_pass'] and c['research']['federal_search'] for c in contracts)
meta = graph['meta']
assert meta['expanded_search_contracts'] == meta['federal_contracts_checked'] == 510
assert sum(meta['litigation_research'].values()) == 510
edges = [e for e in graph['edges'] if e['kind'] == 'litigation']
assert len(edges) == meta['actual_contract_links'] == 14
assert len({e['source'] for e in edges}) == 12
assert not any(e['source'] in {'c:367', 'c:64', 'c:243', 'c:309'} for e in edges)
assert nodes['c:367']['research']['status'] == 'candidate_match'
assert nodes['c:309']['research']['status'] == 'candidate_match'
cases = [c for e in edges for c in nodes[e['target']]['litigation']
         if c['contract_id'] == int(e['source'][2:])]
assert Counter(c['relationship'] for c in cases) == Counter(meta['relationship_counts'])
paid = {}
for c in cases:
    assert c['contract_match_evidence'] and c['sources']
    urls = {s['url'] for s in c['sources']}
    assert all(q['source_url'] in urls and q['locator'] for q in c['judicial_language'])
    for a in c['amounts']:
        assert a['source_url'] in urls and a['currency'] and a['description']
        if a['kind'] == 'paid':
            paid.setdefault(str(c['contract_id']), []).append(a['value'])
assert paid['182'] == ['32900000']
assert paid['81'] == ['8000000'] and paid['360'] == ['3000000']
assert paid['383'] == ['1750000'] and paid['266'] == ['400000']
assert '367' not in paid
phasebio = [c for c in cases if c['contract_id'] == 182]
assert len(phasebio) == 2
assert sum(len(c['amounts']) for c in phasebio) == 2
assert any(a['kind'] == 'settlement_component' and a['value'] == '120000000'
           for c in phasebio for a in c['amounts'])
assert not any(a['is_final'] for c in phasebio for a in c['amounts'])
assert not any(c['judicial_language'] for c in phasebio)
texas = next(c for c in cases if c['contract_id'] == 383 and 'Texas action' in c['case_name'])
assert texas['docket'] is None and texas['reported_docket'] and not texas['amounts']
azul = next(c for c in cases if c['contract_id'] == 91)
assert azul['judicial_language'] and 'signed' in azul['docket_verification']
with connect() as conn:
    official = conn.execute('SELECT count(*),sum(length(decision_text)) FROM dispute WHERE id IN '
                           '(SELECT dispute_id FROM contract_litigation_evidence) '
                           'AND decision_text IS NOT NULL').fetchone()
    withheld = conn.execute("SELECT count(*) FROM contract_litigation_evidence "
                            "WHERE verification->>'disposition'='withhold'").fetchone()[0]
assert official[0] == 3 and official[1] > 100000 and withheld == 1
result = {'ok': True, 'contracts_searched': 510, 'expanded_receipt_gates_passed': 510,
          'federal_caption_checks': 510, 'source_checked_connections': len(edges),
          'linked_contracts': 12, 'relationship_counts': meta['relationship_counts'],
          'statuses': meta['litigation_research'], 'paid_events_usd_by_contract': paid,
          'official_texts': official[0], 'official_text_characters': official[1],
          'withheld_edges': withheld, 'nodes': len(nodes), 'edges': len(graph['edges']),
          'absence_of_litigation_proven': 0,
          'limits': 'Software/evidence consistency checks, not independent legal findings or proof of absence.'}
out.joinpath('deep-graph-final.json').write_text(json.dumps(graph, indent=2), encoding='utf-8')
out.joinpath('deep-api-verification.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result, indent=2))
