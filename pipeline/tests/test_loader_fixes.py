"""Loader correctness fixes: FJC escapechar + docket key, Swiss dates and BGE dockets, ALEA cleanup, clause tagging, boards, CourtListener."""
import bz2
import json
from collections import Counter
from datetime import date

import pandas as pd
import pytest

from pipeline.ingest.loaders import boards, corpora, courtlistener, expansion, fjc_idb
from pipeline.ingest.loaders.common import tag_clause_type, upsert_contract
from pipeline.tests.test_core import raw  # noqa: F401  (fixture)
from pipeline.tests.test_load_accounting import RecordingConn


def _fjc(rows):
    cols = fjc_idb.CSV_COLUMNS
    return pd.DataFrame([dict(zip(cols, r)) for r in rows], columns=cols)


def test_fjc_docket_key_has_office_and_filing_date_so_reopenings_stay_apart():
    df = _fjc([("1", "1:20-cv-0001", "NYSD", "190", "", "2020-01-02", "2020-06-01", "13", "5"),
               ("1", "1:20-cv-0001", "NYSD", "190", "", "2021-03-04", None, None, None)])
    (a, oa), (b, ob) = fjc_idb.build_rows(df)
    assert a["docket"] == "1-1:20-cv-0001@2020-01-02" and b["docket"] == "1-1:20-cv-0001@2021-03-04"
    assert a["forum"] == "D:NYSD" and oa["mode"] == "settled" and ob["mode"] == "ongoing"
    assert oa["amount"] == 5000.0


def test_fjc_prepare_rejects_missing_district_docket_and_exact_repeats():
    row = ("1", "1:20-cv-0001", "NYSD", "190", "", "2020-01-02", None, None, None)
    df = _fjc([row, row, ("1", "", "NYSD", "190", "", "2020-01-02", None, None, None),
               ("1", "1:20-cv-0002", "nan", "190", "", "2020-01-02", None, None, None)])
    clean, rejected = fjc_idb.prepare(df)
    assert len(clean) == 1
    assert rejected == {"duplicate_docket_key": 1, "no_docket_number": 1, "no_district": 1}


def test_fjc_repeated_key_keeps_the_latest_most_complete_snapshot_regardless_of_file_order():
    key = ("1", "1:20-cv-0001", "NYSD", "190", "", "2020-01-02")
    open_first = (*key, None, None, None)
    closed = (*key, "2021-05-06", "13", "5")
    closed_later_no_amount = (*key, "2022-01-01", "13", None)
    closed_later_amount = (*key, "2022-01-01", "13", "9")
    for order in ([open_first, closed], [closed, open_first]):
        clean, rejected = fjc_idb.prepare(_fjc(order))
        assert list(clean["termdate"]) == [date(2021, 5, 6)] and rejected == {"duplicate_docket_key": 1}
    clean, _ = fjc_idb.prepare(_fjc([closed, closed_later_no_amount, closed_later_amount, open_first]))
    assert list(clean["termdate"]) == [date(2022, 1, 1)] and list(clean["amtrec"]) == ["9"]
    twin = (*key, "2021-05-06", "13", "5")
    clean, _ = fjc_idb.prepare(_fjc([(*key, "2021-05-06", None, "5"), twin]))
    assert list(clean["disp"]) == ["13"]
    clean, _ = fjc_idb.prepare(_fjc([twin, twin]))
    assert list(clean.index) == [0]


def test_fjc_csv_read_keeps_rows_with_backslash_escaped_quotes(tmp_path):
    header = ",".join(["office", "docket_number", "district_id", "nature_of_suit", "nature_of_offense", "date_filed", "date_terminated",
                       "disposition", "amount_received", "extra"])
    lines = [header,
             '1,1:20-cv-0001,NYSD,190,,2020-01-02,,,,"Smith \\"The Ace\\" Corp"',
             '1,1:20-cv-0002,NYSD,190,,2020-01-03,,,,plain',
             '1,1:20-cr-0003,NYSD,190,18,2020-01-03,,,,criminal offence',
             '1,1:20-cv-0004,NYSD,440,,2020-01-03,,,,civil rights']
    path = tmp_path / "fjc-integrated-database-test.csv.bz2"
    path.write_bytes(bz2.compress("\n".join(lines).encode()))
    df = fjc_idb.read_csv_contract_cases(path)
    assert list(df["docket_number"]) == ["1:20-cv-0001", "1:20-cv-0002"]


def test_swiss_epoch_milliseconds_are_dates_not_nat():
    assert expansion.parse_date("998611200000") == date(2001, 8, 24)
    assert expansion.parse_date(998611200000) == date(2001, 8, 24)
    assert expansion.parse_date("2019-03-01") == date(2019, 3, 1)


def test_swiss_placeholder_crawl_date_becomes_null():
    assert expansion.parse_date("2025-01-01", placeholder="2025-01-01") is None
    assert expansion.parse_date("2025-01-02", placeholder="2025-01-01") == date(2025, 1, 2)
    assert expansion.parse_date(None) is None


def test_bge_dockets_are_unpacked_from_stringified_lists():
    assert expansion.parse_dockets("['BGE 151 III 544']") == ["BGE 151 III 544"]
    assert expansion.parse_dockets("['4A_1/2020', '4A_2/2020']") == ["4A_1/2020", "4A_2/2020"]
    assert expansion.parse_dockets("4A_1/2020") == ["4A_1/2020"]
    assert expansion.parse_dockets(["4A_3/2020"]) == ["4A_3/2020"]


@pytest.mark.parametrize("raw_text", [
    "[1] Alpha clause.<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\nB",
    "[1] Alpha clause.\n```\n<|im_end|>\n<|im_start|>assistant",
    "[1] Alpha clause.```",
    "[1] Alpha clause.\n\nQuestion: which section is best?",
])
def test_prompt_sections_strip_chat_template_residue(raw_text):
    assert corpora.prompt_sections(raw_text) == ["Alpha clause."]


def test_prompt_sections_are_sequential_and_ignore_answer_markers():
    assert corpora.prompt_sections("[1] One.\n[2] Two.\n[2] Echo of an answer line.\n[3] Three.") == ["One.", "Two.", "Three."]


@pytest.mark.parametrize("label,name", [("non_compete", "Non-Compete"), ("governing_law", "Governing Law"),
                                        ("cap_on_liability", "Cap On Liability"), ("assignment", "Anti-Assignment")])
def test_alea_labels_map_to_title_case_names(label, name):
    assert corpora.clause_type_name(label) == name


def _alea_row(text, group_id, **gold):
    return {"text": text, "group_id": group_id, "gold": json.dumps(gold)}


def test_alea_typed_untyped_and_duplicate_rows():
    rejected = Counter()
    rows = [_alea_row("[1] Alpha.\n[2] Beta.\n[3] Gamma.", "g1", window_labels=[["non_compete"], ["governing_law", "arbitration"], []]),
            _alea_row("no numbered sections", "g2", window_labels=[]),
            _alea_row("[1] Alpha.", "g3", window_labels=[["non_compete"]]),
            _alea_row("x", "g4", clause_a="Same A.", clause_b="Same B."),
            _alea_row("x", "g4", clause_a="Same A.", clause_b="Same B.")]
    clauses = corpora.alea_clauses(rows, rejected)
    assert [(c["text"], c.get("clause_type")) for c in clauses] == [
        ("Alpha.", "Non-Compete"), ("Beta.", None), ("Gamma.", None), ("Same A.", None), ("Same B.", None)]
    assert rejected == {"no_sections": 1, "duplicate_clause": 1, "duplicate_group": 1}


def test_alea_counts_clauses_dropped_from_rows_that_still_add_others():
    rejected, partial = Counter(), Counter()
    rows = [_alea_row("[1] Alpha.\n[2] Beta.", "g1", window_labels=[[], []]),
            _alea_row("[1] Alpha.\n[2] Gamma.\n[3] Beta.", "g2", window_labels=[[], [], []])]
    clauses = corpora.alea_clauses(rows, rejected, partial)
    assert [c["text"] for c in clauses] == ["Alpha.", "Beta.", "Gamma."]
    assert rejected == {} and partial == {"partial_duplicate_clause": 2}


@pytest.mark.parametrize("heading,text,expected", [
    ("7. Governing Law", "This Agreement shall be governed by the laws of Delaware.", "Governing Law"),
    ("Section 9.2 Indemnification", "The Company shall indemnify the Purchaser.", "Indemnification"),
    ("ARTICLE XI MISCELLANEOUS", "Nothing here that any rule recognises.", None),
    (None, "Notices. All notices shall be in writing.", None),
    ("Insurance", "The Supplier shall maintain insurance.", "Insurance"),
])
def test_tag_clause_type_is_rule_based_and_precision_first(heading, text, expected):
    assert tag_clause_type(heading, text) == expected


def test_upsert_contract_derives_is_corpus_from_origin_and_rejects_contradictions():
    conn = RecordingConn()
    upsert_contract(conn, 1, "a", contract_origin="clause_corpus")
    upsert_contract(conn, 1, "b")
    assert [p["corpus"] for p in conn.inserts("contract")] == [True, False]
    assert [p["origin"] for p in conn.inserts("contract")] == ["clause_corpus", "full_contract"]
    with pytest.raises(ValueError, match="contradicts"):
        upsert_contract(conn, 1, "c", is_corpus=True)
    with pytest.raises(ValueError, match="contradicts"):
        upsert_contract(conn, 1, "d", is_corpus=False, contract_origin="clause_corpus")


def test_asbca_recovers_docket_from_file_name_and_keeps_secondary_dockets_as_aliases():
    _, d = boards.build_row("asbca", {"file_name": "57817, Acme Co.pdf", "text": "t"})
    assert d["docket"] == "ASBCA 57817" and d["aliases"] == []
    _, d = boards.build_row("asbca", {"file_name": "60300, 60302 Acme.pdf", "text": "t"})
    assert (d["docket"], d["aliases"]) == ("ASBCA 60300", ["ASBCA 60302"])
    assert boards.build_row("asbca", {"file_name": "Acme decision.pdf", "text": "t"}) is None


def test_asbca_unreadable_pdf_is_pdf_error_not_empty_text(raw):
    (raw / "asbca").mkdir()
    (raw / "asbca" / "bad.pdf").write_bytes(b"not a pdf")
    pd.DataFrame([{"file_name": "57817 Acme.pdf", "pdf": "bad.pdf", "text": ""}, {"file_name": "57667 Empty.pdf", "text": ""}]) \
        .to_csv(raw / "asbca" / "metadata.csv", index=False)
    r = boards.load_asbca(RecordingConn())
    assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (2, 0, {"empty_text": 1, "pdf_error": 1})


def test_asbca_loader_rejects_empty_text_and_no_docket(raw):
    (raw / "asbca").mkdir()
    recs = [{"file_name": "57817 Acme.pdf", "text": "decision"}, {"file_name": "57667 Empty.pdf", "text": " "},
            {"file_name": "nothing.pdf", "text": "orphan"}]
    (raw / "asbca" / "a.jsonl").write_text("\n".join(map(json.dumps, recs)), encoding="utf-8")
    conn = RecordingConn()
    r = boards.load_asbca(conn)
    assert (r.raw_count, r.loaded_count, r.rejected_reasons) == (3, 1, {"empty_text": 1, "no_docket": 1})


@pytest.mark.parametrize("url,court", [
    ("https://www.ca10.uscourts.gov/opinions/20/x.pdf", "ca10"),
    ("http://cafc.uscourts.gov/images/stories/x.pdf", "cafc"),
    ("https://www.cadc.uscourts.gov/internet/opinions.nsf/x.pdf", "cadc"),
    ("https://www.utcourts.gov/opinions/x.pdf", None), (None, None), (float("nan"), None)])
def test_circuit_hint_reads_the_court_from_the_download_host(url, court):
    assert courtlistener.circuit_hint(url) == court


def test_courtlistener_joins_clusters_and_dockets_and_falls_back_to_the_host():
    ops = pd.DataFrame([{"id": 1, "cluster_id": 10, "plain_text": "a", "download_url": None},
                        {"id": 2, "cluster_id": 11, "plain_text": "b", "download_url": "https://x.ca5.uscourts.gov/o.pdf"},
                        {"id": 3, "cluster_id": 12, "plain_text": "c", "download_url": None}])
    clusters = pd.DataFrame([{"id": 10, "docket_id": 100, "date_filed": "2015-05-06"}])
    dockets = pd.DataFrame([{"id": 100, "court_id": "nyed", "docket_number": "1:15-cv-1", "date_filed": "2015-01-01"}])
    rows, rejected = courtlistener.build_rows(ops, clusters, dockets)
    assert rejected == {}
    assert [(r["forum"], r["filed_date"], r["docket_aliases"]) for r in rows] == [
        ("CL:nyed", date(2015, 5, 6), ["1:15-cv-1"]), ("CL:ca5", None, []), ("CL:unknown", None, [])]
    rows, _ = courtlistener.build_rows(ops, None, None)
    assert [r["forum"] for r in rows] == ["CL:unknown", "CL:ca5", "CL:unknown"]
