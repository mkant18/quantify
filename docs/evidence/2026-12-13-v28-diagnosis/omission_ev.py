import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attrib27 import *
C = Counter()
for i in sorted(ALL):
    n = len(PARTS[i])
    for (r, c), l in GLAB[i].items():
        if l["status"] != "present": continue
        gc = {p["id"] for p in PARTS[i] for e in l["evidence"] if p["start"] <= e["start"] < e["end"] <= p["end"]}
        C[(RULES[r]["basis"], "all_clauses" if len(gc) == n and n > 1 else ("single" if len(gc) == 1 else "multi_part"), n > 1)] += 1
for k, v in sorted(C.items()): print(k, v)
