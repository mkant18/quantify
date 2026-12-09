import json,hashlib,sys
from pathlib import Path
from collections import Counter
p=Path(__file__).parent; tranche=sys.argv[1]; start=0 if tranche=="a" else 25
rows=[json.loads(s) for s in (p/f"batch-04{tranche}.raw.jsonl").read_text(encoding="utf-8").splitlines() if s]
ins=[];gold=[]
for i,r in enumerate(rows,1):
 family,rule,kind,jur,scenario,client,brief,paras,quotes,reason,repair,anchor,facts,authorities,basis,*rest=r
 extra=rest[0] if rest else []
 text="\n\n".join(paras);item={"id":f"A-{4000+start+i:04d}","scenario_id":"A-b04-"+scenario,"split":"tune","family":family,"kind":kind,"jurisdiction":jur,"text":text,"client_side":client,"brief":brief,"facts":facts}
 digest=hashlib.sha256(json.dumps({k:item[k] for k in ("text","client_side","brief","jurisdiction","facts")},ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
 ev=[]
 for q in quotes:
  s=text.index(q);ev.append({"start":s,"end":s+len(q)})
 status={"faulty":"present","clean":"absent","insufficient_context":"insufficient_context"}[kind]
 labels=[{"rule_id":rule,"clause_id":f"c{anchor}","status":status,"evidence":ev,"reason":reason,"repair":repair,"authority_ids":authorities}]
 for ex in extra:
  ee=[]
  for q in ex["quotes"]:
   s=text.index(q);ee.append({"start":s,"end":s+len(q)})
  labels.append({"rule_id":ex["rule_id"],"clause_id":f"c{ex['anchor']}","status":status,"evidence":ee,"reason":ex["reason"],"repair":ex["repair"],"authority_ids":ex.get("authority_ids",[])})
 ins.append(item);gold.append({"id":item["id"],"input_sha256":digest,"labels":labels,"primary_basis":basis})
for name,data in [(f"batch-04{tranche}.input.jsonl",ins),(f"batch-04{tranche}.gold.private.jsonl",gold)]:
 with (p/name).open("w",encoding="utf-8",newline="\n") as f:
  for x in data:f.write(json.dumps(x,ensure_ascii=False,separators=(",",":"))+"\n")
print(f"tranche {tranche}: {len(ins)}",dict(Counter(x["kind"] for x in ins)),dict(Counter(g["labels"][0]["rule_id"] for g in gold)))

