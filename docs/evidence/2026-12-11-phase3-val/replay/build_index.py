
"""Replay a run's raw stage answers through the detector code at cwd, verify findings reproduce exactly,
and emit an answer index keyed by (digest(state), digest(question)) -> [answers in ask order]."""
import json, sys
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, read_jsonl, digest, model_input
from pipeline.defects import DefectDetector, DefectInput, GATE_LABELS
pred_path, out_path = sys.argv[1], sys.argv[2]
rows = read_jsonl(Path(pred_path)); ids = {r['id'] for r in rows}
cases = {c['id']: c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in ids}
class RawReplay:
    name = None
    def __init__(self, row): 
        self.st = {s['stage']: s for s in row['raw']}; self.n = {}; self.index = {}
    def ask(self, state, qs):
        out = {}
        for k, q in qs.items():
            if list(q.get('criteria') or []) == list(GATE_LABELS):
                i = self.n.get(('g', k), 0); self.n[('g', k)] = i + 1
                a = self.st['applicability']['samples'][i][k]
            elif q.get('type') == 'noul': a = self._s('defects', k)
            elif k.startswith('select_'): a = self._s('rule_selection', k)
            else: a = self._s('evidence_and_reason', k)
            out[k] = a
            self.index.setdefault(digest(state) + '|' + digest(q), []).append(a)
        return out
    def _s(self, stage, k):
        s = self.st[stage]; i = self.n.get((stage, k), 0); self.n[(stage, k)] = i + 1
        runs = s.get('samples') or [s['answers']]
        runs = [r for r in runs if k in r]
        return runs[i][k]
index, mismatch = {}, []
for r in rows:
    c = RawReplay(r); c.name = r['backend']
    det = DefectDetector(c)
    out = det.analyze(DefectInput.model_validate(model_input(cases[r['id']])))
    strip = lambda fs: sorted(json.dumps(f, sort_keys=True) for f in fs)
    if strip(out['findings']) != strip(r['findings']): mismatch.append(r['id'])
    for key, v in c.index.items(): index.setdefault(key, []).extend(v)
json.dump(index, open(out_path, 'w'))
print(json.dumps({'cases': len(rows), 'reproduced': len(rows) - len(mismatch), 'mismatch': mismatch[:10], 'index_keys': len(index)}))
