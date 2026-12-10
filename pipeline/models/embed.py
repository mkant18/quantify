"""Embedders. Local sentence-transformers need no key; API ones raise BackendUnavailable without one."""
from __future__ import annotations

import os

import numpy as np

from pipeline import config
from pipeline.models.interfaces import BackendUnavailable

LOCAL = {"qwen3-0.6b": "Qwen/Qwen3-Embedding-0.6B", "qwen3-4b": "Qwen/Qwen3-Embedding-4B", "bge-m3": "BAAI/bge-m3"}
VOYAGE = ("voyage-law-2", "voyage-4-large", "voyage-4-nano")
# TODO verify endpoint AND response shape ({"embeddings": [{"index", "embedding"}]}) against the Isaacus API reference before the first keyed run;
# both come from public docs/integration guides and were never called.
ISAACUS_URL = "https://api.isaacus.com/v1/embeddings"
ISAACUS_MODEL = "kanon-2-embedder"
COHERE_MODEL = "embed-v4.0"  # read Cohere's benchmarking terms first (doc 11)
OPENAI_EMBED_MODEL = "text-embedding-3-large"
OPENROUTER_EMBED_URL = "https://openrouter.ai/api/v1/embeddings"
OPENROUTER_EMBED_MODEL_DEFAULT = "qwen/qwen3-embedding-4b"  # override with OPENROUTER_EMBED_MODEL in .env
KEYS = {**{n: "VOYAGE_API_KEY" for n in VOYAGE}, "cohere": "COHERE_API_KEY", "isaacus": "ISAACUS_API_KEY",
        "openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY"}


def _unit(a) -> np.ndarray:
    a = np.asarray(a, dtype=np.float32)
    return a / np.clip(np.linalg.norm(a, axis=1, keepdims=True), 1e-12, None)


def _batches(texts, n):
    texts = list(texts)
    for i in range(0, len(texts), n):
        yield texts[i:i + n]


def _cached(repo: str) -> bool:
    import glob
    import os
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return False
    c = try_to_load_from_cache(repo, "config.json")
    # weights must exist, not just config.json (a download may be mid-flight)
    return isinstance(c, str) and any(glob.glob(os.path.join(os.path.dirname(c), w)) for w in ("*.safetensors", "pytorch_model*.bin"))


def _need_key(name: str) -> str:
    if not config.key(KEYS[name]):
        raise BackendUnavailable(f"{KEYS[name]} not set in .env")
    return config.key(KEYS[name])


def _by_index(items, n: int, what: str):
    """Order response items by 'index', validating strict 0..n-1 coverage (no gaps, duplicates or out-of-range)."""
    idx = [e["index"] for e in items]
    if sorted(idx) != list(range(n)):
        raise ValueError(f"{what}: response indices must cover 0..{n - 1} exactly, got {idx}")
    return [e["embedding"] for e in sorted(items, key=lambda e: e["index"])]


class Local:
    def __init__(self, name: str, max_len: int = 1024, *, device: str | None = None):
        self.name, repo = name, LOCAL[name]
        if not _cached(repo):
            raise BackendUnavailable(f"{repo} is not in HF_HOME; download it first")
        import torch
        from sentence_transformers import SentenceTransformer
        dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.m = SentenceTransformer(repo, device=dev, model_kwargs={"torch_dtype": torch.float16 if dev == "cuda" else torch.float32})
        self.m.max_seq_length = max_len
        self.qprompt = "query" if "query" in (self.m.prompts or {}) else None  # Qwen3 ships a query prompt; BGE-M3 needs none

    def n_truncated(self, texts) -> int:
        """Clauses longer than max_seq_length tokens (their tail is not embedded)."""
        n, tok = self.m.max_seq_length, self.m.tokenizer
        return sum(len(i) > n for i in tok(list(texts), add_special_tokens=False)["input_ids"])

    def embed(self, texts, kind="doc"):
        kw = {"prompt_name": self.qprompt} if kind == "query" and self.qprompt else {}
        return _unit(self.m.encode(list(texts), batch_size=16, convert_to_numpy=True, show_progress_bar=False, **kw))


class Voyage:
    def __init__(self, name: str):
        import voyageai
        self.name, self.c = name, voyageai.Client(api_key=_need_key(name))

    def embed(self, texts, kind="doc"):
        it = "query" if kind == "query" else "document"
        return _unit([e for b in _batches(texts, 64) for e in self.c.embed(b, model=self.name, input_type=it).embeddings])


class Cohere:
    def __init__(self, name="cohere"):
        import cohere
        self.name, self.c = name, cohere.ClientV2(api_key=_need_key(name))

    def embed(self, texts, kind="doc"):
        it = "search_query" if kind == "query" else "search_document"
        return _unit([e for b in _batches(texts, 64)
                      for e in self.c.embed(texts=b, model=COHERE_MODEL, input_type=it, embedding_types=["float"]).embeddings.float_])


class Isaacus:
    def __init__(self, name="isaacus"):
        self.name, self.k = name, _need_key(name)

    def embed(self, texts, kind="doc"):
        import httpx
        from pipeline import spend
        task = "retrieval/query" if kind == "query" else "retrieval/document"
        out = []
        for b in _batches(texts, 64):
            # http_attempt admits against the monthly cap and settles the receipt before the response is trusted,
            # exactly as the OpenRouter and AI Gateway embedders do.
            r, body = spend.http_attempt(
                "isaacus", ISAACUS_MODEL,
                lambda: httpx.post(ISAACUS_URL, headers={"Authorization": f"Bearer {self.k}"}, timeout=120,
                                   json={"model": ISAACUS_MODEL, "texts": b, "task": task}),
                stage="embedding",
            )
            r.raise_for_status()
            if not isinstance(body, dict) or not isinstance(body.get("embeddings"), list):
                raise ValueError("isaacus embeddings: response has no embeddings list")
            out += _by_index(body["embeddings"], len(b), "isaacus embeddings")
        return _unit(out)


class OpenAIEmbed:
    def __init__(self, name="openai"):
        import openai
        self.name, self.c = name, openai.OpenAI(api_key=_need_key(name))

    def embed(self, texts, kind="doc"):
        return _unit([d.embedding for b in _batches(texts, 128)
                      for d in self.c.embeddings.create(model=OPENAI_EMBED_MODEL, input=b).data])


class OpenRouterEmbed:
    """OpenRouter embeddings over its OpenAI-compatible endpoint ({"data": [{"index", "embedding"}]}); needs OPENROUTER_API_KEY."""

    def __init__(self, name: str = "openrouter", *, model: str | None = None, dimensions: int | None = 1024):
        self.name, self.key = name, _need_key(name)
        self.model = model or os.getenv("OPENROUTER_EMBED_MODEL") or OPENROUTER_EMBED_MODEL_DEFAULT
        env_dims = os.getenv("OPENROUTER_EMBED_DIMENSIONS")
        self.dimensions = int(env_dims) if env_dims else dimensions

    def embed(self, texts, kind="doc"):
        import httpx
        from pipeline import spend
        out = []
        for b in _batches(texts, 64):
            body = {"model": self.model, "input": b}
            if self.dimensions:
                body["dimensions"] = self.dimensions
            try:  # http_attempt admits against the monthly cap and settles the receipt, like every other paid backend
                r, data = spend.http_attempt("openrouter", self.model,
                                             lambda: httpx.post(OPENROUTER_EMBED_URL,
                                                                headers={"Authorization": f"Bearer {self.key}"},
                                                                json=body, timeout=120),
                                             stage="embedding")
            except httpx.HTTPError as e:
                raise BackendUnavailable(f"openrouter embeddings request failed: {e}") from e
            if r.status_code != 200:  # 402 (credits), 404 (model unknown) and friends all mean: skip this backend
                err = BackendUnavailable(f"openrouter embeddings HTTP {r.status_code}: {r.text[:200]}")
                err.status_code = r.status_code  # PgRepo._embed reads this: 402 must fall back, never 503
                raise err
            if not isinstance(data, dict) or not isinstance(data.get("data"), list):
                raise BackendUnavailable("openrouter embeddings: response has no data list")
            out += _by_index(data["data"], len(b), "openrouter embeddings")
        return _unit(out)


class OllamaStub:
    def __init__(self, name="ollama"):
        raise BackendUnavailable("Ollama is not running (OLLAMA_URL in .env); this backend is a stub")


REGISTRY = {**{n: Local for n in LOCAL}, **{n: Voyage for n in VOYAGE},
            "cohere": Cohere, "isaacus": Isaacus, "openai": OpenAIEmbed, "openrouter": OpenRouterEmbed, "ollama": OllamaStub}


def get_embedder(name: str, *, device: str | None = None):
    """Build an embedder or raise BackendUnavailable with the reason."""
    name = {repo: n for n, repo in LOCAL.items()}.get(name, name)  # .env may hold the HF repo id
    if device is not None and name in LOCAL:
        return REGISTRY[name](name, device=device)
    return REGISTRY[name](name)


def embedder_status() -> dict[str, str]:
    """name -> 'ok' or the reason it will not run. Does not load weights."""
    out = {}
    for n in REGISTRY:
        if n in LOCAL:
            out[n] = "ok" if _cached(LOCAL[n]) else f"{LOCAL[n]} not downloaded"
        elif n in KEYS:
            out[n] = "ok" if config.key(KEYS[n]) else f"{KEYS[n]} not set"
        else:
            out[n] = "stub: Ollama not running"
    return out
