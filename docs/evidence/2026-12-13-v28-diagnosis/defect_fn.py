import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attrib27 import *
for k in [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]:
    for i in sorted(IDS[k[0]]):
        ex, issues = analyse_pass(PRED[k][i], i, k[0])
        for x in issues:
            if x["kind"] == "FN" and x["stage"] in ("defect_below_cut", "loc_ungrounded"):
                tr = x["tr"]; cands = [(c.clause_a, c.clause_b, c.precedence_status) for c in D.cross_clause.candidates_for_families(CANDS[i], RULES[x["key"][0]]["families"])]
                print(k[0], k[2], i, x["key"], x["stage"], x["basis"], "A %.2f noul %s pair_p %s ptop %s top %s ptarget %s cands %s" % (tr.get("p_assess", 0), tr.get("noul"), tr.get("pair_p"), tr.get("loc_ptop"), tr.get("loc_top"), tr.get("p_target"), cands))
