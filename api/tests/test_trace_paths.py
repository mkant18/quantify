"""Decision-trace recording in api/repo.py: every branch of the matching pipeline records a step; recording never changes a result."""
import json
import re
import tempfile
from pathlib import Path

import pytest

from api import repo as R
from api.repo import MemoryRepo, PgRepo, RemoteEmbedder
from pipeline import spend, trace
from pipeline.link import patterns
from pipeline.stats import estimates
from pipeline.tests.test_core import db  # noqa: F401
from pipeline.tests.test_estimates import FLAG
from pipeline.tests.test_patterns import CAP, UNCAPPED, HashEmbedder

CAPTXT = "2. Cap. " + CAP[0]
UNUSUAL = "The total liability of the supplier shall not exceed the fees."
TYPED = "Liability is limited as set out in Schedule 4."
LUNCH = "The cafeteria serves lunch from noon on weekdays."
TERM = "1. Term. This Agreement starts on January 1, 2027."
CANARY = "ZEBRA-QUARTZ-7731"
VERIFIED = {"status": "verified", "votes": {"jev": "Cap On Liability"}, "agree": 2, "held_out_accuracy": 0.894, "summary": "ok"}
DIVERGENT = {"status": "divergent", "votes": {"jev": "Non-Compete"}, "agree": 0, "held_out_accuracy": 0.453, "summary": "differ"}


@pytest.fixture
def tmp_path():  # pytest's own tmp_path needs a Temp folder this machine denies access to
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


class Enc:
    name = "stub"
    labels = ["Cap On Liability", "Change Of Control", "Uncapped Liability"]

    def __init__(self, label="Cap On Liability"):
        self.label = label

    def classify(self, text, labels=None):
        return {"label": self.label, "score": 0.9, "backend": "encoder:stub"}


@pytest.fixture
def pg(db, monkeypatch):  # noqa: F811
    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','t') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id, external_id) VALUES (%s,'c1') RETURNING id", (sid,)).fetchone()[0]
    for i, t in enumerate(CAP + UNCAPPED):
        db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                   (cid, i, t, str(i), "Cap On Liability" if i < 3 else "Uncapped Liability"))
    patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    pid = db.execute("SELECT pattern_id FROM clause_pattern WHERE clause_type = 'Cap On Liability'").fetchone()[0]
    estimates.write(db, [{**FLAG, "pattern_id": pid}], version=1, run="SYNTHETIC-test")
    monkeypatch.setattr(PgRepo, "_key_terms", staticmethod(lambda text: {"ok": True, "backend": "stub", "parties": ["A", "B"], "dates": [], "amounts": [1]}))
    r = PgRepo(db, embedder=HashEmbedder())
    r._encoder = Enc()
    r._corroborate = lambda text, label: dict(VERIFIED)  # no paid calls
    return r


def analyze(repo, text):
    with spend.run("/analyze") as run:
        out = repo.analyze(text)
    return out, run.trace.finish(run)


def match(repo, text):
    with spend.run("/score") as run:
        trace.meta(0, text)
        m = repo.match(text)
        trace.outcome(0, m)
    return m, run.trace.finish(run)


def names(rec, i=0):
    return [s["step"] for s in rec["clauses"][i]["steps"]]


def step(rec, name, i=0):
    return next(s for s in rec["clauses"][i]["steps"] if s["step"] == name)


def out(rec, i=0):
    return rec["clauses"][i]["outcome"]


def test_a_embedding_match_verified(pg):
    a, rec = analyze(pg, CAPTXT)
    assert a["flagged_count"] == 1
    assert names(rec) == ["segment", "prefilter_floor", "type_model", "family_match", "gate_force_majeure", "gate_typical",
                          "crosscheck", "gate_weak_and_rejected", "precedents", "retrieval_status", "precedent_retrieval"]
    assert step(rec, "family_match")["result"] == "pass" and step(rec, "crosscheck")["status"] == "verified"
    assert step(rec, "crosscheck")["held_out_accuracy"] == 0.894 and step(rec, "gate_typical")["unusual_wording"] is False
    assert out(rec)["flagged"] is True and out(rec)["method"] == "embedding" and out(rec)["abstain_reason"] is None
    assert rec["path"] == "embedding" and rec["fallback_reason"] is None and rec["outcome"] == "ok"
    kt = next(s for s in rec["run_steps"] if s["step"] == "key_terms")
    assert (kt["ok"], kt["parties"], kt["dates"], kt["amounts"], kt["reason"]) == (True, 2, 0, 1, None)


def test_a_score_path_records_the_same_steps(pg):
    m, rec = match(pg, CAP[0])
    assert m and names(rec)[0] == "type_model"
    assert names(rec)[-5:] == ["crosscheck", "gate_weak_and_rejected", "precedents", "retrieval_status", "precedent_retrieval"]
    assert rec["path"] == "embedding" and out(rec)["flagged"]


def test_b_unusual_wording_is_flagged(pg):
    a, rec = analyze(pg, UNUSUAL)
    assert a["flagged_count"] == 1
    assert 0.4 <= step(rec, "family_match")["similarity"] < 0.6
    assert step(rec, "gate_typical") == {"step": "gate_typical", "result": "pass", "unusual_wording": True}
    assert out(rec)["unusual_wording"] is True and out(rec)["flagged"]


def test_c_type_only_without_embedder(pg):
    pg._embedder = False
    a, rec = analyze(pg, TYPED)
    assert a["clauses"][0]["flag"]["matching_method"] == "type_only"
    assert rec["path"] == "type_only" and rec["fallback_reason"] == "no_embedder"
    assert names(rec) == ["segment", "type_model", "family_pick", "crosscheck", "gate_weak_and_rejected", "retrieval_status"]
    assert step(rec, "family_pick")["result"] == "pass" and "family_match" not in names(rec)
    assert out(rec)["method"] == "type_only"
    m, rec = match(pg, TYPED)
    assert m and rec["path"] == "type_only" and names(rec) == ["type_model", "family_pick", "crosscheck", "gate_weak_and_rejected"]


def test_d_keyword_last_resort(pg):
    pg._embedder, pg._encoder = False, False
    a, rec = analyze(pg, CAP[0])
    assert rec["path"] == "keyword" and rec["fallback_reason"] == "no_embedder"
    assert names(rec) == ["segment", "keyword_match", "retrieval_status"] and step(rec, "keyword_match")["result"] == "pass"
    assert step(rec, "keyword_match")["clause_type"] == "Cap On Liability"
    assert out(rec)["flagged"] and out(rec)["method"] == "keyword"
    assert "type_model" not in names(rec)


def test_e_too_short(pg):
    a, rec = analyze(pg, "1. Fees\n" + CAPTXT)
    assert names(rec, 0) == ["segment", "retrieval_status"]
    assert step(rec, "segment", 0) == {"step": "segment", "result": "abstain", "why": "too_short"}
    assert a["clauses"][0]["retrieval_status"]["coverage"] == "not_checked"
    assert out(rec, 0)["abstain_reason"] == "too_short" and out(rec, 1)["flagged"]


def test_e_below_floor_any_type(pg):
    a, rec = analyze(pg, LUNCH)
    assert names(rec) == ["segment", "prefilter_floor", "precedents", "retrieval_status", "precedent_retrieval"]
    assert step(rec, "prefilter_floor")["why"] == "below_floor_any_type" and out(rec)["abstain_reason"] == "below_floor_any_type"


def test_e_no_family_of_type_at_floor(pg):
    pg._encoder = Enc("Change Of Control")
    a, rec = analyze(pg, CAPTXT)
    assert step(rec, "family_match")["why"] == "no_family_of_type_at_floor" and out(rec)["abstain_reason"] == "no_family_of_type_at_floor"
    assert not out(rec)["flagged"]


def test_e_no_family_above_cut_without_encoder(pg):
    pg._encoder = False
    a, rec = analyze(pg, UNUSUAL)
    assert "type_model" not in names(rec)
    assert step(rec, "family_match")["why"] == "no_family_above_cut" and out(rec)["abstain_reason"] == "no_family_above_cut"
    a, rec = analyze(pg, CAPTXT)  # close wording, no encoder: single-model embedding flag, and no crosscheck step
    assert out(rec)["flagged"] and "crosscheck" not in names(rec) and "gate_weak_and_rejected" not in names(rec)


def test_e_force_majeure_guard(pg):
    text = "In no event shall liability exceed the fees in the prior twelve months, force majeure events beyond its reasonable control."
    a, rec = analyze(pg, text)
    assert step(rec, "gate_force_majeure") == {"step": "gate_force_majeure", "result": "abstain", "why": "force_majeure_guard"}
    assert out(rec)["abstain_reason"] == "force_majeure_guard" and "gate_typical" not in names(rec)


def test_e_crosscheck_rejected_embedding_unusual_and_type_only(pg):
    pg._corroborate = lambda text, label: dict(DIVERGENT)
    a, rec = analyze(pg, UNUSUAL)
    assert step(rec, "gate_weak_and_rejected") == {"step": "gate_weak_and_rejected", "result": "abstain", "why": "crosscheck_rejected"}
    assert out(rec)["abstain_reason"] == "crosscheck_rejected" and a["flagged_count"] == 0
    assert step(rec, "crosscheck")["status"] == "divergent" and step(rec, "crosscheck")["votes"] == {"jev": "Non-Compete"}
    a, rec = analyze(pg, CAPTXT)  # typical wording keeps its flag even when Jev differs
    assert step(rec, "gate_weak_and_rejected")["result"] == "pass" and out(rec)["flagged"]
    pg._embedder = False
    a, rec = analyze(pg, TERM)
    assert out(rec)["abstain_reason"] == "crosscheck_rejected" and rec["path"] == "type_only"
    m, rec = match(pg, TERM)  # /score path rejects inside the match functions
    assert m is None and out(rec)["abstain_reason"] == "crosscheck_rejected"


def test_e_no_keyword(pg):
    pg._embedder, pg._encoder = False, False
    a, rec = analyze(pg, "Governing law is Ontario, Canada, for all purposes.")
    assert step(rec, "keyword_match") == {"step": "keyword_match", "result": "abstain", "why": "no_keyword"}
    assert out(rec)["abstain_reason"] == "no_keyword" and not out(rec)["flagged"]


def test_f_crosscheck_incomplete_when_jev_does_not_answer(pg, monkeypatch):
    from pipeline.models import systemone
    del pg._corroborate  # the real one
    monkeypatch.setattr(systemone, "get_client", lambda n: (_ for _ in ()).throw(RuntimeError("no key")))
    a, rec = analyze(pg, CAPTXT)
    c = step(rec, "crosscheck")
    assert (c["status"], c["reason"], c["votes"]) == ("single_model", "no_answer", {}) and a["flagged_count"] == 1
    assert "no key" not in json.dumps(rec)


def test_f_rate_limit(pg, monkeypatch):
    from pipeline.models import systemone
    del pg._corroborate
    monkeypatch.setattr(R, "_paid_call_allowed", lambda *a, **k: False)
    monkeypatch.setattr(systemone, "get_client", lambda n: pytest.fail("must not call"))
    a, rec = analyze(pg, CAPTXT)
    assert step(rec, "crosscheck")["reason"] == "rate_limit" and a["flagged_count"] == 1


def test_f_over_forty_skip_reason(pg, monkeypatch):
    n = R._MAX_CROSSCHECKS + 1
    monkeypatch.setattr(R, "_MAX_ANALYZE_CLAUSES", n)
    a, rec = analyze(pg, "\n".join(f"{i}. Cap. {CAP[0]}" for i in range(1, n + 1)))
    assert a["flagged_count"] == n
    last = step(rec, "crosscheck", n - 1)
    assert (last["status"], last["reason"], last["ms"]) == ("single_model", "over_limit", None)
    assert a["clauses"][n - 1]["flag"]["verification"]["reason"] == "over_limit"
    first = step(rec, "crosscheck", 0)
    assert first["status"] == "verified" and first["reason"] is None and isinstance(first["ms"], int)
    assert step(rec, "gate_weak_and_rejected", n - 1)["result"] == "pass"
    assert sum(1 for c in rec["clauses"] if any(s["step"] == "crosscheck" for s in c["steps"])) == n


def test_g_over_spend_cap_with_hosted_embedder(pg):
    pg._embedder = RemoteEmbedder("https://example.invalid/v1", "tok")
    pg.spend_cap_reached = lambda: True
    del pg._corroborate
    m, rec = match(pg, TYPED)
    assert m["matching_method"] == "type_only"
    assert rec["fallback_reason"] == "spend_cap" and rec["path"] == "type_only"
    assert step(rec, "crosscheck")["reason"] == "spend_cap" and step(rec, "crosscheck")["status"] == "single_model"
    a, rec = analyze(pg, TYPED)
    kt = next(s for s in rec["run_steps"] if s["step"] == "key_terms")
    assert rec["fallback_reason"] == "spend_cap" and kt["reason"] == "spend_cap" and kt["ok"] is False
    assert step(rec, "crosscheck")["reason"] == "spend_cap"


class Broke:
    def embed(self, texts, kind="doc"):
        import httpx
        req = httpx.Request("POST", "https://ai-gateway.vercel.sh/v1/embeddings")
        raise httpx.HTTPStatusError("402", request=req, response=httpx.Response(402, request=req))


def test_h_embedding_402_falls_to_type_only(pg):
    pg._embedder = Broke()
    m, rec = match(pg, TYPED)
    assert m["matching_method"] == "type_only" and rec["fallback_reason"] == "credit_out_402" and rec["path"] == "type_only"
    assert rec["error"] is None and rec["outcome"] == "ok"
    a, rec = analyze(pg, TYPED)
    assert rec["fallback_reason"] == "credit_out_402" and rec["path"] == "type_only" and a["flagged_count"] == 1
    assert any(s["step"] == "embed_batch" for s in rec["run_steps"])


def test_i_embedding_outage(pg):
    class Dead:
        def embed(self, texts, kind="doc"):
            raise RuntimeError("gateway down SECRET-URL")

    pg._embedder = Dead()
    for fn in (match, analyze):
        with spend.run("/x") as run:
            with pytest.raises(R.ModelUnavailable, match="embedding service failed"):
                (pg.match if fn is match else pg.analyze)(CAPTXT)
        rec = run.trace.finish(run)
        assert rec["outcome"] == "model_unavailable"
        assert rec["error"] == {"class": "ModelUnavailable", "stage": "embedding", "cause_class": "RuntimeError", "status": None}
        assert "gateway down" not in json.dumps(rec) and "SECRET-URL" not in json.dumps(rec)


def test_i_type_model_outage(pg):
    class Broken:
        def classify(self, text, labels=None):
            raise RuntimeError("onnx session died SECRET")

    pg._encoder = Broken()
    for fn in (pg.match, pg.analyze):
        with spend.run("/x") as run:
            with pytest.raises(R.ModelUnavailable, match="Legal-BERT failed"):
                fn(CAPTXT)
        rec = run.trace.finish(run)
        assert rec["outcome"] == "model_unavailable" and rec["error"]["stage"] == "type_model" and rec["error"]["cause_class"] == "RuntimeError"
        assert "onnx session" not in json.dumps(rec) and "SECRET" not in json.dumps(rec)


def test_i_encoder_load_failures_are_type_model_errors(monkeypatch, tmp_path):
    from pipeline.models import encoder_onnx
    (tmp_path / "model.onnx").write_bytes(b"x")
    monkeypatch.setattr(R, "_ONNX_DIR", tmp_path)
    monkeypatch.setattr(R.config, "DATA_DIR", tmp_path / "nowhere")
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setattr(encoder_onnx, "OnnxEncoderClassifier", lambda d: (_ for _ in ()).throw(OSError("bad file")))
    with spend.run("/x") as run:
        with pytest.raises(R.ModelUnavailable, match="failed to load"):
            PgRepo(conn=None)._get_encoder()
    assert run.trace.finish(run)["error"] == {"class": "ModelUnavailable", "stage": "type_model", "cause_class": "OSError", "status": None}
    monkeypatch.setattr(R, "_ONNX_DIR", tmp_path / "missing")
    monkeypatch.setenv("VERCEL", "1")
    with spend.run("/x") as run:
        with pytest.raises(R.ModelUnavailable, match="not bundled"):
            PgRepo(conn=None)._get_encoder()
    assert run.trace.finish(run)["error"]["stage"] == "type_model"


def test_j_memory_repo_analyze():
    text = "1. Cap. Liability shall not exceed the fees paid.\n2. Law. Governing law is Ontario, Canada.\n"
    a, rec = analyze(MemoryRepo(), text)
    assert rec["path"] == "memory_keyword" and rec["fallback_reason"] == "no_estimates"
    assert step(rec, "keyword_match", 0)["result"] == "pass" and step(rec, "keyword_match", 0)["clause_type"] == "Cap On Liability"
    assert step(rec, "keyword_match", 1) == {"step": "keyword_match", "result": "abstain", "why": "no_keyword"}
    assert out(rec, 0)["flagged"] and out(rec, 0)["method"] == "keyword" and not out(rec, 1)["flagged"]
    assert out(rec, 1)["abstain_reason"] == "no_keyword"
    assert [s["step"] for s in rec["run_steps"]] == ["segment"] and rec["run_steps"][0]["clauses"] == 2


def test_j_pg_without_estimates_uses_memory_path(db):  # noqa: F811
    a, rec = analyze(PgRepo(db, embedder=HashEmbedder()), "1. Cap. Liability shall not exceed the fees paid.")
    assert rec["path"] == "memory_keyword" and rec["fallback_reason"] == "no_estimates" and out(rec)["flagged"]


def test_k_privacy_and_clause_fingerprints(pg):
    head = "Zanzibar Indemnity"
    text = f"1. {head}. {CAP[0]} {CANARY}\n2. Fees\n"
    seen = []
    for repo in (pg, MemoryRepo()):
        a, rec = analyze(repo, text)
        seen.append(rec)
        heads = [c["heading"] for c in a["clauses"]]
        assert head in heads[0]
        dump = json.dumps(rec)
        assert CANARY not in dump and head not in dump and "Zanzibar" not in dump
        for c, got in zip(a["clauses"], rec["clauses"]):
            assert re.fullmatch(r"[0-9a-f]{64}", got["sha256"])
            assert all(isinstance(got[k], int) for k in ("chars", "words", "start", "end"))
            assert got["chars"] == len(c["text"]) and got["words"] == len(c["text"].split())
    pg._embedder = False
    a, rec = analyze(pg, text)
    assert CANARY not in json.dumps(rec) and "Zanzibar" not in json.dumps(rec)


def test_l_timings(pg):
    a, rec = analyze(pg, CAPTXT)
    for name in ("type_model", "family_match", "crosscheck"):
        assert isinstance(step(rec, name)["ms"], int)
    rs = {s["step"]: s for s in rec["run_steps"]}
    assert rs["segment"]["clauses"] == 1 and isinstance(rs["segment"]["ms"], int) and rs["embed_batch"]["n"] == 1
    assert isinstance(rec["ms_total"], int)


def test_m_trace_context_has_no_urls_or_secrets(pg, monkeypatch):
    for k in ("VERCEL_URL", "VERCEL_DEPLOYMENT_ID", "JEV_MODEL", "MATCH_MIN_SIM", "LOCAL_EMBED_MODEL"):
        monkeypatch.delenv(k, raising=False)
    mem = MemoryRepo().trace_context()
    assert mem["models"]["type"] is None and mem["models"]["pattern_version"] == 0 and mem["models"]["deployment"] == "local"
    assert set(mem["thresholds"]) == {"floor_sim", "typical_sim", "min_words", "max_crosschecks", "crosscheck_wait_s"}
    ctx = pg.trace_context()
    assert ctx["models"]["type"] == "encoder:stub" and ctx["models"]["embed"] == "qwen3-0.6b" and ctx["models"]["crosscheck"] == "jev-1.14.0"
    assert ctx["models"]["pattern_version"] == pg.version and ctx["models"]["estimates_run"] is None  # estimates not read yet
    pg._estimates()
    assert pg.trace_context()["models"]["estimates_run"] == "SYNTHETIC-test"
    assert ctx["thresholds"] == {"floor_sim": patterns.FLOOR_SIM, "typical_sim": patterns.MIN_SIM, "min_words": 6, "max_crosschecks": 40, "crosscheck_wait_s": 12}
    pg._embedder = RemoteEmbedder("https://example.invalid/v1", "tok-secret")
    pg._encoder = None
    ctx = pg.trace_context()
    assert ctx["models"]["embed"] == "alibaba/qwen3-embedding-0.6b" and ctx["models"]["type"] is None
    for c in (mem, ctx, PgRepo(conn=None).trace_context()):
        dump = json.dumps(c).lower()
        assert not any(bad in dump for bad in ("http", "postgres", "token", "key", "secret"))


@pytest.mark.parametrize("text", [CAPTXT, UNUSUAL, LUNCH, "1. Fees\n" + CAPTXT, TERM])
def test_recording_does_not_change_results(pg, text):
    plain = pg.analyze(text)
    traced, rec = analyze(pg, text)
    assert plain == traced and rec["clauses"]
    assert pg.match(text) == match(pg, text)[0]
    pg._embedder = False
    assert pg.analyze(text) == analyze(pg, text)[0]
    pg._embedder = HashEmbedder()


def test_recording_does_not_change_memory_results():
    t = "1. Cap. Liability shall not exceed the fees paid.\n2. Law. Governing law is Ontario, Canada.\n"
    assert MemoryRepo().analyze(t) == analyze(MemoryRepo(), t)[0]


def test_e_no_estimate_for_a_matched_family(pg):
    pg._estimates = lambda: {999: {}}  # estimates exist, but not for the family that matches
    a, rec = analyze(pg, CAPTXT)
    assert a["flagged_count"] == 0 and step(rec, "family_match")["result"] == "pass"
    assert step(rec, "gate_estimate") == {"step": "gate_estimate", "result": "abstain", "why": "no_estimate"}
    assert out(rec)["abstain_reason"] == "no_estimate"


def _logged(caplog):
    return [m.getMessage() for m in caplog.records if m.name == "api.repo"]


def test_n_jev_failure_log_has_exception_type_and_run_not_text(pg, monkeypatch, caplog):
    from pipeline.models import systemone
    del pg._corroborate  # the real one
    monkeypatch.setattr(systemone, "get_client", lambda n: (_ for _ in ()).throw(ValueError("CANARY clause text")))
    with caplog.at_level("WARNING", logger="api.repo"):
        with spend.run("/analyze") as run:
            pg._corroborate(CAPTXT, "Cap On Liability")
    msg = next(m for m in _logged(caplog) if m.startswith("jev corroboration failed"))
    assert "ValueError" in msg and run.id in msg and "CANARY" not in caplog.text


def test_n_scaledown_extract_failure_log_has_exception_type_and_run_not_text(monkeypatch, caplog):
    from pipeline.models import extract_local

    class Boom:
        def extract(self, text):
            raise KeyError("CANARY clause text")

    monkeypatch.setattr(extract_local, "ScaleDownExtractor", Boom)
    with caplog.at_level("WARNING", logger="api.repo"):
        with spend.run("/analyze") as run:
            assert PgRepo._key_terms(TERM)["ok"] is False
    msg = next(m for m in _logged(caplog) if m.startswith("ScaleDown extract failed"))
    assert "KeyError" in msg and run.id in msg and "CANARY" not in caplog.text


def test_n_postgres_unavailable_log_has_exception_type_not_text(monkeypatch, caplog):
    import psycopg
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: (_ for _ in ()).throw(OSError("postgresql://u:CANARY-pw@h/db")))
    with caplog.at_level("WARNING", logger="api.repo"):
        assert isinstance(R.get_repo(), MemoryRepo)
    msg = next(m for m in _logged(caplog) if m.startswith("Postgres unavailable"))
    assert "OSError" in msg and "CANARY" not in caplog.text
