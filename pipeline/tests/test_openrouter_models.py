"""OpenRouter embed/rerank, Qwen yes/no token checks, p_yes stability, Laya temperature buffer. No network."""
import warnings

import httpx
import numpy as np
import pytest

from pipeline.models import embed as em
from pipeline.models import rerank as rr
from pipeline.models.interfaces import BackendUnavailable


def _postReturning(status, payload):
    calls = []

    def post(url, **kw):
        calls.append((url, kw))
        return httpx.Response(status, json=payload, request=httpx.Request("POST", url))

    return post, calls


def _emb_payload(n, order=None, dim=2):
    order = order if order is not None else list(range(n))
    return {"data": [{"index": i, "embedding": [1.0, 0.0] if i % 2 == 0 else [0.0, 3.0]} for i in order]}


@pytest.fixture
def keyed(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-or-key")


# ---- OpenRouterEmbed ----

def test_openrouter_embed_needs_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(BackendUnavailable, match="OPENROUTER_API_KEY"):
        em.OpenRouterEmbed()


def test_openrouter_embed_defaults_and_registry(keyed, monkeypatch):
    monkeypatch.delenv("OPENROUTER_EMBED_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_EMBED_DIMENSIONS", raising=False)
    assert em.REGISTRY["openrouter"] is em.OpenRouterEmbed
    assert em.KEYS["openrouter"] == "OPENROUTER_API_KEY"
    e = em.OpenRouterEmbed()  # get_embedder passes the name positionally; same default
    assert e.name == "openrouter" and e.model == em.OPENROUTER_EMBED_MODEL_DEFAULT and e.dimensions == 1024
    assert em.get_embedder("openrouter").name == "openrouter"


def test_openrouter_embed_env_overrides(keyed, monkeypatch):
    monkeypatch.setenv("OPENROUTER_EMBED_MODEL", "some/embed-model")
    monkeypatch.setenv("OPENROUTER_EMBED_DIMENSIONS", "512")
    e = em.OpenRouterEmbed()
    assert e.model == "some/embed-model" and e.dimensions == 512
    e2 = em.OpenRouterEmbed(model="explicit/model", dimensions=77)  # explicit args still win over nothing
    assert e2.model == "explicit/model"


def test_openrouter_embed_ordered_normalized(keyed, monkeypatch):
    post, calls = _postReturning(200, _emb_payload(3, order=[2, 0, 1]))
    monkeypatch.setattr(httpx, "post", post)
    out = em.OpenRouterEmbed().embed(["a", "b", "c"], kind="query")
    url, kw = calls[0]
    assert url == em.OPENROUTER_EMBED_URL
    assert kw["json"] == {"model": em.OPENROUTER_EMBED_MODEL_DEFAULT, "input": ["a", "b", "c"], "dimensions": 1024}
    assert kw["headers"]["Authorization"] == "Bearer fake-or-key"
    assert out.dtype == np.float32 and out.shape == (3, 2)
    # row order follows index: row 0 and row 2 are [1,0]-style (normalized), row 1 is [0,3]-style
    assert out[0] == pytest.approx([1.0, 0.0]) and out[2] == pytest.approx([1.0, 0.0])
    assert out[1] == pytest.approx([0.0, 1.0])
    for row in out:
        assert float(np.linalg.norm(row)) == pytest.approx(1.0)


def test_openrouter_embed_rejects_bad_indices(keyed, monkeypatch):
    for order, why in (([0, 1], "missing"), ([0, 0, 1], "duplicate"), ([0, 1, 3], "out of range"), ([1, 2, 3], "no zero")):
        post, _ = _postReturning(200, _emb_payload(3, order=order))
        monkeypatch.setattr(httpx, "post", post)
        with pytest.raises(ValueError, match="indices must cover"):
            em.OpenRouterEmbed().embed(["a", "b", "c"])
        assert why  # readability: each case above is labelled


@pytest.mark.parametrize("status", [402, 404, 429, 500])
def test_openrouter_embed_http_errors_are_backend_unavailable(keyed, monkeypatch, status):
    post, _ = _postReturning(status, {"error": "nope"})
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(BackendUnavailable, match=f"HTTP {status}"):
        em.OpenRouterEmbed().embed(["a"])


def test_openrouter_embed_request_errors_are_backend_unavailable(keyed, monkeypatch):
    def boom(url, **kw):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(BackendUnavailable, match="request failed"):
        em.OpenRouterEmbed().embed(["a"])


def test_embedder_status_reports_openrouter(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-or-key")
    assert em.embedder_status()["openrouter"] == "ok"
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert em.embedder_status()["openrouter"] == "OPENROUTER_API_KEY not set"


# ---- Isaacus.embed index validation ----

def test_isaacus_embed_rejects_bad_indices(monkeypatch):
    i = em.Isaacus.__new__(em.Isaacus)  # skip key check; only embed() is under test
    i.name, i.k = "isaacus", "fake"
    post, calls = _postReturning(200, {"embeddings": [{"index": 1, "embedding": [1.0, 0.0]},
                                                      {"index": 1, "embedding": [0.0, 1.0]}]})
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ValueError, match="isaacus embeddings: response indices"):
        i.embed(["a", "b"])
    # valid, shuffled response is ordered by index and normalised
    post, _ = _postReturning(200, {"embeddings": [{"index": 1, "embedding": [0.0, 2.0]},
                                                  {"index": 0, "embedding": [3.0, 0.0]}]})
    monkeypatch.setattr(httpx, "post", post)
    out = i.embed(["a", "b"])
    assert out[0] == pytest.approx([1.0, 0.0]) and out[1] == pytest.approx([0.0, 1.0])


# ---- OpenRouterReranker ----

def _rerank_payload(scores, order=None):
    order = order if order is not None else list(range(len(scores)))
    return {"results": [{"index": i, "relevance_score": scores[i] if i < len(scores) else 0.0} for i in order]}


def test_openrouter_reranker_needs_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(BackendUnavailable, match="OPENROUTER_API_KEY"):
        rr.OpenRouterReranker()


def test_openrouter_reranker_registry_and_defaults():
    assert rr.REGISTRY["openrouter"] is rr.OpenRouterReranker


def test_openrouter_reranker_model_env_override(keyed, monkeypatch):
    monkeypatch.setenv("OPENROUTER_RERANK_MODEL", "other/rerank-1")
    assert rr.OpenRouterReranker().model == "other/rerank-1"
    monkeypatch.delenv("OPENROUTER_RERANK_MODEL", raising=False)
    assert rr.OpenRouterReranker().model == rr.OPENROUTER_RERANK_MODEL_DEFAULT
    assert rr.OpenRouterReranker(model="explicit/r").model == "explicit/r"


def test_openrouter_reranker_score_aligned_by_index(keyed, monkeypatch):
    post, calls = _postReturning(200, _rerank_payload([0.9, 0.1, 0.5], order=[2, 0, 1]))
    monkeypatch.setattr(httpx, "post", post)
    r = rr.OpenRouterReranker()
    out = r.score("q?", ["doc a", "doc b", "doc c"])
    url, kw = calls[0]
    assert url == rr.OPENROUTER_RERANK_URL
    assert kw["json"] == {"model": rr.OPENROUTER_RERANK_MODEL_DEFAULT, "query": "q?",
                          "documents": ["doc a", "doc b", "doc c"]}
    assert out.dtype == np.float32
    assert out == pytest.approx([0.9, 0.1, 0.5])
    assert r.logits("q?", ["doc a", "doc b", "doc c"]) == pytest.approx([0.9, 0.1, 0.5])


def test_openrouter_reranker_rejects_bad_indices(keyed, monkeypatch):
    for order in ([0, 1], [0, 0, 2], [1, 2, 3]):
        post, _ = _postReturning(200, _rerank_payload([0.5, 0.4, 0.3], order=order))
        monkeypatch.setattr(httpx, "post", post)
        with pytest.raises(ValueError, match="indices must cover"):
            rr.OpenRouterReranker().score("q?", ["a", "b", "c"])


@pytest.mark.parametrize("status", [402, 404, 429])
def test_openrouter_reranker_http_errors_are_backend_unavailable(keyed, monkeypatch, status):
    post, _ = _postReturning(status, {"error": "nope"})
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(BackendUnavailable, match=f"HTTP {status}"):
        rr.OpenRouterReranker().score("q?", ["a"])


def test_openrouter_reranker_timeout_is_backend_unavailable(keyed, monkeypatch):
    def boom(url, **kw):
        raise httpx.ReadTimeout("slow")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(BackendUnavailable, match="request failed"):
        rr.OpenRouterReranker().score("q?", ["a"])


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


def test_laya_system_one_applies_the_checkpoint_temperature_map():
    # raw logits [0, 2]: no scaling gives p1 ~ 0.8808. The checkpoint config's per-type temperature of 2
    # gives softmax([0, 1]) -> p1 ~ 0.7311, which is the calibration the published runtime applies.
    out = _choice(_make_laya([[0.0, 2.0]], temperatures=(2.0, 1.0, 1.0)))
    p = out["answers"]["q"]["probabilities"]
    assert p["no"] == pytest.approx(0.7311, abs=1e-3) and p["yes"] == pytest.approx(0.2689, abs=1e-3)
    assert out["answers"]["q"]["type"] == "choice" and out["model"] == "laya-test"
    assert _choice(_make_laya([[0.0, 2.0]]))["answers"]["q"]["probabilities"]["no"] == pytest.approx(0.8808, abs=1e-3)


def test_laya_system_one_prefers_a_fitted_option_count_bucket():
    # temperature_by_options is keyed by (type, option count) and wins over the per-type scalar, as in
    # laya/agent.py `t_scale = temperature_by_options.get(bucket, temperature[qt])`.
    agent = _make_laya([[0.0, 2.0]], temperatures=(1.0, 4.0, 1.0), by_options={"choice:2": 2.0})
    assert _choice(agent)["answers"]["q"]["probabilities"]["no"] == pytest.approx(0.7311, abs=1e-3)


def test_laya_system_one_ignores_the_state_dict_temperature_buffer():
    # The buffer exists so the strict state-dict load succeeds: it is all ones in the shipped
    # typed-decisions checkpoint, and laya/agent.py never reads it. Dividing by it as well would apply a
    # fitted map twice, so a non-unit buffer must leave the probabilities alone.
    agent = _make_laya([[0.0, 2.0]], temperature=(2.0, 1.0, 1.0))
    assert _choice(agent)["answers"]["q"]["probabilities"]["no"] == pytest.approx(0.8808, abs=1e-3)


def test_openrouter_rerank_routes_through_spend_http_attempt(keyed, monkeypatch):
    from pipeline import spend

    seen = []
    real = spend.http_attempt

    def spy(provider, model, send, *, stage="provider"):
        seen.append((provider, model, stage))
        return real(provider, model, send, stage=stage)

    monkeypatch.setattr(spend, "http_attempt", spy)
    post, _ = _postReturning(200, {"results": [{"index": 0, "relevance_score": 0.9}]})
    monkeypatch.setattr(httpx, "post", post)
    scores = rr.OpenRouterReranker().score("q", ["doc"])
    assert scores.tolist() == pytest.approx([0.9])
    assert seen == [("openrouter", rr.OPENROUTER_RERANK_MODEL_DEFAULT, "reference_reranker")]


# ---- response-shape validation shared by the adapters ----

def test_by_index_rejects_gaps_duplicates_and_absent_keys(keyed):
    assert em._by_index([], 0, "x") == []
    with pytest.raises(KeyError):
        em._by_index([{"embedding": [1.0]}], 1, "x")  # no index at all
    for items in ([{"index": "0", "embedding": [1.0]}],   # a non-integer index is not coverage
                  [{"index": 2, "embedding": [1.0]}]):
        with pytest.raises(ValueError, match="got"):
            em._by_index(items, 1, "x")


def test_aligned_by_index_orders_by_index_and_requires_full_coverage(keyed):
    out = rr._aligned_by_index([], 0, "x")
    assert (out.shape, out.dtype) == ((0,), np.float32)
    assert rr._aligned_by_index([{"index": 1, "relevance_score": 0.25},
                                 {"index": 0, "relevance_score": 0.5}], 2, "x").tolist() == [0.5, pytest.approx(0.25)]
    for results in ([{"index": 1, "relevance_score": 0.25}],  # a gap is never zero-filled
                    [{"index": 2, "relevance_score": 0.5}, {"index": 0, "relevance_score": 0.1}],
                    [{"index": 0, "relevance_score": 0.5}, {"index": 0, "relevance_score": 0.1}]):
        with pytest.raises(ValueError, match="indices must cover"):
            rr._aligned_by_index(results, 2, "x")


def test_openrouter_embed_validates_each_batch_separately(keyed, monkeypatch):
    payloads = [{"data": [{"index": i, "embedding": [1.0, 0.0]} for i in range(64)]},
                {"data": [{"index": i, "embedding": [1.0, 0.0]} for i in range(3)]}]
    post, calls = _postReturning(200, payloads[0])
    posts = []

    def sequence(url, **kw):
        posts.append(kw["json"]["input"])
        return httpx.Response(200, json=payloads[len(posts) - 1], request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", sequence)
    assert em.OpenRouterEmbed().embed([f"t{i}" for i in range(67)]).shape == (67, 2)
    assert [len(batch) for batch in posts] == [64, 3]

    # A bad index in the *second* batch fails the whole call rather than returning 64 good rows.
    posts.clear()
    payloads[1] = {"data": [{"index": i, "embedding": [1.0, 0.0]} for i in range(2)]}
    with pytest.raises(ValueError, match="openrouter embeddings: response indices"):
        em.OpenRouterEmbed().embed([f"t{i}" for i in range(67)])
    assert len(posts) == 2


def test_openrouter_embed_omits_dimensions_when_disabled(keyed, monkeypatch):
    post, calls = _postReturning(200, {"data": [{"index": 0, "embedding": [1.0, 0.0]}]})
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.delenv("OPENROUTER_EMBED_DIMENSIONS", raising=False)
    em.OpenRouterEmbed(dimensions=None).embed(["a"])
    assert "dimensions" not in calls[0][1]["json"]


def test_openrouter_embed_reports_a_body_without_a_data_list(keyed, monkeypatch):
    for payload in ({"error": "nope"}, {"data": "not-a-list"}):
        post, _ = _postReturning(200, payload)
        monkeypatch.setattr(httpx, "post", post)
        with pytest.raises(BackendUnavailable, match="no data list"):
            em.OpenRouterEmbed().embed(["a"])


def test_openrouter_reranker_reports_a_body_without_a_results_list(keyed, monkeypatch):
    for payload in ({"error": "nope"}, {"results": {"index": 0}}):
        post, _ = _postReturning(200, payload)
        monkeypatch.setattr(httpx, "post", post)
        with pytest.raises(BackendUnavailable, match="no results list"):
            rr.OpenRouterReranker().score("q", ["a"])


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
    with pytest.raises(ValueError, match="no embeddings list"):
        post, _ = _postReturning(200, {"oops": []})
        monkeypatch.setattr(httpx, "post", post)
        i.embed(["a"])
