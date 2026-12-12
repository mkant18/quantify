"""Degenerate graphs that once passed every invariant: each must now fail, and a healthy graph must still pass."""
from __future__ import annotations

import json

import pytest

from pipeline.ingest import load_all
from pipeline.tests.test_graph_invariants import FakeConn, count
from pipeline.verify import graph_invariants as gi

HEALTHY_KINDS = [("cuad",), ("asbca",), ("opinion_excerpt_extractor",)]


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    path = tmp_path / "MANIFEST.md"
    path.write_text("cuad asbca opinion_excerpt_extractor uk_tna swiss_entscheidsuche icat contractnli", encoding="utf-8")
    monkeypatch.setattr(gi, "MANIFEST_PATH", path)
    monkeypatch.setattr(
        gi, "validate_manifest_contract", lambda _: {"ok": True, "missing_spec": [], "banned_comments": []}
    )


def i2(*, total=5, missing_text=0, missing_clause=0, null_spans=0, mismatches=0, leading=0, narrative=0):
    answers = [total, missing_text, missing_clause, null_spans, mismatches, leading, narrative]
    return gi.check_i2_provenance(FakeConn(*[count(n) for n in answers]))


def i5(rows, members, *, memberless=0):
    rows = [r + (0,) if len(r) == 10 else r for r in rows]  # n_history_partial defaults to 0
    return gi.check_i5_denominators(
        FakeConn(rows, members, count(memberless), count(0), count(0), count(1), count(10))
    )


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


GOOD_ROW = (1, 1, 2, 3, 5, 5, 4, 3, True, 1)


def test_healthy_graph_passes_every_hardened_invariant(manifest, tmp_path):
    assert gi.check_i1_manifest(FakeConn(HEALTHY_KINDS))["pass"] is True
    assert i2()["pass"] is True
    assert i5([GOOD_ROW], [(1, 1, 13)])["pass"] is True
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


def test_i5_fails_memberless_pattern():
    assert i5([GOOD_ROW], [(1, 1, 13)], memberless=1)["pass"] is False


def test_i5_corpus_only_pattern_needs_an_all_zero_non_rate_eligible_row():
    # Pattern 2 has members, but only clause-corpus exemplars (no real contracts): its denominator must be empty.
    zero_row = (2, 1, 0, 0, 0, 0, 0, 0, False, 0)
    assert i5([GOOD_ROW, zero_row], [(1, 1, 13)])["pass"] is True
    for bad in ((2, 1, 0, 0, 0, 0, 0, 3, False, 0), (2, 1, 0, 0, 0, 0, 0, 0, True, 0), (2, 1, 1, 0, 1, 1, 0, 0, True, 0)):
        r = i5([GOOD_ROW, bad], [(1, 1, 13)])
        assert r["pass"] is False and r["origin_split_violations"] == 1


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
