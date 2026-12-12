import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo
from pipeline.tests.test_core import db  # noqa: F401


@pytest.fixture
def c():
    main._repo = MemoryRepo()
    return TestClient(main.app)


def test_health(c):
    assert c.get("/health").json()["status"] == "ok"


def test_request_size_guardrail(c):
    assert c.post("/score", json={"text": ""}).status_code == 422
    assert c.post("/analyze", json={"text": "x" * 100_001}).status_code == 422


def test_flags(c):
    assert c.get("/flags").json()


def test_score_match_and_miss(c):
    r = c.post("/score", json={"text": "Supplier shall use best efforts to deliver."}).json()
    assert r["matched"] and r["clause_type"] == "efforts" and len(r["rate"]["interval_90"]) == 2 and r["caveats"]
    assert not c.post("/score", json={"text": "Governing law is Ontario."}).json()["matched"]


def test_review_flow(c):
    q = c.get("/review").json()
    assert len(q) == 2 and q[0]["evidence_text"]
    assert c.post(f"/review/{q[0]['id']}/approve").json()["status"] == "approved"
    assert c.post(f"/review/{q[1]['id']}/reject").json()["status"] == "rejected"
    assert c.get("/review").json() == []


def test_review_edit_and_404(c):
    r = c.post("/review/1/edit", json={"evidence_text": "x", "role": "mentioned"}).json()
    assert r["status"] == "edited" and r["role"] == "mentioned" and r["evidence_text"] == "x"
    assert c.post("/review/999/approve").status_code == 404


def test_score_through_postgres_patterns_and_estimates(db):
    """Real path: wording-family pattern + estimate rows in Postgres, matched by embedding (hashing embedder, no weights)."""
    from api.repo import PgRepo
    from pipeline.link import patterns
    from pipeline.stats import estimates
    from pipeline.tests.test_estimates import FLAG
    from pipeline.tests.test_patterns import CAP, UNCAPPED, HashEmbedder

    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','t') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id, external_id) VALUES (%s,'c1') RETURNING id", (sid,)).fetchone()[0]
    for i, t in enumerate(CAP + UNCAPPED):
        db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                   (cid, i, t, str(i), "Cap On Liability" if i < 3 else "Uncapped Liability"))
    patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    pid = db.execute("SELECT pattern_id FROM clause_pattern WHERE clause_type = 'Cap On Liability'").fetchone()[0]
    estimates.write(db, [{**FLAG, "pattern_id": pid}], version=1, run="SYNTHETIC-test")
    main._repo = PgRepo(db, embedder=HashEmbedder())
    main._repo._corroborate = lambda text, label: {"status": "verified", "agree": 2, "summary": f"stub agrees on {label}"}  # no paid calls
    c = TestClient(main.app)
    r = c.post("/score", json={"text": "In no event shall liability exceed the fees paid in the prior 12 months."}).json()
    assert r["matched"] and r["pattern_id"] == pid and r["clause_type"] == "Cap On Liability"
    assert r["rate"]["interval_90"] == [0.03, 0.08] and r["similarity"] > 0.6 and r["exemplar"] in CAP
    assert r["model_run"] == "SYNTHETIC-test" and "twelve" in r["explanation"]
    assert not c.post("/score", json={"text": "Governing law is Ontario."}).json()["matched"]

    # Guard: the encoder's type decides whether a close-enough family is trusted.
    class Enc:
        def __init__(self, label):
            self.label = label

        def classify(self, text, labels=None):
            assert labels is None  # Do not force out-of-scope clauses into one of the indexed types.
            return {"label": self.label, "score": 0.9, "backend": "stub"}

    cap = {"text": "In no event shall liability exceed the fees paid in the prior 12 months."}
    main._repo._encoder = Enc("Change Of Control")  # a type with no families here: abstain
    assert not c.post("/score", json=cap).json()["matched"]
    # The encoder decides the type (decision 39): the Cap family is never shown for a clause it reads as another type.
    main._repo._encoder = Enc("Uncapped Liability")
    assert not c.post("/score", json=cap).json()["matched"]
    main._repo._encoder = Enc("Cap On Liability")
    r = c.post("/score", json=cap).json()
    assert r["matched"] and r["pattern_id"] == pid and r["unusual_wording"] is False
    assert r["verification"]["summary"] == "stub agrees on Cap On Liability" and r["matching_method"] == "embedding"
    a = c.post("/analyze", json={"text": cap["text"]}).json()  # analyze corroborates flagged clauses too, and returns key terms
    assert a["clauses"][0]["flag"]["verification"]["status"] == "verified" and "key_terms" in a
    calls = []
    main._repo._encoder.classify = lambda text, labels=None: calls.append(text) or {"label": "Cap On Liability", "score": 0.9, "backend": "stub"}
    a = c.post("/analyze", json={"text": "1. Lunch. The cafeteria serves lunch from noon on weekdays.\n2. Cap. " + cap["text"]}).json()
    assert a["flagged_count"] == 1 and len(calls) == 1  # the cafeteria line is below the floor for every family: no encoder call
    main._repo._encoder = Enc("Cap On Liability")

    class Broken:
        def classify(self, text, labels=None):
            raise RuntimeError("onnx session died")

    main._repo._encoder = Broken()  # a configured type model that fails answers 503; it never falls back to an untyped match
    resp = c.post("/score", json=cap)
    assert resp.status_code == 503 and "no type was guessed" in resp.json()["detail"]
    main._repo._encoder = Enc("Cap On Liability")
    # Right type but between the floor (0.4) and the typical cut (0.6): flagged and marked as unusual wording.
    r = c.post("/score", json={"text": "The total liability of the supplier shall not exceed the fees."}).json()
    assert r["matched"] and r["pattern_id"] == pid and 0.4 <= r["similarity"] < 0.6 and r["unusual_wording"] is True
    # Unusual wording and both specialists reject the type: abstain (a plain "Term" line went through live as Exclusivity).
    # A typical-wording match keeps its flag even when both reject: the wording itself is strong evidence.
    main._repo._corroborate = lambda text, label: {"status": "divergent", "agree": 0, "summary": "both differ"}
    weak = {"text": "The total liability of the supplier shall not exceed the fees."}
    assert not c.post("/score", json=weak).json()["matched"]
    a = c.post("/analyze", json=weak).json()
    assert a["flagged_count"] == 0 and "the wording gave no strong match" in a["clauses"][0]["flag"]["message"]
    assert c.post("/score", json=cap).json()["matched"] and c.post("/analyze", json=cap).json()["flagged_count"] == 1
    main._repo._corroborate = lambda text, label: {"status": "verified", "agree": 2, "summary": f"stub agrees on {label}"}
    # Right type but below the floor: abstain.
    assert not c.post("/score", json={"text": "Liability of each party is limited to the fees paid."}).json()["matched"]
    main._repo._encoder = False  # no encoder weights: nearest family of any type above the 0.6 cut, as before
    r = c.post("/score", json=cap).json()
    assert r["matched"] and r["pattern_id"] == pid and "encoder_classification" not in r
    assert not c.post("/score", json={"text": "The total liability of the supplier shall not exceed the fees."}).json()["matched"]
    main._repo._embedder = False
    result = c.post("/score", json=cap).json()
    assert result["matched"] and result["matching_method"] == "keyword" and "similarity" not in result
    assert result["verification"]["status"] == "single_model"
    uncapped = c.post("/score", json={"text": "Nothing in this agreement shall limit liability for gross negligence; the aggregate liability cap shall not apply."}).json()
    assert not uncapped["matched"]  # No estimates for that type in this scratch DB: never fall through to Cap On Liability.
    # No embedding service but Legal-BERT present: the encoder types it, wording is not compared, no similarity is invented.
    main._repo._encoder = Enc("Cap On Liability")
    t = c.post("/score", json={"text": "Liability is limited as set out in Schedule 4."}).json()  # no cap keyword at all
    assert t["matched"] and t["matching_method"] == "type_only" and t["clause_type"] == "Cap On Liability"
    assert "similarity" not in t and t["unusual_wording"] is False and t["verification"]["summary"].startswith("stub agrees")
    main._repo._encoder = Enc("Change Of Control")  # typed, but no families of that type: abstain
    assert not c.post("/score", json=cap).json()["matched"]
    # Type-only mode has no similarity floor: when both specialists disagree with Legal-BERT, it abstains instead.
    main._repo._encoder = Enc("Cap On Liability")
    main._repo._corroborate = lambda text, label: {"status": "divergent", "agree": 0, "summary": "both differ"}
    assert not c.post("/score", json={"text": "1. Term. This Agreement starts on January 1, 2027."}).json()["matched"]
    a = c.post("/analyze", json={"text": "1. Term. This Agreement starts on January 1, 2027."}).json()
    assert a["flagged_count"] == 0
    main._repo._corroborate = lambda text, label: {"status": "divergent", "agree": 1, "summary": "jev agrees"}
    assert c.post("/score", json={"text": "Liability is limited as set out in Schedule 4."}).json()["matched"]
    # A failed, timed-out or skipped check is not a rejection: the flag stays and says the cross-check is incomplete.
    main._repo._corroborate = lambda text, label: {"status": "single_model", "votes": {}, "summary": "Cross-check incomplete"}
    t = c.post("/score", json={"text": "Liability is limited as set out in Schedule 4."}).json()
    assert t["matched"] and t["verification"]["status"] == "single_model"
    main._repo._corroborate = lambda text, label: {"status": "divergent", "agree": 0, "summary": "both differ"}
    a = c.post("/analyze", json={"text": "Liability is limited as set out in Schedule 4."}).json()
    assert a["flagged_count"] == 0 and "rejected Legal-BERT's clause type, and wording was not compared" in a["clauses"][0]["flag"]["message"]
    # Embedding service configured but failing: 503, never an untyped guess.
    class DeadEmbedder:
        def embed(self, texts, kind="doc"):
            raise RuntimeError("gateway down")
    main._repo._embedder = DeadEmbedder()
    resp = c.post("/score", json=cap)
    assert resp.status_code == 503 and "no type was guessed" in resp.json()["detail"]
    assert "gateway down" not in resp.text
    # Gateway out of prepaid credit (402): stay up on the labelled type-only path, never 503, never a cosine.
    import httpx

    class BrokeEmbedder:
        def embed(self, texts, kind="doc"):
            req = httpx.Request("POST", "https://ai-gateway.vercel.sh/v1/embeddings")
            raise httpx.HTTPStatusError("402", request=req, response=httpx.Response(402, request=req))
    main._repo._embedder = BrokeEmbedder()
    main._repo._corroborate = lambda text, label: {"status": "verified", "agree": 2, "summary": "all agree"}
    s = c.post("/score", json=cap)
    assert s.status_code == 200 and s.json()["matched"] and s.json()["matching_method"] == "type_only"
    a = c.post("/analyze", json=cap)
    assert a.status_code == 200 and a.json()["flagged_count"] == 1
    assert a.json()["clauses"][0]["flag"]["matching_method"] == "type_only"


def test_review_flow_on_postgres(db):
    """Approve / reject / edit change `attribution` rows, and the queue shows only what is still proposed. No commit inside the repo."""
    from api.repo import PgRepo
    from pipeline.tests.test_propose import FakeClient, _setup
    from pipeline.link import propose
    from pipeline.tests.test_patterns import HashEmbedder

    did = _setup(db)
    for size in (200, 250, 300):  # three proposed rows to work with; distinct windows, since re-proposing the same span is idempotent
        propose.propose(db, FakeClient(0.8), HashEmbedder(), [did], version=1, top=1, min_sim=0.0, size=size, stride=100)
    main._repo = PgRepo(db, embedder=HashEmbedder())
    c = TestClient(main.app)
    q = c.get("/review").json()
    assert len(q) >= 2 and all(r["status"] == "proposed" and r["evidence_text"] for r in q)
    assert c.post(f"/review/{q[0]['id']}/approve").json()["status"] == "approved"
    e = c.post(f"/review/{q[1]['id']}/edit", json={"role": "mentioned"}).json()
    assert e["status"] == "edited" and e["role"] == "mentioned"
    assert {r["id"] for r in c.get("/review").json()} == {r["id"] for r in q[2:]}
    assert db.execute("SELECT status FROM attribution WHERE id = %s", (q[0]["id"],)).fetchone()[0] == "approved"
    assert c.post("/review/999999/reject").status_code == 404
    db.rollback()  # proves nothing was committed: the scratch schema must vanish
    assert db.execute("SELECT count(*) FROM pg_namespace WHERE nspname = 'scratch'").fetchone()[0] == 0


def test_overview_patterns_and_analyze_memory(c):
    ov = c.get("/overview").json()
    assert ov["repo"].startswith("memory") and ov["counts"]["patterns"] >= 1
    assert isinstance(ov["models"], list) and len(ov["models"]) >= 6
    sp = c.post("/specialists", json={"text": "Liability is capped."}).json()
    assert "classifications" in sp and "extractions" in sp
    pats = c.get("/patterns").json()
    assert len(pats) >= 1
    pid = pats[0]["pattern_id"]
    det = c.get(f"/patterns/{pid}").json()
    assert det["pattern"]["pattern_id"] == pid
    assert c.get("/patterns/nonexistent-id").status_code == 404

    g = c.get("/graph").json()
    ids = {n["id"] for n in g["nodes"]}
    assert {n["kind"] for n in g["nodes"]} == {"type", "family"} and len(ids) == len(g["nodes"])
    assert g["edges"] and all(e["source"] in ids and e["target"] in ids for e in g["edges"])

    contract = "1. Efforts. Supplier shall use best efforts to deliver.\n2. Law. Governing law is Delaware."
    res = c.post("/analyze", json={"text": contract}).json()
    assert res["total_clauses"] == 2 and res["flagged_count"] == 1 and res["abstained_count"] == 1
    assert res["clauses"][0]["matched"] and not res["clauses"][1]["matched"]

    summary = c.get("/review/summary").json()
    assert summary["proposed"] == 2
    assert len(c.get("/review?status=all").json()) == 2


def test_overview_patterns_and_analyze_postgres(db):
    from api.repo import PgRepo
    from pipeline.link import patterns
    from pipeline.stats import estimates
    from pipeline.tests.test_estimates import FLAG
    from pipeline.tests.test_patterns import CAP, UNCAPPED, HashEmbedder

    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','t2') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id, external_id, title) VALUES (%s,'c2','Master Supply Agreement') RETURNING id", (sid,)).fetchone()[0]
    for i, t in enumerate(CAP + UNCAPPED):
        db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                   (cid, i, t, str(i), "Cap On Liability" if i < 3 else "Uncapped Liability"))
    patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    pids = [r[0] for r in db.execute("SELECT pattern_id FROM clause_pattern ORDER BY pattern_id").fetchall()]
    estimates.write(db, [{**FLAG, "pattern_id": p} for p in pids], version=1, run="SYNTHETIC-test")
    main._repo = PgRepo(db, embedder=HashEmbedder())
    c = TestClient(main.app)

    ov = c.get("/overview").json()
    assert ov["repo"] == "postgres" and ov["counts"]["contracts"] >= 1 and ov["counts"]["patterns"] == len(pids)
    pats = c.get("/patterns?clause_type=Cap On Liability").json()
    assert len(pats) >= 1 and pats[0]["member_count"] >= 2
    det = c.get(f"/patterns/{pats[0]['pattern_id']}").json()
    assert len(det["members"]) >= 2 and det["members"][0]["contract_title"] == "Master Supply Agreement"

    # Graph view: a model-proposed dispute link attaches to the wording family, never to the contract; rejected links vanish.
    ci = db.execute("SELECT clause_instance_id FROM clause_pattern_member LIMIT 1").fetchone()[0]
    did = db.execute("INSERT INTO dispute (source_id, forum, docket) VALUES (%s,'ASBCA','ASBCA 1') RETURNING id", (sid,)).fetchone()[0]
    aid = db.execute("INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, created_by) "
                     "VALUES (%s,%s,'primary','model','t') RETURNING id", (did, ci)).fetchone()[0]
    # A second, weaker proposal for the same dispute and clause must not draw a second edge.
    db.execute("INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, created_by, confidence) "
               "VALUES (%s,%s,'contributing','model','t',0.1)", (did, ci))
    db.execute("UPDATE attribution SET confidence = 0.9 WHERE id = %s", (aid,))
    g = c.get("/graph").json()
    kind = {n["id"]: n["kind"] for n in g["nodes"]}
    assert len(kind) == len(g["nodes"]) and set(kind.values()) == {"type", "family", "contract", "dispute"}
    assert all(e["source"] in kind and e["target"] in kind for e in g["edges"])
    assert sum(k == "family" for k in kind.values()) == len(pids) and f"c:{cid}" in kind
    att = [e for e in g["edges"] if e["kind"] == "attribution"]
    assert len(att) == 1 and att[0]["source"] == f"d:{did}" and kind[att[0]["target"]] == "family" and att[0]["status"] == "proposed"
    assert att[0]["role"] == "primary" and att[0]["confidence"] == 0.9 and att[0]["judge"] == "model"
    assert next(n for n in g["nodes"] if n["id"] == f"c:{cid}")["source"] == "cuad"
    assert not any({kind[e["source"]], kind[e["target"]]} == {"dispute", "contract"} for e in g["edges"])
    assert sum(e["clauses"] for e in g["edges"] if e["kind"] == "member") == len(CAP + UNCAPPED)
    assert g["meta"]["disputes_total"] == 1
    db.execute("UPDATE attribution SET status = 'rejected' WHERE dispute_id = %s", (did,))
    g = c.get("/graph").json()
    assert not [e for e in g["edges"] if e["kind"] == "attribution"] and not [n for n in g["nodes"] if n["kind"] == "dispute"]

    contract = (
        "1. Limitation of Liability. In no event shall liability exceed the fees paid in the prior 12 months.\n"
        "2. Governing Law. This Agreement is governed by the laws of the State of New York."
    )
    res = c.post("/analyze", json={"text": contract}).json()
    assert res["total_clauses"] == 2 and res["flagged_count"] == 1 and res["abstained_count"] == 1
    assert res["clauses"][0]["flag"]["clause_type"] == "Cap On Liability"



def test_graph_memory_repo():
    main._repo = MemoryRepo()
    c = TestClient(main.app)
    g = c.get("/graph").json()
    assert "nodes" in g and "edges" in g and any(n["kind"] == "family" for n in g["nodes"])


def test_review_write_gating(monkeypatch, c):
    monkeypatch.setenv("REVIEW_WRITE_TOKEN", "secret-demo-token")
    assert c.get("/health").json()["write_gated"] is True
    assert c.post("/review/1/approve").status_code == 401
    assert c.post("/review/1/approve", headers={"X-Review-Token": "wrong"}).status_code == 401
    r = c.post("/review/1/approve", headers={"X-Review-Token": "secret-demo-token"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert c.post("/review/1/reopen").status_code == 401
    assert c.get("/review?status=approved").json()[0]["id"] == 1
    reopened = c.post("/review/1/reopen", headers={"Authorization": "Bearer secret-demo-token"})
    assert reopened.status_code == 200 and reopened.json()["status"] == "proposed"
    assert c.get("/review/summary").json() == {"proposed": 2, "approved": 0, "rejected": 0, "edited": 0}


def test_hosted_writes_fail_closed_without_token(monkeypatch, c):
    monkeypatch.delenv("REVIEW_WRITE_TOKEN", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    for action in ("approve", "reject", "edit", "reopen"):
        assert c.post(f"/review/1/{action}", json={}).status_code == 503
    assert c.get("/review").json()[0]["status"] == "proposed"


def test_review_invalid_evidence_does_not_mutate(c):
    assert c.post("/review/1/edit", json={"evidence_text": "  ", "role": "primary"}).status_code == 422
    assert c.post("/review/1/edit", json={"evidence_start": 9, "evidence_end": 2}).status_code == 422
    assert c.get("/review").json()[0]["status"] == "proposed"


def test_vercel_api_prefix_stripping(c):
    from api.index import app as vercel_app
    vc = TestClient(vercel_app)
    assert vc.get("/api/health").json()["status"] == "ok"
    assert vc.get("/health").json()["status"] == "ok"
    assert vc.get("/api/index.py?__vpath=/review&status=rejected").json() == []
    assert vc.get("/api/index.py?__vpath=/patterns/nonexistent-id").status_code == 404


def test_memory_fallback_does_not_invent_vector_similarity(c):
    result = c.post("/score", json={"text": "Aggregate liability shall not exceed fees paid."}).json()
    assert result["matched"] and result["clause_type"] == "Cap On Liability"
    assert result["matching_method"] == "keyword" and "similarity" not in result
    assert result["model_run"] == "SYNTHETIC-fallback"
    assert "invented" in result["explanation"]


def test_corroborate_agreement_levels(monkeypatch):
    """Jev never changes Legal-BERT's type; its agreement sets status and the measured held-out accuracy. ScaleDown is not asked."""
    from api.repo import PgRepo
    from pipeline.models import systemone

    class Enc:
        labels = ["Change Of Control", "Anti-Assignment", "Non-Compete"]

    def run(jev):
        asked = []

        class Clf:
            def __init__(self, client):
                self.name = client

            def classify(self, text, labels):
                asked.append(self.name)
                assert labels == Enc.labels  # the same 34-label question Legal-BERT answered (3 here)
                if isinstance(jev, Exception):
                    raise jev
                return {"label": jev}

        monkeypatch.setattr(systemone, "get_client", lambda n: n)
        monkeypatch.setattr(systemone, "SystemOneClassifier", Clf)
        r = PgRepo.__new__(PgRepo)
        r._encoder = Enc()
        r.spend_cap_reached = lambda: False
        v = r._corroborate("Counterparty may terminate on a Change of Control.", "Change Of Control")
        assert asked in ([], ["jev"])  # never ScaleDown
        return v

    v = run("Change Of Control")
    assert v["status"] == "verified" and v["agree"] == 1 and v["held_out_accuracy"] == 0.894 and "Legal-BERT and Jev both typed this Change Of Control" in v["summary"]
    v = run("Anti-Assignment")
    assert v["status"] == "divergent" and v["agree"] == 0 and v["held_out_accuracy"] == 0.453 and "Jev says Anti-Assignment" in v["summary"]
    v = run(RuntimeError("timeout"))
    assert v["status"] == "single_model" and "incomplete" in v["summary"] and "held_out_accuracy" not in v


def test_remote_embedder_openai_shape_and_dimension_check(monkeypatch):
    import httpx
    import numpy as np
    from api.repo import RemoteEmbedder

    sent = {}

    def fake_post(url, json, headers, timeout):
        sent.update(url=url, body=json, headers=headers)
        dim = 1024 if json["input"][0] != "short" else 8
        data = [{"index": i, "embedding": [2.0] * dim} for i in reversed(range(len(json["input"])))]
        return httpx.Response(200, json={"data": data}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.delenv("AI_GATEWAY_API_KEY", raising=False)
    monkeypatch.delenv("VERCEL_API_GATEWAY_KEY", raising=False)
    monkeypatch.setenv("VERCEL_OIDC_TOKEN", "oidc-test")
    e = RemoteEmbedder("https://ai-gateway.vercel.sh/v1/")
    v = e.embed(["a clause", "another"])
    assert sent["url"] == "https://ai-gateway.vercel.sh/v1/embeddings" and sent["body"]["model"] == "alibaba/qwen3-embedding-0.6b"
    assert sent["headers"]["Authorization"] == "Bearer oidc-test" and v.shape == (2, 1024)
    assert np.allclose(np.linalg.norm(v, axis=1), 1.0)
    with pytest.raises(ValueError, match="expected"):
        e.embed(["short"])  # a model with other dimensions must not be matched against the stored Qwen3 vectors


def test_estimates_cache_expires(monkeypatch):
    from api import repo as R
    from pipeline.stats import estimates

    reads = []
    monkeypatch.setattr(estimates, "read", lambda conn, v: reads.append(1) or {len(reads): {}})
    r = R.PgRepo(conn=None)
    t = [1000.0]
    monkeypatch.setattr(R.time, "time", lambda: t[0])
    assert r._estimates() == {1: {}} and r._estimates() == {1: {}}
    t[0] += 61  # a re-export is picked up within a minute, without a redeploy
    assert r._estimates() == {2: {}} and len(reads) == 2


def test_missing_model_on_vercel_is_an_outage(monkeypatch):
    from pathlib import Path
    from api import repo as R
    missing = Path(__file__).parent / "no-such-model-dir"
    monkeypatch.setattr(R, "_ONNX_DIR", missing)
    monkeypatch.setattr(R.config, "DATA_DIR", missing)
    monkeypatch.setenv("VERCEL", "1")
    r = R.PgRepo(conn=None)
    with pytest.raises(R.ModelUnavailable, match="not bundled"):
        r._get_encoder()
    monkeypatch.delenv("VERCEL")
    assert R.PgRepo(conn=None)._get_encoder() is None  # local without weights: the labelled fallbacks run


def test_paid_call_rate_limit(monkeypatch):
    from api import repo as R
    monkeypatch.setattr(R, "_PAID_CALLS", [])
    assert all(R._paid_call_allowed(limit_per_minute=3) for _ in range(3))
    assert not R._paid_call_allowed(limit_per_minute=3)
