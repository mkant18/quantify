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
import pyarrow.parquet as pq

from pipeline.ingest.loaders import boards, corpora, cuad, edgar_ex10, fjc_idb

FIX = Path(__file__).parent / "fixtures"
FIX_CBCA, FIX_ASBCA = FIX / "cbca", FIX / "asbca"  # dirs holding one real-format file each


def _try_connect():
    try:
        return psycopg.connect(config.DATABASE_URL, connect_timeout=3)
    except Exception as e:  # no DB running
        return e


def enter_scratch_schema(conn, schema: str) -> None:
    """Create `schema` and put it first on the search_path for a migrated test graph.

    The search_path keeps public (the pgvector type lives there), so an unqualified `DROP INDEX IF EXISTS name` in a migration
    would fall through to public's index while the scratch schema has none yet, and a committed scratch schema would drop it
    from the real graph for good. Every index a migration drops unqualified is therefore pre-created in the scratch schema on
    a guard table, so the DROP resolves there."""
    import re as _re

    from pipeline.ingest.migrate import MIGRATIONS

    conn.execute(f'CREATE SCHEMA "{schema}"')
    conn.execute(f'SET search_path = "{schema}", public')
    conn.execute(f'CREATE TABLE "{schema}"._migration_guard (x int)')
    names = {m for f in sorted(MIGRATIONS.glob("*.sql"))
             for m in _re.findall(r"DROP INDEX IF EXISTS\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", f.read_text(encoding="utf-8"))}
    for name in sorted(names):
        conn.execute(f'CREATE INDEX {name} ON "{schema}"._migration_guard (x)')


@pytest.fixture
def db():
    """Scratch schema with the migrations applied; everything rolls back."""
    from pipeline.ingest.migrate import migrate

    conn = _try_connect()
    if isinstance(conn, Exception):
        pytest.skip(f"no Postgres (start Docker: docker compose -f infra/docker-compose.yml up -d): {type(conn).__name__}")
    enter_scratch_schema(conn, "scratch")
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


def test_board_rows_real_format():
    cb = boards.read_records(FIX_CBCA)
    src, d = boards.build_row("cbca", cb[0])
    assert d["forum"] == "CBCA" and d["docket"] and src["ref"].startswith("https://www.cbca.gov")
    src, d = boards.build_row("asbca", boards.read_records(FIX_ASBCA)[0])
    assert d["docket"] == "ASBCA 58172" and d["decision_text"].startswith("ARMED SERVICES") and src["ref"].startswith("https://www.asbca.mil")
    assert boards.build_row("asbca", {"docket": ""}) is None


def test_alea_rows_real_format():
    for name in ("alea-clause-same-diff", "alea-clause-type", "alea-clause-presence-yn"):
        rows = pq.read_table(FIX / f"{name}.parquet").to_pylist()
        cs = corpora.alea_clauses(rows)
        assert cs and all(c["text"] for c in cs), name
        if name != "alea-clause-same-diff":
            assert any(c["clause_type"] for c in cs), name


def test_acord_rows_real_format():
    cs = corpora.corpus_lines((FIX / "acord_corpus.jsonl").read_bytes())
    assert len(cs) == 2 and cs[0]["text"]


def test_cuad_rows_real_format():
    para = json.loads((FIX / "cuad_mini.json").read_text())["data"][0]["paragraphs"][0]
    cs = cuad.contract_clauses(para)
    assert {c["clause_type"] for c in cs} == {"Document Name", "Agreement Date"}
    assert all(para["context"][c["start"]:c["end"]] == c["text"] for c in cs)


def test_empty_raw_skips(raw, caplog):
    for fn in (fjc_idb.load, boards.load_asbca, boards.load_cbca, corpora.load_alea, corpora.load_acord, cuad.load, edgar_ex10.load):
        r = fn(None)  # conn unused when nothing is on disk
        assert (r.raw_count, r.loaded_count, r.rejected_count) == (0, 0, 0)
    assert "skipped: no data" in caplog.text


# ---- DB needed ----
def test_migrate_tracks_and_is_repeatable(db):
    from pipeline.ingest.migrate import migrate

    assert migrate(db) == []
    from pipeline.ingest.migrate import MIGRATIONS
    assert db.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == len(list(MIGRATIONS.glob("*.sql")))
    assert db.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='scratch' AND indexdef LIKE '%hnsw%'").fetchone()[0] == 1


def _count(db, t):
    return db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]


def test_fjc_load_idempotent(db, raw):
    (raw / "fjc_idb").mkdir()
    pd.DataFrame([{"DOCKET": "1", "DISTRICT": "NYS", "NOS": 190, "FILEDATE": "2019-01-02", "TERMDATE": "2020-05-06", "DISP": 13, "AMTREC": 50}]
                 ).to_parquet(raw / "fjc_idb" / "contract_cases.parquet")
    assert fjc_idb.load(db).loaded_count == 1 and fjc_idb.load(db).loaded_count == 1
    assert (_count(db, "dispute"), _count(db, "outcome")) == (1, 1)


def test_boards_load_idempotent(db, raw):
    (raw / "asbca").mkdir()
    (raw / "asbca" / "asbca_over_3pages.jsonl").write_text((FIX_ASBCA / "asbca_over_3pages.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    assert boards.load_asbca(db).loaded_count == 1 and boards.load_asbca(db).loaded_count == 1
    assert (_count(db, "dispute"), _count(db, "source")) == (1, 1)


def test_corpora_cuad_load_idempotent(db, raw):
    d = raw / "alea" / "alea-clause-type" / "data"
    d.mkdir(parents=True)
    (d / "train-00000-of-00001.parquet").write_bytes((FIX / "alea-clause-type.parquet").read_bytes())
    (raw / "acord").mkdir()
    with zipfile.ZipFile(raw / "acord" / "a.zip", "w") as z:
        z.writestr("x (external)/corpus.jsonl", (FIX / "acord_corpus.jsonl").read_text())
    (raw / "cuad").mkdir()
    with zipfile.ZipFile(raw / "cuad" / "data.zip", "w") as z:
        z.writestr("CUADv1.json", (FIX / "cuad_mini.json").read_text())
    first = tuple(r.loaded_count for r in (corpora.load_alea(db), corpora.load_acord(db), cuad.load(db)))
    assert first[1] == 2 and first[2] == 1  # loaded_count counts records: 2 ACORD rows, 1 CUAD contract
    assert tuple(r.loaded_count for r in (corpora.load_alea(db), corpora.load_acord(db), cuad.load(db))) == first
    assert _count(db, "contract") == 3


def test_edgar_load_idempotent(db, raw):
    f = raw / "edgar_ex10" / "123" / "0001" / "ex10.htm"
    f.parent.mkdir(parents=True)
    f.write_text((FIX / "contract.html").read_text())
    pd.DataFrame([{"cik": "123", "company": "Acme", "form": "8-K", "filing_date": "2020-01-01", "exhibit_type": "EX-10.1",
                   "url": "https://example.invalid/ex10.htm", "path": str(f)}]).to_csv(raw / "edgar_ex10" / "exhibits.csv", index=False)
    assert edgar_ex10.load(db).loaded_count == 1 and edgar_ex10.load(db).loaded_count == 1
    assert _count(db, "contract") == 1 and _count(db, "clause_instance") >= 2


@pytest.mark.postgres
def test_scratch_migrations_never_drop_indexes_in_public():
    """A scratch schema's migrations must leave public's indexes alone (an unqualified DROP INDEX once removed the real
    graph's attribution_idempotent_idx whenever a test committed its scratch schema)."""
    from pipeline.ingest.migrate import migrate

    conn = _try_connect()
    if isinstance(conn, Exception):
        pytest.skip(f"no Postgres: {type(conn).__name__}")
    try:
        has_index = conn.execute(
            "SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = 'attribution_idempotent_idx'").fetchone()
        if not has_index:  # give public an index of that name to protect (rolled back below)
            conn.execute("CREATE TABLE public._guard_probe (x int)")
            conn.execute("CREATE INDEX attribution_idempotent_idx ON public._guard_probe (x)")
        before = conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' ORDER BY 1").fetchall()
        enter_scratch_schema(conn, "scratch_guard")
        migrate(conn)
        after = conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' ORDER BY 1").fetchall()
        assert after == before
        assert conn.execute("SELECT count(*) FROM pg_indexes WHERE schemaname = 'scratch_guard' AND indexname = 'attribution_idempotent_idx' "
                            "AND tablename = 'attribution'").fetchone()[0] == 1
    finally:
        conn.rollback()
        conn.close()
