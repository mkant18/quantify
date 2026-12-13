"""Degenerate graphs that once passed every invariant: each must now fail, and a healthy graph must still pass."""
from __future__ import annotations

import json

import pytest

from pipeline.ingest import load_all
from pipeline.tests.test_graph_invariants import (
    CLEAN_SPAN,
    FOOTNOTE_BLEED,
    FakeConn,
    M,
    count,
    denom_row,
    healthy_i5,
    i2_conn,
    i5_conn,
)
from pipeline.verify import graph_invariants as gi

HEALTHY_KINDS = [("cuad",), ("asbca",), ("opinion_excerpt_extractor",)]
TRAILING_PAGE = "Customer may terminate this Agreement for convenience upon thirty (30) days prior written notice. 14"
HEALTHY_MEMBERS = {(1, 1): [M(1), M(2), M(3, history="unknown"), M(4, origin="opinion_excerpt")]}


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    path = tmp_path / "MANIFEST.md"
    path.write_text("cuad asbca opinion_excerpt_extractor uk_tna swiss_entscheidsuche icat contractnli", encoding="utf-8")
    monkeypatch.setattr(gi, "MANIFEST_PATH", path)
    monkeypatch.setattr(
        gi, "validate_manifest_contract", lambda _: {"ok": True, "missing_spec": [], "banned_comments": []}
    )


def i5(conn):
    return gi.check_i5_denominators(conn)


def i2(*, total=5, missing_text=0, missing_clause=0, null_spans=0, mismatches=0, leading=0, narrative=0, residue=()):
    return gi.check_i2_provenance(i2_conn([total, missing_text, missing_clause, null_spans, mismatches, leading, narrative], residue))


def i8(*, clauses=10, centroids=2, scope=10, scope_embedded=10, untagged=0):
    answers = [clauses, centroids, 0, 0, scope, scope_embedded, untagged]
    return gi.check_i8_single_vector_space(FakeConn(*[count(n) for n in answers]))


def healthy_audit():
    return [(k, 10, 10, 0, {}) for k in load_all.US_SOURCES if k not in load_all.EMPTY_ALLOWED] + [
        (k, 0, 0, 0, {}) for k in load_all.EMPTY_ALLOWED
    ]


def i9(audit, *, contracts=None, disputes=None, corpus_clauses=None):
    stored = {k: 10 for k, raw, *_ in audit if raw}
    split = contracts if contracts is not None else list(stored.items())
    return gi.check_i9_record_accounting(FakeConn([("run-1",)], audit, split, disputes or [], corpus_clauses or []))


def test_healthy_graph_passes_every_hardened_invariant(manifest, tmp_path):
    assert gi.check_i1_manifest(FakeConn(HEALTHY_KINDS))["pass"] is True
    assert i2()["pass"] is True
    assert i5(healthy_i5(HEALTHY_MEMBERS, disputed=(1,)))["pass"] is True
    assert i8()["pass"] is True
    assert i9(healthy_audit())["pass"] is True
    assert gi.audit_tune_leakage(["a distinct tune clause"], benchmark_root=tmp_path, expected=True)["pass"] is True


@pytest.mark.parametrize("kind", ["uk_tna", "swiss_entscheidsuche", "icat", "contractnli", "unknown_kind"])
def test_i1_fails_non_us_kind_even_when_manifest_mentions_it(manifest, kind):
    r = gi.check_i1_manifest(FakeConn(HEALTHY_KINDS + [(kind,)]))
    assert r["pass"] is False and r["disallowed_source_kinds"] == [kind]


def test_i2_fails_null_span_attribution():
    r = i2(null_spans=1)
    assert r["pass"] is False and r["null_span_attributions"] == 1


def test_i2_fails_on_a_footnote_bleed_span():
    r = i2(residue=[(7, FOOTNOTE_BLEED)])
    assert r["pass"] is False
    assert r["residue_spans"] == 1 and r["residue_by_reason"] == {"footnote_bleed": 1}
    assert r["residue_first_attribution_ids"] == [7]


def test_i2_fails_on_a_trailing_page_number_span():
    r = i2(residue=[(9, TRAILING_PAGE)])
    assert r["pass"] is False
    assert r["residue_spans"] == 1 and r["residue_by_reason"] == {"trailing_page_number": 1}
    assert r["residue_first_attribution_ids"] == [9]


def test_i2_passes_a_clean_span_and_reports_no_residue():
    r = i2(residue=[(3, CLEAN_SPAN)])
    assert r["pass"] is True
    assert r["residue_spans"] == 0 and r["residue_by_reason"] == {} and r["residue_first_attribution_ids"] == []


def test_i2_reports_the_first_five_offending_ids_in_id_order():
    bad = [(i, FOOTNOTE_BLEED if i % 2 else TRAILING_PAGE) for i in range(1, 9)]
    r = i2(residue=bad)
    assert r["residue_spans"] == 8 and r["residue_first_attribution_ids"] == [1, 2, 3, 4, 5]
    assert r["residue_by_reason"] == {"footnote_bleed": 4, "trailing_page_number": 4}


def test_i5_fails_memberless_pattern():
    assert i5(healthy_i5(HEALTHY_MEMBERS, disputed=(1,)))["pass"] is True
    rows = [denom_row(1, HEALTHY_MEMBERS[(1, 1)], disputed=(1,))]
    assert i5(i5_conn(rows, HEALTHY_MEMBERS, disputed=(1,), memberless=1))["pass"] is False


def test_i5_corpus_only_pattern_needs_an_all_zero_non_rate_eligible_row():
    # Pattern 2 has no real contracts (clause-corpus exemplars only): its row must be all zero and never rate-eligible.
    zero_row = (2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, False, False)
    healthy = [denom_row(1, HEALTHY_MEMBERS[(1, 1)], disputed=(1,)), zero_row]
    assert i5(i5_conn(healthy, HEALTHY_MEMBERS, disputed=(1,)))["pass"] is True
    for bad in (
        (2, 1, 0, 0, 0, 0, 0, 3, 0, 0, 0.0, False, False),  # unknown bucket filled with no members behind it
        (2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, False, True),  # rate-eligible with no contracts
        (2, 1, 1, 0, 1, 1, 0, 0, 0, 0, 1.0, False, True),  # disputed contract that does not exist
    ):
        assert i5(i5_conn([healthy[0], bad], HEALTHY_MEMBERS, disputed=(1,)))["pass"] is False


def test_i8_fails_partial_scope_coverage_and_untagged_centroids():
    partial = i8(scope=10, scope_embedded=9)
    assert partial["pass"] is False and (partial["scope_b_plus_clauses"], partial["scope_b_plus_embedded"]) == (10, 9)
    assert i8(untagged=1)["pass"] is False


def test_i9_fails_loaded_count_not_in_graph():
    audit = healthy_audit()
    contracts = [(k, 10) for k, raw, *_ in audit if raw and k != "cuad"]
    r = i9(audit, contracts=contracts)
    assert r["pass"] is False and r["loaded_count_not_in_graph"] == ["cuad"]


def test_i9_ties_clause_corpora_out_at_clause_level():
    audit = healthy_audit()
    contracts = [(k, 10) for k, raw, *_ in audit if raw and k not in ("alea", "acord")] + [("alea", 3), ("acord", 1)]
    assert i9(audit, contracts=contracts, corpus_clauses=[("alea", 55), ("acord", 10)])["pass"] is True
    r = i9(audit, contracts=contracts, corpus_clauses=[("alea", 9), ("acord", 10)])  # fewer clause rows than loaded records
    assert r["pass"] is False and r["loaded_count_not_in_graph"] == ["alea"]


def test_i9_fails_zero_raw_source_unless_allowed():
    audit = healthy_audit()
    emptied = [(k, 0, 0, 0, {}) if k == "cuad" else row for row in audit for k in [row[0]]]
    r = i9(emptied)
    assert r["pass"] is False and r["empty_sources_not_allowed"] == ["cuad"]
    assert "cap_caselaw" in load_all.EMPTY_ALLOWED


def test_i7_fails_when_a_tune_file_is_expected_but_no_texts_were_checked(tmp_path):
    expected = gi.audit_tune_leakage([], benchmark_root=tmp_path, expected=True)
    assert expected["pass"] is False and expected["reason"] == "vacuous"
    assert gi.audit_tune_leakage([], benchmark_root=tmp_path)["pass"] is True


def test_i7_still_detects_exact_benchmark_overlap(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / "tune-a.jsonl").write_text(json.dumps({"id": "x", "text": "Shared clause text here."}) + "\n", encoding="utf-8")
    r = gi.audit_tune_leakage(["shared  clause text here."], benchmark_root=tmp_path, expected=True)
    assert r["pass"] is False and r["exact_overlap_count"] == 1
