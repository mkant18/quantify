"""For every select_rules group the model answered 'several_distinct' (decision None), list each member rule's own select mass and whether
the member is a gold-present key. Offline, recorded answers only."""
from __future__ import annotations
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
rows = []
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; st = stages(pred)
        rs = st.get("rule_selection", {}).get("answers", {})
        if not rs: continue
        new, info = replay(pred, i); dec = info["dec"]
        pres = {kk for kk, d in dec.items() if d["status"] == "present"}
        # the recorded groups: reconstruct from the recorded answer keys
        for a, v in rs.items():
            cid = a[len("select_"):]
            members = [r for r in v["probabilities"] if r != SEV]
            mx = max(v["probabilities"][r] for r in members)
            for r in members:
                rows.append(dict(split=k[0], n=k[2], case=i, clause=cid, rule=r, mass=v["probabilities"][r], sev=v["probabilities"][SEV], ratio=v["probabilities"][r] / mx if mx else 0,
                                 gold=(r, cid) in TRUTH[i], chosen=v["choice"], decided=v.get("decision"), members=len(members)))
json.dump(rows, open(Path(__file__).resolve().parent / "select_members.json", "w"), indent=0)
sev = [r for r in rows if r["decided"] is None]
print("groups answered several_distinct / no pick:", len({(r['split'], r['n'], r['case'], r['clause']) for r in sev}), "members", len(sev), "gold members", sum(r["gold"] for r in sev))
for thr in (.1, .15, .2, .25, .3, .4, .5):
    for sp in ("devwide", "devfast"):
        s = [r for r in sev if r["split"] == sp]
        drop = [r for r in s if r["ratio"] < thr]
        print("ratio<%.2f %s: drop %d (gold %d, nongold %d) of %d" % (thr, sp, len(drop), sum(r["gold"] for r in drop), sum(not r["gold"] for r in drop), len(s)))
