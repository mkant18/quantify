"""defects-2.7 counterfactual replays of post-answer logic (single knobs). Offline."""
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
 ("recorded 2.7 (replay at defaults)", {}),
 ("pairwise question off (answers ignored)", dict(pair_q=False)),
 ("probe promotion off (promote_noul 1.01)", dict(promote_noul=1.01)),
 ("probe defect_absent_cut .5", dict(defect_absent_cut=.5)),
 ("unscreened drafting reason cut .98", dict(unscreened_cut=.98)),
 ("unscreened drafting reason cut .90 (2.6 value)", dict(unscreened_cut=.90)),
 ("pair-mass grounding off", dict(pair=False)),
 ("select_rules off (harmful)", dict(select=False)),
 ("dedupe_margin 0", dict(dedupe_margin=0)),
 ("dedupe_margin .3", dict(dedupe_margin=.3)),
 ("defect cut .6", dict(defect_cut=.6)),
 ("reason cut .6", dict(reason_cut=.6)),
 ("select_policy strength_all", dict(select_policy="strength_all")),
 ("support_relax (reason keeps if location same)", dict(support_relax=True)),
 ("loc margin .10", dict(loc_margin=.10)),
 ("loc margin .20", dict(loc_margin=.20)),
 ("consolidate back on (2.6)", dict(consolidate=True)),
]
res = []
for name, kw in LIST:
    res.append(cf(name, **kw)); print(line(name[:46], res[-1]), "gl", res[-1]["gain_loss"])
(HERE / "counterfactuals.json").write_text(json.dumps(res, indent=1))
