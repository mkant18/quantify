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
