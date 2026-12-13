"""Remaining FN:defect_below_cut keys of the 2.7 passes: why did the 2.7 pairwise question not rescue them?"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
from attrib27 import analyse_pass
import pipeline.cross_clause as CC
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    print("=====", k)
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; ex, iss = analyse_pass(pred, i, k[0])
        if ex: continue
        st = stages(pred); new, info = replay(pred, i); dec = info["dec"]
        for x in iss:
            if x["kind"] == "FN" and x["stage"] == "defect_below_cut":
                kk = tuple(x["key"]); rule = RULES[kk[0]]; q = [q for q in st["applicability"]["answers"] if qkey(i, q) == kk][0]
                part = BYID[i][kk[1]]
                mine = [c for c in CC.candidates_for_families(CANDS[i], rule.get("families"))]
                role = [("%s>%s %s" % (c.clause_a, c.clause_b, c.precedence_status)) for c in mine]
                asked = (q + "_pair") in st.get("defects_pair", {"answers": {}})["answers"]
                pq = D.compile_pair_prompt(CANDS[i], rule, part, PARTS[i])
                print(i, kk, rule["basis"], "noul %.2f gate %.2f" % (dec[kk]["tr"]["noul"], dec[kk]["tr"]["p_assess"]), "cands", role, "pair_prompt" if pq else "no-pair-prompt", "ASKED" if asked else "")
