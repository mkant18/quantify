"""Offline what-if for iteration 03 (no model calls): evidence-pointer dedupe.
Policy: when rule R is present on clause A, its located evidence is another clause B, and R is also present on B,
drop the finding on A (B carries the defect). Variants: require B's own evidence to point at B ("strict").
Usage (repo root): PYTHONPATH=. python whatif03.py <predictions.jsonl> [...]"""
import copy, sys
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, clauses, digest, read_json, read_jsonl
from pipeline.eval.score import score

ids = read_json(gate.EVIDENCE / "splits.json")["ids"]["dev-fast"]
cases, _ = gate.select(ROOT, ids)
CASE = {c["id"]: c for c in cases}
gold = read_jsonl(gate.EVIDENCE / "dev-fast-gold.jsonl")
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
RULES = {"rule_version": reg["version"], "rule_hash": digest({"rules": reg, "authorities": auth})}


def keys(c):
    out, n = {}, 0
    for rule in reg["rules"]:
        for part in clauses(c["text"]):
            if rule["basis"] == "legal" and c["jurisdiction"] not in rule.get("jurisdictions", []):
                continue
            out[(rule["id"], part["id"])] = f"q{n}"; n += 1
    return out


def policy(p, name):
    p = copy.deepcopy(p)
    if name == "as-run":
        return p
    ev = next(r["answers"] for r in p["raw"] if r["stage"] == "evidence_and_reason")
    k = keys(CASE[p["id"]])
    pres = {(f["rule_id"], f["clause_id"]): f for f in p["findings"] if f["status"] == "present"}
    loc = {key: ev[k[key]]["choice"] for key in pres}
    drop = set()
    for (r, a), b in loc.items():
        if b in (a, "missing_protection") or (r, b) not in pres:
            continue
        if name == "strict" and loc[(r, b)] != b:
            continue
        if loc.get((r, b)) == a and name != "loose":
            continue  # the two point at each other: no signal which is right
        drop.add((r, a))
    for key in drop:
        f = pres[key]
        for x in ("evidence_kind", "reason_code"):
            f.pop(x, None)
        f.update(status="absent", probability=None, evidence=[], reason="Same rule's evidence sits on another flagged clause.")
    return p


for path in sys.argv[1:]:
    pred = read_jsonl(Path(path)); print("==", Path(path).name)
    for name in ("as-run", "pointer", "strict", "loose"):
        s = score(cases, gold, [policy(p, name) for p in pred], **RULES)["summary"]
        print(f"{name:8s} exact {s['exact_cases']:3d}  tp {s['tp']:3d} fp {s['fp']:3d} fn {s['fn']:3d}  "
              f"clean_fa {s['clean_false_alarms']} overreach {s['context_overreach']}  grounded {s['grounded_recall']:.3f}")
