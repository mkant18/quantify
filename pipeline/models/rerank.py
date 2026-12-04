"""Cross-encoder rerankers. score(query, docs) -> np.ndarray, higher = more relevant. Missing weights/key -> BackendUnavailable."""
from __future__ import annotations

import numpy as np

from pipeline import config
from pipeline.models.embed import _cached
from pipeline.models.interfaces import BackendUnavailable

BGE = "BAAI/bge-reranker-v2-m3"
QWEN = "Qwen/Qwen3-Reranker-0.6B"
INSTRUCTION = "Given a contract drafting query, retrieve the contract clause that best answers it"
# Verbatim from the Qwen3-Reranker model card (transformers recipe).
_PREFIX = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. "
           "Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n<|im_start|>user\n")
_SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def qwen_prompt(query: str, doc: str, instruction: str = INSTRUCTION) -> str:
    return f"{_PREFIX}<Instruct>: {instruction}\n\n<Query>: {query}\n\n<Document>: {doc}{_SUFFIX}"


def p_yes(yes: np.ndarray, no: np.ndarray) -> np.ndarray:
    """softmax over the (no, yes) logits, as the card does."""
    return 1 / (1 + np.exp(np.asarray(no, dtype=np.float64) - np.asarray(yes, dtype=np.float64)))


def _need(repo: str):
    if not _cached(repo):
        raise BackendUnavailable(f"{repo} is not in HF_HOME; download it first")


class BGEReranker:
    def __init__(self, name: str, max_len: int = 1024, batch: int = 16, device=None, revision=None):
        _need(BGE)
        import torch
        from sentence_transformers import CrossEncoder
        self.name, self.batch, self.max_len = name, batch, max_len
        dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.m = CrossEncoder(BGE, device=dev, max_length=max_len, revision=revision, local_files_only=True,
                              model_kwargs={"torch_dtype": torch.float16 if dev == "cuda" else torch.float32})
        if device == "cpu":
            parameter = next(self.m.parameters())
            if parameter.device.type != "cpu" or parameter.dtype != torch.float32:
                raise BackendUnavailable("BGE CPU evaluation requires float32 weights on CPU")

    def score(self, query, docs):
        return np.asarray(self.m.predict([(query, d) for d in docs], batch_size=self.batch, show_progress_bar=False), dtype=np.float32)


    def pair_lengths(self, query, docs):
        """Count input and special tokens, capped at one above the limit so truncation is observable."""
        encoded = self.m.tokenizer([query] * len(docs), docs, truncation=True, padding=False,
                                   max_length=self.max_len + 1, return_attention_mask=False)
        return [len(seq) for seq in encoded["input_ids"]]

    def logits(self, query, docs):
        """Uncalibrated model output. Existing benchmark callers retain score()'s activation."""
        import torch
        values = self.m.predict([(query, doc) for doc in docs], batch_size=self.batch, show_progress_bar=False,
                                activation_fn=torch.nn.Identity())
        return np.asarray(values, dtype=np.float32).reshape(-1)


class QwenReranker:
    def __init__(self, name: str, max_len: int = 2048, batch: int = 8):
        _need(QWEN)
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.name, self.batch, self.max_len = name, batch, max_len
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(QWEN, padding_side="left")
        self.m = AutoModelForCausalLM.from_pretrained(QWEN, torch_dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev).eval()
        self.yes, self.no = self.tok.convert_tokens_to_ids("yes"), self.tok.convert_tokens_to_ids("no")
        self.pre = self.tok.encode(_PREFIX, add_special_tokens=False)
        self.suf = self.tok.encode(_SUFFIX, add_special_tokens=False)

    def score(self, query, docs):
        import torch
        out = []
        for i in range(0, len(docs), self.batch):
            # card recipe: truncate the body (instruct+query+doc), then wrap with the fixed prefix/suffix tokens
            body = [f"<Instruct>: {INSTRUCTION}\n\n<Query>: {query}\n\n<Document>: {d}" for d in docs[i:i + self.batch]]
            ids = self.tok(body, padding=False, truncation="longest_first", return_attention_mask=False,
                           max_length=self.max_len - len(self.pre) - len(self.suf))["input_ids"]
            enc = self.tok.pad({"input_ids": [self.pre + x + self.suf for x in ids]}, padding=True, return_tensors="pt").to(self.m.device)
            with torch.no_grad():
                last = self.m(**enc).logits[:, -1, :].float()
            out += p_yes(last[:, self.yes].cpu().numpy(), last[:, self.no].cpu().numpy()).tolist()
        return np.asarray(out, dtype=np.float32)


class Kanon:
    def __init__(self, name: str):
        if not config.key("ISAACUS_API_KEY"):
            raise BackendUnavailable("ISAACUS_API_KEY not set")
        raise BackendUnavailable("kanon-2-reranker HTTP call not implemented")


REGISTRY = {"bge-reranker-v2-m3": BGEReranker, "qwen3-reranker-0.6b": QwenReranker, "kanon-2-reranker": Kanon}


def get_reranker(name: str):
    return REGISTRY[name](name)
