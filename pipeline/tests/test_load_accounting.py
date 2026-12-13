"""Record accounting (LoadResult, ingest_audit), load_all source selection, and every loader's raw = loaded + rejected balance.
Offline: loaders run against a recording connection and fixture files in a temp raw directory."""
import json
import shutil
import zipfile

import pandas as pd
import pytest

from pipeline.ingest import load_all
from pipeline.ingest.loaders import boards, contractual_events, corpora, courtlistener, cuad, edgar_ex10, expansion, fjc_idb, icat
from pipeline.ingest.loaders.common import LoadResult, record_audit, skip
from pipeline.extract.parse import split_clauses
from pipeline.tests.test_core import FIX, FIX_ASBCA, raw  # noqa: F401  (fixture)


class RecordingConn:
    """Stands in for a psycopg connection: keeps every statement, hands out fresh ids from RETURNING."""
    def __init__(self):
        self.calls, self._id = [], 0

    def execute(self, sql, params=None):
        self.calls.append((" ".join(sql.split()), params))
        return self

    def fetchone(self):
        self._id += 1
        return (self._id,)

    def cursor(self): return self
    def executemany(self, sql, rows): self.calls.append((" ".join(sql.split()), list(rows)))
    def __enter__(self): return self
    def __exit__(self, *a): pass

    def inserts(self, table):
        return [p for s, p in self.calls if s.startswith(f"INSERT INTO {table} ")]


def test_load_result_balances_or_raises():
    ok = LoadResult("x", 10, 7, {"empty_text": 2, "exact_duplicate": 1})
    ok.check()
    assert ok.rejected_count == 3
    with pytest.raises(ValueError, match="raw 10 != loaded 6 \\+ rejected 3"):
        LoadResult("x", 10, 6, {"empty_text": 2, "exact_duplicate": 1}).check()
    with pytest.raises(ValueError, match="raw 10 != loaded 7 \\+ rejected 0"):
        LoadResult("x", 10, 7).check()


@pytest.mark.parametrize("reason", ["EmptyText", "empty text", "empty-text", "", "_x", "x__y"])
def test_reason_codes_must_be_snake_case(reason):
    with pytest.raises(ValueError, match="invalid rejection reasons"):
        LoadResult("x", 1, 0, {reason: 1}).check()


def test_checked_sorts_reasons_and_verifies():
    from collections import Counter

    r = LoadResult.checked("x", 5, 2, Counter(b_reason=1, a_reason=2))
    assert list(r.rejected_reasons) == ["a_reason", "b_reason"]
    with pytest.raises(ValueError):
        LoadResult.checked("x", 5, 2, Counter(a_reason=1))


def test_skip_is_an_empty_balanced_result(caplog):
    r = skip("nothing")
    assert (r.source_kind, r.raw_count, r.loaded_count, r.rejected_reasons) == ("nothing", 0, 0, {})
    assert "skipped: no data" in caplog.text


def test_record_audit_upserts_one_row_per_run_and_source():
    conn = RecordingConn()
    record_audit(conn, "run-1", LoadResult("cuad", 10, 9, {"exact_duplicate": 1}))
    (sql, params), = conn.calls
    assert "INSERT INTO ingest_audit" in sql and "ON CONFLICT (run_id, source_kind) DO UPDATE" in sql
    assert params == ("run-1", "cuad", 10, 9, 1, '{"exact_duplicate": 1}')


def test_record_audit_refuses_an_unbalanced_result():
    conn = RecordingConn()
    with pytest.raises(ValueError):
        record_audit(conn, "run-1", LoadResult("cuad", 10, 9, {}))
    assert conn.calls == []


def _stub_loaders(monkeypatch):
    for name in load_all.LOADERS:
        monkeypatch.setitem(load_all.LOADERS, name, lambda conn, n=name: LoadResult(n, 3, 2, {"empty_text": 1}))


def test_us_sources_exclude_uk_and_swiss_and_include_cold_cases():
    assert "uk_tna" not in load_all.US_SOURCES and "swiss_entscheidsuche" not in load_all.US_SOURCES
    assert "cold_cases" in load_all.US_SOURCES and set(load_all.LOADERS) == set(load_all.US_SOURCES)
    assert set(load_all.QUARANTINED_SOURCES) == {"uk_tna", "swiss_entscheidsuche", "icat"}
    assert not set(load_all.QUARANTINED_SOURCES) & set(load_all.LOADERS) and list(load_all.JURISDICTIONS) == ["US"]


def test_run_us_loads_only_us_sources_and_audits_each(monkeypatch):
    _stub_loaders(monkeypatch)
    conn = RecordingConn()
    results = load_all.run(conn, run_id="r1")
    assert [r.source_kind for r in results] == list(load_all.US_SOURCES)
    audited = [p[:2] for p in conn.inserts("ingest_audit")]
    assert audited == [("r1", k) for k in load_all.US_SOURCES]


def test_quarantined_non_us_jurisdictions_cannot_be_loaded(monkeypatch):
    _stub_loaders(monkeypatch)
    for jurisdiction in ("CH", "UK"):
        with pytest.raises(ValueError, match="unknown jurisdiction"):
            load_all.run(RecordingConn(), run_id="r1", jurisdiction=jurisdiction)


def test_run_only_narrows_and_rejects_foreign_sources(monkeypatch):
    _stub_loaders(monkeypatch)
    narrowed = load_all.run(RecordingConn(), run_id="r1", only=["cuad", "acord"])
    assert [r.source_kind for r in narrowed] == [k for k in load_all.US_SOURCES if k in ("cuad", "acord")]
    for bad, jurisdiction in (("uk_tna", "US"), ("swiss_entscheidsuche", "US"), ("nope", "US")):
        with pytest.raises(ValueError, match="not part of jurisdiction"):
            load_all.run(RecordingConn(), run_id="r1", jurisdiction=jurisdiction, only=[bad])
    with pytest.raises(ValueError, match="unknown jurisdiction"):
        load_all.run(RecordingConn(), run_id="r1", jurisdiction="UK")


def test_run_audit_false_writes_nothing(monkeypatch):
    _stub_loaders(monkeypatch)
    conn = RecordingConn()
    load_all.run(conn, run_id="r1", audit=False)
    assert conn.inserts("ingest_audit") == []


def test_run_rejects_a_loader_that_does_not_balance(monkeypatch):
    monkeypatch.setitem(load_all.LOADERS, "cuad", lambda conn: LoadResult("cuad", 5, 1, {}))
    with pytest.raises(ValueError, match="cuad"):
        load_all.run(RecordingConn(), run_id="r1", only=["cuad"])


def test_empty_raw_directory_gives_balanced_zero_results(raw, caplog):
    loaders = (fjc_idb.load, boards.load_asbca, boards.load_cbca, corpora.load_alea, corpora.load_acord, cuad.load, edgar_ex10.load,
               courtlistener.load, icat.load, contractual_events.load, expansion.load_cap, expansion.load_swiss,
               expansion.load_uk_tna, expansion.load_maud, expansion.load_edgar_litigation)
    for fn in loaders:
        r = fn(None)
        assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (0, 0, {})
        r.check()
    assert caplog.text.count("skipped: no data") == len(loaders)


def test_courtlistener_fixture_accounting(raw):
    shutil.copytree(FIX / "courtlistener", raw / "courtlistener")
    conn = RecordingConn()
    r = courtlistener.load(conn)
    assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (3, 2, {"non_numeric_id": 1})
    assert len(conn.inserts("dispute")) == 2


def test_contractual_events_icat_asbca_fixture_accounting(raw):
    shutil.copytree(FIX / "contractual_events", raw / "contractual_events")
    shutil.copytree(FIX / "icat", raw / "icat")
    shutil.copytree(FIX_ASBCA, raw / "asbca")
    ce, ic, asb = (fn(RecordingConn()) for fn in (contractual_events.load, icat.load, boards.load_asbca))
    assert (ce.raw_count, ce.loaded_count, ce.rejected_count) == (2, 2, 0)
    assert (ic.raw_count, ic.loaded_count, ic.rejected_reasons) == (3, 2, {"not_contract_clause": 1})
    assert (asb.raw_count, asb.loaded_count, asb.rejected_count) == (1, 1, 0)


def test_alea_and_acord_fixture_accounting(raw):
    d = raw / "alea"
    for name in ("alea-clause-same-diff", "alea-clause-type", "alea-clause-presence-yn"):
        (d / name / "data").mkdir(parents=True)
        shutil.copy(FIX / f"{name}.parquet", d / name / "data" / "train-00000-of-00001.parquet")
    (raw / "acord").mkdir()
    with zipfile.ZipFile(raw / "acord" / "a.zip", "w") as z:
        z.writestr("x (external)/corpus.jsonl", (FIX / "acord_corpus.jsonl").read_text() + '\n{"_id": "e", "text": "  "}\n')
    conn = RecordingConn()
    alea, acord = corpora.load_alea(conn), corpora.load_acord(conn)
    assert alea.raw_count == alea.loaded_count + alea.rejected_count > 0
    assert (acord.raw_count, acord.loaded_count, acord.rejected_reasons) == (3, 2, {"empty_text": 1})
    origins = {p["origin"] for p in conn.inserts("contract")}
    assert origins == {"clause_corpus"}


def _cuad_zip(raw, docs):
    (raw / "cuad").mkdir()
    with zipfile.ZipFile(raw / "cuad" / "data.zip", "w") as z:
        z.writestr("CUADv1.json", json.dumps({"data": docs}))


def _cuad_doc(title, context, law=None):
    qas = [{"id": f"{title}__Document Name", "answers": [{"text": title, "answer_start": 0}]}]
    if law:
        qas.append({"id": f"{title}__Governing Law", "answers": [{"text": law, "answer_start": context.index(law)}]})
    return {"title": title, "paragraphs": [{"context": context, "qas": qas}]}


def test_cuad_exact_duplicates_are_rejected_and_governing_law_filled(raw):
    law = "This Agreement is governed  by the laws\nof the State of Illinois."
    text = f"ACME SUPPLY AGREEMENT. {law} End."
    _cuad_zip(raw, [_cuad_doc("ACME", text, law), _cuad_doc("ACME-COPY", text.replace("  ", " ")), _cuad_doc("OTHER", "OTHER AGREEMENT text")])
    conn = RecordingConn()
    r = cuad.load(conn)
    assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (3, 2, {"exact_duplicate": 1})
    contracts = {p["ext"]: p for p in conn.inserts("contract")}
    assert set(contracts) == {"ACME", "OTHER"}
    assert contracts["ACME"]["law"] == "This Agreement is governed by the laws of the State of Illinois."
    assert contracts["OTHER"]["law"] is None and contracts["ACME"]["origin"] == "full_contract"


def test_edgar_rejects_xbrl_rows_and_recovers_orphan_files(raw):
    root = raw / "edgar_ex10"
    listed = root / "123" / "0001-24-000001" / "ex10.htm"
    orphan = root / "123" / "0001-24-000001" / "acme-ex10_2.htm"
    xsd = root / "123" / "0001-24-000001" / "acme-20240101.xsd"
    listed.parent.mkdir(parents=True)
    listed.write_text((FIX / "contract.html").read_text())
    orphan.write_text((FIX / "contract.html").read_text())
    xsd.write_text("<xsd/>")
    pd.DataFrame([
        {"cik": "123", "company": "Acme", "form": "8-K", "filing_date": "2024-01-01", "exhibit_type": "EX-10.1", "url": "https://x/ex10.htm", "path": str(listed)},
        {"cik": "123", "company": "Acme", "form": "8-K", "filing_date": "2024-01-01", "exhibit_type": "EX-101.SCH", "url": "https://x/a.xsd", "path": str(xsd)},
        {"cik": "123", "company": "Acme", "form": "8-K", "filing_date": "2024-01-01", "exhibit_type": "EX-10.3", "url": "https://x/gone.htm", "path": str(root / "gone.htm")},
    ]).to_csv(root / "exhibits.csv", index=False)
    conn = RecordingConn()
    r = edgar_ex10.load(conn)
    assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (4, 2, {"missing_file": 1, "xbrl_exhibit": 1})
    sources = {p[1] for p in conn.inserts("source")}
    assert sources == {"https://x/ex10.htm", "https://www.sec.gov/Archives/edgar/data/123/000124000001/acme-ex10_2.htm"}
    assert {p["title"] for p in conn.inserts("contract")} == {"Acme"}


def test_maud_loads_every_segment_without_a_cap(raw):
    contracts = raw / "maud" / "MAUD_v1" / "contracts"
    contracts.mkdir(parents=True)
    body = "\n".join(f"{i}. Section {i}\n" + "The parties agree to terms. " * 12 for i in range(1, 121))
    (contracts / "contract_1.txt").write_text(body)
    (contracts / "contract_2.txt").write_text("   \n")
    conn = RecordingConn()
    r = expansion.load_maud(conn)
    assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (2, 1, {"empty_text": 1})
    (_, rows), = [c for c in conn.calls if c[0].startswith("INSERT INTO clause_instance")]
    assert len(rows) == len(split_clauses(body.strip())) >= 100
    assert {p["hk"] for p in conn.inserts("contract")} == {"unknown"}
