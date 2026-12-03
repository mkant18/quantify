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
    # Right type but between the floor (0.4) and the typical cut (0.6): flagged and marked as unusual wording.
    r = c.post("/score", json={"text": "The total liability of the supplier shall not exceed the fees."}).json()
    assert r["matched"] and r["pattern_id"] == pid and 0.4 <= r["similarity"] < 0.6 and r["unusual_wording"] is True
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


def test_review_flow_on_postgres(db):
    """Approve / reject / edit change `attribution` rows, and the queue shows only what is still proposed. No commit inside the repo."""
    from api.repo import PgRepo
    from pipeline.tests.test_propose import FakeClient, _setup
    from pipeline.link import propose
    from pipeline.tests.test_patterns import HashEmbedder

    did = _setup(db)
    for _ in range(3):  # three proposed rows to work with
        propose.propose(db, FakeClient(0.8), HashEmbedder(), [did], version=1, top=1, min_sim=0.0, size=200, stride=100)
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
