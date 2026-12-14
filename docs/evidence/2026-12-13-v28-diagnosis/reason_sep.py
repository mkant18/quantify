"""Reason-stage separability on keys that reach the reason question (offline, recorded answers)."""
import sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
def auc(pos, neg):
    if not pos or not neg: return None
    w = sum((p > n) + .5 * (p == n) for p in pos for n in neg); return round(w / (len(pos) * len(neg)), 3)
rows = []
for k in [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]:
    for i, p in PRED[k].items():
        new, info = replay(p, i)
        for key, d in info["dec"].items():
            tr = d["tr"]
            if tr.get("p_reason") is None: continue
            rule = RULES[key[0]]
            rows.append(dict(split=k[0], n=k[2], case=i, key=key, basis=rule["basis"], gold=key in TRUTH[i], pr=tr["p_reason"], cut=tr["reason_cut"],
                             loc=d.get("loc"), sup=d.get("sup"), stage=d["stage"], screened=tr["screened"], rej=d["stage"] == "reason_reject", loc_is_key=(d.get("loc") == key[1])))
by = defaultdict(lambda: ([], []))
for r in rows: by[(r["basis"])][0 if r["gold"] else 1].append(r["pr"])
by["ALL"] = ([r["pr"] for r in rows if r["gold"]], [r["pr"] for r in rows if not r["gold"]])
for b, (pos, neg) in by.items(): print("AUC", b, "gold", len(pos), "nongold", len(neg), auc(pos, neg))
print("reason rejects of gold keys:")
for r in rows:
    if r["gold"] and r["rej"]: print(" ", r["split"], r["n"], r["case"], r["key"], r["basis"], "pr %.2f cut %.2f loc %s sup %s screened %s" % (r["pr"], r["cut"], r["loc"], r["sup"], r["screened"]))
# gold keys reaching reason: pass / reject by loc_is_key and sup
import collections
c = collections.Counter((r["basis"], r["gold"], r["rej"], r["sup"] is not None) for r in rows); 
for x, v in sorted(c.items()): print(x, v)
