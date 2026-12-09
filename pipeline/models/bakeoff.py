"""Embedder bake-off (doc 11) without lawyer labels, on ALEA same-diff and ACORD.

Run: .venv/Scripts/python -I -m pipeline.models.bakeoff --backends qwen3-0.6b,bge-m3 [--limit 500]
     .venv/Scripts/python -I -m pipeline.models.bakeoff --all-available
     .venv/Scripts/python -I -m pipeline.models.bakeoff --gen-triples anthropic --n 100   # keyed; writes triples.jsonl
Results: DATA_DIR/derived/bakeoff/<backend>.json. Deviations from the design are listed in docs/setup/bakeoff-results.md.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import zipfile

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import adjusted_rand_score, average_precision_score, ndcg_score, roc_auc_score

from pipeline import config
from pipeline.models.embed import embedder_status, get_embedder
from pipeline.models.interfaces import BackendUnavailable, llm_json

OUT = config.DATA_DIR / "derived" / "bakeoff"
ALEA = config.raw_dir("alea") / "alea-clause-same-diff" / "data" / "train-00000-of-00001.parquet"
ACORD_ZIP = config.raw_dir("acord") / "ACORD Dataset & ReadMe.zip"
ACORD_PFX = "ACORD Dataset & ReadMe (external)/"


# ---------- data ----------
def squash(t: str) -> str:
    """--norm: collapse whitespace and straighten quotes (what an ingest step would do). Case and digits untouched."""
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"')):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()



def load_alea(limit: int | None = None, seed: int = 0):
    """(pairs, triples). Each group_id holds one Same and one Different compare row (summarize rows repeat them, so are dropped).
    pairs: a, b, same, ttype, ident, gid. triples (synthetic number edits only): x, y (Same twin of x), y_edit, trivial (x == y as filed)."""
    d = pd.read_parquet(ALEA, columns=["kind", "label", "gold", "group_id"])
    d = d[d.kind == "compare"]
    gids = sorted(d.group_id.unique())
    if limit:  # sample whole groups so every Different keeps its Same twin
        gids = list(np.random.default_rng(seed).permutation(gids)[: max(1, limit // 2)])
        d = d[d.group_id.isin(gids)]
    rows, trip, by = [], [], {}
    for gid, label, gold in zip(d.group_id, d.label, d.gold):
        g = json.loads(gold)
        rows.append({"a": g["clause_a"], "b": g["clause_b"], "same": label == "Same", "ttype": g["ttype"],
                     "ident": g["clause_a"] == g["clause_b"], "gid": gid})
        by.setdefault(gid, {})[label] = g
    for gid, r in by.items():
        di, sa = r.get("Different"), r.get("Same")
        if di and sa and di["ttype"] == "synth_num":
            x, edited = (di["clause_a"], di["clause_b"]) if di["edited_side"] == "B" else (di["clause_b"], di["clause_a"])
            if x in (sa["clause_a"], sa["clause_b"]):
                y = sa["clause_b"] if x == sa["clause_a"] else sa["clause_a"]
                trip.append({"x": x, "y": y, "y_edit": edited, "trivial": x == y})
    return pd.DataFrame(rows), pd.DataFrame(trip, columns=["x", "y", "y_edit", "trivial"])


def load_acord(limit: int | None = None, split: str = "test"):
    """(queries {id: text}, corpus {id: text}, qrels {qid: {cid: grade}}). Read in memory from the zip; nothing extracted."""
    with zipfile.ZipFile(ACORD_ZIP) as z:
        jl = lambda n: [json.loads(l) for l in z.read(ACORD_PFX + n).decode("utf-8").splitlines() if l.strip()]
        qs = {q["_id"]: q["text"] for q in jl("queries.jsonl")}
        corpus = {c["_id"]: c["text"] for c in jl("corpus.jsonl")}
        qrels: dict[str, dict[str, int]] = {}
        for l in z.read(f"{ACORD_PFX}qrels/{split}.tsv").decode("utf-8").splitlines()[1:]:
            q, c, s = l.strip().split("\t")
            qrels.setdefault(q, {})[c] = int(s)
    qrels = {q: r for q, r in qrels.items() if q in qs and any(v > 0 for v in r.values())}
    if limit:  # quick run: first few queries, and only their judged clauses as the corpus
        qrels = dict(list(qrels.items())[:max(1, limit // 10)])
        keep = {c for r in qrels.values() for c in r}
        corpus = {c: t for c, t in corpus.items() if c in keep}
    return {q: qs[q] for q in qrels}, corpus, qrels


# ---------- metrics (pure: take arrays, no model) ----------
def cos_pairs(ea: np.ndarray, eb: np.ndarray) -> np.ndarray:
    return (ea * eb).sum(1)


def pair_metrics(sim: np.ndarray, same: np.ndarray, ttype: np.ndarray, ident: np.ndarray) -> dict:
    """AP with Same as the positive class; byte-identical Same pairs (cosine 1 by construction) are excluded from the headline numbers.
    nonident_all: every Different vs non-identical Same; _synth / _real restrict the Different side. pair_base_rate_nonident = AP of a random scorer."""
    keep = ~ident

    def ap(m):
        m = m & keep
        return float(average_precision_score(same[m], sim[m])) if same[m].any() and (~same[m]).any() else None

    synth, real = (ttype == "synth_num") & ~same, (ttype == "real_diff") & ~same
    return {"pair_ap_nonident_all": ap(np.ones(len(sim), bool)), "pair_ap_nonident_synth_num": ap(synth | same), "pair_ap_nonident_real": ap(real | same),
            "pair_ap_incl_identical": float(average_precision_score(same, sim)),
            "pair_base_rate_nonident": float(same[keep].mean()), "n_pairs": int(len(sim)), "n_identical_same": int((ident & same).sum()),
            "n_same_nonident": int((same & keep).sum()), "n_synth": int(synth.sum()), "n_real": int(real.sum()),
            "n_nonident_cos_eq_1": int((keep & (sim > 1 - 1e-6)).sum()),
            # Different pairs the embedder cannot tell from a copy (cos >= 0.999): the failure that matters for edit detection
            "blind_rate_diff_all": float((sim[~same] >= 0.999).mean()), "blind_rate_diff_synth": float((sim[synth] >= 0.999).mean()) if synth.any() else None,
            "blind_rate_diff_real": float((sim[real] >= 0.999).mean()) if real.any() else None,
            "median_cos_diff": float(np.median(sim[~same])), "median_cos_same_nonident": float(np.median(sim[same & keep])) if (same & keep).any() else None}


def triplet_report(ex: np.ndarray, ey: np.ndarray, ez: np.ndarray, trivial: np.ndarray) -> dict:
    """Paired minimal-pair check: anchor x, positive y (same wording, maybe other layout), negative z (y with one number changed).
    Pass if cos(x,y) > cos(x,z); ties fail. trivial = x == y as filed (cos 1.0), so the informative number is the non-trivial subset."""
    p, n = cos_pairs(ex, ey), cos_pairs(ex, ez)
    ok, nt = p > n, ~trivial
    return {"minpair_acc_all": float(ok.mean()) if len(ok) else None,
            "minpair_acc_nontrivial": float(ok[nt].mean()) if nt.any() else None,
            "minpair_ties": int((np.abs(p - n) < 1e-6).sum()), "minpair_n": int(len(p)), "minpair_n_nontrivial": int(nt.sum()),
            "minpair_mean_margin_nontrivial": float((p - n)[nt].mean()) if nt.any() else None}


def retrieval_metrics(qe: np.ndarray, ce: np.ndarray, qids: list, cids: list, qrels: dict) -> dict:
    """nDCG@10 over the whole corpus: graded (gain = rating 0-4) and binary (rating >= 1). Unlisted clauses count as 0."""
    pos = {c: i for i, c in enumerate(cids)}
    sims = qe @ ce.T
    g, b = [], []
    for i, q in enumerate(qids):
        y = np.zeros(len(cids))
        for c, s in qrels[q].items():
            if c in pos:
                y[pos[c]] = s
        g.append(ndcg_score(y[None], sims[i][None], k=10))
        b.append(ndcg_score((y > 0)[None].astype(float), sims[i][None], k=10))
    return {"acord_ndcg10_graded": float(np.mean(g)), "acord_ndcg10_binary": float(np.mean(b)), "acord_n_queries": len(qids), "acord_n_corpus": len(cids)}


def cluster_agreement(ea: np.ndarray, eb: np.ndarray, same: np.ndarray, texts_a: list, texts_b: list, gids: list, seed: int = 0) -> dict:
    """Threshold tuned on one half of the pairs (best F1 for 'same'); agglomerative (average, cosine) on the other half's clauses.
    Gold groups = clauses linked by Same pairs (union-find), a weak label: no lawyer pattern grouping exists."""
    sim = cos_pairs(ea, eb)
    ug = sorted(set(gids))  # split by group so a Same/Different twin never straddles the halves
    half = set(np.random.default_rng(seed).permutation(ug)[: len(ug) // 2])
    in_tune = np.array([g in half for g in gids])
    tune, test = np.where(in_tune)[0], np.where(~in_tune)[0]
    best_t, best_f = 0.5, -1.0
    for t in np.linspace(0.5, 1.0, 101):
        p = sim[tune] >= t
        tp = (p & same[tune]).sum()
        f = 2 * tp / max(1, p.sum() + same[tune].sum())
        if f > best_f:
            best_t, best_f = float(t), float(f)
    ids: dict[str, int] = {}
    vec: list[np.ndarray] = []
    parent: list[int] = []

    def node(t, v):
        if t not in ids:
            ids[t] = len(ids); vec.append(v); parent.append(ids[t])
        return ids[t]

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    for i in test:
        a, b = node(texts_a[i], ea[i]), node(texts_b[i], eb[i])
        if same[i]:
            parent[find(a)] = find(b)
    x = np.stack(vec)
    pred = AgglomerativeClustering(n_clusters=None, distance_threshold=1 - best_t + 1e-6, metric="cosine", linkage="average").fit_predict(x)
    gold = [find(i) for i in range(len(x))]
    return {"cluster_threshold": best_t, "cluster_tune_f1": best_f, "cluster_ari": float(adjusted_rand_score(gold, pred)),
            "cluster_n_items": len(x), "cluster_n_gold_groups": len(set(gold)), "cluster_n_pred": int(len(set(pred)))}


def triplet_accuracy(ea: np.ndarray, ep: np.ndarray, en: np.ndarray) -> float:
    """Doc 11 safety metric: the paraphrase (ep) must sit closer to the original (ea) than the meaning-flipped edit (en)."""
    return float((cos_pairs(ea, ep) > cos_pairs(ea, en)).mean())


# ---------- run ----------
def run(name: str, limit: int | None, triples: list[dict] | None = None, norm: bool = False) -> dict:
    t0 = time.time()
    emb = get_embedder(name)
    res = {"backend": name, "limit": limit, "norm": norm, "load_s": round(time.time() - t0, 1)}
    emb.embed(["warm up the model"] * 8)

    df, tr = load_alea(limit)
    if norm:
        df["a"], df["b"] = df.a.map(squash), df.b.map(squash)
        for c in ("x", "y", "y_edit"):
            tr[c] = tr[c].map(squash)
        df["ident"] = df.a == df.b  # identical after squashing
        tr["trivial"] = tr.x == tr.y
    uniq = sorted(set(df.a) | set(df.b) | set(tr.x) | set(tr.y) | set(tr.y_edit))
    t = time.time()
    E = emb.embed(uniq)
    secs = time.time() - t
    res.update(dim=int(E.shape[1]), sec_per_1k_clauses=round(secs / len(uniq) * 1000, 2), n_unique_clauses=len(uniq))
    if hasattr(emb, "n_truncated"):
        res["n_clauses_truncated"] = emb.n_truncated(uniq)
    ix = {s: i for i, s in enumerate(uniq)}
    g = lambda col: E[[ix[s] for s in col]]
    ea, eb = g(df.a), g(df.b)
    same, tt, ident = df.same.to_numpy(), df.ttype.to_numpy(), df.ident.to_numpy()
    res.update(pair_metrics(cos_pairs(ea, eb), same, tt, ident))
    res.update(triplet_report(g(tr.x), g(tr.y), g(tr.y_edit), tr.trivial.to_numpy()))
    res.update(cluster_agreement(ea, eb, same, list(df.a), list(df.b), list(df.gid)))

    qs, corpus, qrels = load_acord(limit)
    if norm:
        qs, corpus = {k: squash(v) for k, v in qs.items()}, {k: squash(v) for k, v in corpus.items()}
    cids, qids = list(corpus), list(qs)
    res.update(retrieval_metrics(emb.embed([qs[q] for q in qids], "query"), emb.embed([corpus[c] for c in cids]), qids, cids, qrels))
    if triples:
        e3 = [emb.embed([x[k] for x in triples]) for k in ("original", "flipped", "paraphrase")]
        res["triplet_acc"], res["n_triples"] = triplet_accuracy(e3[0], e3[2], e3[1]), len(triples)
    res["total_s"] = round(time.time() - t0, 1)
    return res


def gen_triples(provider: str, n: int, seed: int = 0) -> list[dict]:
    """Keyed. Real ALEA clauses -> (original, meaning-flipping edit, meaning-preserving paraphrase). A lawyer must check a sample."""
    df, _ = load_alea()
    clauses = df[df.ttype == "real_diff"].a.sample(n * 2, random_state=seed)
    out = []
    for c in clauses:
        if len(c) > 1500 or len(out) >= n:
            continue
        r = llm_json(provider, "You write test pairs for legal text embedders.",
                     f'Clause:\n{c}\nJSON: {{"flipped": "<the clause with one meaning-changing edit: negation, new carve-out, changed standard or cap>", '
                     '"paraphrase": "<same meaning, different wording>"}')
        if r.get("flipped") and r.get("paraphrase") and r["flipped"] != c:
            out.append({"original": c, "flipped": r["flipped"], "paraphrase": r["paraphrase"]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backends", default="", help="comma list, e.g. qwen3-0.6b,bge-m3,voyage-law-2")
    ap.add_argument("--all-available", action="store_true", help="every backend whose weights or key are present")
    ap.add_argument("--limit", type=int, help="quick run: this many ALEA pairs, limit//10 ACORD queries")
    ap.add_argument("--triples", help="triples.jsonl made by --gen-triples; adds triplet accuracy")
    ap.add_argument("--gen-triples", choices=["anthropic", "openai"], help="keyed: write minimal-pair triples to OUT/triples.jsonl")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--norm", action="store_true", help="squash whitespace/quotes before embedding (default: text as filed)")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.gen_triples:
        tr = gen_triples(a.gen_triples, a.n)
        (OUT / "triples.jsonl").write_text("\n".join(json.dumps(x) for x in tr), encoding="utf-8")
        print(f"wrote {len(tr)} triples to {OUT / 'triples.jsonl'}; a lawyer must check a sample")
        return
    st = embedder_status()
    names = [n for n, s in st.items() if s == "ok"] if a.all_available else [n for n in a.backends.split(",") if n]
    triples = [json.loads(l) for l in open(a.triples, encoding="utf-8")] if a.triples else None
    for n in names:
        try:
            r = run(n, a.limit, triples, a.norm)
        except BackendUnavailable as e:
            print(f"SKIP {n}: {type(e).__name__}")
            continue
        (OUT / f"{n}{'-norm' if a.norm else ''}{'-limit' + str(a.limit) if a.limit else ''}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        print(json.dumps(r))
        import gc, torch
        gc.collect(); torch.cuda.empty_cache()
    if not names:
        print("nothing to run; status:", st)


if __name__ == "__main__":
    main()
