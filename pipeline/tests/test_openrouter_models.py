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


# ---- Retrieval-layer behaviour carried over from the OpenRouter accuracy/speed branch ----
# (error contracts are covered above by the ProviderRequestError tests; these pin env overrides, the bounded rerank
# budget, Isaacus spend routing, the Qwen yes/no checks, p_yes stability and the Laya temperature map)
import warnings

em, rr = embed, rerank


def _postReturning(status, payload):
    calls = []

    def post(url, **kw):
        calls.append((url, kw))
        return httpx.Response(status, json=payload, request=httpx.Request("POST", url))

    return post, calls


@pytest.fixture
def keyed(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-or-key")


def test_openrouter_embed_defaults_and_env_overrides(keyed, monkeypatch):
    monkeypatch.delenv("OPENROUTER_EMBED_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_EMBED_DIMENSIONS", raising=False)
    e = em.OpenRouterEmbed()
    assert e.name == "openrouter" and e.model == em.OPENROUTER_EMBED_MODEL_DEFAULT and e.dimensions == 1024
    monkeypatch.setenv("OPENROUTER_EMBED_MODEL", "some/embed-model")
    monkeypatch.setenv("OPENROUTER_EMBED_DIMENSIONS", "512")
    e = em.OpenRouterEmbed()
    assert e.model == "some/embed-model" and e.dimensions == 512
    assert em.OpenRouterEmbed(model="explicit/model", dimensions=77).dimensions == 77


def test_openrouter_reranker_env_override_and_bounded_budget(keyed, monkeypatch):
    from api import reference_index as ri
    monkeypatch.delenv("OPENROUTER_RERANK_MODEL", raising=False)
    assert rr.OpenRouterReranker().model == rr.OPENROUTER_RERANK_MODEL_DEFAULT
    monkeypatch.setenv("OPENROUTER_RERANK_MODEL", "other/rerank-1")
    assert rr.OpenRouterReranker().model == "other/rerank-1"
    assert rr.OpenRouterReranker(model="explicit/r").model == "explicit/r"
    # the per-operation HTTP budget never exceeds the wait the retrieval layer is willing to give the call
    assert rr.OpenRouterReranker().timeout == rr.OPENROUTER_RERANK_TIMEOUT_S <= ri.RERANKER_REMOTE_WAIT_S


def test_openrouter_reranker_logits_are_the_aligned_scores(keyed, monkeypatch):
    post, _ = _postReturning(200, {"results": [{"index": 1, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.2}]})
    monkeypatch.setattr(httpx, "post", post)
    assert rr.OpenRouterReranker().logits("q", ["a", "b"]).tolist() == pytest.approx([0.2, 0.9])


# ---- QwenReranker yes/no token validation ----

class _FakeTok:
    def __init__(self, ids, encodings):
        self._ids, self._enc = ids, encodings

    def convert_tokens_to_ids(self, token):
        return self._ids[token]

    def encode(self, token, add_special_tokens=False):
        return self._enc[token]


def test_qwen_yes_no_validation_accepts_distinct_single_tokens():
    tok = _FakeTok({"yes": 12, "no": 13}, {"yes": [12], "no": [13]})
    rr._check_yes_no(tok, 12, 13)  # must not raise


@pytest.mark.parametrize("ids, enc", [
    ({"yes": 12, "no": 12}, {"yes": [12], "no": [12]}),                        # same token
    ({"yes": None, "no": None}, {"yes": [], "no": []}),                         # unknown to vocab
    ({"yes": 12, "no": 13}, {"yes": [12, 14], "no": [13]}),                     # multi-token yes
    ({"yes": 12, "no": 13}, {"yes": [12], "no": []}),                           # no-token encodes to nothing
])
def test_qwen_yes_no_validation_rejects_bad_tokens(ids, enc):
    with pytest.raises(BackendUnavailable, match="distinct single tokens"):
        rr._check_yes_no(_FakeTok(ids, enc), ids["yes"], ids["no"])


def test_qwen_yes_no_validation_runs_without_snapshot(monkeypatch):
    # the check lives in __init__ unconditionally; prove it is not gated on `snapshot is not None`
    import inspect
    src = inspect.getsource(rr.QwenReranker.__init__)
    assert "if snapshot is not None and" not in src
    assert "_check_yes_no(self.tok, self.yes, self.no)" in src


# ---- p_yes numerical stability ----

def test_p_yes_matches_sigmoid_semantics():
    assert rr.p_yes(np.array([0.0, 0.0, 10.0]), np.array([0.0, 5.0, 0.0]))[0] == pytest.approx(0.5)
    assert rr.p_yes(np.array([0.0]), np.array([0.0]))[0] == pytest.approx(0.5)


def test_p_yes_does_not_overflow_on_extreme_logits():
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # any RuntimeWarning (overflow) becomes a test failure
        low = rr.p_yes(np.array([0.0]), np.array([1000.0]))
        high = rr.p_yes(np.array([1000.0]), np.array([0.0]))
    assert low[0] == pytest.approx(0.0, abs=1e-12)
    assert high[0] == pytest.approx(1.0, abs=1e-12)


# ---- Laya.system_one applies the loaded temperature buffer ----

class _FakeLayaTok:
    cls_token_id, sep_token_id, pad_token_id = 0, 1, 1
    mask_token, mask_token_id = "[MASK]", 2

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [3 + (sum(map(ord, w)) % 97) for w in text.split()] or [3]}


class _FakeLayaModel:
    def __init__(self, logits, temperature):
        import torch
        self.logits = torch.tensor(logits, dtype=torch.float32)
        self.temperature = torch.tensor(temperature, dtype=torch.float32)

    def __call__(self, *args, **kwargs):
        return self.logits


def _make_laya(logits, temperature=(1.0, 1.0, 1.0), temperatures=(1.0, 1.0, 1.0), by_options=None):
    import torch
    from pipeline.models import laya
    agent = laya.Laya.__new__(laya.Laya)
    agent.cfg = {"model_name": "laya-test", "max_len": 256, "head_max_len": 256,
                 "temperature": list(temperatures), "temperature_by_options": dict(by_options or {})}
    agent.tok, agent.dev, agent.dtype = _FakeLayaTok(), torch.device("cpu"), torch.float16
    agent.m = _FakeLayaModel(logits, temperature)
    return agent


def _choice(agent):
    return agent.system_one("state text", {"q": {"type": "choice", "criteria": {"yes": "", "no": ""},
                                                "instructions": "Pick one."}})


@pytest.mark.legacy_local  # needs torch / local model runtime (D48); runs on GPU dev boxes, not in hosted CI
def test_laya_system_one_applies_the_checkpoint_temperature_map():
    # raw logits [0, 2]: no scaling gives p1 ~ 0.8808. The checkpoint config's per-type temperature of 2
    # gives softmax([0, 1]) -> p1 ~ 0.7311, which is the calibration the published runtime applies.
    out = _choice(_make_laya([[0.0, 2.0]], temperatures=(2.0, 1.0, 1.0)))
    p = out["answers"]["q"]["probabilities"]
    assert p["no"] == pytest.approx(0.7311, abs=1e-3) and p["yes"] == pytest.approx(0.2689, abs=1e-3)
    assert out["answers"]["q"]["type"] == "choice" and out["model"] == "laya-test"
    assert _choice(_make_laya([[0.0, 2.0]]))["answers"]["q"]["probabilities"]["no"] == pytest.approx(0.8808, abs=1e-3)


@pytest.mark.legacy_local  # needs torch / local model runtime (D48); runs on GPU dev boxes, not in hosted CI
def test_laya_system_one_prefers_a_fitted_option_count_bucket():
    # temperature_by_options is keyed by (type, option count) and wins over the per-type scalar, as in
    # laya/agent.py `t_scale = temperature_by_options.get(bucket, temperature[qt])`.
    agent = _make_laya([[0.0, 2.0]], temperatures=(1.0, 4.0, 1.0), by_options={"choice:2": 2.0})
    assert _choice(agent)["answers"]["q"]["probabilities"]["no"] == pytest.approx(0.7311, abs=1e-3)


@pytest.mark.legacy_local  # needs torch / local model runtime (D48); runs on GPU dev boxes, not in hosted CI
def test_laya_system_one_ignores_the_state_dict_temperature_buffer():
    # The buffer exists so the strict state-dict load succeeds: it is all ones in the shipped
    # typed-decisions checkpoint, and laya/agent.py never reads it. Dividing by it as well would apply a
    # fitted map twice, so a non-unit buffer must leave the probabilities alone.
    agent = _make_laya([[0.0, 2.0]], temperature=(2.0, 1.0, 1.0))
    assert _choice(agent)["answers"]["q"]["probabilities"]["no"] == pytest.approx(0.8808, abs=1e-3)



def test_isaacus_embed_settles_through_spend_http_attempt(monkeypatch):
    from pipeline import spend

    seen = []
    real = spend.http_attempt

    def spy(provider, model, send, *, stage="provider"):
        seen.append((provider, model, stage))
        return real(provider, model, send, stage=stage)

    monkeypatch.setattr(spend, "http_attempt", spy)
    i = em.Isaacus.__new__(em.Isaacus)  # skip the key check; only embed() is under test
    i.name, i.k = "isaacus", "fake"
    post, calls = _postReturning(200, {"embeddings": [{"index": 0, "embedding": [2.0, 0.0]}]})
    monkeypatch.setattr(httpx, "post", post)
    assert i.embed(["a"]).tolist() == [pytest.approx([1.0, 0.0])]
    assert seen == [("isaacus", em.ISAACUS_MODEL, "embedding")]
    assert calls[0][1]["json"] == {"model": em.ISAACUS_MODEL, "texts": ["a"], "task": "retrieval/document"}
    with pytest.raises(em.ProviderRequestError, match="embeddings"):
        post, _ = _postReturning(200, {"oops": []})
        monkeypatch.setattr(httpx, "post", post)
        i.embed(["a"])
