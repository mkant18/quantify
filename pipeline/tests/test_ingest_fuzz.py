"""Property-based fuzzing (Hypothesis) for ingest parsers, clause extractors, normalizers, and leakage guards."""
from __future__ import annotations

from hypothesis import given, settings, strategies as st

from pipeline.extract.opinion_clauses import extract_outcome, extract_verbatim_clauses
from pipeline.ingest.loaders.courtlistener import to_text
from pipeline.ingest.sources.cap_caselaw import parse_case_json
from pipeline.ingest.sources.edgar_litigation import extract_litigation_passages
from pipeline.ingest.sources.legalbench_rag import classify_subcorpus
from pipeline.ingest.sources.swiss_entscheidsuche import parse_entscheid_json
from pipeline.ingest.sources.uk_tna import parse_akn_xml, parse_atom_entries
from pipeline.link.patterns import normalise
from pipeline.verify.graph_invariants import audit_tune_leakage, jaccard


@settings(max_examples=80, deadline=None)
@given(st.text(min_size=0, max_size=2500))
def test_opinion_clause_extractor_byte_exact_and_crash_free(text: str):
    extracted = extract_verbatim_clauses(text)
    for ex in extracted:
        assert 0 <= ex.start < ex.end <= len(text)
        assert text[ex.start:ex.end] == ex.quote
        assert ex.quote.strip() != ""
        assert ex.clause_type != ""
    mode, amt, status, currency = extract_outcome(text)
    assert mode in {"settled", "award", "judgment", "withdrawn", "unknown"}
    assert status in {"disclosed", "unknown"}
    if amt is not None:
        assert amt >= 100.0
        assert currency in {"USD", "GBP", "EUR", "CHF"}
    else:
        assert currency is None


@settings(max_examples=60, deadline=None)
@given(st.text(min_size=0, max_size=1500))
def test_html_xml_and_normaliser_crash_free(raw: str):
    assert isinstance(to_text(raw), str)
    assert isinstance(normalise(raw), str)
    assert isinstance(parse_akn_xml(raw), str)
    assert isinstance(parse_atom_entries(raw), list)
    assert isinstance(extract_litigation_passages(raw), list)


@settings(max_examples=50, deadline=None)
@given(
    st.dictionaries(st.text(max_size=20), st.one_of(st.none(), st.text(max_size=100), st.integers())),
    st.one_of(st.none(), st.text(max_size=400)),
)
def test_cap_and_swiss_parsers_crash_free(payload: dict, html: str | None):
    res1 = parse_case_json(payload, "https://static.case.law/test.json")
    assert res1 is None or (isinstance(res1, dict) and bool(res1["text"]))
    res2 = parse_entscheid_json(payload, html, "https://entscheidsuche.ch/test.json")
    assert res2 is None or (isinstance(res2, dict) and bool(res2["text"]) and bool(res2["docket"]))


@settings(max_examples=50, deadline=None)
@given(st.text(min_size=0, max_size=120))
def test_legalbench_rag_subcorpus_classifier_total(path: str):
    res = classify_subcorpus(path)
    assert res in {"cuad", "maud", "contractnli", "privacy_qa", "unknown"}


def test_leakage_auditor_catches_exact_and_near_overlap(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / "tune-01.jsonl").write_text(
        '{"id": "c1", "text": "Each party total aggregate liability under this Agreement shall not exceed fees paid in twelve months."}\n',
        encoding="utf-8",
    )
    clean = audit_tune_leakage(["Completely unrelated Swiss employment clause about vacation days."], benchmark_root=tmp_path)
    assert clean["pass"] is True
    assert clean["exact_overlap_count"] == 0
    assert clean["near_overlap_count"] == 0

    exact = audit_tune_leakage(
        ["Each party total aggregate liability under this Agreement shall not exceed fees paid in twelve months."],
        benchmark_root=tmp_path,
    )
    assert exact["pass"] is False
    assert exact["exact_overlap_count"] == 1

    near = audit_tune_leakage(
        ["Each party total aggregate liability under this Agreement shall not exceed fees paid in twelve months!"],
        benchmark_root=tmp_path,
    )
    assert near["pass"] is False
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0


def test_edgar_ex10_rejects_xbrl_ex101_schemas():
    from pipeline.ingest.sources.edgar_ex10 import parse_filing_index

    html = """<table>
      <tr><td>1</td><td>Material Contract</td><td><a href="/a/ex10-1.htm">ex10-1.htm</a></td><td>EX-10.1</td></tr>
      <tr><td>2</td><td>XBRL Schema</td><td><a href="/a/schema.xsd">schema.xsd</a></td><td>EX-101.SCH</td></tr>
      <tr><td>3</td><td>Base EX-10</td><td><a href="/a/ex10.htm">ex10.htm</a></td><td>EX-10</td></tr>
    </table>"""
    got = parse_filing_index(html)
    assert [g["exhibit_type"] for g in got] == ["EX-10.1", "EX-10"]
