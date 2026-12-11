"""Fresh repeated passes of the current tree's detector over fixed tune ids (no case cache).
usage: stability.py IDS_JSON PASSES OUTDIR LABEL (--live LEDGER CAP_USD MAX_CALLS | --replay RESPONSES_DIR...)"""
import json, sys, collections
from pathlib import Path
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, model_input, canonical, digest, read_json
from pipeline.defects import DefectDetector, DefectInput
from pipeline.models.systemone import SystemOne

class ReplayTransport:
    name, model = 'jev', 'jev-1.14.0'
    def __init__(self, dirs):
        self.q = collections.defaultdict(list)
        for d in dirs:
            for f in sorted(Path(d).glob('*.json')):
                r = read_json(f); self.q[r['request_hash']].append(r['response'])
    def post(self, body, tries=1):
        got = self.q.get(digest(body))
        if not got: raise RuntimeError('replay miss')
        return got.pop(0)

ids_doc, passes, outdir, label = json.load(open(sys.argv[1])), int(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
ids = ids_doc['D'] + ids_doc['R']
mode = sys.argv[5]
if mode == '--live':
    from pipeline.eval.budget import make_client
    client = make_client(float(sys.argv[7]), Path(sys.argv[6]), int(sys.argv[8]), 'jev')
elif mode == '--replay':
    client = SystemOne(ReplayTransport(sys.argv[6:]))
else:
    raise SystemExit('mode must be --live or --replay')
cases = {c['id']: c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in set(ids)}
assert set(cases) == set(ids), 'ids missing from tune split'
det = DefectDetector(client, ROOT)
outdir.mkdir(parents=True, exist_ok=True)
for p in range(passes):
    rows = []
    for cid in ids:
        row = det.analyze(DefectInput.model_validate(model_input(cases[cid])))
        rows.append({'id': cid, **row})
        if row['status'] != 'completed': break
    k = len(list(outdir.glob(f'{label}-pass*.jsonl'))) + 1
    path = outdir / f'{label}-pass{k}.jsonl'
    path.write_text(''.join(canonical(r).decode() + '\n' for r in rows), encoding='utf-8')
    done = sum(r['status'] == 'completed' for r in rows)
    print(json.dumps({'label': label, 'pass': k, 'completed': done, 'of': len(ids)}), flush=True)
    if done != len(ids): raise SystemExit(f'{label} pass {k} halted at {done}/{len(ids)}')
if mode == '--live': print(json.dumps(client.t.summary()))
