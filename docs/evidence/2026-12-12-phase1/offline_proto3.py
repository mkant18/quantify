
exec(open(__import__('pathlib').Path(__file__).with_name('offline_a3.py')).read().split("print(len(cases))")[0])
from pipeline.context_signals import *
r=Counter(); 
for i,c in sorted(cases.items()):
    s=missing_context_signals(c['brief'],c['facts']); parts=clauses(c['text']); aff=affected_clauses(s,parts)
    lab=[(l['rule_id'],l['clause_id'],l['status']) for l in gold[i]['labels']]
    r[(c['kind'],'signal' if s else 'none')]+=1
    if c['kind']=='insufficient_context':
        foc={cl for _,cl,_ in lab}
        r[('IC','focal_clause_affected' if foc&set(aff) else 'focal_not_affected')]+=1
        if not s or not (foc&set(aff)): print('IC',i,'signal' if s else 'NOSIGNAL',[x.items for x in s],'aff',list(aff),'focal',foc, '|', (s[0].evidence if s else json.dumps(c['facts'])[:150]))
    else:
        if s: print('FALSE-SIGNAL',i,c['kind'],[x.evidence[:90] for x in s])
        if aff:
            pres={cl for _,cl,st in lab if st=='present'}
            r[(c['kind'],'affected_clause_present' if pres&set(aff) else 'affected_clause_other')]+=1
            print('  affected',i,c['kind'],list(aff),'gold clauses',lab)
print(r)
