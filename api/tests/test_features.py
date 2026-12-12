"""Feature-level tests for the API and repo layer. No network: every paid or hosted call is stubbed."""
import tempfile
import threading
from pathlib import Path

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from api import main
from api import repo as R
from api.repo import MemoryRepo, PgRepo


@pytest.fixture
def tmp_path():  # pytest's own tmp_path needs a Temp\pytest-of-* folder this machine denies access to
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def c():
    main._repo = MemoryRepo()
    return TestClient(main.app)


def _flag(**kw):
    base = {"pattern_id": "p1", "clause_type": "efforts", "rate_per_contract_year": 0.1, "rate_interval_90": [0.05, 0.2],
            "rate_interval_95": [0.04, 0.25], "severity_median": 5.0, "severity_interval_90": [1.0, 9.0], "caveats": ["c"],
            "covariates_adjusted": ["industry"], "sources": {"disputes": 3}}
    return {**base, **kw}


# ---- /health ----
def test_health_reports_repo_and_embedding_mode(c, monkeypatch):
    monkeypatch.delenv("EMBED_API_URL", raising=False)
    monkeypatch.delenv("REVIEW_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    h = c.get("/health").json()
    assert h["repo"].startswith("memory") and h["write_gated"] is False and h["embeddings"] == "local or keyword fallback"
    monkeypatch.setenv("EMBED_API_URL", "https://example.invalid/v1")
    assert c.get("/health").json()["embeddings"] == "hosted (alibaba/qwen3-embedding-0.6b)"
    monkeypatch.setenv("EMBED_MODEL", "qwen/qwen3-embedding-4b")
    assert "not compatible with the stored vectors" in c.get("/health").json()["embeddings"]


def test_health_type_model_not_bundled(c, monkeypatch, tmp_path):
    monkeypatch.setattr(R, "_ONNX_DIR", tmp_path)
    assert c.get("/health").json()["type_model"] == {"bundled": False}


def test_health_type_model_canary_ok_and_broken(c, monkeypatch, tmp_path):
    from pipeline.models import encoder_onnx
    (tmp_path / "model.onnx").write_bytes(b"x")
    monkeypatch.setattr(R, "_ONNX_DIR", tmp_path)

    class Good:
        def __init__(self, d):
            pass

        def classify(self, text):
            return {"label": "Cap On Liability", "score": 0.91234}

    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", Good)
    assert c.get("/health").json()["type_model"] == {"bundled": True, "canary_ok": True, "canary": "Cap On Liability", "score": 0.912}

    class Wrong(Good):
        def classify(self, text):
            return {"label": "Exclusivity", "score": 0.5}

    main._canary_classifier.cache_clear()  # the classifier is cached per process; each case needs a fresh build
    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", Wrong)
    assert c.get("/health").json()["type_model"]["canary_ok"] is False

    class Dead(Good):
        def __init__(self, d):
            raise RuntimeError("corrupt weights")

    main._canary_classifier.cache_clear()
    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", Dead)
    tm = c.get("/health").json()["type_model"]
    assert tm["bundled"] is True and tm["canary_ok"] is False and tm["error"] == "RuntimeError"
    main._canary_classifier.cache_clear()  # don't leak a stub into later tests


def test_health_builds_canary_classifier_once_and_does_not_cache_failures(c, monkeypatch, tmp_path):
    from pipeline.models import encoder_onnx
    (tmp_path / "model.onnx").write_bytes(b"x")
    monkeypatch.setattr(R, "_ONNX_DIR", tmp_path)
    main._canary_classifier.cache_clear()
    built = []

    class Counting:
        def __init__(self, d):
            built.append(d)

        def classify(self, text):
            return {"label": "Cap On Liability", "score": 0.9}

    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", Counting)
    assert [c.get("/health").json()["type_model"]["canary_ok"] for _ in range(3)] == [True] * 3
    assert len(built) == 1  # /health is public: a per-call 110 MB model load would let a few requests exhaust memory

    main._canary_classifier.cache_clear()
    calls = []

    class Flaky(Counting):
        def __init__(self, d):
            calls.append(d)
            if len(calls) == 1:
                raise RuntimeError("transient")

    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", Flaky)
    assert c.get("/health").json()["type_model"]["canary_ok"] is False
    assert c.get("/health").json()["type_model"]["canary_ok"] is True and len(calls) == 2
    main._canary_classifier.cache_clear()


# ---- read routes on the in-memory repo ----
def test_overview_counts_and_models(c):
    o = c.get("/overview").json()
    assert o["counts"]["attributions_total"] == 2 and o["counts"]["attributions_by_status"] == {"proposed": 2}
    assert o["counts"]["patterns"] == len(c.get("/patterns").json())
    ids = {m["id"] for m in o["models"]}
    assert {"qwen3-embed", "legal-bert-cuad", "jev", "scaledown-classify", "scaledown-extract"} <= ids
    assert {t["clause_type"] for t in o["clause_types"]} == {p["clause_type"] for p in c.get("/patterns").json()}


def test_overview_models_reflect_keys_and_hosted_embeddings(c, monkeypatch):
    monkeypatch.setenv("EMBED_API_URL", "https://example.invalid/v1")
    monkeypatch.setattr(R.config, "key", lambda name: "x" if name == "TYPESAFE_API_KEY" else None)
    m = {x["id"]: x for x in c.get("/overview").json()["models"]}
    assert m["qwen3-embed"]["status"] == "active (remote)" and m["qwen3-embed"]["kind"] == "hosted (EMBED_API_URL)"
    assert m["jev"]["status"] == "active" and m["scaledown-classify"]["status"] == "missing key"


def test_patterns_filter_and_detail(c):
    allp = c.get("/patterns").json()
    assert allp and all({"pattern_id", "label", "clause_type", "rate", "severity", "caveats"} <= set(p) for p in allp)
    t = allp[0]["clause_type"]
    only = c.get("/patterns", params={"clause_type": t}).json()
    assert only and all(p["clause_type"] == t for p in only)
    assert c.get("/patterns", params={"clause_type": "No Such Type"}).json() == []
    d = c.get(f"/patterns/{allp[0]['pattern_id']}").json()
    assert d["pattern"]["pattern_id"] == allp[0]["pattern_id"] and d["members"] == []
    assert all(a["clause_type"] == t and a["pattern_id"] != d["pattern"]["pattern_id"] for a in d["alternatives"])
    assert c.get("/patterns/nope").status_code == 404


def test_graph_edges_connect_types_to_families(c):
    g = c.get("/graph").json()
    ids = {n["id"] for n in g["nodes"]}
    assert g["edges"] and all(e["kind"] == "has_family" and e["source"] in ids and e["target"] in ids for e in g["edges"])
    assert all(e["source"].startswith("t:") and e["target"].startswith("f:") for e in g["edges"])
    assert g["meta"]["disputes_total"] == 0


def test_specialists_memory_fallback_is_empty_with_note(c):
    r = c.post("/specialists", json={"text": "Supplier shall use best efforts."}).json()
    assert r["classifications"] == [] and r["extractions"] == [] and "Postgres" in r["note"]


def test_analyze_memory_counts_and_headings(c):
    text = "1. Efforts. Supplier shall use best efforts to deliver.\n2. Law. Governing law is Ontario."
    a = c.post("/analyze", json={"text": text}).json()
    assert a["total_clauses"] == 2 and a["flagged_count"] == 1 and a["abstained_count"] == 1
    assert [x["matched"] for x in a["clauses"]] == [True, False]
    assert a["clauses"][0]["heading"].startswith("1. Efforts") and a["clauses"][1]["flag"]["matched"] is False


def test_request_body_limits(c):
    assert c.post("/score", json={"text": "x" * 100_000}).status_code == 200  # exactly at the limit
    for path in ("/score", "/analyze", "/specialists"):
        assert c.post(path, json={"text": "x" * 100_001}).status_code == 422
        assert c.post(path, json={}).status_code == 422
        assert c.post(path, json={"text": ""}).status_code == 422


def test_cors_allows_localhost_only(c):
    ok = c.get("/health", headers={"Origin": "http://localhost:5173"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    other_port = c.get("/health", headers={"Origin": "http://127.0.0.1:4321"})
    assert other_port.headers["access-control-allow-origin"] == "http://127.0.0.1:4321"
    assert "access-control-allow-origin" not in c.get("/health", headers={"Origin": "https://evil.example"}).headers


# ---- review queue ----
def test_review_status_filter_and_validation(c):
    assert len(c.get("/review?status=all").json()) == 2 and len(c.get("/review").json()) == 2
    assert c.get("/review?status=approved").json() == []
    assert c.get("/review?status=bogus").status_code == 422
    c.post("/review/1/reject")
    assert [r["id"] for r in c.get("/review?status=rejected").json()] == [1]
    assert c.get("/review/summary").json() == {"proposed": 1, "approved": 0, "rejected": 1, "edited": 0}


def test_review_edit_variants(c):
    assert c.post("/review/1/edit", json={"role": "none", "evidence_text": "  "}).status_code == 200  # blank evidence is allowed for role none
    assert c.post("/review/1/edit", json={"role": "bogus"}).status_code == 422
    assert c.post("/review/1/edit", json={"evidence_start": -1}).status_code == 422
    r = c.post("/review/2/edit", json={"evidence_start": 3, "evidence_end": 3}).json()
    assert r["status"] == "edited" and r["evidence_start"] == 3
    assert c.post("/review/999/edit", json={}).status_code == 404
    assert c.post("/review/999/reopen").status_code == 404 and c.post("/review/999/reject").status_code == 404


def test_write_auth_token_sources(c, monkeypatch):
    monkeypatch.setenv("REVIEW_WRITE_TOKEN", "tok")
    assert c.post("/review/1/approve", headers={"Authorization": "Basic tok"}).status_code == 401
    assert c.post("/review/1/approve", headers={"Authorization": "Bearer "}).status_code == 401
    assert c.post("/review/1/approve", headers={"Authorization": "bearer tok"}).status_code == 200  # scheme is case-insensitive
    r = c.post("/review/1/reject", headers={"X-Review-Token": "tok"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    # reads stay open when writes are gated
    assert c.get("/review").status_code == 200 and c.get("/overview").status_code == 200


def test_write_auth_open_locally_without_token(c, monkeypatch):
    monkeypatch.delenv("REVIEW_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    assert c.post("/review/1/approve").status_code == 200
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("REVIEW_WRITE_TOKEN", "tok")  # hosted with a token: needs the token, not a 503
    assert c.post("/review/1/reopen").status_code == 401


# ---- ModelUnavailable -> 503 ----
def test_model_unavailable_maps_to_503_on_every_model_route(c):
    class Down(R.MemoryRepo):
        name = "down"

        def match(self, text):
            raise R.ModelUnavailable("encoder offline")

        analyze = specialists = match

    main._repo = Down()
    for path in ("/score", "/analyze", "/specialists"):
        r = c.post(path, json={"text": "Supplier shall use best efforts to deliver."})
        assert r.status_code == 503 and "no type was guessed" in r.json()["detail"]
        assert "encoder offline" not in r.text


# ---- pure helpers ----
def test_format_flag_shape_and_optional_keys():
    f = R._format_flag(_flag(similarity=0.7, matching_method="embedding", ignored="x"))
    assert f["matched"] is True and f["similarity"] == 0.7 and f["matching_method"] == "embedding" and "ignored" not in f
    assert f["rate"] == {"per_contract_year": 0.1, "interval_90": [0.05, 0.2], "interval_95": [0.04, 0.25]}
    assert f["severity"] == {"median": 5.0, "interval_90": [1.0, 9.0]} and f["sources"] == {"disputes": 3}
    assert "verification" not in f and "margin" not in f
    assert R._format_flag(_flag(verification=None))["verification"] is None  # present-but-None keys are kept


def test_excerpt_window_and_fallbacks():
    assert R._excerpt(None, "x") is None and R._excerpt("", "x") is None
    text = "a" * 1000 + " NEEDLE " + "b" * 1000
    out = R._excerpt(text, "needle", radius=10)  # case-insensitive, windowed with ellipses
    assert out == "..." + text[text.lower().find("needle") - 10:text.lower().find("needle") + 6 + 10].strip() + "..." and "NEEDLE" in out
    short = "short decision text"
    assert R._excerpt(short, "absent") == short and R._excerpt(short, None) == short
    assert R._excerpt("z" * 50, None, radius=10) == "z" * 20 + "..."


@pytest.mark.parametrize("m,expected", [
    (None, False), ({}, False),
    ({"matching_method": "embedding", "unusual_wording": False, "verification": {"agree": 0}}, False),  # strong wording keeps the flag
    ({"matching_method": "type_only", "verification": {"agree": 0}}, True),
    ({"matching_method": "embedding", "unusual_wording": True, "verification": {"agree": 0}}, True),
    ({"matching_method": "type_only", "verification": {"agree": 1}}, False),
    ({"matching_method": "type_only", "verification": {"agree": 2}}, False),
    ({"matching_method": "type_only", "verification": {"status": "single_model", "votes": {}}}, False),  # incomplete check is not a rejection
    ({"matching_method": "type_only", "verification": None}, False),
])
def test_weak_and_rejected_gate(m, expected):
    assert R._weak_and_rejected(m) is expected


def test_paid_call_window_slides(monkeypatch):
    monkeypatch.setattr(R, "_PAID_CALLS", [])
    t = [100.0]
    monkeypatch.setattr(R.time, "time", lambda: t[0])
    assert R._paid_call_allowed(limit_per_minute=1) and not R._paid_call_allowed(limit_per_minute=1)
    t[0] += 61  # the minute has passed: allowed again
    assert R._paid_call_allowed(limit_per_minute=1)


def test_strip_heading():
    s = PgRepo._strip_heading
    assert s("3. Limitation of Liability. Neither party is liable.") == "Neither party is liable."
    assert s("Section 4 Fees: Fees are due monthly.") == "Fees are due monthly."
    assert s("No heading here, just a sentence.") == "No heading here, just a sentence."
    assert s("5. Only a heading.") == "5. Only a heading."  # nothing left after stripping: keep the original


# ---- RemoteEmbedder ----
def _capture(monkeypatch, dim=1024, status=200):
    sent = {}

    def fake_post(url, json, headers, timeout):
        sent.update(url=url, body=json, headers=headers, timeout=timeout)
        data = [{"index": i, "embedding": [1.0 if j == i else 0.0 for j in range(dim)]} for i in reversed(range(len(json["input"])))]  # one-hot at i survives normalising
        return httpx.Response(status, json={"data": data}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    return sent


def test_remote_embedder_token_precedence(monkeypatch):
    sent = _capture(monkeypatch)
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "gw")
    monkeypatch.setenv("VERCEL_OIDC_TOKEN", "oidc")
    R.RemoteEmbedder("https://h/v1", token="explicit").embed(["a"])
    assert sent["headers"] == {"Authorization": "Bearer explicit"}
    R.RemoteEmbedder("https://h/v1").embed(["a"])
    assert sent["headers"] == {"Authorization": "Bearer gw"}
    monkeypatch.delenv("AI_GATEWAY_API_KEY")
    monkeypatch.setenv("VERCEL_API_GATEWAY_KEY", "doppler")  # the Doppler name for the gateway key
    R.RemoteEmbedder("https://h/v1").embed(["a"])
    assert sent["headers"] == {"Authorization": "Bearer doppler"}
    monkeypatch.delenv("VERCEL_API_GATEWAY_KEY")
    R.RemoteEmbedder("https://h/v1").embed(["a"])
    assert sent["headers"] == {"Authorization": "Bearer oidc"}
    monkeypatch.delenv("VERCEL_OIDC_TOKEN")
    R.RemoteEmbedder("https://h/v1").embed(["a"])
    assert sent["headers"] == {}  # no credential: no Authorization header at all


def test_remote_embedder_model_selection_ordering_and_unit_norm(monkeypatch):
    sent = _capture(monkeypatch)
    monkeypatch.setenv("EMBED_MODEL", "env/model")
    assert R.RemoteEmbedder("https://h/v1").model == "env/model"
    e = R.RemoteEmbedder("https://h/v1/", model="explicit/model")
    v = e.embed(["one", "two", "three"])
    assert sent["body"] == {"model": "explicit/model", "input": ["one", "two", "three"]} and sent["url"] == "https://h/v1/embeddings"
    # the stub answers in reverse index order with a one-hot at its index; row i must come back as input i's vector
    assert v.shape == (3, 1024) and np.allclose(v[:, :3], np.eye(3)) and np.allclose(np.linalg.norm(v, axis=1), 1.0)


def test_remote_embedder_zero_vector_is_not_nan(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: httpx.Response(
        200, json={"data": [{"index": 0, "embedding": [0.0] * 1024}]}, request=httpx.Request("POST", url)))
    v = R.RemoteEmbedder("https://h/v1").embed(["a"])
    assert np.isfinite(v).all()


def test_remote_embedder_http_error_carries_status(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: httpx.Response(402, json={}, request=httpx.Request("POST", url)))
    with pytest.raises(httpx.HTTPStatusError) as ei:
        R.RemoteEmbedder("https://h/v1").embed(["a"])
    assert ei.value.response.status_code == 402  # PgRepo._embed relies on this to pick the credit-out path


def test_embed_wrapper_402_vs_other_failures():
    class E:
        def __init__(self, status):
            self.status = status

        def embed(self, texts):
            req = httpx.Request("POST", "https://h")
            raise httpx.HTTPStatusError("x", request=req, response=httpx.Response(self.status, request=req))

    with pytest.raises(R.EmbeddingCreditOut):
        PgRepo._embed(E(402), ["a"])
    with pytest.raises(R.ModelUnavailable, match="embedding service failed"):
        PgRepo._embed(E(500), ["a"])
    assert not issubclass(R.EmbeddingCreditOut, R.ModelUnavailable)  # credit-out degrades, it never becomes a 503


def test_get_embedder_selection(monkeypatch):
    monkeypatch.setenv("EMBED_API_URL", "https://h/v1")
    monkeypatch.setenv("EMBED_API_TOKEN", "t")
    e = PgRepo(conn=None)._get_embedder()
    assert isinstance(e, R.RemoteEmbedder) and e.token == "t" and e.url == "https://h/v1"
    sentinel = object()
    assert PgRepo(conn=None, embedder=sentinel)._get_embedder() is sentinel
    monkeypatch.delenv("EMBED_API_URL")
    from pipeline.models import embed
    monkeypatch.setattr(embed, "get_embedder", lambda name: (_ for _ in ()).throw(RuntimeError("no weights")))
    assert PgRepo(conn=None)._get_embedder() is None  # no hosted URL and no local weights: keyword/type-only fallback


# ---- _corroborate ----
def _repo_with_encoder():
    class Enc:
        labels = ["Change Of Control", "Anti-Assignment", "Non-Compete"]

    r = PgRepo(conn=None)
    r._encoder = Enc()
    return r


def _stub_clients(monkeypatch, answers):
    from pipeline.models import systemone

    class Clf:
        def __init__(self, client):
            self.name = client

        def classify(self, text, labels):
            a = answers[self.name]
            if callable(a):
                return a(text)
            return {"label": a}

    monkeypatch.setattr(systemone, "get_client", lambda n: n)
    monkeypatch.setattr(systemone, "SystemOneClassifier", Clf)


def test_corroborate_never_asks_scaledown(monkeypatch):
    _stub_clients(monkeypatch, {"jev": "Non-Compete", "scaledown-classify": lambda t: pytest.fail("ScaleDown is not a correctness check")})
    v = _repo_with_encoder()._corroborate("x", "Change Of Control")
    assert v["status"] == "divergent" and v["agree"] == 0 and v["held_out_accuracy"] == 0.453 and "Jev says Non-Compete" in v["summary"]


def test_corroborate_jev_failing_is_incomplete(monkeypatch):
    def boom(text):
        raise TimeoutError("slow")
    _stub_clients(monkeypatch, {"jev": boom})
    v = _repo_with_encoder()._corroborate("x", "Change Of Control")
    assert v["status"] == "single_model" and v["votes"] == {} and "Jev did not answer" in v["summary"]
    assert "held_out_accuracy" not in v and not R._weak_and_rejected({"matching_method": "type_only", "verification": v})


def test_corroborate_strips_heading_before_asking(monkeypatch):
    seen = []
    _stub_clients(monkeypatch, {"jev": lambda t: seen.append(t) or {"label": "Non-Compete"}, "scaledown-classify": "Non-Compete"})
    _repo_with_encoder()._corroborate("4. Restriction. The vendor shall not compete.", "Non-Compete")
    assert seen == ["The vendor shall not compete."]


def test_corroborate_rate_limit_skips_without_calling_models(monkeypatch):
    _stub_clients(monkeypatch, {"jev": lambda t: pytest.fail("must not call"), "scaledown-classify": lambda t: pytest.fail("must not call")})
    monkeypatch.setattr(R, "_paid_call_allowed", lambda *a, **k: False)
    v = _repo_with_encoder()._corroborate("x", "Non-Compete")
    assert v["status"] == "single_model" and v["votes"] == {} and "rate limit" in v["summary"]


def test_corroborate_timeout_leaves_slow_specialist_out(monkeypatch):
    import concurrent.futures as cf
    release = threading.Event()

    def slow(text):
        release.wait(5)
        return {"label": "Change Of Control"}

    _stub_clients(monkeypatch, {"jev": slow})
    real_wait = cf.wait
    monkeypatch.setattr(cf, "wait", lambda fs, timeout=None: real_wait(fs, timeout=0.3))  # shrink the 12 s budget
    try:
        v = _repo_with_encoder()._corroborate("x", "Change Of Control")
    finally:
        release.set()
    assert v["status"] == "single_model" and v["votes"] == {} and "incomplete" in v["summary"]


# ---- _key_terms ----
def test_key_terms_keeps_only_verbatim_values(monkeypatch):
    from pipeline.models import extract_local
    seen = {}

    class Ext:
        def extract(self, text):
            seen["len"] = len(text)
            return {"valid_json": True, "backend": "scaledown-extract", "parties": ["Acme", "Invented Ltd"], "parties_verbatim": [True, False],
                    "dates": [{"value": "January 1, 2027", "verbatim": True}, {"value": "May 5", "verbatim": False}],
                    "amounts": [{"value": "$5", "in_source": True}, {"value": "$9", "in_source": False}]}

    monkeypatch.setattr(extract_local, "ScaleDownExtractor", Ext)
    k = PgRepo._key_terms("x" * 70_000)
    assert k == {"ok": True, "backend": "scaledown-extract", "parties": ["Acme"],
                 "dates": [{"value": "January 1, 2027", "verbatim": True}], "amounts": [{"value": "$5", "in_source": True}]}
    assert seen["len"] == 60_000  # only the first 60k characters are sent


def test_key_terms_failure_and_invalid_json(monkeypatch):
    from pipeline.models import extract_local

    class Boom:
        def extract(self, text):
            raise RuntimeError("no key")

    monkeypatch.setattr(extract_local, "ScaleDownExtractor", Boom)
    assert PgRepo._key_terms("t") == {"ok": False, "backend": "scaledown-extract", "parties": [], "dates": [], "amounts": []}

    class Bad:
        def extract(self, text):
            return {"valid_json": False, "backend": "scaledown-extract", "parties": [], "parties_verbatim": [], "dates": [], "amounts": []}

    monkeypatch.setattr(extract_local, "ScaleDownExtractor", Bad)
    assert PgRepo._key_terms("t")["ok"] is False


# ---- estimates cache ----
def test_estimates_cache_refresh_clears_family_lookups(monkeypatch):
    from pipeline.stats import estimates
    monkeypatch.setattr(estimates, "read", lambda conn, v: {1: {}})
    r = PgRepo(conn=None)
    t = [1000.0]
    monkeypatch.setattr(R.time, "time", lambda: t[0])
    calls = []
    assert r._cached("k", lambda: calls.append(1) or "v") == "v" and r._cached("k", lambda: calls.append(1) or "v2") == "v"
    t[0] += 60  # exactly 60 s is still fresh
    assert r._cached("k", lambda: "v3") == "v"
    t[0] += 1
    assert r._cached("k", lambda: calls.append(1) or "v4") == "v4" and len(calls) == 2


# ---- PgRepo._analyze: segment skip and cross-check cap ----
def _analysis_repo(monkeypatch, label="Cap On Liability"):
    from pipeline.link import patterns
    r = PgRepo(conn=None)
    monkeypatch.setattr(r, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(patterns, "match", lambda *a, **k: {"pattern_id": 1})
    monkeypatch.setattr(PgRepo, "_key_terms", staticmethod(lambda text: {"ok": True, "backend": "stub", "parties": [], "dates": [], "amounts": []}))
    embedded = []

    class Emb:
        def embed(self, texts, kind="doc"):
            embedded.extend(texts)
            return np.ones((len(texts), 4), dtype=np.float32)

    r._embedder = Emb()
    monkeypatch.setattr(r, "_published_analogies", lambda: [])
    monkeypatch.setattr(r, "_match_vec", lambda text, v, corroborate=True, prefilter_match=None: {**_flag(), "encoder_classification": {"label": label, "score": 0.9, "backend": "stub"},
                                                                          "matching_method": "embedding", "unusual_wording": False, "verification": None})
    return r, embedded


def test_analyze_skips_segments_under_six_words(monkeypatch):
    r, embedded = _analysis_repo(monkeypatch)
    monkeypatch.setattr(r, "_corroborate", lambda text, label: {"status": "verified", "agree": 2, "summary": "ok"})
    text = "1. Fees\n2. Cap. Liability shall not exceed the fees paid in the prior year.\n3. Law\n"
    a = r.analyze(text)
    assert [c["matched"] for c in a["clauses"]] == [False, True, False] and a["flagged_count"] == 1 and a["abstained_count"] == 2
    assert len(embedded) == 1 and "Liability" in embedded[0]  # headings were never embedded
    assert a["key_terms"]["backend"] == "stub"


def test_analyze_empty_text_has_no_clauses(monkeypatch):
    r, _ = _analysis_repo(monkeypatch)
    assert r.analyze("   \n ") == {"total_clauses": 0, "flagged_count": 0, "abstained_count": 0, "clauses": []}


def test_analyze_crosschecks_only_the_first_forty_flagged(monkeypatch):
    r, _ = _analysis_repo(monkeypatch)
    checked = []
    monkeypatch.setattr(r, "_corroborate", lambda text, label: checked.append(text) or {"status": "verified", "agree": 2, "summary": "ok"})
    n = R._MAX_CROSSCHECKS + 5
    monkeypatch.setattr(R, "_MAX_ANALYZE_CLAUSES", n)
    text = "\n".join(f"{i}. Clause number {i} says liability shall not exceed the fees paid." for i in range(1, n + 1))
    a = r.analyze(text)
    assert a["total_clauses"] == n and a["flagged_count"] == n and len(checked) == R._MAX_CROSSCHECKS
    v = [c["flag"]["verification"] for c in a["clauses"]]
    assert all(x["status"] == "verified" for x in v[:R._MAX_CROSSCHECKS])
    assert all(x["status"] == "single_model" and "Cross-check skipped" in x["summary"] for x in v[R._MAX_CROSSCHECKS:])


def test_analyze_drops_clauses_jev_rejects_when_wording_is_weak(monkeypatch):
    r, _ = _analysis_repo(monkeypatch)
    monkeypatch.setattr(r, "_corroborate", lambda text, label: {"status": "divergent", "agree": 0, "summary": "both differ"})
    monkeypatch.setattr(r, "_match_vec", lambda text, v, corroborate=True, prefilter_match=None: {**_flag(), "encoder_classification": {"label": "x", "score": 0.9, "backend": "s"},
                                                                          "matching_method": "embedding", "unusual_wording": True, "verification": None})
    a = r.analyze("1. Clause one says liability shall not exceed the fees paid.")
    assert a["flagged_count"] == 0 and "Jev rejected" in a["clauses"][0]["flag"]["message"]


# ---- PgRepo.specialists ----
def test_specialists_consensus_and_failures(monkeypatch):
    from pipeline.models import extract_local, systemone

    class Clf:
        def __init__(self, client):
            self.client = client

        def classify(self, text, labels):
            assert labels[-1] == "Other / Unrelated"
            if self.client == "scaledown-classify":
                raise RuntimeError("quota")
            return {"label": "Cap On Liability", "score": 0.9, "backend": "jev"}

    class Ext:
        def extract(self, text):
            return {"backend": "scaledown-extract", "amounts": [{"value": "$5", "in_source": True}, {"value": "$7", "in_source": False}],
                    "dates": [{"value": "d", "verbatim": True}]}

    class Enc:
        def classify(self, text):
            return {"label": "Cap On Liability", "score": 0.8, "backend": "encoder:stub"}

    monkeypatch.setattr(systemone, "get_client", lambda n: n)
    monkeypatch.setattr(systemone, "SystemOneClassifier", Clf)
    monkeypatch.setattr(extract_local, "ScaleDownExtractor", Ext)
    r = PgRepo(conn=None)
    r._encoder, r._roberta_encoder, r._laya, r._gliner = Enc(), False, False, False
    out = r.specialists("1. Cap. Liability shall not exceed $5.")
    by = {c["model"].split(":")[0] + ":" + c["model"].split(":")[1]: c for c in out["classifications"]}
    assert by["jev:jev-1.14.0"]["ok"] and by["scaledown-classify:scaledown/classify-1"]["ok"] is False
    assert by["scaledown-classify:scaledown/classify-1"]["error"] == "RuntimeError"
    assert "quota" not in str(out)
    assert by["encoder:legal-bert-base-cuad"]["ok"] and by["encoder:roberta-large-cuad"]["ok"] is False
    assert by["laya:laya-typed-decisions"]["ok"] is False
    assert out["extractions"][0]["ok"] and out["extractions"][1]["ok"] is False and out["extractions"][1]["backend"] == "gliner2"
    assert out["consensus"] == {"top_label": "Cap On Liability", "agreement_count": 2, "active_models": 2, "total_models": 5,
                                "amounts_verified": 1, "amounts_total": 2, "dates_verified": 1, "dates_total": 1}


# ---- encoder selection ----
def test_get_encoder_prefers_fp32_then_onnx_and_reports_broken_bundle(monkeypatch, tmp_path):
    from pipeline.models import encoder_cls, encoder_onnx
    monkeypatch.setattr(R.config, "DATA_DIR", tmp_path)
    onnx_dir = tmp_path / "onnx"
    onnx_dir.mkdir()
    (onnx_dir / "model.onnx").write_bytes(b"x")
    monkeypatch.setattr(R, "_ONNX_DIR", onnx_dir)
    monkeypatch.delenv("VERCEL", raising=False)

    class Onnx:
        def __init__(self, d):
            self.kind = "onnx"

    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", Onnx)
    assert PgRepo(conn=None)._get_encoder().kind == "onnx"

    full = tmp_path / "derived" / "models" / "legal-bert-base-cuad"
    full.mkdir(parents=True)

    class Full:
        def __init__(self, d):
            self.kind = "fp32"

    monkeypatch.setattr(encoder_cls, "EncoderClassifier", Full)
    assert PgRepo(conn=None)._get_encoder().kind == "fp32"  # local full-precision weights win over the bundle

    full.rmdir()

    class BrokenOnnx:
        def __init__(self, d):
            raise OSError("bad file")

    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", BrokenOnnx)
    with pytest.raises(R.ModelUnavailable, match="failed to load"):
        PgRepo(conn=None)._get_encoder()


def test_classify_encoder_wraps_failures_and_strips_heading():
    r = PgRepo(conn=None)
    seen = []

    class Enc:
        def classify(self, text):
            seen.append(text)
            return {"label": "Non-Compete", "score": 0.87654, "backend": "b"}

    r._encoder = Enc()
    assert r._classify_encoder("2. Restriction. The vendor shall not compete.") == {"label": "Non-Compete", "score": 0.877, "backend": "b"}
    assert seen == ["The vendor shall not compete."]
    r._encoder = False
    assert r._classify_encoder("anything") is None

    class Broken:
        def classify(self, text):
            raise RuntimeError("onnx blew up")

    r._encoder = Broken()  # must raise, not return None, or the caller would silently fall through to keyword matching
    with pytest.raises(R.ModelUnavailable, match="Legal-BERT failed: onnx blew up"):
        r._classify_encoder("anything")


def test_get_repo_falls_back_to_memory_when_postgres_is_down(monkeypatch):
    import psycopg
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: (_ for _ in ()).throw(OSError("refused")))
    assert isinstance(R.get_repo(), MemoryRepo) and not isinstance(R.get_repo(), PgRepo)
