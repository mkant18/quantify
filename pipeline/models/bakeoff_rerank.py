"""Rerank bake-off on ACORD: an embedder ranks the whole corpus per test query, top-K goes to each cross-encoder.

Run: .venv/Scripts/python -I -m pipeline.models.bakeoff_rerank --embedder qwen3-0.6b --rerankers bge-reranker-v2-m3,qwen3-reranker-0.6b [--k 50] [--limit 5]
Same protocol as bakeoff.py (whole-corpus first stage, nDCG@10 graded + binary). --limit N = first N queries, FULL corpus (unlike bakeoff.py's limit).
Result: DATA_DIR/derived/bakeoff/rerank-<embedder>[-limitN].json
"""
from __future__ import annotations

import argparse
import gc
import json
import time

import numpy as np
from sklearn.metrics import ndcg_score

from pipeline import config
from pipeline.models.bakeoff import OUT, load_acord
from pipeline.models.embed import get_embedder
from pipeline.models.interfaces import BackendUnavailable
from pipeline.models.rerank import get_reranker


def top_k(sims: np.ndarray, k: int) -> np.ndarray:
    return np.argsort(-sims, kind="stable")[:k]


def recall_at(cand: np.ndarray, cids: list, qrel: dict) -> float:
    rel = {c for c, s in qrel.items() if s > 0}
    return len(rel & {cids[i] for i in cand}) / len(rel)


def ndcg_scores(cids: list, qrel: dict, cand: np.ndarray, scores: np.ndarray) -> tuple[float, float]:
    """(graded, binary) nDCG@10 where only `cand` is ranked, by `scores`; relevant clauses outside the pool still count in the ideal."""
    pos = {c: i for i, c in enumerate(cids)}
    y = np.zeros(len(cids))
    for c, s in qrel.items():
        if c in pos:
            y[pos[c]] = s
    sc = np.full(len(cids), -1e9)  # shortcut: assumes pool >= 10 so the filler never reaches the top 10
    sc[cand] = scores
    return ndcg_score(y[None], sc[None], k=10), ndcg_score((y > 0)[None].astype(float), sc[None], k=10)


def _free():
    import torch
    gc.collect()
    torch.cuda.empty_cache()


def pool_mask(sims: np.ndarray, qids: list, cids: list, qrels: dict) -> np.ndarray:
    """ACORD paper protocol: each query ranks only its own rated pool (~1,083 clauses); unrated clauses are not candidates."""
    out = np.full_like(sims, -np.inf)
    pos = {c: j for j, c in enumerate(cids)}
    for i, q in enumerate(qids):
        js = [pos[c] for c in qrels[q] if c in pos]
        out[i, js] = sims[i, js]
    return out


def run(embedder: str, rerankers: list[str], k: int, limit: int | None, pool: bool = False) -> dict:
    qs, corpus, qrels = load_acord()
    qids, cids = list(qs)[:limit] if limit else list(qs), list(corpus)
    emb = get_embedder(embedder)
    t = time.time()
    qe, ce = emb.embed([qs[q] for q in qids], "query"), emb.embed([corpus[c] for c in cids])
    sims = qe @ ce.T
    if pool:
        sims = pool_mask(sims, qids, cids, qrels)
    del emb
    _free()
    cands = [top_k(sims[i], k) for i in range(len(qids))]
    first = [ndcg_scores(cids, qrels[q], cands[i], sims[i][cands[i]]) for i, q in enumerate(qids)]
    res = {"embedder": embedder, "k": k, "protocol": "judged pool per query" if pool else "whole corpus", "n_queries": len(qids), "n_corpus": len(cids),
           "first_stage_recall_at_k": float(np.mean([recall_at(cands[i], cids, qrels[q]) for i, q in enumerate(qids)])),
           "systems": {embedder: {"ndcg10_graded": float(np.mean([f[0] for f in first])), "ndcg10_binary": float(np.mean([f[1] for f in first])),
                                  "s_per_query": round((time.time() - t) / len(qids), 3)}}}
    for name in rerankers:
        try:
            rr = get_reranker(name)
        except BackendUnavailable as e:
            print(f"SKIP {name}: {type(e).__name__}")
            res["systems"][f"{embedder}+{name}"] = {"skipped": type(e).__name__}
            continue
        rr.score("warm up", ["warm up"])
        t, m = time.time(), []
        for i, q in enumerate(qids):
            m.append(ndcg_scores(cids, qrels[q], cands[i], rr.score(qs[q], [corpus[cids[j]] for j in cands[i]])))
            if (i + 1) % 10 == 0:
                print(f"{name}: {i + 1}/{len(qids)} queries, {(time.time() - t) / (i + 1):.2f}s/query", flush=True)
        res["systems"][f"{embedder}+{name}"] = {"ndcg10_graded": float(np.mean([x[0] for x in m])), "ndcg10_binary": float(np.mean([x[1] for x in m])),
                                                "s_per_query": round((time.time() - t) / len(qids), 3)}
        del rr
        _free()
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embedder", default="qwen3-0.6b", choices=["qwen3-0.6b", "bge-m3"])
    ap.add_argument("--rerankers", default="bge-reranker-v2-m3,qwen3-reranker-0.6b")
    ap.add_argument("--k", type=int, default=50)
    ap.add_argument("--limit", type=int, help="first N test queries (whole corpus)")
    ap.add_argument("--out", help="file name under DATA_DIR/derived/bakeoff/")
    ap.add_argument("--pool", action="store_true", help="rank each query's rated pool only (ACORD paper protocol)")
    a = ap.parse_args(argv)
    res = run(a.embedder, [r for r in a.rerankers.split(",") if r], a.k, a.limit, a.pool)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / (a.out or f"rerank-{a.embedder}{'-pool' if a.pool else ''}{'-limit' + str(a.limit) if a.limit else ''}.json")
    f.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1), "\nwrote", f)


if __name__ == "__main__":
    main()
