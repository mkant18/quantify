"""Residual non-exact cases after the 2.9 evidence change (replay), by pass."""
import sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
for k in [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]:
    wrong = []; fail = 0
    for i, p in PRED[k].items():
        new, info = replay(p, i, dict(DEFAULT, key_span=True))
        ex, det = score_case(new, i)
        fail += not ex
        for w in det["wrong_evidence"]: wrong.append((i, tuple(w)))
    print(k, "fail", fail, "of", len(PRED[k]), "wrong_evidence remaining", wrong)
