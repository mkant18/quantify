"""List every FP rule-swap / sibling case with gold, predicted keys, strengths, and the recorded rule_selection / prune outcome."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
from attrib27 import analyse_pass
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    print("=====", k)
    for i in sorted(IDS[k[0]]):
        ex, iss = analyse_pass(PRED[k][i], i, k[0])
        if ex: continue
        fps = [x for x in iss if x["kind"] == "FP" and x["mech"] in ("rule_swap_same_clause", "sibling_rule_same_clause", "anchor_swap")]
        if not fps: continue
        pred = PRED[k][i]; st = stages(pred); new, info = replay(pred, i); dec = info["dec"]
        print(i, "gold", sorted(TRUTH[i]), "pred", sorted(x for x, f in {(f["rule_id"], f["clause_id"]): f for f in pred["findings"]}.items() if f["status"] == "present"))
        for x in iss:
            kk = tuple(x["key"]) if x["key"] else None
            d = dec.get(kk, {})
            print("   ", x["kind"], x.get("mech") or x["stage"], kk, "strength=%s" % (round(d.get("strength", 0), 3)), "fams", sorted(FAMILIES.get(kk[0], [])) if kk else "")
        rs = st.get("rule_selection", {}).get("answers", {})
        for a, v in rs.items(): print("    select", a, {x: round(p, 2) for x, p in v["probabilities"].items()}, "choice", v["choice"], "decision", v.get("decision"))
        cs = st.get("consolidation", {})
        if cs.get("answers"): print("    consol", cs["answers"])
