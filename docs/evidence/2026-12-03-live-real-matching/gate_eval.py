# Held-out CUAD: effect of the weak-and-rejected gate on the embedding path. Local embeddings, cached specialist answers,
# read-only Supabase centroids. No Vercel, Jev or ScaleDown calls. Needs SUPABASE_POOLER_URL in the environment.
# Mirrors live: nearest family of Legal-BERT's type above the 0.4 floor, and a flag only if that family has estimate rows.
# Not mirrored: int8 Legal-BERT (cached fp32 predictions, 97.4% same label), the 6-word fragment skip, the Cap On
# Liability force-majeure guard, the 40-check cap and failed checks (the cached answers are complete).
import json, os, sys, numpy as np, psycopg
sys.path.insert(0, os.getcwd())
from pipeline.models.bakeoff_cls import frozen_sample
from pipeline.link import patterns
from pipeline.models.embed import get_embedder

B = "data/derived/bakeoff/"
lb, jev, sd = (json.load(open(B + f, encoding="utf-8")) for f in (
    "cls-cuad-encoder_legal-bert-base-cuad-pred.json", "cls-cuad-jev-pred.json", "cls-cuad-scaledown-classify-pred.json"))
texts, gold, _ = frozen_sample("cuad")
assert len(texts) == len(lb) == len(jev) == len(sd)
with psycopg.connect(os.environ["SUPABASE_POOLER_URL"], prepare_threshold=None) as c:
    rows = c.execute("""select p.clause_type, p.centroid::text, exists(select 1 from estimate e where e.pattern_id = p.pattern_id
                        and e.pattern_version = p.version) from clause_pattern p where p.version = 1""").fetchall()
types = np.array([r[0] for r in rows])
has_est = np.array([r[2] for r in rows])
C = np.array([json.loads(r[1]) for r in rows], dtype=np.float32)
C /= np.linalg.norm(C, axis=1, keepdims=True)
V = np.asarray(get_embedder("qwen3-0.6b").embed([patterns.normalise(t) for t in texts]), dtype=np.float32)
V /= np.linalg.norm(V, axis=1, keepdims=True)
S = V @ C.T
FLOOR, TYPICAL = patterns.FLOOR_SIM, patterns.MIN_SIM
fam_types = set(types)
n = len(texts)
best_any = S.max(1)
best_t = np.full(n, -1.0)
est_ok = np.zeros(n, dtype=bool)
for i in range(n):
    if lb[i] in fam_types:
        idx = np.flatnonzero(types == lb[i])
        j = idx[S[i, idx].argmax()]
        best_t[i], est_ok[i] = S[i, j], has_est[j]
flag = (best_any >= FLOOR) & (best_t >= FLOOR) & est_ok
print(f"families {len(types)}, with estimates {has_est.sum()}")
unusual = best_t < TYPICAL
answered = lambda p: bool(p) and p not in ("error", "none", "None")
rejected = np.array([answered(jev[i]) and answered(sd[i]) and jev[i] != lb[i] and sd[i] != lb[i] for i in range(n)])
g = [x if isinstance(x, str) else x[0] for x in gold]
right = np.array([lb[i] == g[i] for i in range(n)])
ins = np.array([g[i] in fam_types for i in range(n)])


def report(name, f):
    print(f"{name:34s} flags {f.sum():4d} | wrong type among flags {(f & ~right).sum() / max(f.sum(), 1):.1%} | "
          f"in-scope recall {(f & right & ins).sum() / ins.sum():.3f} | out-of-scope flagged {(f & ~ins).sum() / max((~ins).sum(), 1):.1%}")


print(f"spans {n}, in scope {ins.sum()}, floor {FLOOR}, typical {TYPICAL}")
report("embedding, no gate", flag)
report("gate on unusual wording only (new)", flag & ~(unusual & rejected))
report("gate on every flag", flag & ~rejected)
d = flag & unusual & rejected
print(f"dropped by new gate: {d.sum()}, of which Legal-BERT was right {(d & right).sum()}")
