import json,hashlib
from pathlib import Path
from collections import Counter
p=Path(__file__).parent
rows=[json.loads(s) for s in (p/"batch-02.raw.jsonl").read_text(encoding="utf-8").splitlines() if s]
ins=[]; gold=[]
for i,r in enumerate(rows,1):
 family,rule,kind,jur,scenario,client,brief,paras,quotes,reason,repair,anchor,facts,authorities,basis=r
 text="\n\n".join(paras)
 item={"id":f"A-{2000+i:04d}","scenario_id":"A-b02-"+scenario,"split":"tune","family":family,"kind":kind,"jurisdiction":jur,"text":text,"client_side":client,"brief":brief,"facts":facts}
 digest=hashlib.sha256(json.dumps({k:item[k] for k in ("text","client_side","brief","jurisdiction","facts")},ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
 ev=[]
 for q in quotes:
  s=text.index(q); ev.append({"start":s,"end":s+len(q)})
 status={"faulty":"present","clean":"absent","insufficient_context":"insufficient_context"}[kind]
 ins.append(item); gold.append({"id":item["id"],"input_sha256":digest,"labels":[{"rule_id":rule,"clause_id":f"c{anchor}","status":status,"evidence":ev,"reason":reason,"repair":repair,"authority_ids":authorities}],"primary_basis":basis})
for name,data in [("batch-02.input.jsonl",ins),("batch-02.gold.private.jsonl",gold)]:
 with (p/name).open("w",encoding="utf-8",newline="\n") as f:
  for x in data:f.write(json.dumps(x,ensure_ascii=False,separators=(",",":"))+"\n")
print(len(ins),dict(Counter(x["kind"] for x in ins)),dict(Counter(g["labels"][0]["rule_id"] for g in gold)))
