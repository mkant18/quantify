
import json,re,sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,'/home/micha/dev/quantify/.claude/worktrees/agent-ad475f67d7a0774be')
from pipeline.eval.common import ROOT, clauses, load_rows, read_json, read_jsonl
WT=Path('/home/micha/dev/quantify/.claude/worktrees/agent-ad475f67d7a0774be')
HERE=WT/'docs/evidence/2026-12-12-phase0'
IDS=sorted((HERE/'devfast-ids.txt').read_text().strip().split(','))
cases={c['id']:c for c in load_rows(ROOT,'inputs',split='tune') if c['id'] in set(IDS)}
gold={g['id']:g for g in load_rows(ROOT,'gold',split='tune') if g['id'] in cases}
reg=read_json(ROOT/'rules.json')
RULES={r['id']:r for r in reg['rules']}
PASSES={'main1':'main-devfast-1','main2':'main-devfast-2','v1':'cand-devfast-v23-1','v2':'cand-devfast-v23-2','c1':'cand-devfast-1','c2':'cand-devfast-2'}
PRED={n:{r['id']:r for r in read_jsonl(HERE/'passes'/(f+'-predictions.jsonl'))} for n,f in PASSES.items()}
TRUTH={i:{(l['rule_id'],l['clause_id']) for l in gold[i]['labels'] if l['status']=='present'} for i in IDS}
def stages(p): return {e['stage']:e for e in p['raw']}
def qmap(pred):
    st=stages(pred); gates=st['applicability']['answers']; n=len(gates)
    qs=sorted(gates,key=lambda k:int(k[1:])); model=pred['findings'][len(pred['findings'])-n:]
    defects=st.get('defects',{'answers':{}})['answers']
    pos=[q for q in qs if gates[q]['decision']=='assessable' and defects.get(q,{}).get('decision')]
    first=[q for q in qs if gates[q]['decision']!='assessable']+[q for q in qs if gates[q]['decision']=='assessable' and q not in set(pos)]
    out={}
    for q,f in zip(first,model[:len(first)]): out[q]=(f['rule_id'],f['clause_id'])
    for q,f in zip(pos,model[len(first):]): out[q]=(f['rule_id'],f['clause_id'])
    return out,set(pos)
def classify(f):
    r=f['reason']
    if f['status']=='present': return 'present'
    if r=='Rule not applicable.': return 'gate_not_applicable'
    if r.startswith('Material applicability'): return 'gate_insufficient'
    if r.startswith('Defect not established'): return 'defect_below_cut'
    if r.startswith('The candidate defect reason'): return 'reason_unsubstantiated'
    if r.startswith('A candidate defect lacked'): return 'location_ungrounded'
    if r.startswith('Candidate evidence offsets'): return 'evidence_offsets'
    if r.startswith('Another rule family'): return 'prune_family'
    if r.startswith('Another rule ('): return 'select_rules'
    if r.startswith('Another same-family'): return 'consolidate'
    if r.startswith('Same defect is located'): return 'dedupe'
    return 'router_scope'
def key_trace(name,i):
    pred=PRED[name][i]; st=stages(pred); qm,pos=qmap(pred); tr={}
    fmap={(f['rule_id'],f['clause_id']):f for f in pred['findings']}
    for q,k in qm.items():
        g=st['applicability']['answers'][q]
        t={'stage':classify(fmap[k]),'q':q,'p_assess':g['probabilities'].get('assessable'),'gate_probs':g['probabilities']}
        d=st.get('defects',{'answers':{}})['answers'].get(q)
        if d: t.update(noul=d['noul'])
        ev=st.get('evidence_and_reason',{'answers':{}})['answers']
        if q in ev:
            t.update(loc=ev[q]['decision'],loc_choice=ev[q]['choice'],p_loc=max(ev[q]['probabilities'].values()),
                     sup=ev[q+'_support']['decision'],p_reason=ev[q+'_reason']['probabilities']['rule_reason'])
        tr[k]=t
    for f in pred['findings']:
        k=(f['rule_id'],f['clause_id'])
        if k not in tr: tr[k]={'stage':classify(f),'q':None}
    return tr
TR={n:{i:key_trace(n,i) for i in IDS} for n in PASSES}
def found(n,i): return {k for k,t in TR[n][i].items() if t['stage']=='present'}
