
import json, sys, collections, math
sys.path.insert(0, '.')
from pipeline.defects import gate_decision, vote, mean_answer, GATE_LABELS
idx = json.load(open(sys.argv[1])); G = set(GATE_LABELS)
def mean_dec(v):
    m = mean_answer(v); c = max(sorted(m['probabilities']), key=lambda l: m['probabilities'][l]); p = m['probabilities'][c]
    return 'assessable' if c == 'assessable' and p >= .5 else 'absent' if c == 'not_applicable' and p >= .5 else 'insufficient_context'
out = collections.Counter(); ex = []
for k, v in idx.items():
    if len(v) == 3 and 'probabilities' in v[0] and set(v[0]['probabilities']) == G:
        a, b = mean_dec(v), vote(v, gate_decision, 'insufficient_context').decision
        out[(a, b)] += 1
        if a != b and len(ex) < 3: ex.append([[s['choice'], s['probabilities']] for s in v])
print(json.dumps({'mean->majority': {f'{a}->{b}': n for (a, b), n in out.items() if a != b}, 'same': sum(n for (a, b), n in out.items() if a == b), 'ex': ex}))
