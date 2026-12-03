"""Fine-tuned clause-type encoder as int8 ONNX, so the hosted API can run it without torch (Vercel Python bundle limit 500 MB).

Export (needs torch, transformers, onnx, onnxruntime; local only):
    .venv/Scripts/python -I -m pipeline.models.encoder_onnx export --model-dir data/derived/models/legal-bert-base-cuad --out api/models/legal-bert-cuad-int8
Agreement with the fp32 model on the frozen CUAD test sample:
    .venv/Scripts/python -I -m pipeline.models.encoder_onnx eval --onnx-dir api/models/legal-bert-cuad-int8
Runtime needs only numpy, tokenizers and onnxruntime.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np


class OnnxEncoderClassifier:
    """Same contract as `encoder_cls.EncoderClassifier.classify` (label over all CUAD labels, softmax score)."""

    def __init__(self, onnx_dir):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        d = Path(onnx_dir)
        meta = json.loads((d / "meta.json").read_text("utf-8"))
        self.labels, self.max_len, self.name = meta["labels"], meta["max_len"], meta["name"]
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.tok.enable_truncation(self.max_len)
        so = ort.SessionOptions()
        import os
        so.intra_op_num_threads = min(4, os.cpu_count() or 1)  # more threads than cores only adds contention
        self.sess = ort.InferenceSession(str(d / "model.onnx"), so, providers=["CPUExecutionProvider"])

    def logits(self, texts: list[str]) -> np.ndarray:
        enc = self.tok.encode_batch(texts)
        n = max(len(e.ids) for e in enc)
        pad = lambda rows: np.array([r + [0] * (n - len(r)) for r in rows], dtype=np.int64)
        feeds = {"input_ids": pad([e.ids for e in enc]), "attention_mask": pad([e.attention_mask for e in enc]),
                 "token_type_ids": pad([e.type_ids for e in enc])}
        return self.sess.run(["logits"], feeds)[0]

    def classify(self, text: str, labels=None) -> dict:
        lg = self.logits([text])[0]
        idx = [self.labels.index(l) for l in labels if l in self.labels] if labels else list(range(len(self.labels)))
        if not idx:
            raise ValueError("none of the requested labels are known to this model")
        if not np.isfinite(lg).all():  # NaN softmax would argmax to the first label; fail so the API answers 503
            raise ValueError("model returned non-finite logits")
        z = lg[idx] - lg[idx].max()
        p = np.exp(z) / np.exp(z).sum()
        i = int(p.argmax())
        return {"label": self.labels[idx[i]], "score": float(p[i]), "backend": f"encoder:{self.name}"}


def export(model_dir: str, out: str) -> None:
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    src, dst = Path(model_dir), Path(out)
    dst.mkdir(parents=True, exist_ok=True)
    model = AutoModelForSequenceClassification.from_pretrained(src).eval()
    tok = AutoTokenizer.from_pretrained(src)
    ex = tok(["a clause", "a somewhat longer example clause"], padding=True, return_tensors="pt")
    fp32 = dst / "model-fp32.onnx"
    axes = {"input_ids": {0: "b", 1: "s"}, "attention_mask": {0: "b", 1: "s"}, "token_type_ids": {0: "b", 1: "s"}, "logits": {0: "b"}}
    torch.onnx.export(model, (ex["input_ids"], ex["attention_mask"], ex["token_type_ids"]), str(fp32), dynamo=False,
                      input_names=["input_ids", "attention_mask", "token_type_ids"], output_names=["logits"],
                      dynamic_axes=axes, opset_version=17)
    q = dst / "model-int8.onnx"
    quantize_dynamic(str(fp32), str(q), weight_type=QuantType.QUInt8, per_channel=True,
                    op_types_to_quantize=["MatMul", "Gather"])  # unsigned weights: signed int8 saturated on Vercel CPUs (no VNNI) and returned nonsense
    fp32.unlink()
    # Vercel refuses any uploaded file over 100 MB and int8 BERT-base is ~110 MB: weights go to two external files.
    import onnx
    from onnx.external_data_helper import set_external_data
    m = onnx.load(str(q))
    q.unlink()
    for old in dst.glob("weights-*.bin"):
        old.unlink()
    sizes = [0, 0]
    for t in sorted(m.graph.initializer, key=lambda t: -len(t.raw_data)):
        if len(t.raw_data) < 1024:
            continue
        k = sizes.index(min(sizes))
        set_external_data(t, location=f"weights-{k}.bin", offset=sizes[k], length=len(t.raw_data))
        with open(dst / f"weights-{k}.bin", "ab") as f:
            f.write(t.raw_data)
        sizes[k] += len(t.raw_data)
        t.ClearField("raw_data")
        t.data_location = onnx.TensorProto.EXTERNAL
    onnx.save_model(m, str(dst / "model.onnx"))
    assert max(sizes) < 95e6, sizes
    shutil.copy(src / "tokenizer.json", dst / "tokenizer.json")
    tm = json.loads((src / "train_meta.json").read_text("utf-8"))
    labels = [model.config.id2label[i] for i in range(len(model.config.id2label))]
    (dst / "meta.json").write_text(json.dumps({"name": src.name, "labels": labels, "max_len": tm["max_len"],
                                               "quantization": "onnxruntime dynamic int8 (MatMul, Gather), per channel, unsigned weights"}, indent=1), "utf-8")


def evaluate(onnx_dir: str, batch: int = 32) -> dict:
    """Agreement with the saved fp32 predictions and accuracy against gold, on the frozen CUAD test sample (1,799 spans)."""
    from pipeline import config
    from pipeline.models.bakeoff_cls import frozen_sample
    texts, gold, _ = frozen_sample("cuad")
    fp32 = json.loads((config.DATA_DIR / "derived/bakeoff/cls-cuad-encoder_legal-bert-base-cuad-pred.json").read_text("utf-8"))
    clf = OnnxEncoderClassifier(onnx_dir)
    pred = []
    for s in range(0, len(texts), batch):
        pred += [clf.labels[int(i)] for i in clf.logits(texts[s:s + batch]).argmax(1)]
    n = len(texts)
    return {"n": n, "agree_with_fp32": round(sum(a == b for a, b in zip(pred, fp32)) / n, 4),
            "accuracy_int8": round(sum(a == b for a, b in zip(pred, gold)) / n, 4),
            "accuracy_fp32": round(sum(a == b for a, b in zip(fp32, gold)) / n, 4)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="encoder_onnx")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--model-dir", required=True)
    e.add_argument("--out", required=True)
    v = sub.add_parser("eval")
    v.add_argument("--onnx-dir", required=True)
    a = ap.parse_args()
    if a.cmd == "export":
        export(a.model_dir, a.out)
    else:
        print(json.dumps(evaluate(a.onnx_dir)))
