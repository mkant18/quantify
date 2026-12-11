"""Rerankers. score(query, docs) -> np.ndarray, higher = more relevant. Missing weights/key -> BackendUnavailable.
Production path is hosted (OpenRouter cohere/rerank-5-fast, 32K context); the local cross-encoders import torch/transformers lazily
inside their constructors (Decision 48: roadmap Local-Only Edition), never at module import."""
from __future__ import annotations

import os

import numpy as np

from pipeline import config
from pipeline.models.embed import ProviderRequestError, UnknownBackend, _cached, _indexed, openrouter_post
from pipeline.models.interfaces import BackendUnavailable
from pipeline.models.qwen_reranker_config import BODY, INSTRUCTION, PREFIX as _PREFIX, REPO as QWEN, SUFFIX as _SUFFIX

BGE = "BAAI/bge-reranker-v2-m3"
OPENROUTER_RERANK_URL = "https://openrouter.ai/api/v1/rerank"
OPENROUTER_RERANK_MODEL = "cohere/rerank-5-fast"  # override with OPENROUTER_RERANK_MODEL in .env
OPENROUTER_RERANK_MODEL_DEFAULT = OPENROUTER_RERANK_MODEL  # the name the retrieval layer and its tests use
# api.reference_index.RERANKER_REMOTE_WAIT_S stops waiting for this call after 20 s. httpx's timeout is
# per operation (connect/read/write/pool) and a read timeout restarts on every chunk, so this bounds no wall
# clock: the wait, not this value, is what bounds the caller. A test pins this budget at or below the wait.
OPENROUTER_RERANK_TIMEOUT_S = 20


def qwen_prompt(query: str, doc: str, instruction: str = INSTRUCTION) -> str:
    return _PREFIX + BODY.format(instruction=instruction, query=query, doc=doc) + _SUFFIX


def p_yes(yes: np.ndarray, no: np.ndarray) -> np.ndarray:
    """softmax over the (no, yes) logits, as the card does. tanh form of the sigmoid: never overflows np.exp."""
    diff = np.asarray(yes, dtype=np.float64) - np.asarray(no, dtype=np.float64)
    return 0.5 * (1.0 + np.tanh(0.5 * diff))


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
    def __init__(self, name: str, max_len: int = 2048, batch: int = 8, *, device=None, snapshot=None):
        if snapshot is None:
            _need(QWEN)
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.name, self.batch, self.max_len = name, batch, max_len
        dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        path = snapshot if snapshot is not None else QWEN
        offline = {"local_files_only": True, "trust_remote_code": False} if snapshot is not None else {}
        self.tok = AutoTokenizer.from_pretrained(path, padding_side="left", **offline)
        self.yes, self.no = self.tok.convert_tokens_to_ids("yes"), self.tok.convert_tokens_to_ids("no")
        _check_yes_no(self.tok, self.yes, self.no)
        self.m = AutoModelForCausalLM.from_pretrained(
            path, torch_dtype=torch.float16 if dev == "cuda" else torch.float32, **offline,
        ).to(dev).eval()
        parameter = next(self.m.parameters())
        self.device, self.dtype = parameter.device.type, str(parameter.dtype).removeprefix("torch.")
        if device == "cpu" and (self.device, self.dtype) != ("cpu", "float32"):
            raise BackendUnavailable("Qwen CPU evaluation requires float32 weights on CPU")
        self.pre = self.tok.encode(_PREFIX, add_special_tokens=False)
        self.suf = self.tok.encode(_SUFFIX, add_special_tokens=False)

    def pair_inputs(self, query, docs, instruction=INSTRUCTION):
        """Use the card's prefix/body/suffix inputs and measure the whole pair without clipping."""
        for start in range(0, len(docs), self.batch):
            body = [BODY.format(instruction=instruction, query=query, doc=d) for d in docs[start:start + self.batch]]
            encoded = self.tok(body, add_special_tokens=False, padding=False, truncation=False,
                               return_attention_mask=False)["input_ids"]
            yield from (self.pre + tokens + self.suf for tokens in encoded)

    def pair_logits(self, pairs):
        """Raw yes-minus-no for one complete batch, without allocating logits for prompt tokens."""
        if not pairs or len(pairs) > self.batch or any(len(ids) > self.max_len for ids in pairs):
            raise ValueError("Qwen pair batch exceeds its configured limit")
        encoded = self.tok.pad({"input_ids": pairs}, padding=True, return_attention_mask=True,
                               return_tensors="pt").to(self.m.device)
        return qwen_last_token_margins(self.m, encoded, self.yes, self.no)

    def score(self, query, docs):
        import torch
        out = []
        for i in range(0, len(docs), self.batch):
            # card recipe: truncate the body (instruct+query+doc), then wrap with the fixed prefix/suffix tokens
            body = [BODY.format(instruction=INSTRUCTION, query=query, doc=d) for d in docs[i:i + self.batch]]
            ids = self.tok(body, padding=False, truncation="longest_first", return_attention_mask=False,
                           max_length=self.max_len - len(self.pre) - len(self.suf))["input_ids"]
            enc = self.tok.pad({"input_ids": [self.pre + x + self.suf for x in ids]}, padding=True, return_tensors="pt").to(self.m.device)
            with torch.no_grad():
                last = self.m(**enc).logits[:, -1, :].float()
            out += p_yes(last[:, self.yes].cpu().numpy(), last[:, self.no].cpu().numpy()).tolist()
        return np.asarray(out, dtype=np.float32)


def _check_yes_no(tok, yes, no):
    """yes/no must each map to one distinct single token, whatever the snapshot; else scoring reads the wrong logits."""
    if yes == no or any(type(token) is not int or tok.encode(label, add_special_tokens=False) != [token]
                        for label, token in (("yes", yes), ("no", no))):
        raise BackendUnavailable("Qwen yes and no must be distinct single tokens")


def qwen_last_token_margins(model, encoded, yes: int, no: int):
    import torch

    with torch.inference_mode():
        last = model(**encoded, logits_to_keep=1, use_cache=False).logits[:, -1].float()
        return (last[:, yes] - last[:, no]).cpu().numpy()


class Kanon:
    def __init__(self, name: str):
        if not config.key("ISAACUS_API_KEY"):
            raise BackendUnavailable("ISAACUS_API_KEY not set")
        raise BackendUnavailable("kanon-2-reranker HTTP call not implemented")




class OpenRouterReranker:
    """cohere/rerank-5-fast through OpenRouter. Scores are aligned 1:1 with the docs passed in; the response must cover 0..n-1 exactly."""

    def __init__(self, name: str = "openrouter", *, model: str | None = None, timeout: float = OPENROUTER_RERANK_TIMEOUT_S):
        k = config.key("OPENROUTER_API_KEY")
        if not k:
            raise BackendUnavailable("OPENROUTER_API_KEY not set in .env")
        self.name, self.timeout, self.k = name, timeout, k
        self.model = model or os.getenv("OPENROUTER_RERANK_MODEL") or OPENROUTER_RERANK_MODEL
        self.last_meta: dict = {}

    def score_with_meta(self, query, docs) -> dict:
        docs = list(docs)
        if not docs:
            self.last_meta = {"scores": np.zeros((0,), dtype=np.float32), "margin": None, "model": self.model, "latency_ms": 0.0, "usage": {}}
            return self.last_meta
        body, latency = openrouter_post(OPENROUTER_RERANK_URL, {"model": self.model, "query": query, "documents": docs, "top_n": len(docs)},
                                        self.k, timeout=self.timeout, what="openrouter rerank", stage="rerank")
        items = _indexed(body.get("results"), len(docs), "openrouter rerank", "relevance_score")
        raw = [it["relevance_score"] for it in items]
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in raw):
            raise ProviderRequestError("malformed_response", None, "openrouter rerank: relevance_score is not numeric")
        scores = np.asarray(raw, dtype=np.float64)
        if not np.all(np.isfinite(scores)):
            raise ProviderRequestError("non_finite", None, "openrouter rerank: relevance_score has NaN/Inf")
        top = np.sort(scores)[::-1]
        usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        self.last_meta = {"scores": scores.astype(np.float32), "margin": float(top[0] - top[1]) if len(top) >= 2 else None,
                          "model": self.model, "latency_ms": latency, "usage": dict(usage)}
        return self.last_meta

    def score(self, query, docs):
        return self.score_with_meta(query, docs)["scores"]

    def logits(self, query, docs):
        """OpenRouter returns relevance only; no raw logits are exposed, so the same aligned scores serve both."""
        return self.score(query, docs)


REGISTRY = {"bge-reranker-v2-m3": BGEReranker, "qwen3-reranker-0.6b": QwenReranker, "kanon-2-reranker": Kanon,
            "openrouter": OpenRouterReranker, OPENROUTER_RERANK_MODEL: OpenRouterReranker}


def get_reranker(name: str):
    if name not in REGISTRY:
        raise UnknownBackend(f"unknown reranker {name!r}; registered: {', '.join(sorted(REGISTRY))}")
    return REGISTRY[name](name)
