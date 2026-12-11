import json, sys, hashlib
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, read_jsonl
B = {r['id']: r for r in read_jsonl(Path('/tmp/q-baseline/.cache/contract-eval/runs/20261211T014834-1a490a92/predictions.jsonl'))}
N = {r['id']: r for r in read_jsonl(Path(sys.argv[1]))}
gold = {g['id']: g for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in B}
inputs = {c['id']: c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in B}
pres = lambda r: {(f['rule_id'], f['clause_id']) for f in r['findings'] if f['status'] == 'present'}
D = sorted(i for i in B if pres(B[i]) != pres(N[i]))
rest = sorted((i for i in B if i not in D), key=lambda i: hashlib.sha256(i.encode()).hexdigest())
R = rest[:50 - len(D)]
def calls(r): return sum(1 + any(isinstance(a, dict) and a.get('samples_used', 1) > 1 for a in (s.get('answers') or {}).values()) for s in r.get('raw', []))
L = {i: len(inputs[i]['text']) for i in B}
w = {i: L[i] * max(1, calls(N[i])) for i in B}
share = sum(w[i] for i in D + R) / sum(w.values())
print(json.dumps({'D': len(D), 'R': len(R), 'D_ids': D, 'R_ids': R, 'cost_share_of_val': round(share, 3),
  'est_redesign_3pass': round(3 * 0.2525 * share, 3), 'est_baseline_2pass': round(2 * 0.529 * share, 3),
  'est_baseline_2pass_D_only': round(2 * 0.529 * sum(w[i] for i in D) / sum(w.values()), 3)}))
json.dump({'D': D, 'R': R}, open(sys.argv[2], 'w'))
