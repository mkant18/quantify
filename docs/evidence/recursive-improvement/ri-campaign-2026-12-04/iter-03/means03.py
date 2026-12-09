"""Means rule (adopted 2026-12-07): three val runs per side. Per case, average exact status over a side's runs;
report mean exact rates, the rise, and a paired bootstrap lower 95% bound on the per-case mean difference.
Usage (repo root): PYTHONPATH=. python means03.py --base b1 b2 b3 --cand c1 c2 c3"""
import argparse, random
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl
from pipeline.eval.score import score

ap = argparse.ArgumentParser()
ap.add_argument("--base", nargs=3, type=Path, required=True)
ap.add_argument("--cand", nargs=3, type=Path, required=True)
a = ap.parse_args()
ids = read_json(gate.EVIDENCE / "splits.json")["ids"]["val"]
cases, gold = gate.select(ROOT, ids)
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
R = {"rule_version": reg["version"], "rule_hash": digest({"rules": reg, "authorities": auth})}
g = {x["id"]: x for x in gold}


def per_case(path):
    p = {r["id"]: r for r in read_jsonl(path)}
    return {c["id"]: score([c], [g[c["id"]]], [p[c["id"]]], **R)["summary"]["exact_cases"] for c in cases}


B = [per_case(p) for p in a.base]; C = [per_case(p) for p in a.cand]
mb = {i: sum(r[i] for r in B) / 3 for i in ids}; mc = {i: sum(r[i] for r in C) / 3 for i in ids}
diff = [mc[i] - mb[i] for i in ids]
rise = sum(diff) / len(ids)
rng = random.Random(20261207)
boots = sorted(sum(rng.choice(diff) for _ in ids) / len(ids) for _ in range(10000))
lo = boots[int(.025 * len(boots))]
print({"base_runs": [sum(r.values()) for r in B], "cand_runs": [sum(r.values()) for r in C],
       "base_mean_rate": round(sum(mb.values()) / len(ids), 4), "cand_mean_rate": round(sum(mc.values()) / len(ids), 4),
       "rise": round(rise, 4), "lower_95": round(lo, 4), "pass": rise >= .02 and lo > 0})
