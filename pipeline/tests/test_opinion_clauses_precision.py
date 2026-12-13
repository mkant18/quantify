"""Precision regressions for pipeline.extract.opinion_clauses (straight-quote mispairing).

Root cause being guarded: a naive `"([^"]{50,1800})"` regex pairs the CLOSING quote of one quotation with the
OPENING quote of the next, so the narrative between two quotations was extracted as a "disputed clause"
(832 of 2,365 court_finding attributions). Fixtures are local only (repo fixtures + verified-sources).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.extract.opinion_clauses import extract_verbatim_clauses

ROOT = Path(__file__).resolve().parents[2]
FLOTEK = ROOT / "docs/research/litigation-2026-12-03/verified-sources/flotek-official-opinion.txt"
ASBCA = ROOT / "pipeline/tests/fixtures/asbca/asbca_over_3pages.jsonl"

CLAUSE_A = "Contractor shall indemnify and hold harmless the Government against all claims arising out of performance"
CLAUSE_B = "In no event shall either party be liable for consequential damages exceeding the aggregate contract price"
NARRATIVE = (
    "The Board then considered whether appellant had given timely written notice of the changed conditions and "
    "whether the contracting officer had actually responded to that notice before the work proceeded further"
)


def _quotes(text: str) -> list[str]:
    return [c.quote for c in extract_verbatim_clauses(text)]


def test_extracts_properly_paired_straight_quote():
    text = f'The agreement provides: "{CLAUSE_A}." The court agreed.'
    assert _quotes(text) == [CLAUSE_A + "."]


def test_narrative_between_two_quotations_is_not_extracted():
    # Old regex captured NARRATIVE (closing quote of A .. opening quote of B).
    text = f'The contract provides "{CLAUSE_A}" and then {NARRATIVE}; the contract also states "{CLAUSE_B}" in section 9.'
    quotes = _quotes(text)
    assert CLAUSE_A in quotes and CLAUSE_B in quotes
    assert not any("contracting officer" in q for q in quotes)
    assert all('"' not in q for q in quotes)


def test_odd_stray_quote_cannot_shift_pairing():
    # A stray inch-mark / unmatched opener must not flip parity for the quotes that follow.
    text = f'The 3" pipe clause was disputed. {NARRATIVE}. The agreement provides "{CLAUSE_B}" verbatim.'
    assert _quotes(text) == [CLAUSE_B]


def test_closer_without_opener_is_ignored():
    text = f'{NARRATIVE}." The contract states "{CLAUSE_A}" plainly.'
    assert _quotes(text) == [CLAUSE_A]


def test_smart_quotes_still_work():
    text = f"The agreement provides \u201c{CLAUSE_A}\u201d which governs."
    assert _quotes(text) == [CLAUSE_A]


def test_offsets_roundtrip_and_are_flanked_by_quote_marks():
    text = f'The contract states "{CLAUSE_A}" and "{CLAUSE_B}" appear.'
    for c in extract_verbatim_clauses(text):
        assert text[c.start : c.end] == c.quote
        assert text[c.start - 1] == '"' and text[c.end] == '"'


@pytest.mark.skipif(not FLOTEK.exists(), reason="local verified-source fixture missing")
def test_flotek_opinion_every_extraction_is_a_real_quotation():
    text = FLOTEK.read_text(errors="ignore")
    clauses = extract_verbatim_clauses(text, max_per_dispute=50)
    assert clauses
    for c in clauses:
        assert text[c.start : c.end] == c.quote
        assert text[c.start - 1] in "\"\u201c" and text[c.end] in "\"\u201d"


@pytest.mark.skipif(not ASBCA.exists(), reason="local ASBCA fixture missing")
def test_asbca_fixture_extractions_are_flanked_by_quote_marks():
    for line in ASBCA.read_text().splitlines():
        text = json.loads(line)["text"]
        for c in extract_verbatim_clauses(text, max_per_dispute=50):
            assert text[c.start - 1] in "\"\u201c" and text[c.end] in "\"\u201d"
