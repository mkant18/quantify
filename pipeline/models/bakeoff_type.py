"""End-to-end "which clause type, or abstain" bake-off on the CUAD held-out contracts (1,799 spans, 34 labels).

Leak-free: wording families and the kNN index are built from the CUAD *train* contracts only, in memory (the Postgres
families include the test contracts, so scoring against them would be in-sample). Classifier arms reuse the saved per-item
predictions of bakeoff_cls on the same frozen test order, so Jev and ScaleDown cost nothing here.

Two regimes per arm:
  all-34:  every type is indexed; score = share of spans given their gold type (an abstain is wrong).
  demo-7:  only patterns.DEMO_TYPES are indexed; right = gold type when in scope, abstain when out of scope.
Writes derived/bakeoff/type-cuad.json.  CLI: .venv/Scripts/python -I -m pipeline.models.bakeoff_type
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np

from pipeline import config
from pipeline.link import patterns
from pipeline.models import bakeoff_cls, encoder_cls

OUT = config.DATA_DIR / "derived" / "bakeoff"
SAVED = {"legal-bert": "encoder_legal-bert-base-cuad", "roberta-large": "encoder_roberta-large-cuad", "jev": "jev",
         "scaledown": "scaledown-classify", "laya": "laya"}


def score(pred: list[str | None], gold: list[str], indexed: set[str], also: list[set[str]] | None = None) -> dict:
    """pred None = abstain. A prediction outside `indexed` is an abstain (the system has no family to show for it).
    right = gold type when gold is indexed, abstain when it is not. `also`: every gold label of the same text (CUAD is
    multi-label), for the lenient rate."""
    pred = [p if p in indexed else None for p in pred]
    ins = [i for i, g in enumerate(gold) if g in indexed]
    outs = [i for i, g in enumerate(gold) if g not in indexed]
    hit = sum(pred[i] == gold[i] for i in ins)
    held = sum(pred[i] is None for i in outs)
    r = {"right": (hit + held) / len(gold), "in_scope_right": hit / len(ins) if ins else None,
         "in_scope_wrong_type": sum(pred[i] not in (None, gold[i]) for i in ins) / len(ins) if ins else None,
         "in_scope_abstain": sum(pred[i] is None for i in ins) / len(ins) if ins else None,
         "out_of_scope_false_flag": 1 - held / len(outs) if outs else None, "n": len(gold), "n_in_scope": len(ins)}
    if also:
        r["right_lenient"] = (sum(pred[i] in also[i] for i in ins) + held) / len(gold)
    return r


def _embed(name: str, texts: list[str], embedder) -> np.ndarray:
    f = OUT / f"type-cuad-emb-{name}.npy"
    if f.exists() and len(v := np.load(f)) == len(texts):
        return v
    v = np.vstack([embedder.embed([patterns.normalise(t) for t in texts[i:i + 128]]) for i in range(0, len(texts), 128)]).astype(np.float32)
    np.save(f, v)
    return v


def centroids(vecs: np.ndarray, labs: list[str], types, threshold=0.25, min_size=3) -> tuple[np.ndarray, list[str]]:
    """Same recipe as patterns.build: per type, average-linkage cut, families of at least min_size."""
    cen, typ = [], []
    for t in types:
        v = vecs[[i for i, l in enumerate(labs) if l == t]]
        if not len(v):
            continue
        cl = patterns.cluster(v, threshold)
        for c in set(cl.tolist()):
            m = v[cl == c]
            if len(m) >= min_size:
                x = m.mean(0)
                cen.append(x / np.linalg.norm(x))
                typ.append(t)
    return np.array(cen), typ


def knn(sims: np.ndarray, labs: list[str], k: int) -> list[str]:
    """Similarity-weighted vote of the k nearest train clauses."""
    top = np.argpartition(-sims, k - 1, axis=1)[:, :k]
    out = []
    for row, idx in zip(sims, top):
        w = Counter()
        for j in idx:
            w[labs[j]] += float(row[j])
        out.append(w.most_common(1)[0][0])
    return out


def vote(arms: list[list[str | None]]) -> list[str | None]:
    """Plurality across arms; ties go to the earliest arm listed."""
    out = []
    for ps in zip(*arms):
        c = Counter(p for p in ps if p)
        best = max(c.values())
        out.append(next(p for p in ps if p and c[p] == best))
    return out


def main():
    from pipeline.models.embed import get_embedder
    tr_t, tr_l = encoder_cls.load_dataset("cuad", "train")
    te_t, te_l, _ = bakeoff_cls.frozen_sample("cuad")
    types = encoder_cls.label_names("cuad")
    emb = get_embedder("qwen3-0.6b")
    tr_v, te_v = _embed("train", tr_t, emb), _embed("test", te_t, emb)
    sims = te_v @ tr_v.T
    by_text: dict[str, set[str]] = {}
    for t, l in zip(te_t, te_l):
        by_text.setdefault(t, set()).add(l)
    also = [by_text[t] for t in te_t]

    arms: dict[str, dict[str, list]] = {"all-34": {}, "demo-7": {}}
    extra: dict[str, dict] = {}
    saved = {k: json.loads((OUT / f"cls-cuad-{v}-pred.json").read_text("utf-8")) for k, v in SAVED.items()
             if (OUT / f"cls-cuad-{v}-pred.json").exists()}
    for scope, idx_types in (("all-34", types), ("demo-7", patterns.DEMO_TYPES)):
        cen, ctyp = centroids(tr_v, tr_l, idx_types)
        cs = te_v @ cen.T
        near = [ctyp[i] for i in cs.argmax(1)]
        best = cs.max(1)
        a = arms[scope]
        # Sweep of the abstain cut (tuned on test: shows the trade-off, not a calibrated pick).
        extra[scope] = {"cut_sweep": {f"{c:.2f}": score([n if s >= c else None for n, s in zip(near, best)], te_l, set(idx_types))
                                      for c in (0.4, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8)}}
        ct, ins = np.array(ctyp), np.array([g in idx_types for g in te_l])
        for enc in ("legal-bert", "roberta-large"):  # the encoder names the type; is there a family of that type to show?
            if enc in saved:
                within = np.array([cs[i, ct == p].max() if (ct == p).any() else -1.0 for i, p in enumerate(saved[enc])])
                ok = np.array([p == g for p, g in zip(saved[enc], te_l)])
                extra[scope][f"{enc} type, then family within type"] = {
                    "in_scope_type_right": float(ok[ins].mean()), "right_with_family_at_0.6": float((ok & (within >= 0.6))[ins].mean()),
                    "right_with_family_at_0.5": float((ok & (within >= 0.5))[ins].mean()),
                    "right_with_any_family": float((ok & (within > -1))[ins].mean())}
        a["family, no cut"] = near
        a["family, cut 0.6 (old demo)"] = [n if s >= patterns.MIN_SIM else None for n, s in zip(near, best)]
        if "legal-bert" in saved:  # the shipped guard: abstain when the encoder names a type with no family
            a["family, cut 0.6 + guard (current)"] = [None if (n is None or (e != n and e not in idx_types)) else n
                                                      for n, e in zip(a["family, cut 0.6 (old demo)"], saved["legal-bert"])]
        for k in (1, 10):
            a[f"kNN k={k} over train clauses"] = knn(sims, tr_l, k)
        a.update(saved)
        k10 = a["kNN k=10 over train clauses"]
        if {"roberta-large", "legal-bert", "jev", "scaledown"} <= saved.keys():
            a["vote: roberta + kNN10 + jev"] = vote([saved["roberta-large"], k10, saved["jev"]])
            a["vote: roberta + legal-bert + kNN10 (local only)"] = vote([saved["roberta-large"], saved["legal-bert"], k10])
            a["vote: roberta + legal-bert + kNN10 + jev + scaledown"] = vote(
                [saved["roberta-large"], saved["legal-bert"], k10, saved["jev"], saved["scaledown"]])
    res = {"n_train": len(tr_t), "n_test": len(te_t), "multi_label_share": sum(len(s) > 1 for s in also) / len(also),
           **{scope: {name: score(p, te_l, set(types if scope == "all-34" else patterns.DEMO_TYPES), also) for name, p in a.items()}
              for scope, a in arms.items()}}
    res["extra"] = extra
    (OUT / "type-cuad.json").write_text(json.dumps(res, indent=1), "utf-8")
    print(f"train {len(tr_t)}  test {len(te_t)}  spans whose text has more than one gold label: {res['multi_label_share']:.3f}")
    for scope in arms:
        print(f"\n{scope}: right | lenient | in-scope right / wrong type / abstain | out-of-scope false flag")
        for name, m in sorted(res[scope].items(), key=lambda kv: -kv[1]["right"]):
            f = lambda x: "  n/a" if x is None else f"{x:.3f}"
            print(f"  {name:52} {m['right']:.3f} | {m['right_lenient']:.3f} | {f(m['in_scope_right'])} / {f(m['in_scope_wrong_type'])} / "
                  f"{f(m['in_scope_abstain'])} | {f(m['out_of_scope_false_flag'])}")
        for name, m in extra[scope].items():
            if name == "cut_sweep":
                print("  family matcher by cut (in-scope right / out-of-scope false flag): " + "  ".join(
                    f"{c}: {v['in_scope_right']:.3f}/{f(v['out_of_scope_false_flag'])}" for c, v in m.items()))
            else:
                print(f"  {name}: " + "  ".join(f"{k} {v:.3f}" for k, v in m.items()))


if __name__ == "__main__":
    main()
