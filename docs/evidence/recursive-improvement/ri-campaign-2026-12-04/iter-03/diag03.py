"""Offline error breakdown of the merged iteration-02 detector on dev-fast. No model calls.
Usage (repo root): PYTHONPATH=. python diag03.py <predictions.jsonl>"""
import sys
from collections import Counter
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl
from pipeline.eval.score import score

ids = read_json(gate.EVIDENCE / "splits.json")["ids"]["dev-fast"]
cases, _ = gate.select(ROOT, ids)
gold = read_jsonl(gate.EVIDENCE / "dev-fast-gold.jsonl")
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
FAM = {r["id"]: r["families"][0] for r in reg["rules"]}
pred = read_jsonl(Path(sys.argv[1]))
out = score(cases, gold, pred, rule_version=reg["version"], rule_hash=digest({"rules": reg, "authorities": auth}))
print(out["summary"])
kinds, blockers, pairs, miss_fam, extra_fam = Counter(), Counter(), Counter(), Counter(), Counter()
for d in out["details"]:
    ex, mi = [tuple(x) for x in d["extra"]], [tuple(x) for x in d["missed"]]
    if not (ex or mi or d["wrong_evidence"]):
        continue
    case_kinds = set()
    for r, c in ex:
        same = [m for m in mi if m[1] == c]
        k = ("extra: same clause, same family" if same and any(FAM[m[0]] == FAM[r] for m in same)
             else "extra: same clause, other family" if same else "extra: no missed rule on that clause")
        kinds[k] += 1; case_kinds.add(k); extra_fam[FAM[r]] += 1
        for m in same:
            pairs[f"{m[0]} -> {r}"] += 1
    for r, c in mi:
        if not any(e[1] == c for e in ex):
            kinds["missed: nothing flagged on that clause"] += 1; case_kinds.add("missed alone")
        miss_fam[FAM[r]] += 1
    if d["wrong_evidence"]:
        kinds["wrong evidence"] += len(d["wrong_evidence"]); case_kinds.add("wrong evidence")
    blockers[" + ".join(sorted(case_kinds))] += 1
print("\nError items:"); [print(f"  {n:3d} {k}") for k, n in kinds.most_common()]
print("\nNon-exact cases by what blocks them:"); [print(f"  {n:3d} {k}") for k, n in blockers.most_common(8)]
print("\nTop wrong-rule pairs (gold -> extra):"); [print(f"  {n:3d} {k}") for k, n in pairs.most_common(6)]
print("\nMissed by family:", dict(miss_fam.most_common()))
print("Extras by family:", dict(extra_fam.most_common()))
