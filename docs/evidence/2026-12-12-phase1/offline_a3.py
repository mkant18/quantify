
import json,sys
sys.path.insert(0,'/home/micha/dev/quantify/.claude/worktrees/agent-ad475f67d7a0774be')
from collections import Counter
from pathlib import Path
from pipeline.eval.common import ROOT, clauses, load_rows
WT=Path('/home/micha/dev/quantify/.claude/worktrees/agent-ad475f67d7a0774be')
DF=set((WT/'docs/evidence/2026-12-12-phase0/devfast-ids.txt').read_text().strip().split(','))
DW=set(json.load(open(WT/'docs/evidence/recursive-improvement/dev-wide.json'))['ids'])
print(len(DF),len(DW),len(DF&DW))
sp=json.load(open(WT/'docs/evidence/recursive-improvement/splits.json'))
print({k:(len(v) if hasattr(v,'__len__') else v) for k,v in sp.items()})
V=set(sp.get('val',[]))
print('overlap val',len((DF|DW)&V))
cases={c['id']:c for c in load_rows(ROOT,'inputs',split='tune') if c['id'] in DF|DW}
gold={g['id']:g for g in load_rows(ROOT,'gold',split='tune') if g['id'] in cases}
print(len(cases))
g=next(iter(gold.values())); print(json.dumps(g)[:1200])
c=next(iter(cases.values())); print({k:(v if k!='text' else v[:80]) for k,v in c.items()})
kinds=Counter()
for i,g in gold.items():
    st=Counter(l['status'] for l in g['labels'])
    kinds[tuple(sorted(k for k in st if k!='absent'))]+=1
print(kinds)
print(Counter(k for g in gold.values() for k in g if k!='labels'))
