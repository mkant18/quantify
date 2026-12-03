"""Search retained FJC party captions. Hits are leads, never agreement identity or paid outcomes."""
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

root = Path(__file__).resolve().parent
source = root.parents[1] / 'raw/fjc_idb/contract_cases.parquet'
inventory = json.loads((root / 'inventory.json').read_text(encoding='utf-8'))
suffixes = set('inc incorporated corp corporation co company limited ltd llc llp lp n a plc gmbh ag s p z o f s a r l'.split())
generic = set('party parties licensor licensee client customer supplier manufacturer distributor provider company borrower lender bank agent agency seller purchaser buyer endorser franchisee franchisor trust trustee advisors advisor fund guarantor guarantors transporter charterer sponsor talent programmer servicer reseller sender custodian principal principles repairer counterparty collectively individually hereinafter subsidiaries subsidiary north south east west international american america national general new united universal first global the this and its on behalf insurance affiliate holding holdings services service investor investors technologies technology financial finance medical mortgage'.split())
aliases = defaultdict(set)
for item in inventory:
    for name in item['parties']:
        if len(name) > 85 or any(s in name.lower() for s in ['hereinafter', 'collectively', 'referred', ' and/or ', 'specified', 'together with']):
            continue
        words = [w for w in re.findall('[a-z0-9]+', name.lower()) if w not in suffixes]
        while words and words[0] == 'the':
            words.pop(0)
        if not words or set(words).issubset(generic):
            continue
        candidates = [' '.join(words), ' '.join(words[:2])]
        for alias in candidates:
            if len(alias) >= 5:
                aliases[alias].add(item['id'])
by_first = defaultdict(list)
for alias, ids in aliases.items():
    by_first[alias.split()[0]].append((' ' + alias + ' ', ids))
word_pattern = re.compile('[a-z0-9]+')


def matches(caption):
    words = word_pattern.findall(caption.lower())
    normalized = ' ' + ' '.join(words) + ' '
    found = set()
    for word in set(words).intersection(by_first):
        for phrase, ids in by_first[word]:
            if phrase in normalized:
                found.update(ids)
    return found


columns = ['id', 'plaintiff', 'defendant', 'district_id', 'office', 'docket_number', 'date_filed',
           'date_terminated', 'disposition', 'amount_received', 'monetary_demand', 'version', 'year_of_tape']
hits = []
scanned = raw_hits = 0
for batch in pq.ParquetFile(source).iter_batches(batch_size=65536, columns=columns):
    for row in batch.to_pylist():
        scanned += 1
        plaintiff, defendant = matches(row['plaintiff']), matches(row['defendant'])
        if plaintiff or defendant:
            raw_hits += 1
        for cid in plaintiff | defendant:
            hits.append({'contract_id': cid, 'both_sides_name_hit': cid in plaintiff & defendant, **row})
    print(f'Scanned {scanned}; candidate contract-row pairs {len(hits)}', flush=True)
result = {'rows_scanned': scanned, 'contracts_screened': len(inventory), 'aliases': len(aliases),
          'source_path': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'raw_rows_matching_any_party': raw_hits, 'contract_row_hits': len(hits),
          'method': 'Normalized supplied entity names and two-word prefixes, excluding generic role names. No derived first-word entity matches. Caption hits only; agreement/version and amount basis require independent review. Party captions may be truncated or omit additional parties.',
          'records': hits}
(root / 'fjc-party-hits.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
for low, high, name in [(5, 184, '01-06'), (185, 364, '07-12'), (365, 514, '13-17')]:
    subset = [r for r in hits if low <= r['contract_id'] <= high]
    (root / f'fjc-party-hits-{name}.json').write_text(json.dumps(subset, indent=2), encoding='utf-8')
both = [r for r in hits if r['both_sides_name_hit']]
print(json.dumps({'rows_scanned': scanned, 'party_row_hits': raw_hits, 'contract_row_hits': len(hits), 'two_sided_hits': len(both)}))
for row in both[:25]:
    print(json.dumps(row))
