"""Precision/cost of extending the 2.7 pairwise question to (a) intra-clause (self) unresolved candidates, (b) the EARLIER clause of a pair."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
import pipeline.cross_clause as CC
for k in [("devwide", "cand", 1), ("devfast", "cand", 1), ("devfast", "cand", 2)]:
    out = {"self": [], "earlier": []}
    for i in sorted(IDS[k[0]]):
        pred = PRED[k][i]; st = stages(pred); new, info = replay(pred, i); dec = info["dec"]
        for kk, d in dec.items():
            rule = RULES[kk[0]]
            if rule["basis"] != "drafting" or d["stage"] != "defect_below_cut": continue
            noul = d["tr"].get("noul")
            if noul is None or noul < .10: continue
            mine = [c for c in CC.candidates_for_families(CANDS[i], rule.get("families")) if c.precedence_status == "unresolved"]
            if any(c.clause_a == c.clause_b == kk[1] for c in mine): out["self"].append((i, kk, round(noul, 2), kk in TRUTH[i]))
            if any(c.clause_a == kk[1] and c.clause_b != kk[1] for c in mine): out["earlier"].append((i, kk, round(noul, 2), kk in TRUTH[i]))
    for kind, rows in out.items():
        print(k, kind, "keys asked-if-extended", len(rows), "gold", sum(r[3] for r in rows), rows)
