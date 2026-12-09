"""Audit retained second-pass receipts; this checks coverage, not truth or absence of litigation."""
import csv
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

root = Path(__file__).resolve().parent
inventory = json.loads((root / 'inventory.json').read_text(encoding='utf-8'))
baseline = json.loads((root / 'first-pass-canonical-results.json').read_text(encoding='utf-8'))
old_queries = {r['contract_id']: set(r['queries']) for r in baseline['records']}
records = {}
duplicates = []
for path in sorted(root.glob('deep-results-*.json')):
    if not re.fullmatch(r'deep-results-\d{2}\.json', path.name):
        continue
    for row in json.loads(path.read_text(encoding='utf-8-sig')):
        cid = row['contract_id']
        if cid in records:
            duplicates.append(cid)
        records[cid] = row
audit = []
for item in inventory:
    cid = item['id']
    r = records.get(cid)
    issues = []
    if not r:
        issues.append('expanded record not yet saved')
    else:
        queries = set(r.get('appended_queries', []))
        steps = r.get('search_steps', [])
        if len(queries - old_queries[cid]) < 3:
            issues.append('fewer than three distinct additional searches')
        if not queries.issubset({s.get('query') for s in steps}):
            issues.append('query receipt missing')
        if len({s.get('search_scope', s.get('channel')) for s in steps}) < 3:
            issues.append('fewer than three search channels')
        if len(queries) < 4 and not any(s.get('result_urls') for s in steps):
            issues.append('all searches empty; relaxed query required')
        for step in steps:
            if not step.get('observation'):
                issues.append('search observation missing')
            for url in step.get('result_urls', []):
                parsed = urlsplit(url)
                if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
                    issues.append('invalid result URL')
        if not r.get('remaining_gap') or not r.get('next_action'):
            issues.append('explicit remaining gap or next action missing')
        for source in r.get('sources_examined', []):
            if not source.get('observation') or not source.get('source_kind') or not source.get('locator'):
                issues.append('examined source missing observation, kind or locator')
            parsed = urlsplit(source.get('url') or '')
            if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
                issues.append('examined source needs public source URL; retain local receipt separately')
        if r.get('assessment') not in {'exact_match', 'candidate', 'no_public_match_after_expanded_search', 'access_blocked', 'template_unidentifiable'}:
            issues.append('unsupported assessment')
    audit.append({'contract_id': cid, 'receipt_gate': 'pass' if not issues else 'pending',
                  'issues': '; '.join(sorted(set(issues))), 'assessment': r.get('assessment') if r else None,
                  'query_count': len(r.get('appended_queries', [])) if r else 0,
                  'sources_examined': len(r.get('sources_examined', [])) if r else 0})
summary = {'contracts_expected': len(inventory), 'expanded_records': len(records),
           'duplicates': duplicates, 'unexpected_ids': sorted(set(records) - set(old_queries)),
           'receipt_gates': dict(Counter(r['receipt_gate'] for r in audit)),
           'assessment_counts': dict(Counter(r['assessment'] for r in audit if r['assessment'])),
           'expanded_queries': sum(r['query_count'] for r in audit),
           'unattributed_batch_steps': sum(s.get('result_scope') == 'batch_response_unattributed'
                                          for r in records.values() for s in r.get('search_steps', [])),
           'proved_no_litigation': 0,
           'limitation': 'Receipt gates check retained search coverage only. No public no-hit proves absence. Domain judgments require source review.',
           'records': audit}
(root / 'expanded-query-audit.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
with (root / 'expanded-query-audit.csv').open('w', encoding='utf-8-sig', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(audit[0]))
    writer.writeheader()
    writer.writerows(audit)
print(json.dumps({k: v for k, v in summary.items() if k != 'records'}, indent=2))
