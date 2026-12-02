"""Row-building and parse tests always run; DB tests need Postgres from `docker compose -f infra/docker-compose.yml up -d`."""
import json
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import psycopg
import pytest

from pipeline import config
from pipeline.extract.parse import parse, split_clauses
from pipeline.ingest.loaders import boards, corpora, edgar_ex10, fjc_idb

FIX = Path(__file__).parent / "fixtures"


def _try_connect():
    try:
        return psycopg.connect(config.DATABASE_URL, connect_timeout=3)
    except Exception as e:  # no DB running
        return e


@pytest.fixture
def db():
    """Scratch schema with the migrations applied; everything rolls back."""
    from pipeline.ingest.migrate import migrate

    conn = _try_connect()
    if isinstance(conn, Exception):
        pytest.skip(f"no Postgres at {config.DATABASE_URL} (start Docker: docker compose -f infra/docker-compose.yml up -d): {conn}")
    conn.execute("CREATE SCHEMA scratch")
    conn.execute("SET search_path = scratch, public")
    migrate(conn)
    yield conn
    conn.rollback()
    conn.close()


@pytest.fixture
def raw(monkeypatch):
    with tempfile.TemporaryDirectory() as d:  # not tmp_path: pytest's basetemp is not writable here
        monkeypatch.setattr(config, "RAW_DIR", Path(d))
        yield Path(d)


# ---- no DB needed ----
def test_split_clauses():
    cs = split_clauses("Intro\n1. Term\nOne year.\n2. Fees\nPaid monthly.\n")
    assert [c["heading"] for c in cs] == ["1. Term", "2. Fees"]
    assert cs[0]["text"].startswith("1. Term") and cs[1]["end"] == len("Intro\n1. Term\nOne year.\n2. Fees\nPaid monthly.\n")


def test_parse_html():
    cs = parse(FIX / "contract.html")
    heads = " | ".join(str(c["heading"]) for c in cs)
    assert "Term" in heads and "Limitation of Liability" in heads


def test_fjc_rows():
    df = pd.DataFrame([
        {"DOCKET": "1", "DISTRICT": "NYS", "NOS": 190, "FILEDATE": "2019-01-02", "TERMDATE": "2020-05-06", "DISP": 13, "AMTREC": 50},
        {"DOCKET": "2", "DISTRICT": "NYS", "NOS": 190, "FILEDATE": "2021-01-02", "TERMDATE": None, "DISP": None, "AMTREC": 0},
    ])
    (d1, o1), (_, o2) = fjc_idb.build_rows(df)
    assert d1["forum"] == "D:NYS" and o1["mode"] == "settled" and o1["amount"] == 50000.0 and o1["amount_status"] == "disclosed"
    assert o2["mode"] == "ongoing" and o2["amount_status"] == "unknown"


def test_board_row():
    rows = pd.read_csv(FIX / "asbca_metadata.csv", dtype=str).to_dict("records")
    src, d = boards.build_row("asbca", rows[0])
    assert d["docket"] == "ASBCA No. 61234" and src["ref"].endswith("61234.pdf")
    assert boards.build_row("asbca", rows[1]) is None


def test_corpus_rows():
    assert corpora.df_clauses(pd.DataFrame({"text": ["a", " "], "label": ["x", "y"]})) == [{"position": 0, "text": "a", "clause_type": "x"}]
    assert corpora.corpus_lines("c.jsonl", b'{"_id":"1","text":"hello"}\n') == [{"position": 0, "text": "hello"}]


def test_empty_raw_skips(raw, caplog):
    for fn in (fjc_idb.load, boards.load_asbca, boards.load_cbca, corpora.load_alea, corpora.load_acord, edgar_ex10.load):
        assert fn(None) == 0  # conn unused when nothing is on disk
    assert "skipped: no data" in caplog.text


# ---- DB needed ----
def test_migrate_tracks_and_is_repeatable(db):
    from pipeline.ingest.migrate import migrate

    assert migrate(db) == []
    assert db.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == 1
    assert db.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='scratch' AND indexdef LIKE '%hnsw%'").fetchone()[0] == 1


def _count(db, t):
    return db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]


def test_fjc_load_idempotent(db, raw):
    (raw / "fjc_idb").mkdir()
    pd.DataFrame([{"DOCKET": "1", "DISTRICT": "NYS", "NOS": 190, "FILEDATE": "2019-01-02", "TERMDATE": "2020-05-06", "DISP": 13, "AMTREC": 50}]
                 ).to_parquet(raw / "fjc_idb" / "contract_cases.parquet")
    assert fjc_idb.load(db) == 1 and fjc_idb.load(db) == 1
    assert (_count(db, "dispute"), _count(db, "outcome")) == (1, 1)


def test_boards_load_idempotent(db, raw):
    (raw / "asbca").mkdir()
    (raw / "asbca" / "metadata.csv").write_text((FIX / "asbca_metadata.csv").read_text())
    assert boards.load_asbca(db) == 1 and boards.load_asbca(db) == 1
    assert (_count(db, "dispute"), _count(db, "source")) == (1, 1)


def test_corpora_load_idempotent(db, raw):
    d = raw / "alea" / "alea-clause-type" / "data"
    d.mkdir(parents=True)
    pd.DataFrame({"text": ["Clause one", "Clause two"], "label": ["a", "b"]}).to_parquet(d / "train-00000-of-00001.parquet")
    (raw / "acord").mkdir()
    with zipfile.ZipFile(raw / "acord" / "a.zip", "w") as z:
        z.writestr("acord/corpus.jsonl", json.dumps({"_id": "1", "text": "Indemnity text"}) + "\n")
    for _ in range(2):
        assert corpora.load_alea(db) == 2 and corpora.load_acord(db) == 1
    assert (_count(db, "contract"), _count(db, "clause_instance")) == (2, 3)
    assert db.execute("SELECT bool_and(is_corpus) FROM contract").fetchone()[0]


def test_edgar_load_idempotent(db, raw):
    f = raw / "edgar_ex10" / "123" / "0001" / "ex10.htm"
    f.parent.mkdir(parents=True)
    f.write_text((FIX / "contract.html").read_text())
    pd.DataFrame([{"cik": "123", "company": "Acme", "form": "8-K", "filing_date": "2020-01-01", "exhibit_type": "EX-10.1",
                   "url": "https://example.invalid/ex10.htm", "path": str(f)}]).to_csv(raw / "edgar_ex10" / "exhibits.csv", index=False)
    n = edgar_ex10.load(db)
    assert n >= 2 and edgar_ex10.load(db) == n
    assert _count(db, "contract") == 1 and _count(db, "clause_instance") == n
