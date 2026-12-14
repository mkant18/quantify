"""Wrong-evidence cases: gold evidence clauses vs predicted evidence clauses, plus rule fields (offline)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attrib27 import *
rows = []
for k in [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]:
    for i in sorted(IDS[k[0]]):
        ex, issues = analyse_pass(PRED[k][i], i, k[0])
        for x in issues:
            if x["kind"] == "WRONG_EVIDENCE":
                key = x["key"]; r = RULES[key[0]]
                tr = x["tr"]
                print(k[0], k[2], i, key, "basis", r["basis"], "fam", sorted(r["families"]), "pred", x["pred_clauses"], "gold", x["gold_clauses"],
                      "loc", tr.get("loc_decided"), "sup", tr.get("support"), "pairg", tr.get("pair_grounded"))
