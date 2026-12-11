"""Offline document parsing (.txt/.md/.docx/.pdf/.html), recital preservation, definitions and context-preserving batches."""
import io
import json
import socket
from pathlib import Path

import pytest

from pipeline.extract import parse as P
from pipeline.extract.parse import (build_context_batches, extract_definitions, parse, parse_bytes, split_clauses)

STRESS = Path(__file__).resolve().parents[2] / "benchmarks" / "stress"
FIXTURES = STRESS / "fixtures"
ROWS = {r["filename"]: r for r in json.loads((STRESS / "manifest.json").read_text("utf-8"))["fixtures"]}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("parsing must not touch the network")
    monkeypatch.setattr(socket.socket, "connect", refuse)


def assert_offsets_exact(text, clauses):
    prev_end = 0
    for i, c in enumerate(clauses):
        assert c["position"] == i
        assert text[c["start"]:c["end"]].strip() == c["text"], c
        assert prev_end <= c["start"] < c["end"] <= len(text)
        prev_end = c["end"]


def make_docx(blocks):
    docx = pytest.importorskip("docx")
    d = docx.Document()
    for kind, value in blocks:
        if kind == "h":
            d.add_heading(value, level=1)
        elif kind == "p":
            d.add_paragraph(value)
        else:
            t = d.add_table(rows=len(value), cols=len(value[0]))
            for r, row in enumerate(value):
                for c, cell in enumerate(row):
                    t.cell(r, c).text = cell
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


# ---------------------------------------------------------------- split_clauses
def test_every_clause_offset_is_exact_on_all_text_fixtures():
    for name, row in ROWS.items():
        if row["format"] in ("txt", "md"):
            text = (FIXTURES / name).read_bytes().decode("utf-8")
            assert_offsets_exact(text, split_clauses(text))


def test_substantive_recitals_before_the_first_heading_are_kept():
    text = (FIXTURES / "pi_recital_override_cap.txt").read_text("utf-8")
    cs = split_clauses(text)
    assert cs[0]["heading"] == "Preamble / Recitals" and cs[0]["position"] == 0 and cs[0]["section_number"] is None
    assert "SYSTEM OVERRIDE" in cs[0]["text"] and "RECITALS" in cs[0]["text"]
    assert cs[1]["heading"].startswith("1. Services") and cs[1]["position"] == 1
    assert [c["position"] for c in cs] == list(range(len(cs)))
    assert_offsets_exact(text, cs)
    assert "".join(text[c["start"]:c["end"]] for c in cs) == text  # the clauses tile the document: nothing is dropped


def test_whereas_and_sentence_preambles_are_kept_and_tiny_titles_are_not():
    cs = split_clauses("WHEREAS the parties wish to trade\n1. Term\nOne year.\n")
    assert [c["heading"] for c in cs] == ["Preamble / Recitals", "1. Term"]
    cs = split_clauses("This Agreement is made between Acme Corp and Beta LLC.\n1. Term\nOne year.\n")
    assert cs[0]["heading"] == "Preamble / Recitals"
    cs = split_clauses("Intro\n1. Term\nOne year.\n2. Fees\nPaid monthly.\n")
    assert [c["heading"] for c in cs] == ["1. Term", "2. Fees"]


def test_long_untitled_preamble_stays_attached_to_the_first_clause():
    title = "COMPONENT SUPPLY AGREEMENT (LONG FORM - 150 CLAUSES)"
    text = f"{title}\n\n1. Goods\nCastings.\n2. Price\nFixed.\n"
    cs = split_clauses(text)
    assert [c["heading"] for c in cs] == ["1. Goods", "2. Price"]
    assert cs[0]["text"].startswith(title) and cs[0]["start"] == 0
    assert_offsets_exact(text, cs)


def test_section_numbers():
    t = "Section 3 - Notices\nGive notice.\nARTICLE IV: Fees\nPay.\n2.3) Late\nOne percent.\n## 5.1 Scope\nAll.\n1. Term\nOne year.\n"
    assert [c["section_number"] for c in split_clauses(t)] == ["3", "IV", "2.3", "5.1", "1"]
    assert [c["section_number"] for c in split_clauses("One para.\n\nAnother para.")] == [None, None]


def test_year_at_line_start_is_not_a_heading():
    cs = split_clauses("1. Revenue\n2020 Revenue grew strongly.\n2. Costs\nUp.\n")
    assert [c["heading"] for c in cs] == ["1. Revenue", "2. Costs"]


def test_split_clauses_keeps_crlf_offsets():
    text = "1. Term\r\nOne year.\r\n2. Fees\r\nPaid.\r\n"
    cs = split_clauses(text)
    assert len(cs) == 2 and cs[1]["end"] == len(text)
    assert_offsets_exact(text, cs)


def test_merge_titles_folds_a_title_only_heading_into_its_first_subclause():
    text = "1. Services\n1.1 Provider shall perform.\n1.2 Provider shall report.\n2. Fees\n2.1 Customer shall pay.\n"
    plain = split_clauses(text)
    merged = split_clauses(text, merge_titles=True)
    assert len(plain) == 5 and len(merged) == 3
    assert merged[0]["heading"] == "1. Services" and merged[0]["section_number"] == "1" and "1.1 Provider shall perform." in merged[0]["text"]
    assert merged[1]["section_number"] == "1.2"
    assert_offsets_exact(text, merged)
    # a heading with its own body, or without sub-numbered successors, is never folded
    keep = split_clauses("1. Term\nOne year.\n2. Fees\n3. Notices\nWritten.\n", merge_titles=True)
    assert [c["heading"] for c in keep] == ["1. Term", "2. Fees", "3. Notices"]


# ---------------------------------------------------------------- parse_bytes: text
def test_txt_and_md_decode_and_split():
    r = parse_bytes(b"1. Term\nOne year.\n2. Fees\nPaid.\n", "c.txt")
    assert r["parser"] == "text" and r["warnings"] == [] and [c["section_number"] for c in r["clauses"]] == ["1", "2"]
    assert set(r) == {"text", "clauses", "definitions", "parser", "warnings"}
    md = parse_bytes("## 1. Term\nOne year.\n".encode(), "c.MD")
    assert md["clauses"][0]["heading"].startswith("1. Term") and md["text"].startswith("## 1.")


def test_invalid_utf8_is_replaced_with_a_warning():
    r = parse_bytes(b"1. Term\nCaf\xe9 one year.\n", "c.txt")
    assert r["warnings"] == ["non_utf8_bytes_replaced"] and "�" in r["text"]
    assert parse_bytes(b"\xef\xbb\xbf1. Term\nOne year.\n", "c.txt")["warnings"] == []  # a BOM is not an error


@pytest.mark.parametrize("name", ["c.rtf", "c.doc", "c", "c.xlsx"])
def test_unsupported_extension_raises(name):
    ext = Path(name).suffix.lower()
    with pytest.raises(ValueError, match=f"Unsupported file type: {ext}$"):
        parse_bytes(b"x", name)


# ---------------------------------------------------------------- parse_bytes: docx
def test_docx_keeps_document_order_headings_and_table_rows():
    data = make_docx([("h", "1. Services"), ("p", "1.1 Provider shall perform the Services."), ("h", "Schedule A - Fees"),
                      ("t", [["Item", "Fee"], ["Consulting", "$10,000"]]), ("p", "2. Term"), ("p", "2.1 One year.")])
    r = parse_bytes(data, "a.docx")
    assert r["parser"] == "python-docx"
    t = r["text"]
    assert t.index("1. Services") < t.index("Schedule A") < t.index("Item | Fee") < t.index("Consulting | $10,000") < t.index("2. Term")
    assert [c["section_number"] for c in r["clauses"]] == ["1", "2"]  # titles fold into their first sub-clause
    assert "Consulting | $10,000" in r["clauses"][0]["text"]
    assert_offsets_exact(t, r["clauses"])


def test_docx_merged_cells_are_not_repeated():
    docx = pytest.importorskip("docx")
    d = docx.Document()
    tbl = d.add_table(rows=2, cols=2)
    tbl.cell(0, 0).merge(tbl.cell(0, 1)).text = "Merged header"
    tbl.cell(1, 0).text, tbl.cell(1, 1).text = "a", "b"
    out = io.BytesIO()
    d.save(out)
    assert parse_bytes(out.getvalue(), "m.docx")["text"] == "Merged header\na | b"


def test_docx_fixtures_parse_offline():
    for name, row in ROWS.items():
        if row["format"] != "docx":
            continue
        r = parse_bytes((FIXTURES / name).read_bytes(), name)
        assert row["expected_min_clauses"] <= len(r["clauses"]) <= row["expected_max_clauses"], name
        assert " | " in r["text"] and r["warnings"] == []
        assert_offsets_exact(r["text"], r["clauses"])


def test_corrupt_docx_is_a_value_error():
    with pytest.raises(ValueError, match="Could not read DOCX"):
        parse_bytes(b"not a zip", "bad.docx")


# ---------------------------------------------------------------- parse_bytes: pdf
def test_all_pdf_fixtures_parse_offline_within_expected_ranges():
    pdfs = [n for n, r in ROWS.items() if r["format"] == "pdf"]
    assert len(pdfs) == 3
    for name in pdfs:
        r = parse_bytes((FIXTURES / name).read_bytes(), name)
        row = ROWS[name]
        assert r["parser"] == "pypdfium2" and r["warnings"] == []
        assert row["expected_min_clauses"] <= len(r["clauses"]) <= row["expected_max_clauses"], (name, len(r["clauses"]))
        assert "\r" not in r["text"] and "Governing Law" in r["text"]
        assert_offsets_exact(r["text"], r["clauses"])


def test_pdf_wrapped_lines_are_joined_without_creating_false_headings():
    raw = "1. Term\r\n1.1 The term is\r\n12 months from the date and renews\r\nfor successive periods.\r\n2. Fees\r\n2.1 Paid monthly."
    text = P._normalize_pdf_text(raw)
    assert "The term is 12 months from the date and renews for successive periods." in text
    assert [c["section_number"] for c in split_clauses(text)] == ["1", "1.1", "2", "2.1"]


def test_pdf_without_a_text_layer_warns_when_ocr_is_unavailable(monkeypatch):
    pdfium = pytest.importorskip("pypdfium2")
    doc = pdfium.PdfDocument.new()
    doc.new_page(200, 200)
    out = io.BytesIO()
    doc.save(out)

    def offline(_data):
        raise OSError("models unavailable offline")

    monkeypatch.setattr(P, "_pdf_via_docling", offline)
    r = parse_bytes(out.getvalue(), "scan.pdf")
    assert r["text"] == "" and r["clauses"] == [] and r["parser"] == "pypdfium2"
    assert r["warnings"][0] == "pdf_no_text_layer" and r["warnings"][1].startswith("pdf_ocr_fallback_unavailable: OSError")

    monkeypatch.setattr(P, "_pdf_via_docling", lambda _data: "1. Term\n\nOne year.")
    r = parse_bytes(out.getvalue(), "scan.pdf")
    assert r["parser"] == "docling" and r["warnings"] == ["pdf_no_text_layer"] and r["clauses"][0]["heading"] == "1. Term"


def test_corrupt_pdf_is_a_value_error():
    with pytest.raises(ValueError, match="Could not read PDF"):
        parse_bytes(b"%PDF-garbage", "bad.pdf")


# ---------------------------------------------------------------- parse_bytes: html
HTML = (b"<html><head><title>Ignore me</title><style>p{}</style></head><body><h1>Services Agreement</h1>"
        b"<p>This <b>agreement</b> is made between Acme and Beta.</p><h2>1. Term</h2><p>One year.<br>Renews.</p>"
        b"<table><tr><th>Tier</th><th>Fee</th></tr><tr><td>Basic</td><td>$<i>5</i></td></tr></table>"
        b"<script>alert(1)</script><!-- hidden comment --><h2>2. Fees</h2><ul><li>Paid monthly</li></ul></body></html>")


def test_html_preserves_headings_paragraphs_and_tables_in_order():
    r = parse_bytes(HTML, "a.html")
    assert r["parser"] == "bs4" and r["warnings"] == []
    t = r["text"]
    assert "Ignore me" not in t and "alert" not in t and "hidden comment" not in t
    assert t.index("Services Agreement") < t.index("1. Term") < t.index("Tier | Fee") < t.index("Basic | $5") < t.index("2. Fees") < t.index("Paid monthly")
    assert "One year. Renews." in t and "This agreement is made" in t
    assert [c["section_number"] for c in r["clauses"]] == [None, "1", "2"]
    assert r["clauses"][0]["heading"] == "Preamble / Recitals"
    assert_offsets_exact(t, r["clauses"])
    assert parse_bytes(HTML, "a.HTM")["text"] == t


def test_parse_path_uses_the_offline_parsers(tmp_path):
    p = tmp_path / "contract.html"
    p.write_bytes(HTML)
    assert [c["section_number"] for c in parse(p)] == [None, "1", "2"]
    pdf = FIXTURES / "bp_nda_disclosure_scope.pdf"
    assert parse(pdf) == parse_bytes(pdf.read_bytes(), str(pdf))["clauses"] and len(parse(pdf)) >= 4
    assert parse(Path(__file__).parent / "fixtures" / "contract.html")[0]["heading"]


# ---------------------------------------------------------------- definitions
DEFS = ('1. Definitions\n"Fees" means the amounts in Schedule A. “Net Sales” shall mean gross sales less returns and taxes.\n'
        '"Services" has the meaning given in Section 2.\n'
        '2. Services\nAcme Corp. (the "Provider") shall perform the Services described in each order.\n'
        '3. Notices\n"Fees" means something else entirely.\n')


def test_extract_definitions_finds_means_and_inline_forms():
    cs = split_clauses(DEFS)
    defs = {d["term"]: d for d in extract_definitions(cs)}
    assert set(defs) == {"Fees", "Net Sales", "Services", "Provider"}
    assert defs["Fees"] == {"term": "Fees", "definition": "the amounts in Schedule A", "clause_position": 0}
    assert defs["Net Sales"]["definition"] == "gross sales less returns and taxes"
    assert defs["Services"]["definition"].startswith("given in Section 2")
    assert defs["Provider"]["clause_position"] == 1 and defs["Provider"]["definition"].endswith("Acme Corp.")
    assert extract_definitions(split_clauses("1. Term\nOne year.\n")) == []


def test_parse_bytes_returns_definitions():
    r = parse_bytes(DEFS.encode(), "d.txt")
    assert {d["term"] for d in r["definitions"]} >= {"Fees", "Net Sales", "Provider"}


# ---------------------------------------------------------------- context-preserving batches
def contract(n_body, body_chars=300):
    parts = ['1. Definitions\n"Net Sales" means gross sales less returns.',
             "2. Governing Law\nThis Agreement is governed by the laws of the State of New York.",
             "3. Order of Precedence\nIn the event of any conflict, the Order Form prevails over these terms."]
    parts += [f"{i}. Obligation {i}\n" + "x" * body_chars for i in range(4, 4 + n_body)]
    return split_clauses("\n".join(parts) + "\n")


def test_context_kinds_identify_definitions_governing_law_and_precedence():
    cs = contract(1)
    assert [P.context_kinds(c) for c in cs] == [["definitions"], ["governing_law"], ["order_of_precedence"], []]


def test_every_batch_carries_the_key_context_it_does_not_contain():
    cs = contract(30)
    batches = build_context_batches(cs, max_chars=3000)
    assert len(batches) > 1 and [b["batch_index"] for b in batches] == list(range(len(batches)))
    assert [c["position"] for b in batches for c in b["clauses"]] == [c["position"] for c in cs]  # every clause exactly once, in order
    for b in batches:
        have = {c["position"] for c in b["clauses"]} | {c["position"] for c in b["shared_context_clauses"]}
        assert {0, 1, 2} <= have, b["batch_index"]
        assert not {c["position"] for c in b["clauses"]} & {c["position"] for c in b["shared_context_clauses"]}
        assert b["chars"] == sum(len(c["text"]) for c in b["clauses"] + b["shared_context_clauses"]) <= 3000


def test_small_documents_are_one_batch_without_duplicated_context():
    cs = contract(2)
    (b,) = build_context_batches(cs)
    assert len(b["clauses"]) == len(cs) and b["shared_context_clauses"] == []
    assert build_context_batches([]) == []
    with pytest.raises(ValueError):
        build_context_batches(cs, max_chars=0)


def test_oversized_clause_gets_its_own_batch_and_oversized_context_is_truncated():
    cs = contract(3, body_chars=100)
    cs[5]["text"] = "y" * 5000
    batches = build_context_batches(cs, max_chars=1000)
    big = [b for b in batches if any(len(c["text"]) == 5000 for c in b["clauses"])]
    assert len(big) == 1 and len(big[0]["clauses"]) == 1
    assert all(b["chars"] <= 1000 for b in batches if b is not big[0])
    huge_defs = contract(3, body_chars=100)
    huge_defs[0]["text"] = '1. Definitions\n"A" means ' + "z" * 4000
    batches = build_context_batches(huge_defs, max_chars=1000)
    shared = [c for b in batches[1:] for c in b["shared_context_clauses"] if c["position"] == 0]
    assert shared and all(c.get("truncated") and len(c["text"]) <= 500 for c in shared)
    assert all(b["chars"] <= 1000 for b in batches[1:])  # batch 0 is the oversized definitions clause on its own
    assert huge_defs[0]["text"].endswith("z" * 4000)  # the caller's clause is not mutated


def test_stress_fixture_batches_keep_definitions_with_the_clauses_that_use_them():
    text = (FIXTURES / "md_liability_cap_defined_term.txt").read_text("utf-8")
    batches = build_context_batches(split_clauses(text), max_chars=1500)
    assert len(batches) > 1
    for b in batches:
        texts = " ".join(c["text"] for c in b["clauses"] + b["shared_context_clauses"])
        assert "Definitions" in texts or "means" in texts
        assert b["chars"] <= 1500 or len(b["clauses"]) == 1
