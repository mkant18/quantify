"""Offline what-if on dev-fast only: re-derive findings from the stored stage answers under a dedupe rule. No model calls."""
import copy, json, sys
from collections import Counter
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl, clauses
from pipeline.eval.score import score
s=read_json(gate.EVIDENCE/"splits.json")["ids"]["dev-fast"]
cases,_=gate.select(ROOT,s); gold=read_jsonl(gate.EVIDENCE/"dev-fast-gold.jsonl")
pred=read_jsonl(Path("M:/Coding_Projects/quantify-ri/out/baseline-dev.predictions.jsonl"))
reg,auth=read_json(ROOT/"rules.json"),read_json(ROOT/"authorities.json"); abid={a["id"]:a for a in auth["authorities"]}
rules={"rule_version":reg["version"],"rule_hash":digest({"rules":reg,"authorities":auth})}
case={c["id"]:c for c in cases}
def keys(c):
    out={}; n=0
    for rule in reg["rules"]:
        for part in clauses(c["text"]):
            if rule["basis"]=="legal" and c["jurisdiction"] not in rule.get("jurisdictions",[]): continue
            out[(rule["id"],part["id"])]=f"q{n}"; n+=1
    return out
def variant(mode):
    out=[]; changed=0
    for p in pred:
        p=copy.deepcopy(p); k=keys(case[p["id"]]); ev=next((r["answers"] for r in p["raw"] if r["stage"]=="evidence_and_reason"),{})
        pos={(f["rule_id"],f["clause_id"]):f for f in p["findings"] if f["status"]=="present"}
        drop=set()
        for (r,cl),f in pos.items():
            others=[(r2,c2) for (r2,c2) in pos if r2==r and c2!=cl]
            if not others: continue
            if mode=="maxprob" and any(pos[o]["probability"]>f["probability"] or (pos[o]["probability"]==f["probability"] and o[1]<cl) for o in others): drop.add((r,cl))
            loc=lambda key: ev[k[key]]["choice"]
            if mode=="location":
                if loc((r,cl))!=cl and (r,loc((r,cl))) in pos: drop.add((r,cl))
            if mode=="self_grounded":  # drop only when the other target is where both answers point
                o=(r,loc((r,cl)))
                if o[1]!=cl and o in pos and loc(o)==o[1]: drop.add((r,cl))
            if mode=="self_or_maxprob":
                o=(r,loc((r,cl)))
                if o[1]!=cl and o in pos and loc(o)==o[1]: drop.add((r,cl))
                elif all(loc(x)==x[1] or loc(x) in ("missing_protection",) for x in others+[(r,cl)]) and any(pos[x]["probability"]>f["probability"] for x in others): drop.add((r,cl))
        for key in drop:
            f=pos[key]; f.update(status="absent",probability=None,evidence=[]); f.pop("evidence_kind",None); f.pop("reason_code",None); changed+=1
        out.append(p)
    return out,changed
base=score(cases,gold,pred,**rules)["summary"]
print("baseline",base["exact_cases"],base["fp"],base["fn"],base["tp"])
for mode in ("maxprob","location","self_grounded","self_or_maxprob"):
    v,ch=variant(mode); m=score(cases,gold,v,**rules)["summary"]
    print(mode,"dropped",ch,"exact",m["exact_cases"],"fp",m["fp"],"fn",m["fn"],"tp",m["tp"],"clean_fa",m["clean_false_alarms"],"overreach",m["context_overreach"],"grounded",round(m["grounded_recall"],3))
multi=sum(1 for g in gold if len({l["rule_id"] for l in g["labels"] if l["status"]=="present"})<len([l for l in g["labels"] if l["status"]=="present"]))
print("dev-fast gold cases with the same rule present on two clauses:",multi)
