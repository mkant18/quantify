"""Would pooling the location mass of {target clause, missing_protection} ground more gold keys than false keys? Recorded answers only."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
lab_cache = {}
def pooled(le, part, labels, K):
    p = le["probabilities"]
    pm = p.get(part["id"], 0) + p.get("missing_protection", 0)
    others = max([v for c, v in p.items() if c not in (part["id"], "missing_protection", "ungrounded")] or [0])
    return pm, others, p.get("ungrounded", 0)
tot = {}
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    rows = []
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; st = stages(pred); ev = st.get("evidence_and_reason", {"answers": {}})["answers"]
        labels = {p["id"] for p in PARTS[i]} | {"missing_protection", "ungrounded"}
        K = len(labels); lc = D.location_cut(K)
        new, info = replay(pred, i); dec = info["dec"]
        for q in ev:
            if q.endswith("_support") or q.endswith("_reason"): continue
            rule, part = routed(i)[int(q[1:])]; kk = (rule["id"], part["id"])
            le = ev[q]
            if D.accepted_location(le, labels) is not None: continue
            if D.pair_location(CANDS[i], rule, part, le, labels): continue
            pm, oth, ung = pooled(le, part, labels, K)
            ok = pm >= lc and pm - ung >= D.LOCATION_UNGROUNDED_MARGIN and pm > oth
            rows.append((i, kk, kk in TRUTH[i], ok, round(pm, 2), round(oth, 2), round(ung, 2), rule["basis"], round(dec[kk]["tr"].get("noul") or 0, 2)))
    ok = [r for r in rows if r[3]]
    print(k, "rejected-location keys", len(rows), "pooled-accept", len(ok), "gold", sum(r[2] for r in ok))
    for r in ok: print("   ", r)
