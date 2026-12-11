"""Learn from the live redesign val run: per-pair diff vs baseline with the mechanism that decided it."""
import json, sys, collections
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, read_jsonl
B = {r['id']: r for r in read_jsonl(Path('/tmp/q-baseline/.cache/contract-eval/runs/20261211T014834-1a490a92/predictions.jsonl'))}
N = {r['id']: r for r in read_jsonl(Path(sys.argv[1]))}
gold = {g['id']: g for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in B}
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
out = collections.defaultdict(list); tally = collections.Counter(); errors = []
for cid, n in N.items():
    if n['status'] != 'completed': errors.append(cid); continue
    truth = {(l['rule_id'], l['clause_id']) for l in gold[cid]['labels'] if l['status'] == 'present'}
    bf = {(f['rule_id'], f['clause_id']): f for f in B[cid]['findings']}
    nf = {(f['rule_id'], f['clause_id']): f for f in n['findings']}
    bp = {k for k, f in bf.items() if f['status'] == 'present'}; np_ = {k for k, f in nf.items() if f['status'] == 'present'}
    for k in (bp & truth) - np_: out['lost_tp'].append((cid, *k, mech(nf.get(k)))); tally['lost_tp:' + mech(nf.get(k))] += 1
    for k in (np_ & truth) - bp: out['gained_tp'].append((cid, *k, mech(bf.get(k)))); tally['gained_tp:' + mech(bf.get(k))] += 1
    for k in (np_ - truth) - bp: out['new_fp'].append((cid, *k)); tally['new_fp'] += 1
    for k in (bp - truth) - np_: out['gone_fp'].append((cid, *k, mech(nf.get(k)))); tally['gone_fp:' + mech(nf.get(k))] += 1
    for k in truth - np_: tally['fn_now:' + mech(nf.get(k))] += 1
    for k in np_ - truth: tally['fp_now:' + ('sibling_rule_same_clause' if any(t[1] == k[1] for t in truth) else 'other')] += 1
res = {'errors': errors, 'tally': dict(sorted(tally.items())), **{k: v for k, v in out.items()}}
json.dump(res, open(sys.argv[2], 'w'), indent=1)
print(json.dumps({'errors': errors, 'tally': res['tally']}, indent=0))
