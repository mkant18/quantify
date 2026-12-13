"""defects-2.7 stage attribution (offline, zero model calls). Writes attribution.json; prints cluster tables."""
from __future__ import annotations
import json, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
from attrib27 import analyse_pass, cluster_tag
HERE = Path(__file__).resolve().parent
CANDP = [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]
print(self_check())
rec = {k: sum(score_case(PRED[k][i], i)[0] for i in IDS[k[0]]) for k in CANDP}
print("recorded exact", rec)
attrib, counts = {}, {}
for k in CANDP:
    rows = []
    for i in sorted(IDS[k[0]]):
        ex, issues = analyse_pass(PRED[k][i], i, k[0])
        if ex: continue
        rows.append(dict(case=i, kind=cases[i]["kind"], issues=[dict(kind=x["kind"], key=list(x["key"]) if x["key"] else None, stage=x["stage"], tag=cluster_tag(x),
            mech=x.get("mech"), margins=x.get("margins"), tr={a: b for a, b in (x.get("tr") or {}).items() if isinstance(b, (int, float, str, bool, type(None)))}) for x in issues]))
    name = "%s_%d" % (k[0], k[2]); attrib[name] = rows
    c = collections.Counter(o["tag"] for r in rows for o in r["issues"]); counts[name] = c
def ladder(rows):
    need = {r["case"]: {o["tag"] for o in r["issues"]} for r in rows}
    sole = collections.Counter(); anyc = collections.Counter()
    for c, t in need.items():
        for x in t: anyc[x] += 1
        if len(t) == 1: sole[next(iter(t))] += 1
    return sole, anyc
tags = sorted({t for c in counts.values() for t in c}, key=lambda t: -counts["devwide_1"].get(t, 0))
sw, aw = ladder(attrib["devwide_1"]); sf, af = ladder(attrib["devfast_1"]); sf2, af2 = ladder(attrib["devfast_2"])
print("| tag | devwide issues | sole | devfast1 issues | sole | devfast2 issues | sole |")
for t in tags:
    print("| %s | %d | %d | %d | %d | %d | %d |" % (t, counts["devwide_1"].get(t, 0), sw.get(t, 0), counts["devfast_1"].get(t, 0), sf.get(t, 0), counts["devfast_2"].get(t, 0), sf2.get(t, 0)))
(HERE / "attribution.json").write_text(json.dumps(attrib, indent=1, default=str))
