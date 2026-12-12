"""Board per-decision keys and the CourtListener / ICAT / Contractual Events loaders (fixture-based)."""
import json
import shutil
from datetime import date

from pipeline.ingest.loaders import boards, contractual_events, courtlistener, icat
from pipeline.tests.test_core import FIX, db, raw  # noqa: F401  (fixtures)


def _rows(conn, sql):
    return conn.execute(sql).fetchall()


def test_same_docket_different_dates_are_two_rows(db, raw):
    (raw / "asbca").mkdir()
    recs = [{"docket_number": "ASBCA 58172", "decision_date": d, "pdf_url": f"https://x/{d}", "text": f"text {d}"}
            for d in ("2016-01-12", "2019-03-01")]
    (raw / "asbca" / "a.jsonl").write_text("\n".join(map(json.dumps, recs)), encoding="utf-8")
    assert boards.load_asbca(db).loaded_count == 2 and boards.load_asbca(db).loaded_count == 2
    rows = _rows(db, "SELECT docket, decision_text FROM dispute ORDER BY docket")
    assert rows == [("ASBCA 58172 [2016-01-12]", "text 2016-01-12"), ("ASBCA 58172 [2019-03-01]", "text 2019-03-01")]


def test_same_docket_same_date_gets_ref_hash(db, raw):
    (raw / "asbca").mkdir()
    recs = [{"docket_number": "ASBCA 1", "decision_date": "2019-03-01", "pdf_url": f"https://x/{i}", "text": f"t{i}"} for i in (1, 2)]
    (raw / "asbca" / "a.jsonl").write_text("\n".join(map(json.dumps, recs)), encoding="utf-8")
    assert boards.load_asbca(db).loaded_count == 2
    dockets = [r[0] for r in _rows(db, "SELECT docket FROM dispute")]
    assert len(set(dockets)) == 2 and all(d.startswith("ASBCA 1 [2019-03-01] #") for d in dockets)


def test_courtlistener(db, raw):
    shutil.copytree(FIX / "courtlistener", raw / "courtlistener")
    assert courtlistener.load(db).loaded_count == 2 and courtlistener.load(db).loaded_count == 2  # fragment row skipped
    rows = _rows(db, "SELECT forum, docket, filed_date, length(decision_text) > 100 FROM dispute ORDER BY docket")
    assert rows[0] == ("CL:unknown", "opinion:11172397", date(2025, 10, 17), True)
    assert rows[1][:3] == ("CL:cafc", "opinion:209664", None)  # no dockets table: the court comes from the download host
    assert _rows(db, "SELECT kind, licence FROM source")[0][1].startswith("Public Domain Mark")


def test_courtlistener_html_stripped():
    assert courtlistener.to_text('<p id="a">Hello <em>there</em></p>') == "Hello \nthere"


def test_contractual_events(db, raw):
    shutil.copytree(FIX / "contractual_events", raw / "contractual_events")
    assert contractual_events.load(db).loaded_count == 2 and contractual_events.load(db).loaded_count == 2
    rows = _rows(db, "SELECT forum, docket FROM dispute ORDER BY docket")
    assert rows == [("LA-court", "7059800-0"), ("LA-court", "9046211-0")]


def test_icat_clauses_only(db, raw):
    shutil.copytree(FIX / "icat", raw / "icat")
    assert icat.load(db).loaded_count == 2 and icat.load(db).loaded_count == 2  # the notcontract row is dropped
    assert _rows(db, "SELECT count(*) FROM clause_instance") == [(2,)]
    assert _rows(db, "SELECT is_corpus FROM contract") == [(True,)]
    assert _rows(db, "SELECT count(*) FROM dispute") == [(0,)]
