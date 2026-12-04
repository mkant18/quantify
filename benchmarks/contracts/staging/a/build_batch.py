import json,hashlib
from pathlib import Path
p=Path(__file__).parent
rows=[json.loads(s) for s in (p/'batch-01.raw.jsonl').read_text(encoding='utf-8').splitlines() if s]
ins=[]; gold=[]
for i,r in enumerate(rows,1):
 rule,kind,jur,scenario,client,brief,paras,quotes,reason,repair,anchor=r
 text='\n\n'.join(paras); item={'id':f'A-{1000+i:04d}','scenario_id':'A-'+scenario,'split':'tune','family':'coc','kind':kind,'jurisdiction':jur,'text':text,'client_side':client,'brief':brief,'facts':{'agreement_context':'The supplied paragraphs are the complete agreement terms governing change of control, internal reorganizations, and transfer-related termination.'} if rule=='COC_REORG' else {}}
 h=hashlib.sha256(json.dumps({k:item[k] for k in ('text','client_side','brief','jurisdiction','facts')},ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 ev=[]
 for q in quotes:
  s=text.index(q); ev.append({'start':s,'end':s+len(q)})
 ins.append(item); gold.append({'id':item['id'],'input_sha256':h,'labels':[{'rule_id':rule,'clause_id':f'c{anchor}','status':{'faulty':'present','clean':'absent','insufficient_context':'insufficient_context'}[kind],'evidence':ev,'reason':reason,'repair':repair,'authority_ids':[]}],'primary_basis':'drafting' if rule=='COC_REORG' else 'brief'})
for name,data in [('batch-01.input.jsonl',ins),('batch-01.gold.private.jsonl',gold)]:
 with (p/name).open('w',encoding='utf-8',newline='\n') as f:
  for x in data:f.write(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n')
from collections import Counter
print(len(ins),dict(Counter(x['kind'] for x in ins)),dict(Counter(x['labels'][0]['rule_id'] for x in gold)))
