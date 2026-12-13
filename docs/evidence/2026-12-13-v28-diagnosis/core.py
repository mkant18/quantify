"""Shared loaders for the defects-2.7 offline diagnosis. ZERO model/API calls; tune-split dev-fast/dev-wide only."""
from __future__ import annotations
import copy, json, re
from collections import Counter, defaultdict
from pathlib import Path
import pipeline.defects as D
from pipeline import abstention, context_signals, cross_clause
from pipeline.eval.common import ROOT, clauses, digest, load_rows, read_json, read_jsonl
from pipeline.eval.score import score

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
EV = REPO / "docs/evidence/2026-12-12-phase0"
IDS = {"devfast": sorted((EV / "devfast-ids.txt").read_text().strip().split(",")),
       "devwide": sorted((EV / "devwide-ids.txt").read_text().strip().split(","))}
assert not set(IDS["devfast"]) & set(IDS["devwide"])
ALL = set(IDS["devfast"]) | set(IDS["devwide"])
SPLIT_OF = {i: s for s, ids in IDS.items() for i in ids}
cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in ALL}
gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
assert set(cases) == ALL and set(gold) == ALL
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
RV, RH = reg["version"], digest({"rules": reg, "authorities": auth})
RULES = {r["id"]: r for r in reg["rules"]}
FAMILIES = {r["id"]: set(r["families"]) for r in reg["rules"]}
PARTS = {i: clauses(cases[i]["text"]) for i in ALL}
BYID = {i: {p["id"]: p for p in PARTS[i]} for i in ALL}
DET = D.DefectDetector(None)  # offline: only the deterministic router is used
CANDS = {i: cross_clause.find_conflict_candidates(PARTS[i]) for i in ALL}
SEV = D.SEVERAL
# (split, arm, n) -> {id: prediction}
PASSFILES = {("devfast", "cand", 1): "cand-devfast-v28-1", ("devfast", "cand", 2): "cand-devfast-v28-2", ("devwide", "cand", 1): "cand-devwide-v28-1",
             ("devfast", "main", 1): "main-devfast-1", ("devfast", "main", 2): "main-devfast-2", ("devwide", "main", 1): "main-devwide-1"}
PRED = {k: {r["id"]: r for r in read_jsonl(EV / "passes" / (v + "-predictions.jsonl"))} for k, v in PASSFILES.items()}
for k, v in PRED.items():
    assert set(v) == set(IDS[k[0]]), k
TRUTH = {i: {(l["rule_id"], l["clause_id"]) for l in gold[i]["labels"] if l["status"] == "present"} for i in ALL}
GLAB = {i: {(l["rule_id"], l["clause_id"]): l for l in gold[i]["labels"]} for i in ALL}


def stages(pred):
    return {e["stage"]: e for e in pred["raw"]}


_ROUTED = {}


def routed(i):
    """Ordered (rule, part) pairs the router sends to the model; q index n is the n-th pair."""
    if i not in _ROUTED:
        c = cases[i]
        doc = {k: c.get(k) for k in ("text", "jurisdiction", "brief", "facts")}
        _ROUTED[i] = DET.route_rules(doc, PARTS[i])[1]
    return _ROUTED[i]


def qkey(i, q):
    r, p = routed(i)[int(q[1:])]
    return r["id"], p["id"]


def score_case(pred, i):
    s = score([cases[i]], [gold[i]], [pred], rule_version=RV, rule_hash=RH)
    return s["summary"]["exact_cases"], s["details"][0]


def score_set(preds, ids):
    s = score([cases[i] for i in ids], [gold[i] for i in ids], [preds[i] for i in ids], rule_version=RV, rule_hash=RH)
    t = s["summary"]
    return {"n": len(ids), "exact": t["exact_cases"], "exact_pct": round(100 * t["exact_case_accuracy"], 1), "tp": t["tp"], "fp": t["fp"], "fn": t["fn"]}
