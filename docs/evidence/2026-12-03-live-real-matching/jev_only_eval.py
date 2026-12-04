# Held-out CUAD: Legal-BERT accuracy by Jev agreement, and the weak-wording rule with Jev as the only cross-check.
import json, os, sys, numpy as np, psycopg
sys.path.insert(0, os.getcwd())
from pipeline.models.bakeoff_cls import frozen_sample
from pipeline.link import patterns
from pipeline.models.embed import get_embedder

B = "data/derived/bakeoff/"
lb, jev, sd = (json.load(open(B + f, encoding="utf-8")) for f in (
    "cls-cuad-encoder_legal-bert-base-cuad-pred.json", "cls-cuad-jev-pred.json", "cls-cuad-scaledown-classify-pred.json"))
texts, gold, _ = frozen_sample("cuad")
g = [x if isinstance(x, str) else x[0] for x in gold]
n = len(texts)
right = np.array([lb[i] == g[i] for i in range(n)])
ok = lambda p: bool(p) and p not in ("error", "none", "None")
ja = np.array([ok(jev[i]) and jev[i] == lb[i] for i in range(n)])
jd = np.array([ok(jev[i]) and jev[i] != lb[i] for i in range(n)])
sa = np.array([ok(sd[i]) and sd[i] == lb[i] for i in range(n)])
print(f"all spans {n}: Jev agrees {ja.mean():.0%} -> Legal-BERT right {right[ja].mean():.3f}; Jev differs {jd.mean():.0%} -> {right[jd].mean():.3f}")
print(f"  (old) all agree {right[ja & sa].mean():.3f}, Jev only {right[ja & ~sa].mean():.3f}, ScaleDown only {right[~ja & sa & jd].mean():.3f}, both differ {right[jd & ~sa].mean():.3f}")

with psycopg.connect(os.environ["SUPABASE_POOLER_URL"], prepare_threshold=None) as c:
    rows = c.execute("select clause_type, centroid::text from clause_pattern where version=1").fetchall()
types = np.array([r[0] for r in rows]); fam = set(types)
C = np.array([json.loads(r[1]) for r in rows], dtype=np.float32); C /= np.linalg.norm(C, axis=1, keepdims=True)
V = np.asarray(get_embedder("qwen3-0.6b").embed([patterns.normalise(t) for t in texts]), dtype=np.float32)
V /= np.linalg.norm(V, axis=1, keepdims=True)
S = V @ C.T
best_t = np.array([S[i, types == lb[i]].max() if lb[i] in fam else -1 for i in range(n)])
flag = (S.max(1) >= patterns.FLOOR_SIM) & (best_t >= patterns.FLOOR_SIM)
unusual = best_t < patterns.MIN_SIM
ins = np.array([x in fam for x in g])
both_rej = jd & np.array([ok(sd[i]) and sd[i] != lb[i] for i in range(n)])


def report(name, f):
    print(f"{name:40s} flags {f.sum():4d} | wrong type {(f & ~right).sum() / f.sum():.1%} | in-scope recall {(f & right & ins).sum() / ins.sum():.3f} | out-of-scope flagged {(f & ~ins).sum() / (~ins).sum():.1%}")


report("no rule", flag)
report("unusual & Jev+ScaleDown reject (current)", flag & ~(unusual & both_rej))
report("unusual & Jev rejects (Jev only)", flag & ~(unusual & jd))
report("any flag & Jev rejects", flag & ~jd)
