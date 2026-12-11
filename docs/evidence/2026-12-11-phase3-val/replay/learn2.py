import json, sys, random, collections
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, read_jsonl
MECH = [('not assessed','router_family'),('No deal brief','router_brief'),('Rule not applicable','gate_not_applicable'),
 ('applicability or context is unresolved','gate_unresolved'),('Defect not established','defect_noul'),('reason is not established','reason'),
 ('lacked grounded','grounding'),('offsets failed','offset_verify'),('family is clearly stronger','select_prune'),('names the defect','select_pick'),
 ('Same defect is located','dedupe'),('Governing law','jurisdiction'),('outside this legal','jurisdiction')]
def mech(f):
    if f is None: return 'missing'
    if f['status'] == 'present': return 'present'
    for s, m in MECH:
        if s in f['reason']: return m
    return 'other:' + f['reason'][:40]
B = {r['id']: r for r in read_jsonl(Path('/tmp/q-baseline/.cache/contract-eval/runs/20261211T014834-1a490a92/predictions.jsonl'))}
N = {r['id']: r for r in read_jsonl(Path(sys.argv[1]))}
C = {r['id']: r for r in read_jsonl(Path('.cache/contract-eval-groundfix/runs/20261211T023948-d029a5a1/predictions.jsonl'))}
gold = {g['id']: g for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in B}
def pres(r): return {(f['rule_id'], f['clause_id']) for f in r['findings'] if f['status'] == 'present'}
def exact(r, cid): return pres(r) == {(l['rule_id'], l['clause_id']) for l in gold[cid]['labels'] if l['status'] == 'present'}
ids = sorted(B)
eb = [exact(B[i], i) for i in ids]; en = [exact(N[i], i) for i in ids]; ec = [exact(C[i], i) for i in ids]
d = [a - b for a, b in zip(en, eb)]
random.seed(0); bs = sorted(sum(random.choice(d) for _ in d) / len(d) for _ in range(10000))
fl = lambda x, y: sum(pres(x[i]) != pres(y[i]) for i in ids)
res = {'exact': {'base': sum(eb) / 300, 'new': sum(en) / 300, 'groundfix': sum(ec) / 300},
       'cases_gained': sum(1 for x in d if x > 0), 'cases_lost': sum(1 for x in d if x < 0),
       'diff_ci95': [bs[250], bs[9750]],
       'present_set_differs_cases': {'new_vs_base': fl(N, B), 'groundfix_vs_base': fl(C, B), 'new_vs_groundfix': fl(N, C)}}
nf = collections.Counter(); rules = collections.Counter(); samples = collections.Counter()
for i in ids:
    truth = {(l['rule_id'], l['clause_id']) for l in gold[i]['labels'] if l['status'] == 'present'}
    bf = {(f['rule_id'], f['clause_id']): f for f in B[i]['findings']}
    for k in (pres(N[i]) - truth) - pres(B[i]):
        nf[mech(bf.get(k))] += 1; rules[k[0]] += 1
for r in N.values():
    for s in r.get('raw', []):
        for a in (s.get('answers') or {}).values():
            if isinstance(a, dict) and 'samples_used' in a: samples[(s['stage'], a['samples_used'])] += 1
res['new_fp_blocked_in_baseline_by'] = dict(nf); res['new_fp_rules'] = dict(rules.most_common(8))
res['samples_used_by_stage'] = {f'{a}:{b}': v for (a, b), v in sorted(samples.items())}
print(json.dumps(res, indent=0))
