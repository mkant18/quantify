"""Stable-vs-flipping split of dev-fast failures over the two defects-2.8 passes (offline)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import *
A = json.loads((Path(__file__).resolve().parent / "attribution.json").read_text())
f1 = {r["case"]: r for r in A["devfast_1"]}; f2 = {r["case"]: r for r in A["devfast_2"]}
both = sorted(set(f1) & set(f2)); only = sorted(set(f1) ^ set(f2))
def sigs(r): return sorted((o["kind"], tuple(o["key"] or ()), o["stage"], o["tag"]) for o in r["issues"])
same = [c for c in both if sigs(f1[c]) == sigs(f2[c])]
diff = [c for c in both if c not in same]
print("fast fail pass1", len(f1), "pass2", len(f2), "both", len(both), "one-only", len(only))
print("both, identical issue signature (stable-identical):", len(same), " both but different signature:", len(diff))
def show(c, r1, r2):
    print("\n==", c, cases[c]["kind"], "gold", sorted(TRUTH[c]))
    for nm, r in (("p1", r1), ("p2", r2)):
        if r: print("  ", nm, [(o["kind"], o["key"], o["stage"], o.get("mech"), o.get("margins")) for o in r["issues"]])
for grp, lst in (("SAME", same), ("DIFF", diff), ("ONE", only)):
    print("\n#####", grp)
    for c in lst: show(c, f1.get(c), f2.get(c))
