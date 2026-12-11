"""Hosted OpenRouter embed/rerank adapters, Isaacus index validation and the template explainer. No network: httpx.post is faked."""
import json

import httpx
import numpy as np
import pytest

from pipeline.models import embed, rerank
from pipeline.models.embed import Isaacus, OpenRouterEmbed, ProviderRequestError
from pipeline.models.explain import TemplateExplainer
from pipeline.models.interfaces import BackendUnavailable
from pipeline.models.rerank import OpenRouterReranker

KEY = "sk-or-v1-SECRET-KEY-123"
DIM = 1024


class Resp:
    def __init__(self, body=None, status=200, bad_json=False):
        self.status_code, self._body, self._bad = status, body, bad_json

    def json(self):
        if self._bad:
            raise json.JSONDecodeError("nope", "", 0)
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=None, response=self)


@pytest.fixture
def post(monkeypatch):
    """Queue responses (or exceptions); record every call."""
    calls, queue = [], []

    def fake(url, **kw):
        calls.append({"url": url, **kw})
        r = queue.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(httpx, "post", fake)
    monkeypatch.setattr(embed.config, "key", lambda n: KEY if n == "OPENROUTER_API_KEY" else None)
    fake.calls, fake.queue = calls, queue
    return fake


def vec(seed, dim=DIM):
    return np.random.default_rng(seed).normal(size=dim).tolist()


def emb_body(n, order=None, dim=DIM, usage=None):
    order = order if order is not None else list(range(n))
    return {"data": [{"object": "embedding", "index": i, "embedding": vec(i, dim)} for i in order],
            "model": "qwen/qwen3-embedding-4b", "usage": usage or {"prompt_tokens": 7 * n, "total_tokens": 7 * n, "cost": 0.0001 * n}}


def assert_no_key(e: Exception):
    assert KEY not in str(e) and KEY not in repr(e) and all(KEY not in str(a) for a in e.args)


# ---- OpenRouterEmbed ----

def test_embed_sorts_out_of_order_indices_normalises_and_reports_usage(post):
    post.queue.append(Resp(emb_body(3, order=[2, 0, 1])))
    e = OpenRouterEmbed()
    out = e.embed(["a", "b", "c"])
    assert out.shape == (3, DIM) and out.dtype == np.float32
    assert np.allclose(np.linalg.norm(out, axis=1), 1.0, atol=1e-5)
    for i in range(3):  # row i must be the vector the provider labelled index i
        want = np.asarray(vec(i)) / np.linalg.norm(vec(i))
        assert np.allclose(out[i], want, atol=1e-5)
    c = post.calls[0]
    assert c["url"] == "https://openrouter.ai/api/v1/embeddings"
    assert c["json"] == {"model": "qwen/qwen3-embedding-4b", "input": ["a", "b", "c"], "dimensions": 1024}
    assert c["headers"] == {"Authorization": f"Bearer {KEY}"}
    u = e.last_usage
    assert u["prompt_tokens"] == 21 and u["total_tokens"] == 21 and u["cost"] == pytest.approx(0.0003)
    assert u["model"] == "qwen/qwen3-embedding-4b" and u["latency_ms"] >= 0


def test_embed_batches_at_64_and_empty_makes_no_call(post):
    post.queue += [Resp(emb_body(64)), Resp(emb_body(6))]
    out = OpenRouterEmbed().embed([f"t{i}" for i in range(70)])
    assert out.shape == (70, DIM) and [len(c["json"]["input"]) for c in post.calls] == [64, 6]
    assert OpenRouterEmbed().embed([]).shape == (0, DIM) and len(post.calls) == 2


def test_embed_needs_key(monkeypatch):
    monkeypatch.setattr(embed.config, "key", lambda n: None)
    with pytest.raises(BackendUnavailable, match="OPENROUTER_API_KEY not set in .env"):
        OpenRouterEmbed()


@pytest.mark.parametrize("mutate,reason", [
    (lambda b: b["data"].append(b["data"][0]), "bad_indices"),                       # too many items
    (lambda b: b["data"].pop(), "bad_indices"),                                      # too few
    (lambda b: b["data"][1].update(index=0), "bad_indices"),                         # duplicate index
    (lambda b: b["data"][1].update(index=5), "bad_indices"),                         # out of range
    (lambda b: b["data"][1].update(index=-1), "bad_indices"),
    (lambda b: b["data"][1].pop("index"), "bad_indices"),                            # missing index
    (lambda b: b["data"][1].update(index="1"), "bad_indices"),
    (lambda b: b["data"][1].update(embedding=vec(1, 768)), "bad_dimension"),
    (lambda b: b["data"][1]["embedding"].__setitem__(3, float("nan")), "non_finite"),
    (lambda b: b["data"][1]["embedding"].__setitem__(3, float("inf")), "non_finite"),
    (lambda b: b["data"][1].update(embedding=[0.0] * DIM), "malformed_response"),
    (lambda b: b["data"][1].update(embedding="oops"), "malformed_response"),
    (lambda b: b.update(data="x"), "malformed_response"),
])
def test_embed_rejects_corrupt_responses(post, mutate, reason):
    body = emb_body(3)
    mutate(body)
    post.queue.append(Resp(body))
    with pytest.raises(ProviderRequestError) as ei:
        OpenRouterEmbed().embed(["a", "b", "c"])
    assert ei.value.reason == reason
    assert_no_key(ei.value)


@pytest.mark.parametrize("resp,reason,status", [
    (Resp({"error": {"message": "credits"}}, status=402), "credit_out_402", 402),
    (Resp({"error": {"message": "blocked"}}, status=404), "model_unavailable_404", 404),
    (Resp({"error": {"message": "slow down"}}, status=429), "rate_limit_429", 429),
    (Resp({}, status=401), "auth_401", 401),
    (Resp({}, status=503), "http_503", 503),
    (httpx.ReadTimeout("took too long"), "timeout", None),
    (httpx.ConnectError(f"conn refused Bearer {KEY}"), "network_error", None),
    (Resp(bad_json=True), "malformed_response", 200),
    (Resp([1, 2]), "malformed_response", 200),
])
def test_embed_translates_provider_failures_without_leaking_key(post, resp, reason, status):
    post.queue.append(resp)
    with pytest.raises(ProviderRequestError) as ei:
        OpenRouterEmbed().embed(["a"])
    assert ei.value.reason == reason and ei.value.status_code == status and isinstance(ei.value, RuntimeError)
    assert_no_key(ei.value)


def test_embed_registry_and_get_embedder(monkeypatch):
    monkeypatch.setattr(embed.config, "key", lambda n: KEY)
    for name in ("openrouter", "qwen/qwen3-embedding-4b"):
        assert isinstance(embed.get_embedder(name), OpenRouterEmbed)
        assert embed.KEYS[name] == "OPENROUTER_API_KEY"
    with pytest.raises(BackendUnavailable, match="unknown embedder 'nope'"):
        embed.get_embedder("nope")
    with pytest.raises(KeyError):  # older callers catch KeyError
        embed.get_embedder("nope")
    assert embed.embedder_status()["openrouter"] == "ok"
    monkeypatch.setattr(embed.config, "key", lambda n: None)
    assert embed.embedder_status()["openrouter"] == "OPENROUTER_API_KEY not set"


# ---- Isaacus ----

def isaacus_body(order, dim=4):
    return {"embeddings": [{"index": i, "embedding": [float(i + 1)] + [0.5] * (dim - 1)} for i in order]}


@pytest.fixture
def isaacus(monkeypatch):
    monkeypatch.setattr(embed.config, "key", lambda n: "isaacus-key")
    return Isaacus()


def test_isaacus_reorders_valid_indices(post, isaacus):
    post.queue.append(Resp(isaacus_body([1, 2, 0])))
    out = isaacus.embed(["a", "b", "c"])
    assert out.shape == (3, 4) and out[0, 0] < out[1, 0] < out[2, 0]  # first coord grows with the labelled index


@pytest.mark.parametrize("order", [[0, 0, 1], [0, 1], [0, 1, 2, 2], [0, 1, 7], [-1, 0, 1]])
def test_isaacus_rejects_corrupt_indices(post, isaacus, order):
    post.queue.append(Resp(isaacus_body(order)))
    with pytest.raises(ProviderRequestError) as ei:
        isaacus.embed(["a", "b", "c"])
    assert ei.value.reason == "bad_indices"


def test_isaacus_rejects_missing_index_key_and_missing_embeddings(post, isaacus):
    body = isaacus_body([0, 1])
    del body["embeddings"][1]["index"]
    post.queue += [Resp(body), Resp({"nope": []})]
    for _ in range(2):
        with pytest.raises(ProviderRequestError):
            isaacus.embed(["a", "b"])


# ---- OpenRouterReranker ----

def rr_body(scores, order=None, usage=None):
    order = order if order is not None else list(range(len(scores)))
    return {"results": [{"index": i, "relevance_score": scores[i]} for i in order], "usage": usage or {"search_units": 1, "cost": 0.00002}}


def test_rerank_aligns_scores_to_doc_order_and_computes_margin(post):
    post.queue.append(Resp(rr_body([0.1, 0.9, 0.4], order=[1, 2, 0])))  # provider returns sorted by relevance
    r = OpenRouterReranker()
    meta = r.score_with_meta("q", ["d0", "d1", "d2"])
    assert meta["scores"].dtype == np.float32 and meta["scores"].tolist() == pytest.approx([0.1, 0.9, 0.4])
    assert meta["margin"] == pytest.approx(0.5) and meta["model"] == "cohere/rerank-5-fast"
    assert meta["latency_ms"] >= 0 and meta["usage"]["cost"] == 0.00002
    c = post.calls[0]
    assert c["url"] == "https://openrouter.ai/api/v1/rerank" and c["headers"] == {"Authorization": f"Bearer {KEY}"}
    assert c["json"] == {"model": "cohere/rerank-5-fast", "query": "q", "documents": ["d0", "d1", "d2"], "top_n": 3}
    post.queue.append(Resp(rr_body([0.3, 0.8])))
    assert r.score("q", ["a", "b"]).tolist() == pytest.approx([0.3, 0.8])


def test_rerank_single_doc_has_no_margin_and_empty_makes_no_call(post):
    post.queue.append(Resp(rr_body([0.7])))
    r = OpenRouterReranker()
    assert r.score_with_meta("q", ["only"])["margin"] is None
    empty = r.score("q", [])
    assert empty.shape == (0,) and empty.dtype == np.float32 and len(post.calls) == 1
    assert r.score_with_meta("q", [])["margin"] is None


def test_rerank_needs_key(monkeypatch):
    monkeypatch.setattr(rerank.config, "key", lambda n: None)
    with pytest.raises(BackendUnavailable, match="OPENROUTER_API_KEY"):
        OpenRouterReranker()


@pytest.mark.parametrize("mutate,reason", [
    (lambda b: b["results"].pop(), "bad_indices"),
    (lambda b: b["results"][0].update(index=1), "bad_indices"),
    (lambda b: b["results"][0].update(index=9), "bad_indices"),
    (lambda b: b["results"][0].pop("relevance_score"), "malformed_response"),
    (lambda b: b["results"][0].update(relevance_score=float("nan")), "non_finite"),
    (lambda b: b["results"][0].update(relevance_score=None), "malformed_response"),
    (lambda b: b.pop("results"), "malformed_response"),
])
def test_rerank_rejects_corrupt_responses(post, mutate, reason):
    body = rr_body([0.2, 0.8])
    mutate(body)
    post.queue.append(Resp(body))
    with pytest.raises(ProviderRequestError) as ei:
        OpenRouterReranker().score("q", ["a", "b"])
    assert ei.value.reason == reason
    assert_no_key(ei.value)


@pytest.mark.parametrize("resp,reason", [
    (Resp({}, status=402), "credit_out_402"), (Resp({}, status=404), "model_unavailable_404"), (Resp({}, status=429), "rate_limit_429"),
    (httpx.ConnectTimeout("t"), "timeout"), (Resp(bad_json=True), "malformed_response"),
])
def test_rerank_translates_provider_failures_without_leaking_key(post, resp, reason):
    post.queue.append(resp)
    with pytest.raises(ProviderRequestError) as ei:
        OpenRouterReranker().score("q", ["a"])
    assert ei.value.reason == reason
    assert_no_key(ei.value)


def test_rerank_registry(monkeypatch):
    monkeypatch.setattr(rerank.config, "key", lambda n: KEY)
    for name in ("openrouter", "cohere/rerank-5-fast"):
        assert isinstance(rerank.get_reranker(name), OpenRouterReranker)
    with pytest.raises(KeyError):
        rerank.get_reranker("nope")


# ---- TemplateExplainer ----

def explain(clause, base):
    r = TemplateExplainer().explain(clause, base)
    assert r["backend"] == "template" and set(r["deltas"]) == {"numeric_changes", "added_terms", "removed_terms"}
    return r


def test_explainer_unchanged_wording():
    for c, b in [("same", "same"), ("Pay within 30 days.", "pay  within\n30 days.")]:
        r = explain(c, b)
        assert r["text"] == "Matches the baseline wording." and r["deltas"] == {"numeric_changes": [], "added_terms": [], "removed_terms": []}


@pytest.mark.parametrize("clause,base,frm,to", [
    ("pay within 60 days", "pay within 30 days", "30 days", "60 days"),
    ("capped at fees paid in the prior 12 months", "capped at fees paid in the prior 24 months", "24 months", "12 months"),
    ("capped at fees paid in the prior twelve months", "capped at fees paid in the prior six months", "six months", "twelve months"),
    ("liability up to $50,000", "liability up to $5,000", "$5,000", "$50,000"),
    ("a 10% late fee", "a 5% late fee", "5%", "10%"),
    ("liability of 3x the fees", "liability of 1x the fees", "1x", "3x"),
])
def test_explainer_reports_numeric_threshold_changes(clause, base, frm, to):
    r = explain(clause, base)
    (c,) = r["deltas"]["numeric_changes"]
    assert c["from"] == frm and c["to"] == to
    assert frm in r["text"] and to in r["text"] and "became" not in r["text"] and len(r["text"].split(". ")) <= 2


def test_explainer_equivalent_number_spellings_are_not_a_threshold_change():
    r = explain("fees paid in the prior 12 months.", "fees paid in the prior twelve months.")
    assert r["deltas"]["numeric_changes"] == [] and "twelve" in r["text"] and "12" in r["text"]
    assert explain("fee of $5 million", "fee of $5,000,000")["deltas"]["numeric_changes"] == []


def test_explainer_added_and_removed_carve_outs():
    cap = "In no event shall liability exceed the fees paid in the prior twelve months, including consequential damages."
    carved = "In no event shall liability exceed the fees paid in the prior twelve months, except for fraud or willful misconduct."
    r = explain(carved, cap)
    assert {"fraud", "willful misconduct"} <= set(r["deltas"]["added_terms"]) and "consequential damages" in r["deltas"]["removed_terms"]
    assert r["deltas"]["numeric_changes"] == [] and "fraud" in r["text"] and "consequential damages" in r["text"]
    r = explain("Liability is uncapped.", "Liability shall not exceed the fees paid.")
    assert "uncapped or unlimited liability" in r["deltas"]["added_terms"] and "amount cap" in r["deltas"]["removed_terms"]
    r = explain("Supplier may terminate in its sole discretion on written notice.", "Supplier may terminate for reasonable cause.")
    assert {"sole discretion", "written notice"} <= set(r["deltas"]["added_terms"]) and "reasonableness" in r["deltas"]["removed_terms"]


def test_explainer_falls_back_to_concise_wording_difference():
    r = explain("Buyer shall pay the invoice promptly.", "Buyer shall pay the invoice on receipt.")
    assert r["text"].startswith("Wording differs from the baseline:") and r["deltas"]["numeric_changes"] == []
    assert "promptly" in r["text"] and "difflib" not in r["text"] and "became" not in r["text"]


def test_openrouter_calls_are_metered_through_spend(post, monkeypatch):
    """Hosted embed and rerank POSTs go through spend.http_attempt, so a metered run admits and prices them."""
    seen, real = [], embed.spend.http_attempt

    def spy(provider, model, send, *, stage="provider"):
        seen.append((provider, model, stage))
        return real(provider, model, send, stage=stage)

    monkeypatch.setattr(embed.spend, "http_attempt", spy)
    post.queue += [Resp({"data": [{"index": 0, "embedding": vec(0)}]}), Resp({"results": [{"index": 0, "relevance_score": 0.5}]})]
    OpenRouterEmbed().embed(["a"])
    OpenRouterReranker().score("q", ["d"])
    assert seen == [("openrouter", embed.OPENROUTER_EMBED_MODEL, "embedding"), ("openrouter", rerank.OPENROUTER_RERANK_MODEL, "rerank")]
