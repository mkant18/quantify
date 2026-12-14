"""Counterfactual evaluation over recorded answers (offline replay)."""
from __future__ import annotations
from replay27 import *

CAND = [("devfast", 1), ("devfast", 2), ("devwide", 1)]
_REC = {}


def recorded_exact(k, i):
    if (k, i) not in _REC:
        _REC[(k, i)] = score_case(PRED[k][i], i)[0]
    return _REC[(k, i)]


def evaluate(cfg, oracle_too=True):
    """-> {split: {'strict': mean exact over cand passes, 'oracle': ..., 'unknown_cases': mean, 'per_pass': [...]}}"""
    res = {}
    for split in ("devfast", "devwide"):
        passes = [(split, "cand", n) for (s, n) in CAND if s == split]
        per = []
        for k in passes:
            ex_s = ex_o = unk = 0
            for i, p in PRED[k].items():
                new, info = replay(p, i, cfg)
                if info["unknown"]:
                    unk += 1
                    ex_s += recorded_exact(k, i)
                    new_o, _ = replay(p, i, cfg, oracle=True)
                    ex_o += score_case(new_o, i)[0]
                else:
                    e = score_case(new, i)[0]
                    ex_s += e; ex_o += e
            n = len(PRED[k])
            per.append(dict(strict=ex_s, oracle=ex_o, unknown_cases=unk, n=n))
        res[split] = dict(per_pass=per, strict_pct=round(100 * sum(x["strict"] for x in per) / sum(x["n"] for x in per), 1),
                          oracle_pct=round(100 * sum(x["oracle"] for x in per) / sum(x["n"] for x in per), 1),
                          unknown_cases=sum(x["unknown_cases"] for x in per) / len(per))
    return res


def line(name, r):
    return f"{name:46s} fast {r['devfast']['strict_pct']:5.1f} (or {r['devfast']['oracle_pct']:5.1f}, unk {r['devfast']['unknown_cases']:.0f})  wide {r['devwide']['strict_pct']:5.1f} (or {r['devwide']['oracle_pct']:5.1f}, unk {r['devwide']['unknown_cases']:.0f})"
