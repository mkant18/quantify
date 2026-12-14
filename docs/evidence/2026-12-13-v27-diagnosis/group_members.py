"""Members of every multi-rule same-clause group that the select stage left standing (decision None): features vs gold."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
rows = []
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; st = stages(pred); rs = st.get("rule_selection", {}).get("answers", {})
        new, info = replay(pred, i); dec = info["dec"]
        for a, v in rs.items():
            if v.get("decision") is not None: continue
            cid = a[len("select_"):]
            for r in [x for x in v["probabilities"] if x != SEV]:
                kk = (r, cid); d = dec[kk]; tr = d["tr"]
                pres = new_status = [f for f in new["findings"] if (f["rule_id"], f["clause_id"]) == kk][0]["status"]
                rows.append((k[0][3:], k[2], i, kk, kk in TRUTH[i], pres, round(v["probabilities"][r], 2), round(tr.get("p_assess") or 0, 2), round(tr.get("noul") or 0, 2), round(tr.get("p_reason") or 0, 2), round(d["strength"], 2), round(tr.get("loc_ptop") or 0, 2), RULES[r]["basis"]))
print("split n case key gold final selmass gate noul reason strength loc basis")
for r in sorted(rows, key=lambda r: (r[0], r[2], r[1])): print(*r)
