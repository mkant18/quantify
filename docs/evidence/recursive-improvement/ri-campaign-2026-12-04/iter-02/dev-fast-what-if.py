"""Offline what-ifs on dev-fast only, on two stored runs (baseline, and iter01 whose dedupe is undone from raw probabilities is not possible, so it is used as is)."""
import copy, sys
from collections import Counter
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl
from pipeline.eval.score import score
s=read_json(gate.EVIDENCE/"splits.json")["ids"]["dev-fast"]
cases,_=gate.select(ROOT,s); gold=read_jsonl(gate.EVIDENCE/"dev-fast-gold.jsonl")
reg,auth=read_json(ROOT/"rules.json"),read_json(ROOT/"authorities.json")
rules={"rule_version":reg["version"],"rule_hash":digest({"rules":reg,"authorities":auth})}
fams={r["id"]:set(r["families"]) for r in reg["rules"]}
def off(f): f.update(status="absent",probability=None,evidence=[]); f.pop("evidence_kind",None); f.pop("reason_code",None)
def variant(pred,mode):
    out=[]; ch=0
    for p in pred:
        p=copy.deepcopy(p); pos=[dict(f) for f in p["findings"] if f["status"]=="present"]; live=[f for f in p["findings"] if f["status"]=="present"]; pos=list(zip(pos,live))
        snap=[x for x,_ in pos]
        for f,l in pos:
            same=[o for o in snap if o["clause_id"]==f["clause_id"]]
            if mode=="top_rule_per_clause" and any(o["probability"]>f["probability"] for o in same): off(l); ch+=1
            if mode=="top_family_per_case" and not fams[f["rule_id"]]&fams[max(snap,key=lambda o:o["probability"])["rule_id"]]: off(l); ch+=1
            if mode=="top_family_per_clause" and not fams[f["rule_id"]]&fams[max(same,key=lambda o:o["probability"])["rule_id"]]: off(l); ch+=1
            if mode.startswith("fam_sum"):
                tot=Counter()
                for o in snap: tot[next(iter(fams[o["rule_id"]]))]+=o["probability"]
                top,second=(tot.most_common(2)+[(None,0)])[:2]
                mine=next(iter(fams[f["rule_id"]]))
                if mine!=top[0] and tot[mine]<top[1]-float(mode[7:] or 0): off(l); ch+=1
            if mode=="fam_lowp" and not fams[f["rule_id"]]&fams[max(snap,key=lambda o:o["probability"])["rule_id"]] and f["probability"]<.75: off(l); ch+=1
            if mode.startswith("minp") and f["probability"]<float(mode[4:]): off(l); ch+=1
        out.append(p)
    return out,ch
for name in ("baseline-dev","iter01-dev"):
    pred=read_jsonl(Path(f"M:/Coding_Projects/quantify-ri/out/{name}.predictions.jsonl"))
    for mode in ("fam_sum0","fam_sum0.03","fam_sum0.06","fam_sum0.1"):
        v,ch=variant(pred,mode); m=score(cases,gold,v,**rules)["summary"]
        print(name,mode,"dropped",ch,"exact",m["exact_cases"],"tp",m["tp"],"fp",m["fp"],"fn",m["fn"],"cfa",m["clean_false_alarms"],"ovr",m["context_overreach"],"grounded",round(m["grounded_recall"],3),"source",round(m["legal_source_recall"],3))
print("rules:",len(fams),"families per rule:",Counter(len(v) for v in fams.values()))
g2=Counter(); 
for g in gold:
    pr=[l for l in g["labels"] if l["status"]=="present"]
    if len(pr)>1: g2[("same clause" if len({l["clause_id"] for l in pr})==1 else "diff clause", "shared family" if set.intersection(*[fams[l["rule_id"]] for l in pr]) else "no shared family")]+=1
print("gold multi-defect cases:",dict(g2))
