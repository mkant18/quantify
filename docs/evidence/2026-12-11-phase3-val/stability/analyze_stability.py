"""Pre-registered analysis of the stability run. usage: analyze_stability.py IDS_JSON OUTDIR OUT_JSON"""
import json, sys, random, itertools, collections
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows
ids_doc, outdir = json.load(open(sys.argv[1])), Path(sys.argv[2])
D, R = ids_doc['D'], ids_doc['R']
W = {'D': len(D) / 300, 'R': 1 - len(D) / 300}
gold = {g['id']: {(l['rule_id'], l['clause_id']) for l in g['labels'] if l['status'] == 'present'}
        for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in set(D + R)}
def load(label):
    runs = [{json.loads(l)['id']: json.loads(l) for l in open(p)} for p in sorted(outdir.glob(f'{label}-pass*.jsonl'))]
    return [r for r in runs if set(r) == set(D + R) and all(x['status'] == 'completed' for x in r.values())]  # complete passes only
pres = lambda r: frozenset((f['rule_id'], f['clause_id']) for f in r['findings'] if f['status'] == 'present')
def strat(f):  # stratified population estimate of a per-case quantity
    return sum(W[s] * sum(f(i) for i in ids) / len(ids) for s, ids in (('D', D), ('R', R)))
def arm(passes):
    pairs = list(itertools.combinations(range(len(passes)), 2))
    return {'passes': len(passes),
            'pairwise_disagreement': round(strat(lambda i: sum(pres(passes[a][i]) != pres(passes[b][i]) for a, b in pairs) / len(pairs)), 4),
            'any_flip': round(strat(lambda i: len({pres(p[i]) for p in passes}) > 1), 4),
            'any_flip_D': sum(len({pres(p[i]) for p in passes}) > 1 for i in D), 'any_flip_R': sum(len({pres(p[i]) for p in passes}) > 1 for i in R),
            'exact_mean': round(strat(lambda i: sum(pres(p[i]) == gold[i] for p in passes) / len(passes)), 4)}
red, base = load('redesign'), load('baseline')
res = {'redesign': arm(red), 'baseline': arm(base) if base else None}
if base:
    ex = lambda passes, i: sum(pres(p[i]) == gold[i] for p in passes) / len(passes)
    d = {i: ex(red, i) - ex(base, i) for i in D + R}
    point = strat(lambda i: d[i])
    rng = random.Random(0); boots = []
    for _ in range(10000):
        sD, sR = [d[rng.choice(D)] for _ in D], [d[rng.choice(R)] for _ in R]
        boots.append(W['D'] * sum(sD) / len(sD) + W['R'] * sum(sR) / len(sR))
    boots.sort(); lo, hi = boots[249], boots[9749]
    res['exact_diff_redesign_minus_baseline'] = {'point': round(point, 4), 'ci95': [round(lo, 4), round(hi, 4)]}
    res['verdict'] = ('NOISE: parity at lower cost' if lo <= 0 <= hi and abs(point) <= 0.015 else
                      'SYSTEMATIC LOSS' if hi < 0 else 'SYSTEMATIC GAIN' if lo > 0 else 'INCONCLUSIVE')
flips = collections.Counter(); seen = collections.Counter()
for i in D + R:
    per = [{(s['stage'], k): (json.dumps(a.get('decision'), sort_keys=True) if isinstance(a, dict) else None)
            for s in p[i].get('raw', []) for k, a in (s.get('answers') or {}).items()} for p in red]
    for key in set.intersection(*(set(x) for x in per)):
        seen[key[0]] += 1; flips[key[0]] += len({x[key] for x in per}) > 1
res['redesign_stage_decision_flip_rate'] = {s: round(flips[s] / seen[s], 4) for s in seen}
json.dump(res, open(sys.argv[3], 'w'), indent=1); print(json.dumps(res, indent=1))
