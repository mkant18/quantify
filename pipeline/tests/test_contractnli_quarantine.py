"""Offline checks that ContractNLI and PrivacyQA (non-commercial) rows never reach the commercial corpus."""
from __future__ import annotations

import json

from pipeline import config
from pipeline.ingest.sources.legalbench_rag import _row_allowed, allowed_subcorpora
from pipeline.verify import package_tune_only

PASSAGE_ID = "lbrag-doc-0123456789abcdef"


def _row(query: str, *, notes: str = "", passages: list[dict] | None = None, **extra: str) -> dict:
    return {
        "query": query,
        "notes": notes,
        "relevant_passages": passages or [{"text": "Clause text.", "doc_id": PASSAGE_ID}],
        **extra,
    }


def test_contractnli_row_named_in_subcorpus_field_is_rejected():
    assert _row_allowed({"subcorpus": "contractnli", "query": "q"}, allowed_subcorpora()) == (False, "contractnli")


def test_privacy_qa_row_named_in_file_path_is_rejected():
    row = _row("q", passages=[{"text": "x", "file_path": "privacy_qa/policy.txt"}])
    assert _row_allowed(row, allowed_subcorpora())[0] is False


def test_row_referencing_contractnli_only_through_relevant_passages_is_rejected():
    row = _row("q", passages=[{"text": "NDA clause.", "file_path": "contractnli/AGProjects-NDA.txt", "doc_id": PASSAGE_ID}])
    assert _row_allowed(row, allowed_subcorpora()) == (False, "contractnli")


def test_row_referencing_contractnli_only_through_notes_is_rejected():
    row = _row("q", notes="Imported from LegalBench-RAG retrieval slice. sources=contractnli/QuickBooks-NDA-template.txt@5146-5379")
    assert _row_allowed(row, allowed_subcorpora()) == (False, "contractnli")


def test_mixed_row_with_one_noncommercial_source_is_rejected():
    notes = "sources=cuad/ACME-EX-10.txt@1-20; contractnli/Beta-NDA.txt@5-30"
    assert _row_allowed(_row("q", notes=notes), allowed_subcorpora())[0] is False


def test_cuad_row_is_allowed_by_notes_and_passage_reference():
    notes = "Imported from LegalBench-RAG retrieval slice. sources=cuad/FIBROGENINC_10_01_2014-EX-10.11.txt@63625-63821"
    assert _row_allowed(_row("q", notes=notes), allowed_subcorpora()) == (True, "cuad")
    row = _row("q", passages=[{"text": "x", "file_path": "cuad/ACME-EX-10.txt"}])
    assert _row_allowed(row, allowed_subcorpora()) == (True, "cuad")


def test_row_with_no_known_subcorpus_is_rejected():
    assert _row_allowed(_row("q"), allowed_subcorpora()) == (False, "unknown")


def test_noncommercial_subcorpora_only_when_explicitly_requested():
    row = {"subcorpus": "contractnli", "query": "q"}
    assert _row_allowed(row, allowed_subcorpora(allow_noncommercial=True)) == (True, "contractnli")
    assert _row_allowed(row, allowed_subcorpora()) == (False, "contractnli")


def _write_clean(tmp_path, monkeypatch, rows: list[dict]) -> None:
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    clean = tmp_path / "legalbench_rag" / "legalbench_rag_clean.jsonl"
    clean.parent.mkdir()
    clean.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_collect_legalbench_rag_drops_noncommercial_rows(tmp_path, monkeypatch):
    _write_clean(tmp_path, monkeypatch, [
        {"subcorpus": "cuad", "licence": "CC-BY-4.0", "query": "Keep: exclusivity clause?"},
        {"subcorpus": "contractnli", "licence": "CC-BY-NC-SA-4.0", "query": "Drop: NDA notice duty?"},
        {"subcorpus": "privacy_qa", "licence": "CC-BY-4.0", "query": "Drop: privacy policy question?"},
        {"subcorpus": "cuad", "licence": "CC-BY-NC-4.0", "query": "Drop: NC licence tag?"},
    ])

    collected, dropped = package_tune_only._collect_legalbench_rag()

    assert [item["text"] for item in collected] == ["Keep: exclusivity clause?"]
    assert collected[0]["licence"] == "CC-BY-4.0"
    assert dropped == 3


def test_collect_legalbench_rag_requires_allowlisted_subcorpus(tmp_path, monkeypatch):
    _write_clean(tmp_path, monkeypatch, [
        {"subcorpus": "maud", "licence": "CC-BY-4.0", "query": "Keep: MAUD query?"},
        {"licence": "CC-BY-4.0", "query": "Drop: no subcorpus label?"},
        {"subcorpus": None, "licence": "CC-BY-4.0", "query": "Drop: null subcorpus?"},
        {"subcorpus": "mleb", "licence": "CC-BY-4.0", "query": "Drop: not on the allowlist?"},
    ])

    collected, dropped = package_tune_only._collect_legalbench_rag()

    assert [item["text"] for item in collected] == ["Keep: MAUD query?"]
    assert dropped == 3


def test_is_commercial_rejects_missing_subcorpus():
    assert package_tune_only._is_commercial({"licence": "CC-BY-4.0", "query": "q"}) is False
    assert package_tune_only._is_commercial({"subcorpus": "cuad", "licence": "CC-BY-4.0"}) is True


def test_collect_legalbench_rag_empty_when_clean_file_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    assert package_tune_only._collect_legalbench_rag() == ([], 0)
