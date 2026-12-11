
"""Offline policy replay: the real DefectDetector over cached answers. Usage: sim.py INDEX POLICY [ROT]"""
import json, sys, math, collections
sys.path.insert(0, ".")
from pathlib import Path
import pipeline.defects as D
from pipeline.eval.common import ROOT, load_rows, read_jsonl, digest, model_input, read_json
from pipeline.eval.score import score
index = json.load(open(sys.argv[1])); policy = sys.argv[2]; rot = int(sys.argv[3]) if len(sys.argv) > 3 else 0
ids = [r['id'] for r in read_jsonl(Path('.cache/contract-eval-groundfix/runs/20261211T023948-d029a5a1/predictions.jsonl'))]
cases = {c['id']: c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in set(ids)}
gold = [g for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in set(ids)]
class Miss(Exception): pass
STAGECALLS = collections.Counter()  # stagecalls
class Replay:
    name = 'jev:jev-1.14.0'
    def __init__(self): self.calls = 0; self.questions = collections.Counter(); self.misses = 0; self.used = collections.Counter()
    def ask(self, state, qs):
        self.calls += 1; out = {}; sd = digest(state)
        q0 = next(iter(qs.values())); tag = ("gate" if list(q0.get("criteria") or []) == list(D.GATE_LABELS) else q0.get("type")) + ("#" if any("#" in k for k in qs) else ""); STAGECALLS[tag] += 1
        for k, q in qs.items():
            key = sd + '|' + digest(q); pool = index.get(key)
            i = self.used[key]; self.used[key] += 1
            if not pool: self.misses += 1; raise Miss(k)
            if i >= len(pool):
                self.misses += 1
                if LENIENT: out[k] = pool[-1]; self.questions["resample_miss"] += 1; continue
                raise Miss(k)
            out[k] = pool[(i + rot) % len(pool)] if len(pool) > 1 else pool[0]
            self.questions['gate' if list(q.get('criteria') or []) == list(D.GATE_LABELS) else q.get('type')] += 1
        return out
opts = set(policy.split('+'))
LENIENT = "lenient" in opts
D.ADAPTIVE_MAX_SAMPLES = 3 if 'adapt3' in opts else 1
if 'nofamily' in opts: D.DefectDetector.route_rules.__defaults__  # placeholder
if 'norouter' in opts:
    orig_route = D.DefectDetector.route_rules
    def route_all(self, document, parts):
        f, r = orig_route(self, document, parts)
        keep = [x for x in f if x['reason'] in ('Governing law is missing.', "Jurisdiction outside this legal rule's supported scope.")]
        skipped = {(x['rule_id'], x['clause_id']) for x in f} - {(x['rule_id'], x['clause_id']) for x in keep}
        byid = {x['id']: x for x in self.rules}; pid = {p['id']: p for p in parts}
        extra = [(rule, p) for rule in self.rules for p in parts if (rule['id'], p['id']) in skipped]
        order = {(rule['id'], p['id']): i for i, (rule, p) in enumerate((rule, p) for rule in self.rules for p in parts)}
        return keep, sorted(r + extra, key=lambda rp: order[(rp[0]['id'], rp[1]['id'])])
    D.DefectDetector.route_rules = route_all
if 'gate1' in opts or 'gateadapt' in opts:
    def gate(self, state, questions, samples=None):
        a, runs = self.ask_adaptive(state, questions, max_samples=3 if 'gateadapt' in opts else 1, tie_order=D.GATE_TIE_ORDER, stage_label='applicability')
        return a, runs
    D.DefectDetector.ask_pooled = gate
if 'argmaxloc' in opts:
    def gl(samples, allowed, cut):
        picks = [D.selected(s, allowed)[0] for s in samples]
        loc = max(sorted(set(picks)), key=picks.count)
        if loc == 'ungrounded' or picks.count(loc) * 2 <= len(samples): return None
        return loc, math.fsum(D.probability(s['probabilities'][loc]) for s in samples) / len(samples)
    D.grounded_location = gl
det = D.DefectDetector(Replay())
preds, missed_cases = [], []
for cid in ids:
    det.client = Replay() if not hasattr(det, '_tot') else det.client
    c = det.client
    row = det.analyze(D.DefectInput.model_validate(model_input(cases[cid])))
    if row["status"] != "completed": missed_cases.append((cid, sorted({f["reason"] for f in row["findings"] if f["status"] == "error"})))
    preds.append({'id': cid, **row}); 
    for k in ('calls', 'misses'): setattr(det, '_'+k, getattr(det, '_'+k, 0) + getattr(c, k))
    det._q = det.__dict__.get('_q', collections.Counter()) + c.questions
reg, auth = read_json(ROOT / 'rules.json'), read_json(ROOT / 'authorities.json')
s = score([cases[i] for i in ids], gold, preds, rule_version=reg['version'], rule_hash=digest({'rules': reg, 'authorities': auth}))
m = s['summary']
present = {p['id']: sorted((f['rule_id'], f['clause_id']) for f in p['findings'] if f['status'] == 'present') for p in preds}
tok = 3036 * det._calls + 175.7 * sum(det._q.values())
out = {'policy': policy, 'rot': rot, 'exact': round(m['exact_case_accuracy'], 4), 'tp': m['tp'], 'fp': m['fp'], 'fn': m['fn'],
  'src_recall': round(m['legal_source_recall'], 4), 'overreach': round(m['context_overreach_rate'], 4), 'clean_fa': m['clean_false_alarms'],
  'calls': det._calls, 'questions': dict(det._q), 'est_usd': round(tok * 0.042e-6, 3), 'error_cases': len(missed_cases), 'errs': missed_cases[:3], 'stagecalls': dict(STAGECALLS), 'misses': det._misses}
json.dump({'summary': out, 'present': present, 'score': s}, open(f'{sys.argv[4] if len(sys.argv) > 4 else "/dev/null"}', 'w'))
print(json.dumps(out))
