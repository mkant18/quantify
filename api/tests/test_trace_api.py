"""Run trace and plain-language text in the API responses and in run_trace (unit U4)."""
import asyncio
import json
import logging
import re
import uuid

import pytest
from fastapi.testclient import TestClient

from api import main, plain
from api.repo import MemoryRepo
from api.tests.test_trace_paths import CANARY, CAPTXT, LUNCH, Enc, pg  # noqa: F401
from pipeline.tests.test_core import db  # noqa: F401

TEXT = f"{CAPTXT}\n3. Lunch. {LUNCH}"
COLS = "run_id, route, contract_id, part, parts, outcome, clauses, flagged, trace"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    return TestClient(main.app)


@pytest.fixture
def pgc(pg, monkeypatch):  # noqa: F811
    monkeypatch.setattr(main, "_repo", pg)
    return TestClient(main.app), pg


def rows(conn):
    return conn.conn.execute(f"SELECT {COLS} FROM run_trace ORDER BY at, run_id").fetchall()


def strip_new(a):
    a = {k: v for k, v in a.items() if k not in ("trace", "plain_run", "spend")}
    for it in a["clauses"]:
        it.pop("plain", None)
        it["flag"].pop("plain", None)
    return a


def test_analyze_pg_embedding_trace_and_plain(pgc):
    c, _ = pgc
    a = c.post("/analyze", json={"text": TEXT}).json()
    t = a["trace"]
    assert t["schema"] == 2 and t["run_id"] == a["spend"]["run_id"] and t["route"] == "/analyze" and t["path"] == "embedding"
    assert isinstance(t["diagnostics"], list) and "defect_summary" in t  # schema 2 adds both, additively
    assert t["input"]["chars"] == len(TEXT) and re.fullmatch(r"[0-9a-f]{64}", t["input"]["sha256"])
    assert t["models"]["type"] == "encoder:stub" and t["models"]["pattern_version"] == 1
    assert all(v is not None for v in t["thresholds"].values())
    assert a["plain_run"] is None
    assert len(t["clauses"]) == a["total_clauses"] >= 2
    for it in a["clauses"]:
        assert set(it["plain"]) == {"headline", "confidence", "text", "notice", "retrieval_status"}
        assert it["flag"]["plain"] == it["plain"]
        assert it["plain"]["retrieval_status"] == it["flag"]["retrieval_status"] == it["retrieval_status"]
    assert any(it["matched"] for it in a["clauses"])


def test_score_matched_and_unmatched(pgc):
    c, _ = pgc
    for text, flagged in ((CAPTXT, True), (LUNCH, False)):
        r = c.post("/score", json={"text": text}).json()
        assert set(r["plain"]) == {"headline", "confidence", "text", "notice", "retrieval_status"}
        assert r["plain"]["retrieval_status"] == r["retrieval_status"]
        (cl,) = r["trace"]["clauses"]
        assert cl["sha256"] and cl["chars"] == len(text) and cl["outcome"]["flagged"] is flagged
        assert bool(cl["outcome"]["abstain_reason"]) is (not flagged)
        assert r["matched"] is flagged and r["trace"]["route"] == "/score"


def test_contract_fields_round_trip_and_validation(client):
    cid = str(uuid.uuid4())
    t = client.post("/score", json={"text": LUNCH, "contract_id": cid, "part": 2, "parts": 5}).json()["trace"]
    assert t["contract"] == {"id": cid, "part": 2, "parts": 5}
    assert client.post("/score", json={"text": LUNCH}).json()["trace"]["contract"] == {"id": None, "part": None, "parts": None}
    for bad in ({"contract_id": "nope"}, {"part": 0}, {"parts": 0}):
        assert client.post("/score", json={"text": LUNCH, **bad}).status_code == 422


def test_row_per_run_matches_response(pgc):
    c, conn = pgc
    cid = str(uuid.uuid4())
    a = c.post("/analyze", json={"text": TEXT, "contract_id": cid, "part": 1, "parts": 2}).json()
    s = c.post("/score", json={"text": CAPTXT}).json()
    got = {str(r[0]): r for r in rows(conn)}
    assert set(got) == {a["trace"]["run_id"], s["trace"]["run_id"]}
    ra, rs = got[a["trace"]["run_id"]], got[s["trace"]["run_id"]]
    assert ra[1:8] == ("/analyze", uuid.UUID(cid), 1, 2, "ok", a["total_clauses"], a["flagged_count"])
    assert rs[1:8] == ("/score", None, None, None, "ok", 1, 1)
    assert ra[8] == a["trace"] and rs[8] == s["trace"]


def test_stored_row_and_response_hold_no_text_or_secrets(pgc, monkeypatch):
    c, conn = pgc
    monkeypatch.setenv("TYPESAFE_API_KEY", "sk-canary-123")
    monkeypatch.setenv("EMBED_API_URL", "https://canary.invalid/x")
    from api.repo import PgRepo
    monkeypatch.setattr(PgRepo, "_key_terms", staticmethod(lambda text: {"ok": True, "backend": "stub", "parties": ["Zebracorp Holdings"], "dates": [], "amounts": []}))
    text = f"1. Quartzheading. {CAPTXT[3:]} {CANARY}\n2. Lunch. {LUNCH}"
    a = c.post("/analyze", json={"text": text}).json()
    stored = conn.conn.execute("SELECT trace::text FROM run_trace").fetchone()[0]
    blob = stored + json.dumps(a["trace"])
    for s in (CANARY, "Quartzheading", "Zebracorp", "cafeteria", "sk-canary-123", "canary.invalid"):
        assert s not in blob


def test_model_outage_is_503_with_run_id_and_plain(pgc):
    c, conn = pgc

    class Broken:
        name = "broken"

        def classify(self, text, labels=None):
            raise RuntimeError("secret-onnx-explosion-text")

    conn_repo = main._repo
    conn_repo._encoder = Broken()
    r = c.post("/analyze", json={"text": TEXT})
    body = r.json()
    assert r.status_code == 503 and body["detail"].startswith("A clause-type model is unavailable, so no type was guessed.")
    assert str(uuid.UUID(body["run_id"])) == body["run_id"]
    assert body["plain"]["headline"] and body["plain"]["text"] and body["plain"]["next"]
    (row,) = [x for x in rows(conn) if str(x[0]) == body["run_id"]]
    assert row[5] == "model_unavailable"
    assert "secret-onnx-explosion-text" not in json.dumps(body) + json.dumps(row[8])


def test_trace_includes_models_loaded_during_first_request(pgc, monkeypatch):
    c, pg = pgc
    pg._encoder = None

    def load():
        pg._encoder = Enc()
        return pg._encoder

    monkeypatch.setattr(pg, "_get_encoder", load)
    result = c.post("/score", json={"text": CAPTXT}).json()
    assert result["trace"]["models"]["type"] == "encoder:stub"
    assert result["trace"]["models"]["estimates_run"] == "SYNTHETIC-test"


def test_unhandled_error_is_a_plain_500_and_logs_no_exception_text(pgc, monkeypatch, caplog, capsys):
    c, conn = pgc
    secret = CANARY

    def boom(*a, **k):
        raise RuntimeError(secret)
    monkeypatch.setattr(conn, "analyze", boom)
    with caplog.at_level(logging.ERROR, logger="api.main"):
        r = c.post("/analyze", json={"text": TEXT}, headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 500 and r.text == "Internal Server Error"
    assert r.headers["content-type"] == "text/plain; charset=utf-8" and "access-control-allow-origin" not in r.headers
    (rec,) = [x for x in caplog.records if x.name == "api.main" and x.levelno == logging.ERROR]
    assert "RuntimeError" in rec.getMessage() and any('File "' in ln for ln in rec.getMessage().splitlines())
    out = capsys.readouterr()
    assert CANARY not in caplog.text + out.out + out.err
    (row,) = rows(conn)
    assert row[5] == "error" and CANARY not in json.dumps(row[8])


def test_unhandled_error_after_the_response_started_sends_nothing_more_and_logs_no_text(caplog, capsys):
    sent, seen = [], []

    async def inner(scope, receive, send):
        seen.append(scope)
        if scope["type"] != "http":
            return
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"part", "more_body": True})
        raise RuntimeError(CANARY)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    mw = main._QuietServerErrors(inner)
    with caplog.at_level(logging.ERROR, logger="api.main"):
        asyncio.run(mw({"type": "http", "method": "GET", "path": "/", "headers": []}, receive, send))
        assert [m["type"] for m in sent] == ["http.response.start", "http.response.body"]
        assert sent[1]["body"] == b"part"
        (rec,) = [x for x in caplog.records if x.name == "api.main" and x.levelno == logging.ERROR]
        assert "RuntimeError" in rec.getMessage() and any('File "' in ln for ln in rec.getMessage().splitlines())
        out = capsys.readouterr()
        assert CANARY not in caplog.text + out.out + out.err
        # A non-http scope goes straight through: same scope object, nothing logged.
        caplog.clear()
        lifespan = {"type": "lifespan"}
        asyncio.run(mw(lifespan, receive, send))
    assert seen[-1] is lifespan and not caplog.records and len(sent) == 2


def test_failing_trace_write_never_fails_the_request(pgc, monkeypatch):
    c, conn = pgc
    baseline = c.post("/analyze", json={"text": TEXT}).json()

    def boom(record):
        raise RuntimeError("down")
    with monkeypatch.context() as m:
        m.setattr(conn, "log_trace", boom, raising=False)
        a = c.post("/analyze", json={"text": TEXT})
    assert a.status_code == 200 and set(a.json()) == set(baseline)
    conn.conn.execute("DROP TABLE run_trace")
    a = c.post("/analyze", json={"text": TEXT})
    assert a.status_code == 200 and set(a.json()) == set(baseline)


def test_memory_repo_trace_and_plain(client):
    a = client.post("/analyze", json={"text": "1. Efforts. Supplier shall use best efforts to deliver.\n2. Law. Governing law is Ontario."}).json()
    assert a["trace"]["path"] == "memory_keyword" and a["plain_run"]["headline"] == "Running on key words only"
    assert len(a["clauses"]) == 2
    for clause in a["clauses"]:
        assert set(clause["plain"]) == {"headline", "confidence", "text", "notice", "retrieval_status"}
        assert clause["plain"]["retrieval_status"] == clause["retrieval_status"] == {
            "result": "none", "coverage": "unavailable", "reasons": ["reference_store_unavailable"],
        }
    assert a["clauses"][0]["flag"]["plain"] == a["clauses"][0]["plain"]
    s = client.post("/score", json={"text": a["clauses"][0]["text"]}).json()
    assert s["trace"]["path"] == "memory_keyword" and s["plain_run"]["headline"] == "Running on key words only" and s["plain"]["headline"]
    assert s["plain"]["retrieval_status"] == s["retrieval_status"] == a["clauses"][0]["retrieval_status"]
    # The built-in sample flag has no model_run; its figures are invented, so the made-up notice must still show.
    assert s["matched"] and s["trace"]["clauses"][0]["outcome"]["synthetic_outcomes"] is True and s["plain"]["notice"] == plain.NOTICE


def test_no_leak_into_repo_state(client):
    for _ in range(2):
        assert "plain" in client.post("/score", json={"text": "Supplier shall use best efforts."}).json()
    for f in client.get("/flags").json():
        assert not {"plain", "trace", "spend", "plain_run"} & set(f)


def test_response_meaning_unchanged(pgc):
    c, repo = pgc
    a = c.post("/analyze", json={"text": TEXT}).json()
    assert strip_new(a) == json.loads(json.dumps(repo.analyze(TEXT)))


def test_specialists_has_trace_and_plain_run(client):
    r = client.post("/specialists", json={"text": "Supplier shall use best efforts."}).json()  # memory repo only: pg needs paid models
    assert r["classifications"] == [] and r["extractions"] == [] and "note" in r and r["trace"]["route"] == "/specialists" and "plain_run" in r
    assert "plain" not in r


def test_a_broken_plain_renderer_never_fails_or_masks_a_request(pgc, monkeypatch):
    c, pg = pgc  # noqa: F811
    monkeypatch.setattr(main.plain, "render", lambda record: 1 / 0)
    a = c.post("/analyze", json={"text": TEXT})
    assert a.status_code == 200 and a.json()["plain_run"] is None and a.json()["flagged_count"] == 1

    class Broken:
        labels = Enc.labels

        def classify(self, text, labels=None):
            raise RuntimeError("boom")
    pg._encoder = Broken()
    r = c.post("/analyze", json={"text": TEXT})
    assert r.status_code == 503 and r.json()["detail"].startswith("A clause-type model is unavailable") and r.json()["plain"] is None


def test_plain_text_in_the_response_is_the_rendering_of_its_own_trace(pgc):
    c, _ = pgc
    a = c.post("/analyze", json={"text": TEXT}).json()
    assert [it["plain"] for it in a["clauses"]] == main.plain.render(a["trace"])["clauses"]
    flagged = next(it for it in a["clauses"] if it["matched"])["plain"]
    assert flagged["confidence"] == "High" and flagged["notice"] == main.plain.NOTICE and "89%" in flagged["text"]
    s = c.post("/score", json={"text": LUNCH}).json()
    assert s["plain"] == main.plain.render(s["trace"])["clauses"][0] and s["plain"]["notice"] is None
