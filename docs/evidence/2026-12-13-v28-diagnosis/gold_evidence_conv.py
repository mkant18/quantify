"""Gold evidence convention on dev-fast/dev-wide (tune gold only): does gold evidence include the key clause?"""
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attrib27 import *
C = Counter(); ex = []
for i in sorted(ALL):
    for (r, c), l in GLAB[i].items():
        if l["status"] != "present": continue
        gc = sorted({p["id"] for p in PARTS[i] for e in l["evidence"] if p["start"] <= e["start"] < e["end"] <= p["end"]})
        rule = RULES[r]
        cat = "incl_key" if c in gc else "excl_key"
        n = "single" if len(gc) == 1 else "multi"
        C[(rule["basis"], cat, n)] += 1
        if cat == "excl_key": ex.append((i, r, c, gc))
for k, v in sorted(C.items()): print(k, v)
print(ex)
