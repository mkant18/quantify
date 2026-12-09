import json,collections,sys,copy
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, read_json, read_jsonl, digest
from pipeline.eval.score import score
s=read_json(gate.EVIDENCE/"splits.json")["ids"]["dev-fast"]
cases,_=gate.select(ROOT,s); gl=read_jsonl(gate.EVIDENCE/"dev-fast-gold.jsonl"); gold={g["id"]:g for g in gl}
reg,auth=read_json(ROOT/"rules.json"),read_json(ROOT/"authorities.json")
rules={"rule_version":reg["version"],"rule_hash":digest({"rules":reg,"authorities":auth})}
multi=sum(1 for g in gl for c,n in collections.Counter(l["clause_id"] for l in g["labels"] if l["status"]=="present").items() if n>1)
print("dev-fast gold clauses with 2+ present rules:",multi)
def run(pred,mode):
    pred=copy.deepcopy(pred); groups=0
    for p in pred:
        g=gold[p["id"]]; truth={(l["rule_id"],l["clause_id"]) for l in g["labels"] if l["status"]=="present"}
        byc=collections.defaultdict(list)
        for f in p["findings"]:
            if f["status"]=="present": byc[f["clause_id"]].append(f)
        for c,fs in byc.items():
            if len(fs)<2: continue
            groups+=1
            if mode=="none": continue
            if mode=="oracle_one":   # selector picks one rule; picks a gold one if any, never SEVERAL
                keep={next((f["rule_id"] for f in fs if (f["rule_id"],c) in truth), max(fs,key=lambda f:f["probability"])["rule_id"])}
            elif mode=="oracle":     # perfect, with SEVERAL when gold has several
                keep={f["rule_id"] for f in fs if (f["rule_id"],c) in truth} or {max(fs,key=lambda f:f["probability"])["rule_id"]}
            for f in fs:
                if f["rule_id"] not in keep:
                    f.update(status="absent",probability=None,evidence=[]); f.pop("evidence_kind",None); f.pop("reason_code",None)
    m=score(cases,gl,pred,**rules)["summary"]
    return groups,m
for name in sys.argv[1:]:
    pred=read_jsonl(Path(f"/mnt/project-files/ri-iter02/{name}.predictions.jsonl"))
    for mode in ("none","oracle_one","oracle"):
        g,m=run(pred,mode)
        print(name,mode,"groups",g,"exact",m["exact_cases"],"tp",m["tp"],"fp",m["fp"],"grounded",round(m["grounded_recall"],3),"clean_fa",m["clean_false_alarms"],"overreach",m["context_overreach"])
