"""Offline what-if for iteration 02 on dev-fast. No model calls.

Input: dev-fast predictions from the candidate (defects-1.3, rule_selection stage), optionally baseline ones.
Replays four policies from the stored answers:
  as-run           the candidate's own output (selection on every clause with 2+ present rules)
  no-selection     candidates restored: what the detector gives without the new stage
  prune-only       no-selection + cross-family pruning (pruning thread's rule: clause, other family,
                   P(assessable) x P(defect), margin 0.1)
  prune+select     pruning first; the recorded selection answer is applied only where 2+ rules survive
Usage: PYTHONPATH=. python <this> <candidate-dev.predictions.jsonl>"""
import copy, sys
from collections import defaultdict
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl, clauses
from pipeline.eval.score import score
ids = read_json(gate.EVIDENCE / "splits.json")["ids"]["dev-fast"]
cases, _ = gate.select(ROOT, ids); gold = read_jsonl(gate.EVIDENCE / "dev-fast-gold.jsonl")
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
RULES = {"rule_version": reg["version"], "rule_hash": digest({"rules": reg, "authorities": auth})}
FAM = {r["id"]: r["families"][0] for r in reg["rules"]}
CASE = {c["id"]: c for c in cases}
SEVERAL, MARGIN = "several_distinct", 0.1


def keys(c):  # same question numbering as DefectDetector.analyze
    out, n = {}, 0
    for rule in reg["rules"]:
        for part in clauses(c["text"]):
            if rule["basis"] == "legal" and c["jurisdiction"] not in rule.get("jurisdictions", []):
                continue
            out[(rule["id"], part["id"])] = f"q{n}"; n += 1
    return out


def drop(f, why):
    f.update(status="absent", probability=None, evidence=[], reason=why)
    f.pop("evidence_kind", None); f.pop("reason_code", None)


def policy(p, name):
    p = copy.deepcopy(p)
    stages = {r["stage"]: r for r in p["raw"]}
    sel = stages.get("rule_selection", {"answers": {}, "candidates": {}})
    by_key = {(f["rule_id"], f["clause_id"]): f for f in p["findings"]}
    if name == "as-run":
        return p
    for fs in sel["candidates"].values():  # restore pre-selection findings
        for f in fs:
            by_key[(f["rule_id"], f["clause_id"])].clear(); by_key[(f["rule_id"], f["clause_id"])].update(copy.deepcopy(f))
    if name == "no-selection":
        return p
    k = keys(CASE[p["id"]])
    pos = {key: f for key, f in by_key.items() if f["status"] == "present"}
    strength = {key: stages["applicability"]["answers"][k[key]]["probabilities"]["assessable"] *
                stages["defects"]["answers"][k[key]]["noul"] for key in pos}
    gone = {key for key in pos if any(o[1] == key[1] and FAM[o[0]] != FAM[key[0]] and strength[o] > strength[key] + MARGIN for o in pos)}
    for key in gone:
        drop(pos[key], "pruned: another family is stronger on this clause")
    if name == "prune-only":
        return p
    survivors = defaultdict(list)
    for key in pos:
        if key not in gone:
            survivors[key[1]].append(key)
    for cid, keys_ in survivors.items():
        a = sel["answers"].get(f"select_{cid}")
        if len(keys_) < 2 or not a:
            continue
        pick = a["choice"]
        if pick == SEVERAL or a["probabilities"][pick] < .5 or pick not in {r for r, _ in keys_}:
            continue  # pick was pruned away: keep the survivors rather than guess
        for key in keys_:
            if key[0] != pick:
                drop(pos[key], f"Another rule ({pick}) names the defect established on this clause.")
    return p


def row(label, pred):
    s = score(cases, gold, pred, **RULES)["summary"]
    print(f"{label:14s} exact {s['exact_cases']:3d}  tp {s['tp']:3d} fp {s['fp']:3d} fn {s['fn']:3d}  "
          f"clean_fa {s['clean_false_alarms']} overreach {s['context_overreach']}  grounded {s['grounded_recall']:.3f}")


for path in sys.argv[1:]:
    pred = read_jsonl(Path(path)); print("==", Path(path).name)
    groups = sum(len(next((r["candidates"] for r in p["raw"] if r["stage"] == "rule_selection"), {})) for p in pred)
    picks = [a["choice"] for p in pred for r in p["raw"] if r["stage"] == "rule_selection" for a in r["answers"].values()]
    print(f"selection questions {groups}, answered {SEVERAL}: {picks.count(SEVERAL)}")
    for name in ("as-run", "no-selection", "prune-only", "prune+select"):
        row(name, [policy(p, name) for p in pred])
