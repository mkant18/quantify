
exec(open(__import__('pathlib').Path(__file__).with_name('offline_trace_lib.py')).read())
from pipeline.abstention import resolve_shortfall
from pipeline.context_signals import missing_context_signals, affected_clauses
tot=Counter(); per={}
for n in ('main1','main2','v1','v2'):
  c=Counter()
  for i in IDS:
    case=cases[i]; sig=bool(missing_context_signals(case['brief'],case['facts']))
    labs={(l['rule_id'],l['clause_id']):l['status'] for l in gold[i]['labels']}
    for k,t in TR[n][i].items():
        if t['stage']!='gate_insufficient': continue
        out=resolve_shortfall(t['gate_probs'],signalled=sig)
        foc=k in labs
        c[(case['kind'] if foc else 'nonfocal',out)]+=1
        if foc and case['kind']=='clean' : print(n,i,k,out,{a:round(b,2) for a,b in t['gate_probs'].items()})
        if foc and case['kind']=='insufficient_context' and out!='insufficient_context': print('IC-LOSS',n,i,k,out,t['gate_probs'])
  per[n]=dict(c)
  print(n,sorted(c.items()))
