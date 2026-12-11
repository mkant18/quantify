
import json, sys, collections, statistics as S
exec(open(sys.argv[1]).read().split("def mech")[0])  # reuse loaders + trace from forensic.py
agree = collections.Counter(); byrule = collections.defaultdict(collections.Counter)
locB, locC, gateflip_samples = [], [], collections.Counter()
calls = collections.Counter(); qs = collections.Counter()
import math
for b, c in zip(B, C):
    case = cases[b['id']]
    bt, ct = trace(b, case, False), trace(c, case, True)
    for k, t in ct.items():
        if k in bt:
            same = bt[k]['gate'] == t['gate']; agree[same] += 1
            if not same: byrule[k[0]][bt[k]['gate'] + '->' + t['gate']] += 1
        if 'loc' in t: locC.append(t['loc'][0][1])
    for k, t in bt.items():
        if 'loc' in t: locB.append(t['loc'][0][1])
    # within-run sample disagreement (intrinsic noise proxy) on gate samples
    for row, tr in ((b, bt), (c, ct)):
        for k, t in tr.items():
            gateflip_samples[(row is c, len(set(t['gate_samples'])) > 1)] += 1
    for name, row in (('B', b), ('C', c)):
        for s in row['raw']:
            runs = s.get('samples') or ([s['answers']] if s.get('answers') else [])
            for r in runs:
                n = len(r); qs[(name, s['stage'])] += n; calls[(name, s['stage'])] += math.ceil(n / 64)
def q(xs): xs = sorted(xs); return [round(xs[int(len(xs)*p)], 3) for p in (.1, .25, .5, .75, .9)] + [len(xs), round(sum(x >= .5 for x in xs)/len(xs), 3)]
print(json.dumps({'gate_agree': {str(k): v for k, v in agree.items()},
  'gate_shift_by_rule': {r: dict(c) for r, c in sorted(byrule.items(), key=lambda x: -sum(x[1].values()))[:12]},
  'within_run_gate_sample_disagreement': {f"{'C' if k[0] else 'B'} split={k[1]}": v for k, v in gateflip_samples.items()},
  'loc_top_p_quantiles_B': q(locB), 'loc_top_p_quantiles_C': q(locC),
  'calls': {f'{k[0]}:{k[1]}': v for k, v in sorted(calls.items())}, 'questions': {f'{k[0]}:{k[1]}': v for k, v in sorted(qs.items())}}, indent=1))
