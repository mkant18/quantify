
import json, sys, collections
from pathlib import Path
from pipeline.eval.common import ROOT, load_rows, read_jsonl, clauses
from pipeline.defects import DefectDetector, selected, probability, GATE_LABELS
B = read_jsonl(Path('/tmp/q-baseline/.cache/contract-eval/runs/20261211T014834-1a490a92/predictions.jsonl'))
C = read_jsonl(Path('.cache/contract-eval-groundfix/runs/20261211T023948-d029a5a1/predictions.jsonl'))
ids = [r['id'] for r in B]; assert ids == [r['id'] for r in C]
cases = {c['id']: c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in set(ids)}
gold = {g['id']: g for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in set(ids)}
class Dummy: name='x'
det = DefectDetector(Dummy())
def keymap(row, case, routed):
    parts = clauses(case['text'])
    if routed:
        doc = {k: case.get(k) for k in ('text','brief','jurisdiction','facts')}
        doc['facts'] = doc['facts'] or {}
        _, pairs = det.route_rules(doc, parts)
        pairs = [(r['id'], p['id']) for r, p in pairs]
    else:
        pairs = [(r['id'], p['id']) for r in det.rules for p in parts
                 if not (r['basis']=='legal' and case['jurisdiction'] not in r.get('jurisdictions', []))]
    return {f'q{i}': k for i, k in enumerate(pairs)}
def stages(row):
    return {s['stage']: s for s in row['raw']}
def trace(row, case, routed):
    km = keymap(row, case, routed); inv = {v: k for k, v in km.items()}
    st = stages(row); out = {}
    app = st.get('applicability', {})
    assert set(app.get('answers', {})) == set(km), (row['id'], len(app.get('answers', {})), len(km))
    for pair, q in inv.items():
        t = {}
        t['gate'] = app['answers'][q]['choice']; t['gate_p'] = round(app['answers'][q]['probabilities'][t['gate']], 3)
        t['gate_samples'] = [s[q]['choice'] for s in app['samples']]
        d = st.get('defects', {}).get('answers', {}).get(q)
        if d: t['noul'] = round(d['noul'], 3); t['nouls'] = [round(x, 3) for x in d.get('raw_nouls', [d['noul']])]
        ev = st.get('evidence_and_reason', {})
        if q in ev.get('answers', {}):
            samp = ev.get('samples') or [ev['answers']]
            t['loc'] = [(s[q]['choice'], round(s[q]['probabilities'][s[q]['choice']], 3)) for s in samp if q in s]
            t['reason'] = [(s[q+'_reason']['choice'], round(s[q+'_reason']['probabilities'][s[q+'_reason']['choice']], 3)) for s in samp if q+'_reason' in s]
        out[pair] = t
    return out
MECH = [('not assessed','router_family'),('No deal brief','router_brief'),('Rule not applicable','gate_not_applicable'),
 ('applicability or context is unresolved','gate_unresolved'),('Defect not established','defect_noul'),('reason is not established','reason'),
 ('lacked grounded','grounding'),('offsets failed','offset_verify'),('family is clearly stronger','select_prune'),('names the defect','select_pick'),
 ('Same defect is located','dedupe'),('Governing law','jurisdiction'),('outside this legal','jurisdiction')]
def mech(f):
    if f is None: return 'missing'
    if f['status']=='present': return 'present'
    for s, m in MECH:
        if s in f['reason']: return m
    return 'other:'+f['reason'][:40]
rows = []
for b, c in zip(B, C):
    cid = b['id']; case = cases[cid]; g = gold[cid]
    bf = {(f['rule_id'], f['clause_id']): f for f in b['findings']}
    cf = {(f['rule_id'], f['clause_id']): f for f in c['findings']}
    bt = trace(b, case, False); ct = trace(c, case, True)
    truth = {(l['rule_id'], l['clause_id']) for l in g['labels'] if l['status']=='present'}
    keys = truth | {k for k, f in bf.items() if f['status']=='present'} | {k for k, f in cf.items() if f['status']=='present'}
    for k in sorted(keys):
        rows.append(dict(id=cid, family=case['family'], kind=case['kind'], rule=k[0], clause=k[1], gold=k in truth,
            b=mech(bf.get(k)), c=mech(cf.get(k)), bt=bt.get(k), ct=ct.get(k)))
json.dump(rows, open(sys.argv[1], 'w'))
print(len(rows))
