"""FN keys lost at loc_ungrounded / reason_reject: recorded location, support and reason answers vs gold evidence clauses."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
from attrib27 import analyse_pass, clause_ids_of
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    print("=====", k)
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; ex, iss = analyse_pass(pred, i, k[0])
        if ex: continue
        st = stages(pred); new, info = replay(pred, i); dec = info["dec"]
        for x in iss:
            if x["kind"] == "FN" and x["stage"] in ("loc_ungrounded", "reason_reject"):
                kk = tuple(x["key"]); q = [q for q in st["applicability"]["answers"] if qkey(i, q) == kk][0]
                ev = st["evidence_and_reason"]["answers"]
                le = ev[q]; gl = GLAB[i][kk]
                print(i, kk, x["stage"], "K=%d" % (len(PARTS[i]) + 2), "gold ev clauses", clause_ids_of(i, gl["evidence"]), "noul %.2f gate %.2f" % (dec[kk]["tr"]["noul"], dec[kk]["tr"]["p_assess"]))
                print("    loc", {a: round(b, 2) for a, b in le["probabilities"].items() if b >= .02}, "n", le["samples_used"])
                print("    sup", {a: round(b, 2) for a, b in ev[q + "_support"]["probabilities"].items() if b >= .02})
                if q + "_reason" in ev: print("    reason", {a: round(b, 2) for a, b in ev[q + "_reason"]["probabilities"].items()}, "cut", dec[kk]["tr"].get("reason_cut"))
