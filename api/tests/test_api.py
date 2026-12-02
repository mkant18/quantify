import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo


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
