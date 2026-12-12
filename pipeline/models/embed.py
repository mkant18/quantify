"""Embedders. The production path is the hosted 0.6B (AI Gateway, EMBED_API_URL); OpenRouter qwen3-embedding-4b is an explicit opt-in (Decision 51); API embedders raise BackendUnavailable without a key.
Local sentence-transformers (Decision 48: roadmap Local-Only Edition) import torch lazily inside Local.__init__, never at module import."""
from __future__ import annotations

import math
import os
import time

import httpx
import numpy as np

from pipeline import config, spend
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
OPENROUTER_EMBED_MODEL = "qwen/qwen3-embedding-4b"  # override with OPENROUTER_EMBED_MODEL in .env
OPENROUTER_EMBED_MODEL_DEFAULT = OPENROUTER_EMBED_MODEL  # the name the retrieval layer and its tests use
OPENROUTER_EMBED_DIM = 1024  # Matryoshka cut matching the pgvector column; override with OPENROUTER_EMBED_DIMENSIONS in .env
OPENROUTER_BATCH = 64
KEYS = {**{n: "VOYAGE_API_KEY" for n in VOYAGE}, "cohere": "COHERE_API_KEY", "isaacus": "ISAACUS_API_KEY", "openai": "OPENAI_API_KEY",
        "openrouter": "OPENROUTER_API_KEY", OPENROUTER_EMBED_MODEL: "OPENROUTER_API_KEY"}


class ProviderRequestError(RuntimeError):
    """A hosted provider answered badly. `reason` is a stable slug (credit_out_402, model_unavailable_404, rate_limit_429, timeout,
    network_error, malformed_response, bad_indices, bad_dimension, non_finite, auth_<code>, http_<code>). The message never carries
    credentials; `response` is the raw httpx response when there was one (kept off repr/str)."""

    def __init__(self, reason: str, status_code: int | None = None, message: str = "", response=None):
        super().__init__(f"{reason}: {message}" if message else reason)
        self.reason, self.status_code, self.response = reason, status_code, response


class UnknownBackend(BackendUnavailable, KeyError):
    """An unregistered backend name. Also a KeyError so older `except KeyError` callers keep working."""

    def __str__(self):
        return RuntimeError.__str__(self)


_HTTP_REASONS = {402: "credit_out_402", 404: "model_unavailable_404", 429: "rate_limit_429"}


def openrouter_post(url: str, payload: dict, key: str, *, timeout: float, what: str, stage: str = "provider"):
    """POST JSON to OpenRouter -> (parsed JSON dict, latency_ms). Every failure becomes a ProviderRequestError with no key in it.
    The request goes through spend.http_attempt, so inside a metered run it is admitted against the cap and its receipt settled."""
    t0 = time.perf_counter()
    try:
        r, _ = spend.http_attempt("openrouter", str(payload.get("model", "")),
                                  lambda: httpx.post(url, json=payload, headers={"Authorization": f"Bearer {key}"}, timeout=timeout),
                                  stage=stage)
    except httpx.TimeoutException:
        raise ProviderRequestError("timeout", None, f"{what} request timed out after {timeout}s") from None
    except httpx.HTTPError as e:
        raise ProviderRequestError("network_error", None, f"{what} request failed ({type(e).__name__})") from None
    latency = (time.perf_counter() - t0) * 1000
    code = r.status_code
    if code >= 400:
        reason = _HTTP_REASONS.get(code) or (f"auth_{code}" if code in (401, 403) else f"http_{code}")
        raise ProviderRequestError(reason, code, f"{what} returned HTTP {code}", response=r)
    try:
        body = r.json()
    except ValueError:
        raise ProviderRequestError("malformed_response", code, f"{what} returned invalid JSON", response=r) from None
    if not isinstance(body, dict):
        raise ProviderRequestError("malformed_response", code, f"{what} returned a non-object body", response=r)
    return body, latency


def _indexed(items, n: int, what: str, field: str):
    """Items must be dicts carrying an int `index`; the indices must be exactly 0..n-1 once each. Returns items in index order."""
    if not isinstance(items, list):
        raise ProviderRequestError("malformed_response", None, f"{what}: results are not a list")
    if len(items) != n:
        raise ProviderRequestError("bad_indices", None, f"{what}: expected {n} items, got {len(items)}")
    seen = [None] * n
    for it in items:
        i = it.get("index") if isinstance(it, dict) else None
        if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < n:
            raise ProviderRequestError("bad_indices", None, f"{what}: index {i!r} outside 0..{n - 1}")
        if seen[i] is not None:
            raise ProviderRequestError("bad_indices", None, f"{what}: duplicate index {i}")
        if field not in it:
            raise ProviderRequestError("malformed_response", None, f"{what}: item {i} has no {field!r}")
        seen[i] = it
    return seen


def _vector(v, dim: int | None, what: str) -> np.ndarray:
    try:
        a = np.asarray(v, dtype=np.float64)
    except (TypeError, ValueError):
        raise ProviderRequestError("malformed_response", None, f"{what}: embedding is not numeric") from None
    if a.ndim != 1 or a.size == 0 or (dim is not None and a.size != dim):
        raise ProviderRequestError("bad_dimension", None, f"{what}: embedding shape {a.shape}, expected ({dim or 'n'},)")
    if not np.all(np.isfinite(a)):
        raise ProviderRequestError("non_finite", None, f"{what}: embedding has NaN/Inf")
    if not np.any(a):
        raise ProviderRequestError("malformed_response", None, f"{what}: all-zero embedding")
    return a


def _ordered_vectors(items, n: int, what: str, dim: int | None = None) -> list[np.ndarray]:
    """Strict 0..n-1 index check, then input-order vectors (same dimension, finite)."""
    vecs = [_vector(it["embedding"], dim, what) for it in _indexed(items, n, what, "embedding")]
    if len({v.size for v in vecs}) > 1:
        raise ProviderRequestError("bad_dimension", None, f"{what}: embeddings differ in dimension")
    return vecs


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
            items = body.get("embeddings") if isinstance(body, dict) else None
            if not isinstance(items, list):
                raise ProviderRequestError("malformed_response", None, "isaacus: no embeddings in response")
            out += _ordered_vectors(items, len(b), "isaacus")
        return _unit(out)


class OpenRouterEmbed:
    """qwen/qwen3-embedding-4b through OpenRouter at 1024 dims. Strict about the response: wrong count/index/dimension/NaN raises
    ProviderRequestError instead of silently misaligning vectors with texts. `last_usage` holds the latest embed() call's telemetry."""

    def __init__(self, name="openrouter", *, model: str | None = None, timeout: float = 60.0, dimensions: int | None = None):
        self.name, self.timeout, self.k = name, timeout, _need_key(name)
        self.model = model or os.getenv("OPENROUTER_EMBED_MODEL") or OPENROUTER_EMBED_MODEL
        env_dims = os.getenv("OPENROUTER_EMBED_DIMENSIONS")
        self.dimensions = dimensions or (int(env_dims) if env_dims else OPENROUTER_EMBED_DIM)
        self.last_usage: dict = {}

    def embed(self, texts, kind="doc"):
        texts = list(texts)
        usage = {"prompt_tokens": 0, "total_tokens": 0, "cost": None, "latency_ms": 0.0, "model": self.model}
        self.last_usage = usage
        out = []
        for b in _batches(texts, OPENROUTER_BATCH):
            body, latency = openrouter_post(OPENROUTER_EMBED_URL, {"model": self.model, "input": b, "dimensions": self.dimensions},
                                            self.k, timeout=self.timeout, what="openrouter embeddings", stage="embedding")
            out += _ordered_vectors(body.get("data"), len(b), "openrouter embeddings", self.dimensions)
            u = body.get("usage") if isinstance(body.get("usage"), dict) else {}
            usage["latency_ms"] += latency
            for f in ("prompt_tokens", "total_tokens"):
                usage[f] += u.get(f) if isinstance(u.get(f), (int, float)) else 0
            if isinstance(u.get("cost"), (int, float)) and math.isfinite(u["cost"]):
                usage["cost"] = (usage["cost"] or 0.0) + u["cost"]
        if not out:
            return np.zeros((0, self.dimensions), dtype=np.float32)
        return _unit(out)


class OpenAIEmbed:
    def __init__(self, name="openai"):
        import openai
        self.name, self.c = name, openai.OpenAI(api_key=_need_key(name))

    def embed(self, texts, kind="doc"):
        return _unit([d.embedding for b in _batches(texts, 128)
                      for d in self.c.embeddings.create(model=OPENAI_EMBED_MODEL, input=b).data])


class OllamaStub:
    def __init__(self, name="ollama"):
        raise BackendUnavailable("Ollama is not running (OLLAMA_URL in .env); this backend is a stub")


REGISTRY = {**{n: Local for n in LOCAL}, **{n: Voyage for n in VOYAGE},
            "cohere": Cohere, "isaacus": Isaacus, "openai": OpenAIEmbed, "ollama": OllamaStub,
            "openrouter": OpenRouterEmbed, OPENROUTER_EMBED_MODEL: OpenRouterEmbed}


def get_embedder(name: str, *, device: str | None = None):
    """Build an embedder or raise BackendUnavailable with the reason."""
    name = {repo: n for n, repo in LOCAL.items()}.get(name, name)  # .env may hold the HF repo id
    if name not in REGISTRY:
        raise UnknownBackend(f"unknown embedder {name!r}; registered: {', '.join(sorted(REGISTRY))}")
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
