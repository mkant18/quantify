"""How did the two 2.7 model-answered promotions perform, and how big is the gate-NA band?"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    npair = pprom = pgold = 0; nprobe = prom = promgold = 0; band = []; 
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; st = stages(pred); new, info = replay(pred, i); dec = info["dec"]
        pa = st.get("defects_pair", {"answers": {}})["answers"]
        for q, a in pa.items():
            npair += 1; key = qkey(i, q[:-5]); d = dec[key]
            if d["tr"].get("pair_promoted"):
                pprom += 1
                fin = {(f["rule_id"], f["clause_id"]): f["status"] for f in new["findings"]}[key]
                pgold += (key in TRUTH[i] and fin == "present")
                print("  pair-promoted", i, key, "p_first %.2f p_pair %.2f" % (st["defects"]["answers"][q[:-5]]["noul"], a["noul"]), "gold" if key in TRUTH[i] else "NOT-gold", "final", fin, d["stage"])
        for q in st.get("defects", {}).get("probes", []):
            nprobe += 1; key = qkey(i, q); d = dec[key]
            if d["stage"] not in ("gate_probe_ic", "gate_probe_absent"):
                prom += 1; print("  probe-promoted", i, key, d["stage"], "gold" if key in TRUTH[i] else "NOT-gold", "gate %.2f noul %.2f" % (d["tr"]["p_assess"], d["tr"]["noul"]))
        for q, g in st["applicability"]["answers"].items():
            p = g["probabilities"]; key = qkey(i, q)
            if g["decision"] == "absent" and .25 <= p["assessable"] < .5: band.append((key in TRUTH[i], RULES[key[0]]["basis"]))
    print(k, "pair asked", npair, "promoted", pprom, "(final present&gold %d)" % pgold, "| probes", nprobe, "promoted", prom, "| gate-NA band [.25,.5): %d keys, gold %d" % (len(band), sum(b[0] for b in band)))
