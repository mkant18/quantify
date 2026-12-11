
import json, sys, collections
idx = json.load(open(sys.argv[1])); EPS = float(sys.argv[2])
G = {'assessable','insufficient_context','not_applicable'}
def dec(a):
    if 'noul' in a: return a['noul'] >= .5
    c = a['choice']; p = a['probabilities'][c]
    if set(a['probabilities']) == G:
        return 'assess' if c == 'assessable' and p >= .5 else 'absent' if c == 'not_applicable' and p >= .5 else 'insuff'
    return c if c not in ('ungrounded', 'none', 'unsubstantiated', 'several_distinct') and p >= .5 else None
def radius(a):
    if 'noul' in a: return abs(a['noul'] - .5)
    ps = sorted(a['probabilities'].values(), reverse=True)
    return min(abs(ps[0] - .5), (ps[0] - ps[1]) / 2)
def old_border(a):
    if 'noul' in a: return .35 <= a['noul'] <= .65
    ps = sorted(a['probabilities'].values(), reverse=True)
    return .35 <= ps[0] <= .65 or ps[0] - ps[1] < .15
def majority(ds, conservative):
    c = collections.Counter(ds); top, n = c.most_common(1)[0]
    return top if n * 2 > len(ds) else conservative
out = collections.Counter()
for k, v in idx.items():
    if len(v) != 3: continue
    kind = 'noul' if 'noul' in v[0] else ('gate' if set(v[0]['probabilities']) == G else 'choice')
    cons = 'insuff' if kind == 'gate' else (False if kind == 'noul' else None)
    full = majority([dec(s) for s in v], cons)
    for rot in range(3):
        s = v[rot:] + v[:rot]
        asked = 1
        if radius(s[0]) < EPS:
            asked = 2
            if dec(s[0]) != dec(s[1]): asked = 3
        got = majority([dec(x) for x in s[:asked]], cons)
        single = dec(s[0])
        out[(kind, 'n')] += 1; out[(kind, 'q_new')] += asked
        out[(kind, 'q_old')] += 3 if old_border(s[0]) else 1
        out[(kind, 'new_ne_full')] += got != full; out[(kind, 'single_ne_full')] += single != full
        out[(kind, 'old_mean_ne_full')] += 0
print(json.dumps({f'{a}:{b}': v for (a, b), v in sorted(out.items())}))
