"""Gate-NA false negatives: gate probabilities and clause text (offline)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attrib27 import *
for k in [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]:
    for i in sorted(IDS[k[0]]):
        ex, issues = analyse_pass(PRED[k][i], i, k[0])
        for x in issues:
            if x["kind"] == "FN" and x["stage"] in ("gate_na", "gate_abstain_absent", "gate_probe_ic"):
                tr = x["tr"]
                print(k[0], k[2], i, x["key"], x["stage"], x["basis"], "A %.2f NA %.2f IC %.2f n=%s" % (tr.get("p_assess", 0), tr.get("p_na", 0), tr.get("p_ic", 0), tr.get("gate_n")))
