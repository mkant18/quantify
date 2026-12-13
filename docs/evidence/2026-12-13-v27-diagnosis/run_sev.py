import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
exec(open(str(Path(__file__).resolve().parent / "run_cf.py")).read().split("LIST = [")[0])
for r in (0, .2, .25, .3, .4, .5):
    for fl in ((.2,) if r else (.2,)):
        x = cf("sev ratio %s" % r, sev_ratio=r, sev_floor=fl); print(line("ratio %s floor %s" % (r, fl), x), x["gain_loss"])
for fl in (.1, .3):
    x = cf("floor", sev_ratio=.4, sev_floor=fl); print(line("ratio .4 floor %s" % fl, x), x["gain_loss"])
