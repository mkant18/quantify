
import json, sys, collections
sys.path.insert(0, '.')
from pipeline.eval.common import ROOT, load_rows, clauses, read_jsonl
from pipeline.symbolic_verifiers import extract_symbolic_facts
from pathlib import Path
ids = {r['id'] for r in read_jsonl(Path('.cache/contract-eval-groundfix/runs/20261211T023948-d029a5a1/predictions.jsonl'))}
cases = {c['id']: c for c in load_rows(ROOT, 'inputs', split='tune') if c['id'] in ids}
gold = {g['id']: g for g in load_rows(ROOT, 'gold', split='tune') if g['id'] in ids}
ex = None; tab = collections.Counter()
for cid, c in cases.items():
    parts = clauses(c['text'])
    f = extract_symbolic_facts(c['text'], c.get('brief', ''), parts, jurisdiction=c.get('jurisdiction', ''), facts=c.get('facts') or {})
    if ex is None and f.get('notice_periods'): ex = f
    truth = {(l['rule_id'], l['clause_id']) for l in gold[cid]['labels'] if l['status'] == 'present'}
    for n in f.get('notice_periods', []) if isinstance(f.get('notice_periods'), list) else []:
        flag = n.get('shorter_than_brief') or n.get('mismatch') or n.get('conflict')
        cl = n.get('clause_id')
        tab[('flag' if flag else 'noflag', ('TERM_NOTICE_MISMATCH', cl) in truth)] += 1
print(json.dumps({'example': json.dumps(ex)[:900], 'flag_vs_gold': {f'{a}/{b}': v for (a, b), v in tab.items()}}))
