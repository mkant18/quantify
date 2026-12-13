import json, glob, collections, sys
sys.path.insert(0, "/home/micha/dev/quantify")
from pipeline.eval.common import ROOT, digest, load_rows, read_json, read_jsonl
from pipeline.eval.score import score
E = "/home/micha/dev/quantify/docs/evidence/2026-12-12-main-vs-baseline/passes/"
IDS = json.load(open("/home/micha/dev/quantify/docs/evidence/recursive-improvement/splits.json"))["ids"]["val"]
cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in set(IDS)}
gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
rv, rh = reg["version"], digest({"rules": reg, "authorities": auth})
R = {}  # (arm,pass,id) -> dict(exact, missed, extra, wrong_ev, unsupported)
for f in sorted(glob.glob(E + "*-predictions.jsonl")):
    name = f.split("/")[-1].split("-")[0]; arm = name.rstrip("0123456789")
    preds = {r["id"]: r for r in read_jsonl(__import__("pathlib").Path(f))}
    for i in IDS:
        s = score([cases[i]], [gold[i]], [preds[i]], rule_version=rv, rule_hash=rh)
        d = s["details"][0]
        R[(arm, name, i)] = dict(exact=s["summary"]["exact_cases"], missed=d["missed"], extra=d["extra"],
                                 wrong_ev=d["wrong_evidence"], unsup=d["unsupported"],
                                 wrong_auth=s["summary"].get("wrong_authority", 0) if "wrong_authority" in s["summary"] else None)
json.dump({f"{a}|{n}|{i}": v for (a, n, i), v in R.items()}, open(sys.argv[1], "w"))
print("scored", len(R))
