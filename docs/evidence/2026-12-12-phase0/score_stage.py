"""Score Phase 0 live passes (cand vs main) on one split with the repo scorer, read-only.
usage: python docs/evidence/2026-12-12-phase0/score_stage.py devfast|val2"""
import json, random, sys
from collections import Counter
from pathlib import Path
from pipeline.eval.common import ROOT, digest, load_rows, read_json, read_jsonl
from pipeline.eval.score import score

HERE = Path(__file__).parent
split = sys.argv[1]
tag = sys.argv[2] if len(sys.argv) > 2 else ""  # e.g. "v23-" to score only cand passes named cand-<split>-v23-*
ids_file = {"devfast": HERE / "devfast-ids.txt", "devwide": HERE / "devwide-ids.txt"}.get(split, HERE.parent / "2026-12-12-val2-ids.txt")
IDS = sorted(ids_file.read_text().strip().split(","))
cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in set(IDS)}
gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
rv, rh = reg["version"], digest({"rules": reg, "authorities": auth})
out, per_case = {}, {}
for arm in ("cand", "main"):
    pat = f"{arm}-{split}-{tag}*-predictions.jsonl" if arm == "cand" and tag else f"{arm}-{split}-[0-9]*-predictions.jsonl"
    for p in sorted((HERE / "passes").glob(pat)):
        preds = {r["id"]: r for r in read_jsonl(p)}
        s = score([cases[i] for i in IDS], [gold[i] for i in IDS], [preds[i] for i in IDS], rule_version=rv, rule_hash=rh)
        name = p.name.replace("-predictions.jsonl", "")
        fp = Counter({r: v["fp"] for r, v in s["by_rule"].items() if v.get("fp")})
        fn = Counter({r: v["fn"] for r, v in s["by_rule"].items() if v.get("fn")})
        per_case[name] = {i: score([cases[i]], [gold[i]], [preds[i]], rule_version=rv, rule_hash=rh)["summary"]["exact_cases"] for i in IDS}
        out[name] = {"summary": s["summary"], "fp_by_rule": dict(fp.most_common()), "fn_by_rule": dict(fn.most_common())}
json.dump(out, open(HERE / f"stage-{split}{('-' + tag.rstrip('-')) if tag else ''}-scores.json", "w"), indent=1, default=str)
print(json.dumps({k: v["summary"] for k, v in out.items()}, default=str)[:3000])
print("FP", {k: {r: v["fp_by_rule"].get(r, 0) for r in ("RESTRICTION_EXCEPTION_CONFLICT", "COC_TRIGGER", "DISPUTE_FORUM_CONFLICT")} for k, v in out.items()})
print("FPtotal", {k: sum(v["fp_by_rule"].values()) for k, v in out.items()}, "FNtotal", {k: sum(v["fn_by_rule"].values()) for k, v in out.items()})
# paired case-level delta (mean over passes per arm), scenario-clustered bootstrap
def arm_mean(arm):
    names = [n for n in per_case if n.startswith(arm + "-")]
    return {i: sum(per_case[n].get(i, 0) for n in names) / len(names) for i in IDS}
c, m = arm_mean("cand"), arm_mean("main")
scen = {}
for i in IDS:
    scen.setdefault(cases[i].get("scenario_id", i), []).append(i)
groups = list(scen.values())
d = sum(c[i] - m[i] for i in IDS) / len(IDS)
rng = random.Random(0); boots = []
for _ in range(10000):
    pick = [g for _ in groups for g in [groups[rng.randrange(len(groups))]]]
    xs = [c[i] - m[i] for g in pick for i in g]
    boots.append(sum(xs) / len(xs))
boots.sort()
print(json.dumps({"cand_exact": sum(c.values()) / len(IDS), "main_exact": sum(m.values()) / len(IDS), "delta": d,
                  "ci95": [boots[250], boots[9749]], "cand_better": sum(c[i] > m[i] for i in IDS), "main_better": sum(c[i] < m[i] for i in IDS)}))
