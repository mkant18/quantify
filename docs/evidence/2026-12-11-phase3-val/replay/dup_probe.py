
"""Are duplicate keys inside one request sampled independently? 3 live calls, budget-capped at $0.05."""
import json, sys
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, read_jsonl, digest, model_input, clauses
from pipeline.eval.budget import make_client
import pipeline.defects as D
idx = json.load(open(sys.argv[1])); out_path = sys.argv[2]
ids = [r['id'] for r in read_jsonl(Path('.cache/contract-eval-groundfix/runs/20261211T023948-d029a5a1/predictions.jsonl'))]
cases = sorted((c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in set(ids)), key=lambda c: len(c['text']))
class Capture:
    name = 'jev:jev-1.14.0'
    def ask(self, state, qs): self.state, self.qs = state, qs; raise RuntimeError('captured')
for case in cases:
    cap = Capture(); det = D.DefectDetector(cap)
    det.analyze(D.DefectInput.model_validate(model_input(case)))
    noisy = [k for k, q in cap.qs.items()
             if len({json.dumps(a['probabilities'], sort_keys=True) for a in idx.get(digest(cap.state) + '|' + digest(q), [])}) > 1]
    if len(noisy) >= 4: break
pick = noisy[:4]
client = make_client(0.05, Path('.cache/contract-eval-redesign-probe/budget.sqlite'), 3, 'jev')
dup = client.ask(cap.state, {f'{k}#{i}': cap.qs[k] for k in pick for i in range(3)})
solo = [client.ask(cap.state, {k: cap.qs[k] for k in pick}) for _ in range(2)]
res = {'case': case['id'], 'questions': pick,
       'within_call': {k: [dup[f'{k}#{i}']['probabilities'] for i in range(3)] for k in pick},
       'across_calls': {k: [s[k]['probabilities'] for s in solo] for k in pick},
       'cached_baseline': {k: [a['probabilities'] for a in idx[digest(cap.state) + '|' + digest(cap.qs[k])]] for k in pick},
       'budget': client.t.summary()}
json.dump(res, open(out_path, 'w'), indent=1)
spread = lambda ps: round(max(abs(a[l] - b[l]) for a in ps for b in ps for l in a), 3)
print(json.dumps({'case': res['case'], 'within_call_max_spread': {k: spread(v) for k, v in res['within_call'].items()},
  'across_calls_max_spread': {k: spread(v) for k, v in res['across_calls'].items()},
  'usd': res['budget']['estimated_usd'], 'calls': res['budget']['calls']}))
