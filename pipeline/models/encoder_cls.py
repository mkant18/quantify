"""Fine-tuned encoder classifiers for clause type (LEDGAR 100 labels, CUAD clause spans): train, evaluate, classify.
CLI: python -I -m pipeline.models.encoder_cls {train|eval} --base roberta-large --dataset ledgar ..."""
from __future__ import annotations

import argparse
import json
import os
import random
import time
import zipfile

from pipeline import config  # loads .env (HF_HOME, DATA_DIR) before transformers is imported

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # never download; weights must already be in HF_HOME

BASES = {"roberta-large": "FacebookAI/roberta-large", "legal-bert-base": "nlpaueb/legal-bert-base-uncased"}
# Metadata fields, not clause text. Governing Law is kept (it is a real clause).
CUAD_EXCLUDED = ["Document Name", "Parties", "Agreement Date", "Effective Date", "Expiration Date",
                 "Renewal Term", "Notice Period To Terminate Renewal"]
SEED = 13


def _cls_dir():
    d = config.DATA_DIR / "derived" / "cls"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------- pure parts (unit-tested) ----------

def label_maps(names: list[str]) -> tuple[dict[str, int], dict[int, str]]:
    if len(set(names)) != len(names):
        raise ValueError("duplicate label names")
    return {n: i for i, n in enumerate(names)}, dict(enumerate(names))


def cuad_examples(data: list[dict]) -> list[dict]:
    """One example per distinct (contract, label, span text); metadata categories dropped."""
    out = []
    for doc in data:
        seen = set()
        for q in doc["paragraphs"][0]["qas"]:
            label = q["id"].rsplit("__", 1)[1]
            if label in CUAD_EXCLUDED:
                continue
            for a in q["answers"]:
                t = a["text"].strip()
                if t and (label, t) not in seen:
                    seen.add((label, t))
                    out.append({"title": doc["title"], "text": t, "label": label})
    return out


def split_titles(titles: list[str], seed: int = SEED, test_frac: float = 0.2) -> dict[str, list[str]]:
    ts = sorted(set(titles))
    random.Random(seed).shuffle(ts)
    n = round(len(ts) * test_frac)
    return {"seed": seed, "test": sorted(ts[:n]), "train": sorted(ts[n:])}


def metrics(y_true: list[int], y_pred: list[int]) -> dict:
    """Micro-F1 (== accuracy for single-label), macro-F1 over labels seen in truth or prediction."""
    n = len(y_true)
    labs = set(y_true) | {p for p in y_pred if p >= 0}  # -1 = invalid/failed prediction: wrong, but not a label
    f1s = []
    for l in labs:
        tp = sum(t == l and p == l for t, p in zip(y_true, y_pred))
        fp = sum(t != l and p == l for t, p in zip(y_true, y_pred))
        fn = sum(t == l and p != l for t, p in zip(y_true, y_pred))
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
    acc = sum(t == p for t, p in zip(y_true, y_pred)) / n if n else 0.0
    return {"micro_f1": acc, "macro_f1": sum(f1s) / len(f1s) if f1s else 0.0, "accuracy": acc, "n": n}


# ---------- data ----------

def ledgar_label_names() -> list[str]:
    """100 LEDGAR names: parquet schema metadata if present, else derived/cls/ledgar_labels.json (see README fetch)."""
    cache = _cls_dir() / "ledgar_labels.json"
    if cache.exists():
        return json.loads(cache.read_text("utf-8"))["names"]
    import pyarrow.parquet as pq
    f = config.RAW_DIR / "ledgar" / "ledgar" / "train-00000-of-00001.parquet"
    meta = (pq.read_schema(f).metadata or {}).get(b"huggingface")
    if not meta:
        raise FileNotFoundError(f"no label names in {f} metadata and no {cache}; fetch the lex_glue README and save them there")
    names = json.loads(meta)["info"]["features"]["label"]["names"]
    cache.write_text(json.dumps({"source": f"parquet schema metadata of {f.name}", "names": names}, indent=1), "utf-8")
    return names


def _cuad_data() -> list[dict]:
    with zipfile.ZipFile(config.RAW_DIR / "cuad" / "data.zip") as zf:  # in memory, never extracted
        return json.loads(zf.read("CUADv1.json"))["data"]


def cuad_split_file():
    return _cls_dir() / "cuad_split.json"


def load_dataset(dataset: str, split: str) -> tuple[list[str], list[str]]:
    """(texts, label names) for a split. ledgar: train/validation/test. cuad: train/test (frozen by-contract split)."""
    if dataset == "ledgar":
        import pandas as pd
        names = ledgar_label_names()
        df = pd.read_parquet(config.RAW_DIR / "ledgar" / "ledgar" / f"{split}-00000-of-00001.parquet")
        return df["text"].tolist(), [names[i] for i in df["label"]]
    if dataset == "cuad":
        data = _cuad_data()
        f = cuad_split_file()
        if f.exists():
            sp = json.loads(f.read_text("utf-8"))
        else:
            sp = split_titles([d["title"] for d in data])
            f.write_text(json.dumps(sp, indent=1), "utf-8")
        keep = set(sp[split])
        ex = [e for e in cuad_examples(data) if e["title"] in keep]
        return [e["text"] for e in ex], [e["label"] for e in ex]
    raise ValueError(f"unknown dataset {dataset!r}")


def label_names(dataset: str) -> list[str]:
    if dataset == "ledgar":
        return ledgar_label_names()
    return sorted({e["label"] for e in cuad_examples(_cuad_data())})


# ---------- model ----------

def _load(model_dir, device):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir)  # weights_only torch.load is the default; never disabled
    return tok, model.to(device).eval()


def _device():
    import torch
    return "cuda" if torch.cuda.is_available() else "cpu"


def _predict_logits(tok, model, texts, max_len, batch=64):
    import torch
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # similar lengths per batch = less padding
    out = [None] * len(texts)
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16, enabled=model.device.type == "cuda"):
        for s in range(0, len(order), batch):
            idx = order[s:s + batch]
            enc = tok([texts[i] for i in idx], truncation=True, max_length=max_len, padding=True, return_tensors="pt").to(model.device)
            for i, row in zip(idx, model(**enc).logits.float().cpu()):
                out[i] = row
    return out


def train(base, dataset, out_dir=None, epochs=3, max_len=256, lr=2e-5, batch=16, limit=None, grad_ckpt=False, seed=SEED):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup
    random.seed(seed)
    torch.manual_seed(seed)
    hf = BASES.get(base, base)
    short = base if base in BASES else hf.split("/")[-1]
    out_dir = out_dir or config.DATA_DIR / "derived" / "models" / f"{short}-{dataset}"
    texts, labs = load_dataset(dataset, "train")
    names = label_names(dataset)
    l2i, i2l = label_maps(names)
    ids = list(range(len(texts)))
    random.shuffle(ids)
    if limit:
        ids = ids[:limit]
    tok = AutoTokenizer.from_pretrained(hf)
    model = AutoModelForSequenceClassification.from_pretrained(hf, num_labels=len(names), id2label=i2l, label2id=l2i)
    if grad_ckpt:
        model.gradient_checkpointing_enable()
    dev = _device()
    model.to(dev).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = epochs * ((len(ids) + batch - 1) // batch)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    t0, step, seen = time.time(), 0, 0
    for ep in range(epochs):
        random.shuffle(ids)
        for s in range(0, len(ids), batch):
            b = ids[s:s + batch]
            enc = tok([texts[i] for i in b], truncation=True, max_length=max_len, padding=True, return_tensors="pt").to(dev)
            y = torch.tensor([l2i[labs[i]] for i in b], device=dev)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda"):
                logits = model(**enc).logits
            loss = torch.nn.functional.cross_entropy(logits.float(), y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
            step += 1; seen += len(b)
            if step % 50 == 0 or step == steps:
                print(f"ep {ep + 1}/{epochs} step {step}/{steps} loss {loss.item():.4f} {seen / (time.time() - t0):.1f} ex/s", flush=True)
    secs = time.time() - t0
    model.save_pretrained(out_dir)
    tok.save_pretrained(out_dir)
    meta = {"base": hf, "dataset": dataset, "epochs": epochs, "max_len": max_len, "lr": lr, "batch": batch, "limit": limit,
            "n_train": len(ids), "train_seconds": secs, "train_examples_per_sec": seen / secs, "seed": seed, "labels": names}
    (out_dir / "train_meta.json").write_text(json.dumps(meta, indent=1), "utf-8")
    del model, opt
    torch.cuda.empty_cache()
    return out_dir


def evaluate(model_dir, dataset, split="test", max_len=None, limit=None):
    from pathlib import Path
    model_dir = Path(model_dir)
    meta = json.loads((model_dir / "train_meta.json").read_text("utf-8"))
    max_len = max_len or meta["max_len"]
    texts, labs = load_dataset(dataset, split)
    if limit:
        texts, labs = texts[:limit], labs[:limit]
    tok, model = _load(model_dir, _device())
    l2i = model.config.label2id
    t0 = time.time()
    logits = _predict_logits(tok, model, texts, max_len)
    secs = time.time() - t0
    res = metrics([l2i[l] for l in labs], [int(x.argmax()) for x in logits])
    res.update(model=model_dir.name, dataset=dataset, split=split, seconds_per_1k=secs / max(len(texts), 1) * 1000)
    (model_dir / f"eval_{dataset}_{split}.json").write_text(json.dumps(res, indent=1), "utf-8")
    return res


class EncoderClassifier:
    def __init__(self, model_dir, max_len=None, *, device=None):
        from pathlib import Path
        model_dir = Path(model_dir)
        self.tok, self.model = _load(model_dir, device or _device())
        if device == "cpu":
            self.model.float()
        self.max_len = max_len or json.loads((model_dir / "train_meta.json").read_text("utf-8"))["max_len"]
        self.name = model_dir.name

    def classify(self, text, labels=None):
        import torch
        l2i = self.model.config.label2id
        if labels is not None:
            labels = [l for l in labels if l in l2i]
            if not labels:
                raise ValueError("none of the requested labels are known to this model")
        else:
            labels = list(l2i)
        logits = _predict_logits(self.tok, self.model, [text], self.max_len)[0]
        p = torch.softmax(logits[[l2i[l] for l in labels]], 0)  # renormalised over the allowed subset
        i = int(p.argmax())
        return {"label": labels[i], "score": float(p[i]), "backend": f"encoder:{self.name}"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="encoder_cls")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--base", required=True)
    t.add_argument("--dataset", required=True, choices=["ledgar", "cuad"])
    t.add_argument("--out-dir")
    t.add_argument("--epochs", type=int, default=3)
    t.add_argument("--max-len", type=int, default=256)
    t.add_argument("--lr", type=float, default=2e-5)
    t.add_argument("--batch", type=int, default=16)
    t.add_argument("--limit", type=int)
    t.add_argument("--grad-ckpt", action="store_true")
    e = sub.add_parser("eval")
    e.add_argument("--model-dir")
    e.add_argument("--base")
    e.add_argument("--dataset", required=True, choices=["ledgar", "cuad"])
    e.add_argument("--split", default="test")
    e.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "train":
        d = train(a.base, a.dataset, a.out_dir and __import__("pathlib").Path(a.out_dir), a.epochs, a.max_len, a.lr, a.batch, a.limit, a.grad_ckpt)
        print("saved", d)
    else:
        d = a.model_dir or config.DATA_DIR / "derived" / "models" / f"{a.base}-{a.dataset}"
        print(json.dumps(evaluate(d, a.dataset, a.split, limit=a.limit), indent=1))


if __name__ == "__main__":
    main()
