import sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
F = {}
for n in (1, 2):
    k = ("devfast", "cand", n); F[n] = set()
    for i, p in PRED[k].items():
        new, info = replay(p, i, dict(DEFAULT, key_span=True))
        if not score_case(new, i)[0]: F[n].add(i)
print("2.9 replay dev-fast fails p1", len(F[1]), "p2", len(F[2]), "both", len(F[1] & F[2]), "one-only", len(F[1] ^ F[2]), sorted(F[1] ^ F[2]))
