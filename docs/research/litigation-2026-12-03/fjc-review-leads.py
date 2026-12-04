"""Rank raw caption hits for human/source review; never publishes a contract link."""
import json
import re
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent
inventory = {r['id']: r for r in json.loads((root / 'inventory.json').read_text(encoding='utf-8'))}
raw = json.loads((root / 'fjc-party-hits.json').read_text(encoding='utf-8'))
suffixes = set('inc incorporated corp corporation co company limited ltd llc llp lp n a plc gmbh ag s p z o f s a r l'.split())
roles = set('party parties licensor licensee client customer supplier manufacturer distributor provider borrower lender bank agent agency seller purchaser buyer endorser franchisee franchisor trust trustee advisors advisor fund guarantor guarantors transporter charterer sponsor talent programmer servicer reseller sender custodian principal repairer counterparty collectively individually hereinafter subsidiary the this and its on behalf insurance services service investor investors technologies technology financial finance medical mortgage of'.split())


def normalized(value):
    return ' ' + ' '.join(re.findall('[a-z0-9]+', value.lower())) + ' '


def names_for(cid, caption):
    text = normalized(caption)
    found = set()
    for name in inventory[cid]['parties']:
        if len(name) > 85 or any(s in name.lower() for s in ['hereinafter', 'collectively', 'referred', ' and/or ', 'specified', 'together with']):
            continue
        words = [w for w in re.findall('[a-z0-9]+', name.lower()) if w not in suffixes]
        while words and words[0] == 'the':
            words.pop(0)
        if not words or set(words).issubset(roles):
            continue
        aliases = [' '.join(words)]
        if len(words) > 2 and not set(words[:2]).issubset(roles):
            aliases.append(' '.join(words[:2]))
        if any(len(alias) >= 5 and ' ' + alias + ' ' in text for alias in aliases):
            found.add(' '.join(words))
    return found


leads = []
seen = set()
for row in raw['records']:
    if not row['both_sides_name_hit']:
        continue
    cid = row['contract_id']
    plaintiff, defendant = names_for(cid, row['plaintiff']), names_for(cid, row['defendant'])
    # Same generic/company alias on both sides is not two different identified counterparties.
    if not (plaintiff - defendant and defendant - plaintiff):
        continue
    years = [int(y) for date in inventory[cid]['agreement_dates'] for y in re.findall(r'\b(?:19|20)\d{2}\b', date)]
    if years and row['date_filed'] and int(row['date_filed'][:4]) < min(years) - 1:
        continue
    key = (cid, row['district_id'], row['office'], row['docket_number'])
    if key in seen:
        continue
    seen.add(key)
    leads.append({**row, 'matched_plaintiff_names': sorted(plaintiff), 'matched_defendant_names': sorted(defendant),
                  'contract_title': inventory[cid]['title'], 'agreement_dates': inventory[cid]['agreement_dates'],
                  'warning': 'Caption/date lead only. Retrieve pleadings to establish the actual agreement/version; raw monetary fields are not verified recovery.'})
for low, high, name in [(5, 184, '01-06'), (185, 364, '07-12'), (365, 514, '13-17')]:
    subset = [r for r in leads if low <= r['contract_id'] <= high]
    (root / f'fjc-review-leads-{name}.json').write_text(json.dumps(subset, indent=2), encoding='utf-8')
summary = {'source_rows_scanned': raw['rows_scanned'], 'contracts_screened': len(inventory),
           'date_limit': 'Retained mirror filing dates 1964-07-28 through 2021-06-30; this is not current all-court coverage.',
           'one_or_both_side_hits': dict(Counter(r['contract_id'] for r in raw['records'])),
           'priority_leads': leads, 'priority_count': len(leads),
           'limitation': 'All names and 510 contracts screened, but aliases, truncated captions, missing additional parties, state/private cases and source date bounds prevent proof of absence.'}
(root / 'fjc-party-crosswalk-summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print('Priority distinct-counterparty leads:', len(leads))
for r in leads:
    print(r['contract_id'], r['plaintiff'], '|', r['defendant'], r['district_id'], r['office'], r['docket_number'], r['date_filed'])
