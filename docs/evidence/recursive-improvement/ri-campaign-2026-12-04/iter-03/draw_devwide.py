"""Draw a ~300-case tuning set ("dev-wide") from the reserve, whole scenarios, by sha256(salt + scenario_id).
Approved by Michael 2026-12-06 ("Pick A"). Writes the new splits.json to argv[1] (repo copy is not touched).
Usage (repo root): python draw_devwide.py <out-splits.json>"""
import hashlib, json, sys
from collections import Counter, defaultdict
from pipeline.eval import gate
from pipeline.eval.common import ROOT

SALT, TARGET = "dev-wide-2026-12-06:", 300
path = gate.EVIDENCE / "splits.json"
splits = json.loads(path.read_text(encoding="utf-8"))
reserve = splits["ids"]["reserve"]
cases, _ = gate.select(ROOT, reserve)
by_scn = defaultdict(list)
for c in cases:
    by_scn[c["scenario_id"]].append(c)
picked = []
for scn in sorted(by_scn, key=lambda s: hashlib.sha256((SALT + s).encode()).hexdigest()):
    if len(picked) >= TARGET:
        break
    picked += by_scn[scn]
ids = {c["id"] for c in picked}
assert len(ids) == len(picked) and ids <= set(reserve)
assert not {c["scenario_id"] for c in picked} & {c["scenario_id"] for c in cases if c["id"] not in ids}, "scenario split across sets"
splits["ids"]["dev-wide"] = [i for i in reserve if i in ids]
splits["ids"]["reserve"] = [i for i in reserve if i not in ids]
kinds = lambda cs: dict(Counter(c["kind"] for c in cs))
splits["counts"]["dev-wide"] = kinds(picked)
splits["counts"]["reserve"] = kinds([c for c in cases if c["id"] not in ids])
splits["dev_wide_drawn"] = {"by": f"sha256('{SALT}' + scenario_id), whole scenarios, first >= {TARGET} cases",
                            "approved": "Michael, 2026-12-06, 'Pick A'", "use": "tuning only (iteration 03)"}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(splits, indent=1) + "\n")
print(len(ids), splits["counts"]["dev-wide"], "reserve left", len(splits["ids"]["reserve"]))
