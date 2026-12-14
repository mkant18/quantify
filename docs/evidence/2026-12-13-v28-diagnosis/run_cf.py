"""defects-2.9 single-knob counterfactual replays over the recorded defects-2.8 passes. Offline."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *
HERE = Path(__file__).resolve().parent
CANDP = [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]
REC = {k: {i for i in PRED[k] if recorded_exact(k, i)} for k in CANDP}
def exact_sets(cfg):
    out = {}
    for k in CANDP:
        s = set(); unk = set()
        for i, p in PRED[k].items():
            new, info = replay(p, i, cfg)
            if info["unknown"]:
                unk.add(i)
                if recorded_exact(k, i): s.add(i)
            elif score_case(new, i)[0]: s.add(i)
        out[k] = (s, unk)
    return out
def cf(name, **kw):
    cfg = dict(DEFAULT, **kw); r = evaluate(cfg); es = exact_sets(cfg); gl = {}
    for sp in ("devfast", "devwide"):
        ks = [k for k in CANDP if k[0] == sp]
        gl[sp] = dict(gained=sum(len(es[k][0] - REC[k]) for k in ks) / len(ks), lost=sum(len(REC[k] - es[k][0]) for k in ks) / len(ks))
    return dict(name=name, cfg={a: str(b) for a, b in kw.items()}, devfast=r["devfast"], devwide=r["devwide"], gain_loss=gl)
LIST = [
 ("recorded 2.8 (replay at defaults)", {}),
 ("keyed clause span in evidence (2.9)", dict(key_span=True)),
 ("reason cut .45", dict(reason_cut=.45)),
 ("reason cut .40", dict(reason_cut=.40)),
 ("reason cut .35", dict(reason_cut=.35)),
 ("dedupe policy pair_first", dict(dedupe_policy="pair_first")),
 ("dedupe policy earlier", dict(dedupe_policy="earlier")),
 ("dedupe margin 0", dict(dedupe_margin=0)),
 ("defect cut .45", dict(defect_cut=.45)),
 ("select laggard off", dict(sev_ratio=0.0)),
]
if len(sys.argv) > 1: LIST = [x for x in LIST if any(a in x[0] for a in sys.argv[1:])]
res = []
for name, kw in LIST:
    res.append(cf(name, **kw)); print(line(name[:46], res[-1]), "gl", res[-1]["gain_loss"], flush=True)
(HERE / "counterfactuals.json").write_text(json.dumps(res, indent=1))
