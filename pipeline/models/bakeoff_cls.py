"""Clause-type bake-off on one frozen sample per dataset: fine-tuned encoders vs System One models (Jev, Laya, ScaleDown).

Sample: a seeded 1,000 LEDGAR test items; every CUAD test span (contract-level split in derived/cls/cuad_split.json).
Writes derived/bakeoff/cls-<dataset>.json. Keyed backends run under `doppler run -p quantify -c dev --` and skip without a key.
CLI: .venv/Scripts/python -I -m pipeline.models.bakeoff_cls --dataset ledgar --backends jev,laya,encoder:roberta-large-ledgar
"""
from __future__ import annotations

import argparse
import json
import re
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from pipeline import config
from pipeline.models import encoder_cls
from pipeline.models.interfaces import BackendUnavailable

OUT = config.DATA_DIR / "derived" / "bakeoff"
SAMPLE = {"ledgar": 1000, "cuad": None}


def frozen_sample(dataset: str, seed: int = 0) -> tuple[list[str], list[str], list[int]]:
    """Same items for every backend: indices are saved on first use and reused after."""
    texts, labs = encoder_cls.load_dataset(dataset, "test")
    f = config.DATA_DIR / "derived" / "cls" / f"{dataset}_bakeoff_sample.json"
    if f.exists():
        idx = json.loads(f.read_text("utf-8"))["indices"]
    else:
        n = SAMPLE[dataset]
        idx = sorted(random.Random(seed).sample(range(len(texts)), n)) if n and n < len(texts) else list(range(len(texts)))
        f.write_text(json.dumps({"seed": seed, "n_test": len(texts), "indices": idx}), "utf-8")
    return [texts[i] for i in idx], [labs[i] for i in idx], idx


def run_encoder(model_dir, texts):
    from pipeline.models.encoder_cls import _device, _load, _predict_logits
    meta = json.loads((model_dir / "train_meta.json").read_text("utf-8"))
    tok, model = _load(model_dir, _device())
    t0 = time.time()
    logits = _predict_logits(tok, model, texts, meta["max_len"])
    i2l = model.config.id2label
    return [i2l[int(x.argmax())] for x in logits], time.time() - t0, {}


def run_systemone(name, texts, labels, workers):
    from pipeline.models.systemone import SystemOneClassifier, get_client
    c = SystemOneClassifier(get_client(name))
    lock, out = threading.Lock(), [None] * len(texts)

    def one(i):
        try:
            r = c.classify(texts[i], labels)["label"]
        except BackendUnavailable:  # a rejected key skips the backend; it must not be scored as wrong answers
            raise
        except (ValueError, RuntimeError) as e:  # an answer outside the list, or a failed call, counts as wrong
            r = f"ERROR: {e}"[:200]
        with lock:
            out[i] = r

    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, range(len(texts))))
    return out, time.time() - t0, {**c.client.usage, "served_by": getattr(c.client, "served_by", None)}


PRESENCE_TYPES = ["Cap On Liability", "Uncapped Liability", "Termination For Convenience", "Non-Compete", "Exclusivity",
                  "Liquidated Damages", "Anti-Assignment", "Audit Rights", "Insurance", "Change Of Control"]


def presence_items(n: int = 1000, seed: int = 0, width: int = 2000) -> list[dict]:
    """CUAD test contracts only (frozen split). Positive: a `width`-char window containing a gold span of the type, placed at a
    random offset. Negative: a random window from a test contract with no span of that type at all. Expert labels, balanced."""
    rng = random.Random(seed)
    split = set(json.loads(encoder_cls.cuad_split_file().read_text("utf-8"))["test"])
    docs = [d for d in encoder_cls._cuad_data() if d["title"] in split]
    spans, desc = {}, {}
    for d in docs:
        p = d["paragraphs"][0]
        for q in p["qas"]:
            lab = q["id"].rsplit("__", 1)[1]
            spans[(d["title"], lab)] = [(a["answer_start"], a["answer_start"] + len(a["text"])) for a in q["answers"]]
            desc.setdefault(lab, q["question"].split("Details:", 1)[-1].strip())
    ctx = {d["title"]: d["paragraphs"][0]["context"] for d in docs}
    items = []
    while len(items) < n:
        lab, pos = rng.choice(PRESENCE_TYPES), len(items) % 2 == 0
        pool = [t for t in ctx if bool(spans.get((t, lab))) == pos and len(ctx[t]) > width]
        t = rng.choice(pool)
        if pos:
            s, e = rng.choice([x for x in spans[(t, lab)] if x[1] - x[0] < width])
            start = max(0, min(s - rng.randint(0, width - (e - s)), len(ctx[t]) - width))
        else:
            start = rng.randint(0, len(ctx[t]) - width)
        items.append({"passage": ctx[t][start:start + width], "label": lab, "definition": desc[lab], "present": pos, "title": t})
    return items


def presence_scores(y: list[bool], p: list[float]) -> dict:
    """Accuracy at 0.5, Brier, AUROC (Mann-Whitney, ties count half)."""
    import numpy as np
    y, p = np.asarray(y, bool), np.asarray(p, float)
    pos, neg = p[y], p[~y]
    auc = float(((pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])).mean()) if len(pos) and len(neg) else float("nan")
    return {"accuracy": float(((p >= 0.5) == y).mean()), "brier": float(((p - y) ** 2).mean()), "auroc": auc, "n": int(len(y))}


def run_presence(name, items, workers):
    from pipeline.models.systemone import get_client
    c, out = get_client(name), [None] * len(items)

    def one(i):
        it = items[i]
        out[i] = c.noul(f"Does `passage` (an excerpt of a contract) contain a {it['label']} clause? CUAD definition: {it['definition']}",
                        {"passage": it["passage"]})

    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, range(len(items))))
    return out, time.time() - t0, {**c.usage, "served_by": getattr(c, "served_by", None)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["ledgar", "cuad", "cuad-presence"], required=True)
    ap.add_argument("--backends", required=True, help="jev, laya, scaledown-classify, encoder:<model dir name>")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.dataset == "cuad-presence":
        items = presence_items(a.limit or 1000)
        f = OUT / "presence-cuad.json"
        res = json.loads(f.read_text("utf-8")) if f.exists() and not a.limit else {}
        for b in a.backends.split(","):
            try:
                p, secs, usage = run_presence(b, items, 1 if b == "laya" else a.workers)
            except BackendUnavailable as e:
                print(f"{b}: skipped: {type(e).__name__}")
                res[b] = {"skipped": type(e).__name__}
                continue
            res[b] = {**presence_scores([it["present"] for it in items], p), "seconds_per_item": round(secs / len(items), 4), "usage": usage}
            print(b, res[b], flush=True)
        if not a.limit:
            f.write_text(json.dumps(res, indent=1), "utf-8")
        return
    texts, gold, _ = frozen_sample(a.dataset)
    if a.limit:
        texts, gold = texts[:a.limit], gold[:a.limit]
    labels = encoder_cls.label_names(a.dataset)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"cls-{a.dataset}.json"
    res = json.loads(f.read_text("utf-8")) if f.exists() and not a.limit else {}
    for b in a.backends.split(","):
        try:
            if b.startswith("encoder:"):
                pred, secs, usage = run_encoder(config.DATA_DIR / "derived" / "models" / b.split(":", 1)[1], texts)
            else:
                pred, secs, usage = run_systemone(b, texts, labels, 1 if b == "laya" else a.workers)
        except BackendUnavailable as e:
            print(f"{b}: skipped: {type(e).__name__}")
            res[b] = {"skipped": type(e).__name__}
            continue
        l2i = {l: i for i, l in enumerate(labels)}
        m = encoder_cls.metrics([l2i[g] for g in gold], [l2i.get(p, -1) for p in pred])
        m.update(n_errors=sum(str(p).startswith("ERROR") for p in pred), wall_seconds=round(secs, 1),
                 seconds_per_item=round(secs / len(texts), 4), usage=usage, limit=a.limit)
        res[b] = m
        print(f"{b:40} micro-F1 {m['micro_f1']:.3f}  macro-F1 {m['macro_f1']:.3f}  n {m['n']}  errors {m['n_errors']}  "
              f"{m['seconds_per_item']}s/item  {usage}", flush=True)
        if not a.limit:
            (OUT / f"cls-{a.dataset}-{b.replace(':', '_')}-pred.json").write_text(json.dumps(pred), "utf-8")
    if not a.limit:
        f.write_text(json.dumps(res, indent=1), "utf-8")


if __name__ == "__main__":
    main()
