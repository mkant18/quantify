"""Phase 4 escalation simulation. OFFLINE, ZERO model/API calls, tune-split dev-fast/dev-wide only.

  PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-13-phase4-sim/sim.py [--out sim.json]

Universe of questions = every answer key recorded in the raw stage records (first-pass keys; '#k' resamples are not questions).
A question is escalatable when its exact decision radius (pipeline.defects.decision_radius_for, stage cut 0.5) is below a band
radius b (b=0.20 == probability band 0.30..0.70). Policies are schema-only (INV-9): they see only the answer, its stage
and its radius, never a rule id. Gold is used ONLY to report which error keys the escalated set touches (oracle metrics).
Replay of key -> (rule, clause) follows docs/evidence/2026-12-12-phase0/diagnose.py (qmap/classify).
"""
from __future__ import annotations
import argparse, json, math, re
from collections import Counter
from pathlib import Path
import pipeline.defects as D
from pipeline.eval.common import ROOT, load_rows, read_jsonl

HERE = Path(__file__).resolve().parent
P0 = HERE.parent / "2026-12-12-phase0"
CAP = 0.05
BANDS = (0.05, 0.10, 0.15, 0.20)
STAGE_Q = {"applicability": "gate", "defects": "defect", "evidence_and_reason": "evidence", "rule_selection": "select"}


def qmap(pred):
    st = {e["stage"]: e for e in pred["raw"]}
    gates = st["applicability"]["answers"]
    n = len(gates)
    qs = sorted(gates, key=lambda k: int(k[1:]))
    model = pred["findings"][len(pred["findings"]) - n:]
    defects = st.get("defects", {"answers": {}})["answers"]
    pos = [q for q in qs if gates[q]["decision"] == "assessable" and defects.get(q, {}).get("decision")]
    first = [q for q in qs if gates[q]["decision"] != "assessable"] + [q for q in qs if gates[q]["decision"] == "assessable" and q not in set(pos)]
    out = {}
    for q, f in zip(first, model[:len(first)]):
        out[q] = (f["rule_id"], f["clause_id"])
    for q, f in zip(pos, model[len(first):]):
        out[q] = (f["rule_id"], f["clause_id"])
    return out


def classify(f):
    r = f["reason"]
    if f["status"] == "present": return "present"
    if r == "Rule not applicable.": return "gate"
    if r.startswith("Material applicability"): return "gate"
    if r.startswith("Defect not established"): return "defect"
    if r.startswith("The candidate defect reason"): return "reason"
    if r.startswith("A candidate defect lacked"): return "location"
    return "other"  # offsets / prune / select / consolidate / dedupe / router scope


def questions(pred):
    """[(stage, key, answer, base_q, role)] for every first-pass question; role in gate/defect/location/reason/support/select/other."""
    out = []
    for e in pred["raw"]:
        ans = e.get("answers")
        if not isinstance(ans, dict): continue
        for k, a in ans.items():
            if "#" in k or not isinstance(a, dict): continue
            m = re.fullmatch(r"(q\d+)(?:_(reason|support))?", k)
            role = {"applicability": "gate", "defects": "defect"}.get(e["stage"])
            if e["stage"] == "evidence_and_reason":
                role = m.group(2) or "location" if m else "other"
            elif e["stage"] == "rule_selection":
                role = "select"
            elif role is None:
                role = "other"
            out.append((e["stage"], k, a, m.group(1) if m else None, role))
    return out


def radius(a):
    return D.decision_radius_for(a, cut=0.5)


def load(split, ids_file):
    ids = sorted((P0 / ids_file).read_text().strip().split(","))
    cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in set(ids)}
    gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
    return ids, {i: {(l["rule_id"], l["clause_id"]) for l in gold[i]["labels"] if l["status"] == "present"} for i in ids}


def analyse(path, ids, truth):
    preds = {r["id"]: r for r in read_jsonl(path)}
    Q = []  # one dict per question
    keyinfo = {}  # (case, key) -> {stage_class, correct}
    for i in ids:
        p = preds[i]
        qm = qmap(p)
        fm = {(f["rule_id"], f["clause_id"]): f for f in p["findings"]}
        present = {k for k, f in fm.items() if f["status"] == "present"}
        for k in set(qm.values()):
            keyinfo[(i, k)] = {"cls": classify(fm[k]), "present": k in present, "truth": k in truth[i]}
        for t in set(truth[i]) - set(qm.values()):  # gold-present keys the pipeline never routed
            keyinfo[(i, t)] = {"cls": "unrouted", "present": False, "truth": True}
        for stage, k, a, base, role in questions(p):
            key = (i, qm[base]) if base in qm else None
            Q.append({"case": i, "stage": stage, "k": k, "role": role, "key": key, "r": radius(a), "n": a.get("samples_used", 1)})
    return Q, keyinfo, {i: (i in preds and {k for k, v in keyinfo.items() if k[0] == i and v["present"]} == truth[i]) for i in ids}


def decisive(q, ki):
    """Oracle: does escalating this question address the key's recorded failure (FN) or any contributing question (FP)?"""
    if q["key"] is None or q["key"] not in ki: return False
    v = ki[q["key"]]
    if v["present"] and not v["truth"]: return q["role"] in ("gate", "defect", "location", "reason")
    if v["truth"] and not v["present"]: return q["role"] == v["cls"] or (v["cls"] == "location" and q["role"] == "location")
    return False


POLICIES = {
    "P1 any-stage, min radius": lambda q: True,
    "P2 defect/location/reason only": lambda q: q["role"] in ("defect", "location", "reason"),
    "P3 gate+defect only": lambda q: q["role"] in ("gate", "defect"),
}


def run(Q, ki, exact, band, pol, budget):
    cand = sorted((q for q in Q if q["r"] < band and POLICIES[pol](q)), key=lambda q: (q["r"], q["case"], q["k"]))
    uncapped = len(cand)
    esc = cand[:budget]
    touched = {q["key"] for q in esc if q["key"] in ki}
    fixable = {q["key"] for q in esc if decisive(q, ki)}
    err = {k for k, v in ki.items() if v["present"] != v["truth"]}
    corr = {k for k, v in ki.items() if v["present"] == v["truth"] and v["cls"] != "unrouted"}
    cases = {q["case"] for q in esc}
    bad_cases = {i for i, ok in exact.items() if not ok}
    # exact-case upper bound: a non-exact case is recoverable when every error key in it is fixable
    rec = {i for i in bad_cases if {k for k in err if k[0] == i} and {k for k in err if k[0] == i} <= fixable}
    return {"band": band, "policy": pol, "cand_uncapped": uncapped, "cand_rate": uncapped / len(Q), "escalated": len(esc), "rate": len(esc) / len(Q),
            "err_total": len(err), "err_touched": len(touched & err), "err_fixable": len(fixable & err),
            "correct_keys": len(corr), "correct_exposed": len(touched & corr), "correct_exposed_frac": len(touched & corr) / max(1, len(corr)),
            "exact_cases_exposed": sum(1 for i in cases if exact.get(i)), "exact_cases": sum(exact.values()),
            "cases_recoverable_ub": len(rec), "bad_cases": len(bad_cases)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(HERE / "sim.json")); a = ap.parse_args()
    passes = {"devfast-v26-1": ("devfast-ids.txt", "cand-devfast-v26-1"), "devfast-v26-2": ("devfast-ids.txt", "cand-devfast-v26-2"),
              "devwide-v26-1": ("devwide-ids.txt", "cand-devwide-v26-1")}
    res = {}
    for name, (idf, stem) in passes.items():
        ids, truth = load(name, idf)
        Q, ki, exact = analyse(P0 / "passes" / f"{stem}-predictions.jsonl", ids, truth)
        budget = math.floor(CAP * len(Q))
        res[name] = {"questions": len(Q), "budget": budget, "cases": len(ids), "rows": [run(Q, ki, exact, b, p, budget) for p in POLICIES for b in BANDS],
                     "stage_mix": dict(Counter(q["role"] for q in Q if q["r"] < 0.20))}
    Path(a.out).write_text(json.dumps(res, indent=1))
    for n, r in res.items():
        print(n, "questions", r["questions"], "budget(5%)", r["budget"], "stage mix r<0.20", r["stage_mix"])
        for x in r["rows"]:
            print(f"  {x['policy']:34s} b={x['band']:.2f} uncapped {x['cand_uncapped']:4d} ({x['cand_rate']:.1%}) esc {x['escalated']:3d} ({x['rate']:.1%}) "
                  f"err touched {x['err_touched']}/{x['err_total']} fixable {x['err_fixable']} correct exposed {x['correct_exposed']}/{x['correct_keys']} ({x['correct_exposed_frac']:.1%}) "
                  f"cases recoverable<= {x['cases_recoverable_ub']}/{x['bad_cases']} exactcases exposed {x['exact_cases_exposed']}/{x['exact_cases']}")


if __name__ == "__main__":
    main()
