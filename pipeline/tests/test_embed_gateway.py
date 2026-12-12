"""Hosted bulk embedder: batching, cache-first resume, the token guard, the spend cap and strict response validation.
Offline: an injected fake transport stands in for the AI Gateway and a small in-memory connection for embed_cache."""
import math

import httpx
import numpy as np
import pytest

from pipeline import spend
from pipeline.models import embed_gateway as eg
from pipeline.models.embed import ProviderRequestError
from pipeline.models.interfaces import BackendUnavailable



@pytest.fixture(autouse=True)
def _instant_backoff(monkeypatch):
    """Transient-failure retries back off for real in production; tests skip the wait."""
    monkeypatch.setattr("pipeline.spend.retry_wait", lambda seconds: True)

@pytest.fixture(autouse=True)
def gateway_env(monkeypatch):
    monkeypatch.setenv("EMBED_API_URL", "https://gateway.invalid/v1")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test-token")
    monkeypatch.setattr(eg, "register_vector", lambda conn: None)


def vector_for(text: str) -> list[float]:
    rng = np.random.default_rng(abs(hash(text)) % (2**32))
    return (rng.standard_normal(eg.EMBED_DIM) * 3.0).tolist()


class FakeGateway:
    """Echoes a deterministic vector per text, in reverse order, so the embedder must honour `index`."""

    def __init__(self, tokens_per_text: int = 10):
        self.calls: list[dict] = []
        self.tokens_per_text = tokens_per_text

    def __call__(self, url, *, json, headers, timeout):
        self.calls.append({"url": url, "json": json, "headers": headers})
        data = [{"index": i, "embedding": vector_for(t)} for i, t in enumerate(json["input"])][::-1]
        usage = {"prompt_tokens": self.tokens_per_text * len(json["input"]), "total_tokens": self.tokens_per_text * len(json["input"])}
        return httpx.Response(200, json={"data": data, "usage": usage})


def respond(body, status=200):
    if isinstance(body, bytes):
        return lambda url, *, json, headers, timeout: httpx.Response(status, content=body)
    return lambda url, *, json, headers, timeout: httpx.Response(status, json=body)


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0]


class Cursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def executemany(self, sql, rows):
        assert "INSERT INTO embed_cache" in sql
        for model, key, dim, vec, n in rows:
            assert dim == eg.EMBED_DIM
            self.conn.cache.setdefault((model, key), np.asarray(vec, dtype=np.float32))


class FakeConn:
    """Just enough of a connection for embed_cache and the Scope b+ queries."""

    def __init__(self, scope=(), pending=()):
        self.cache: dict[tuple[str, str], np.ndarray] = {}
        self.commits = 0
        self.scope, self.pending = list(scope), list(pending)

    def execute(self, sql, params=()):
        if "FROM embed_cache" in sql:
            model, keys = params
            if "SELECT text_hash, embedding" in sql:
                return Result([(k, self.cache[(model, k)]) for k in keys if (model, k) in self.cache])
            return Result([(k,) for k in keys if (model, k) in self.cache])
        if "JOIN clause_instance ci ON ci.id = s.id" in sql:
            return Result(self.pending)
        if "count(*)" in sql:
            return Result([(len(self.scope),)])
        raise AssertionError(sql)

    def cursor(self):
        return Cursor(self)

    def commit(self):
        self.commits += 1


def test_batches_of_64_unit_norm_1024_and_input_order():
    texts = [f"clause number {i} about liability" for i in range(150)]
    gw = FakeGateway()
    out = eg.GatewayEmbedder(transport=gw).embed(texts)
    assert [len(c["json"]["input"]) for c in gw.calls] == [64, 64, 22]
    assert all(c["json"]["model"] == eg.EMBED_MODEL and c["url"] == "https://gateway.invalid/v1/embeddings" for c in gw.calls)
    assert all(c["headers"] == {"Authorization": "Bearer test-token"} for c in gw.calls)
    assert out.shape == (150, 1024) and out.dtype == np.float32
    assert np.allclose(np.linalg.norm(out, axis=1), 1.0, atol=1e-5)
    expected = np.asarray(vector_for(texts[100]))
    assert np.allclose(out[100], expected / np.linalg.norm(expected), atol=1e-5)


def test_duplicate_texts_are_sent_once_and_empty_input_is_free():
    gw = FakeGateway()
    emb = eg.GatewayEmbedder(transport=gw)
    out = emb.embed(["same", "other", "same"])
    assert sum(len(c["json"]["input"]) for c in gw.calls) == 2 and np.array_equal(out[0], out[2])
    assert emb.embed([]).shape == (0, 1024) and len(gw.calls) == 1


def test_second_run_is_served_from_embed_cache_with_zero_paid_calls():
    conn, texts = FakeConn(), [f"clause {i}" for i in range(70)]
    first_gw, second_gw = FakeGateway(), FakeGateway()
    first = eg.GatewayEmbedder(conn, transport=first_gw)
    a = first.embed(texts)
    assert first.stats["paid_calls"] == 2 and first.stats["cache_misses"] == 70 and len(conn.cache) == 70
    assert conn.commits == 2  # each paid batch is committed, so a halted run resumes from it
    second = eg.GatewayEmbedder(conn, transport=second_gw)
    b = second.embed(texts)
    assert second.stats["paid_calls"] == 0 and second.stats["cache_hits"] == 70 and second.stats["cache_misses"] == 0
    assert second_gw.calls == [] and np.allclose(a, b, atol=1e-6)


def test_cache_is_keyed_by_model():
    conn = FakeConn()
    eg.GatewayEmbedder(conn, transport=FakeGateway()).embed(["a clause"])
    other = eg.GatewayEmbedder(conn, model="alibaba/other-model", transport=FakeGateway())
    other.embed(["a clause"])
    assert other.stats["paid_calls"] == 1 and {m for m, _ in conn.cache} == {eg.EMBED_MODEL, "alibaba/other-model"}


def test_token_guard_truncates_to_at_most_8192_estimated_tokens():
    huge = "indemnify " * 20_000
    cut = eg.truncate_to_tokens(huge)
    assert eg.estimate_tokens(huge) > eg.MAX_TOKENS and eg.estimate_tokens(cut) <= eg.MAX_TOKENS and huge.startswith(cut)
    assert eg.truncate_to_tokens("short") == "short"
    assert eg.estimate_tokens("abcd") == 2 and eg.estimate_tokens("abcde") == 3
    gw = FakeGateway()
    emb = eg.GatewayEmbedder(transport=gw)
    emb.embed([huge])
    assert eg.estimate_tokens(gw.calls[0]["json"]["input"][0]) <= eg.MAX_TOKENS and emb.stats["truncated"] == 1


def test_cap_refuses_before_any_request_and_keeps_paid_batches():
    gw = FakeGateway()
    with pytest.raises(spend.AdmissionClosed, match="cap"):
        eg.GatewayEmbedder(cap_usd=0.0, transport=gw).embed(["a clause"])
    assert gw.calls == []
    conn, texts = FakeConn(), [f"clause {i}" for i in range(65)]
    emb = eg.GatewayEmbedder(conn, cap_usd=eg._usd(64 * 4) * 1.01, transport=FakeGateway(tokens_per_text=4))
    with pytest.raises(spend.AdmissionClosed):
        emb.embed(texts)
    assert emb.stats["paid_calls"] == 1 and len(conn.cache) == 64


def test_a_provider_over_reporting_tokens_runs_at_most_one_batch_past_the_cap():
    conn, texts = FakeConn(), [f"clause {i}" for i in range(64 * 3)]
    gw = FakeGateway(tokens_per_text=10_000)  # settled cost of one batch is far above the cap
    emb = eg.GatewayEmbedder(conn, cap_usd=eg._usd(64 * 4) * 1.01, transport=gw)
    with pytest.raises(spend.AdmissionClosed, match="settled cost"):
        emb.embed(texts)
    assert emb.stats["paid_calls"] == 1 and len(gw.calls) == 1 and emb.stats["usd"] >= emb.cap_usd


def test_two_stages_sharing_one_embedder_share_one_cap():
    conn = FakeConn()
    emb = eg.GatewayEmbedder(conn, cap_usd=eg._usd(64 * 4) * 1.01, transport=FakeGateway(tokens_per_text=4))
    emb.embed([f"stage one {i}" for i in range(64)])
    with pytest.raises(spend.AdmissionClosed):
        emb.embed([f"stage two {i}" for i in range(64)])
    assert emb.stats["paid_calls"] == 1 and len(conn.cache) == 64


def test_cap_defaults_to_spend_cap_usd(monkeypatch):
    monkeypatch.setattr(spend, "CAP_USD", 1.0)
    assert eg.GatewayEmbedder().cap_usd == 1.0
    assert eg.GatewayEmbedder(cap_usd=0.25).cap_usd == 0.25


def test_usd_prefers_reported_cost_and_prices_tokens_otherwise():
    emb = eg.GatewayEmbedder(transport=respond({"data": [{"index": 0, "embedding": vector_for("x")}],
                                                "usage": {"prompt_tokens": 1_000_000, "cost": 0.5}}))
    emb.embed(["x"])
    assert emb.stats["usd"] == 0.5 and emb.stats["tokens"] == 1_000_000
    emb = eg.GatewayEmbedder(transport=respond({"data": [{"index": 0, "embedding": vector_for("x")}], "usage": {"total_tokens": 2_000_000}}))
    emb.embed(["x"])
    assert math.isclose(emb.stats["usd"], 0.02)


@pytest.mark.parametrize("body,reason", [
    ({"data": [{"index": 0, "embedding": [0.1] * 512}]}, "bad_dimension"),
    ({"data": []}, "bad_indices"),
    ({"data": [{"index": 1, "embedding": [0.1] * 1024}]}, "bad_indices"),
    ({"data": [{"embedding": [0.1] * 1024}]}, "bad_indices"),
    (b'{"data": [{"index": 0, "embedding": [NaN' + b", 0.1" * 1023 + b"]}]}", "non_finite"),
    ({"data": [{"index": 0, "embedding": [0.0] * 1024}]}, "malformed_response"),
    ({"data": [{"index": 0}]}, "malformed_response"),
    ({"data": "nope"}, "malformed_response"),
    ({"error": "no data"}, "malformed_response"),
])
def test_malformed_responses_raise_and_cache_nothing(body, reason):
    conn = FakeConn()
    with pytest.raises(ProviderRequestError) as e:
        eg.GatewayEmbedder(conn, transport=respond(body)).embed(["a clause"])
    assert e.value.reason == reason and conn.cache == {}


def test_duplicate_index_and_non_object_body_and_http_errors():
    dup = {"data": [{"index": 0, "embedding": [0.1] * 1024}, {"index": 0, "embedding": [0.2] * 1024}]}
    with pytest.raises(ProviderRequestError) as e:
        eg.GatewayEmbedder(transport=respond(dup)).embed(["a", "b"])
    assert e.value.reason == "bad_indices"
    with pytest.raises(ProviderRequestError) as e:
        eg.GatewayEmbedder(transport=respond([1, 2])).embed(["a"])
    assert e.value.reason == "malformed_response"
    for status, reason in ((429, "rate_limit_429"), (402, "credit_out_402"), (401, "auth_401"), (500, "http_500")):
        with pytest.raises(ProviderRequestError) as e:
            eg.GatewayEmbedder(transport=respond({"error": "x"}, status)).embed(["a"])
        assert e.value.reason == reason and "test-token" not in str(e.value)


def test_transport_failure_becomes_provider_error():
    def timeout(url, *, json, headers, timeout):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(ProviderRequestError) as e:
        eg.GatewayEmbedder(transport=timeout).embed(["a"])
    assert e.value.reason == "timeout"


def test_empty_text_and_missing_configuration_are_refused(monkeypatch):
    with pytest.raises(ValueError, match="empty"):
        eg.GatewayEmbedder(transport=FakeGateway()).embed(["ok", "  "])
    monkeypatch.delenv("EMBED_API_URL")
    with pytest.raises(BackendUnavailable, match="EMBED_API_URL"):
        eg.GatewayEmbedder(transport=FakeGateway()).embed(["a"])
    monkeypatch.setenv("EMBED_API_URL", "https://gateway.invalid/v1")
    for name in eg.TOKEN_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(BackendUnavailable, match="AI_GATEWAY_API_KEY"):
        eg.GatewayEmbedder(transport=FakeGateway()).embed(["a"])


def test_dry_run_cost_counts_only_uncached_pending_text_and_never_calls_the_network(monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("dry run must not touch the network")

    monkeypatch.setattr(eg.httpx, "post", no_network)
    texts = ["alpha clause " * 10, "beta clause " * 10, "gamma clause " * 10]
    conn = FakeConn(scope=range(5), pending=list(enumerate(texts)) + [(9, "alpha   clause " * 10)])
    full = eg.dry_run_cost(conn, cap_usd=1.0)
    assert full["clauses"] == 5 and full["uncached"] == 3 and full["batches"] == 1 and full["under_cap"] is True
    assert full["tokens"] == sum(eg.estimate_tokens(eg.normalise(t)) for t in texts)
    assert math.isclose(full["usd"], full["tokens"] * 0.01 / 1e6, abs_tol=1e-6) and full["cap_usd"] == 1.0
    eg.GatewayEmbedder(conn, transport=FakeGateway()).embed([eg.normalise(texts[0])])
    assert eg.dry_run_cost(conn, cap_usd=1.0)["uncached"] == 2
    assert eg.dry_run_cost(conn, cap_usd=0.0)["under_cap"] is False


def test_scope_query_covers_us_non_corpus_and_typed_alea_only():
    sql = eg.scope_b_plus_query()
    assert "NOT c.is_corpus" in sql and "s.kind = 'alea' AND ci.clause_type IS NOT NULL" in sql
    assert " IN (" in sql and "NOT IN" not in sql


def test_scope_query_allowlists_source_kinds_so_an_unknown_kind_is_excluded():
    from pipeline.ingest.load_all import US_SOURCES, QUARANTINED_SOURCES
    sql = eg.scope_b_plus_query()
    for kind in (*US_SOURCES, "opinion_excerpt_extractor", "contract_litigation_research"):
        assert f"'{kind}'" in sql
    for kind in (*QUARANTINED_SOURCES, "analogous_litigation_research", "mystery_kind"):
        assert f"'{kind}'" not in sql


def test_transient_503_is_retried_and_metered_then_succeeds(monkeypatch):
    from pipeline.models import embed_gateway as eg
    monkeypatch.setattr(eg.spend, "retry_wait", lambda s: True)
    calls = []

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._body = code, body

        def json(self):
            return self._body

    def transport(url, json, headers, timeout):
        calls.append(1)
        if len(calls) < 3:
            return R(503)
        n = len(json["input"])
        return R(200, {"data": [{"index": i, "embedding": [1.0] + [0.0] * (eg.EMBED_DIM - 1)} for i in range(n)],
                       "usage": {"prompt_tokens": 10}})

    monkeypatch.setenv("EMBED_API_URL", "https://example.invalid/v1")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test")
    e = eg.GatewayEmbedder(conn=None, transport=transport, cap_usd=1.0)
    out = e.embed(["alpha clause"])
    assert out.shape == (1, eg.EMBED_DIM) and len(calls) == 3 and e.stats["paid_calls"] == 3


def test_permanent_401_is_not_retried(monkeypatch):
    import pytest
    from pipeline.models import embed_gateway as eg
    monkeypatch.setattr(eg.spend, "retry_wait", lambda s: True)
    calls = []

    class R:
        status_code = 401

        def json(self):
            return None

    def transport(url, json, headers, timeout):
        calls.append(1)
        return R()

    monkeypatch.setenv("EMBED_API_URL", "https://example.invalid/v1")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test")
    with pytest.raises(eg.ProviderRequestError):
        eg.GatewayEmbedder(conn=None, transport=transport, cap_usd=1.0).embed(["alpha clause"])
    assert len(calls) == 1


def test_cached_vectors_accept_pgvector_vector_objects():
    from pgvector import Vector
    from pipeline.models import embed_gateway as eg

    class Conn:
        def execute(self, *a, **k):
            return self

        def fetchall(self):
            return [("h1", Vector([1.0] + [0.0] * (eg.EMBED_DIM - 1)))]

    e = eg.GatewayEmbedder(conn=None)
    e.conn = Conn()
    got = e._cached(["h1"])
    assert got["h1"].dtype == np.float32 and got["h1"].shape == (eg.EMBED_DIM,) and got["h1"][0] == 1.0
