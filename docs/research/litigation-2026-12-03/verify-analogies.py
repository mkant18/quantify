"""Read back the actual API and database against the independently reviewed package."""
import argparse
import hashlib
import json
from pathlib import Path

import httpx

from pipeline.db import connect
from pipeline.ingest.analogous_litigation import record_hash

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--api-url', default='http://127.0.0.1:8014')
ap.add_argument('--output', type=Path, required=True)
args = ap.parse_args()
root = Path(__file__).resolve().parent
cases = json.loads((root / 'analogous/curated-cases.json').read_text(encoding='utf-8'))
reviews = {r['case_key']: r for r in json.loads((root / 'analogous/verified-matches.json').read_text(encoding='utf-8'))}
published = {c['case_key']: c for c in cases if reviews[c['case_key']]['disposition'] == 'publish'}
expected = {(c['case_key'], l['contract_id'], l['clause_id']) for c in published.values() for l in c['links']}
graph = httpx.get(args.api_url + '/graph', timeout=90).raise_for_status().json()
nodes = {n['id']: n for n in graph['nodes']}
assert len(nodes) == len(graph['nodes'])
assert all(e['source'] in nodes and e['target'] in nodes for e in graph['edges'])
actual = {(a['case_key'], a['contract_id'], a['clause_id']) for n in nodes.values() for a in n.get('analogies', [])}
assert actual == expected
assert len([e for e in graph['edges'] if e['kind'] == 'analogy']) == len(expected) == 20
assert graph['meta']['analogous_cases'] == len(published) == 17
assert graph['meta']['actual_contract_links'] == 14
assert graph['meta']['expanded_search_contracts'] == graph['meta']['federal_contracts_checked'] == 510
assert sum(graph['meta']['litigation_research'].values()) == 510
assert not any(e['kind'] == 'litigation' and e['source'] in {'c:367', 'c:64', 'c:243', 'c:309'} for e in graph['edges'])
for c in published.values():
    assert record_hash(c) == reviews[c['case_key']]['record_sha256']
    for a in c.get('amounts', []):
        assert (a['kind'] == 'paid') == (a['status'] == 'reported_paid')
with connect() as conn:
    rows = conn.execute("SELECT DISTINCT e.record->>'case_key',d.decision_text FROM analogous_litigation_evidence e "
                        "JOIN dispute d ON d.id=e.dispute_id WHERE e.verification->>'disposition'='publish'").fetchall()
    assert len(rows) == len(published)
    for key, text in rows:
        assert text and hashlib.sha256(text.encode()).hexdigest() == reviews[key]['source_text_sha256']
    counts = {t: conn.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in ('outcome', 'attribution', 'estimate', 'dispute_contract')}
result = {'meta': graph['meta'], 'nodes': len(nodes), 'edges': len(graph['edges']), 'published_comparisons_match_review': len(expected),
          'judicial_text_hashes_match': len(rows), 'preserved_table_counts': counts,
          'scope': 'Software/evidence consistency; not proof of legal truth, complete precedent coverage, payment beyond source reports or absence.'}
args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
