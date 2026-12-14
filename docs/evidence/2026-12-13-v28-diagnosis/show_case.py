import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attrib27 import *
for i in sys.argv[1:]:
    c = cases[i]
    print("=====", i, c["kind"], "gold", [(k, [e["start"] for e in l["evidence"]]) for k, l in GLAB[i].items() if l["status"] == "present"])
    print("BRIEF", str(c.get("brief"))[:300])
    for p in PARTS[i]:
        print(" ", p["id"], c["text"][p["start"]:p["end"]].replace("\n", " ")[:600])
    p = PRED[("devfast", "cand", 1)].get(i)
    if p:
        st = stages(p); ev = st.get("evidence_and_reason", {"answers": {}})["answers"]
        for q, a in ev.items():
            if q.endswith("_support") or q.endswith("_reason"): continue
            r, pt = routed(i)[int(q[1:])]
            top = sorted(a["probabilities"].items(), key=lambda x: -x[1])[:3]
            print("  LOC", r["id"], pt["id"], top)
