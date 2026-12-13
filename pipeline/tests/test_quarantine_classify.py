"""Fail-closed sub-corpus classification: quarantined markers (ContractNLI, PrivacyQA) always win over CUAD/MAUD."""
from __future__ import annotations

import pytest

from pipeline import config
from pipeline.ingest.sources.legalbench_rag import (
    CLEAN_SUBCORPORA,
    QUARANTINED_SUBCORPORA,
    _row_allowed,
    allowed_subcorpora,
    classify_subcorpus,
)
from pipeline.verify.package_tune_only import _is_commercial

QUARANTINED = {"contractnli", "privacy_qa"}


def test_quarantined_path_containing_cuad_is_quarantined():
    assert classify_subcorpus("contractnli/cuad_nda_12.txt") == "contractnli"


def test_quarantined_path_containing_maud_is_quarantined():
    assert classify_subcorpus("contractnli/Maud_Smith_NDA.txt") == "contractnli"


def test_privacy_qa_path_containing_cuad_is_quarantined():
    assert classify_subcorpus("privacy_qa/cuad.txt") == "privacy_qa"


def test_quarantine_markers_match_separator_variants_and_path_segments():
    assert classify_subcorpus("contract_nli/x.txt") == "contractnli"
    assert classify_subcorpus("contract-nli/x.txt") == "contractnli"
    assert classify_subcorpus("corpus/en/ContractNLI/x.txt") == "contractnli"
    assert classify_subcorpus("privacy-qa/x.txt") == "privacy_qa"
    assert classify_subcorpus("corpus/privacy/policy.txt") == "privacy_qa"


def test_legitimate_clean_paths_are_still_classified():
    assert classify_subcorpus("cuad/Some_Agreement.txt") == "cuad"
    assert classify_subcorpus("maud/deal.txt") == "maud"
    assert classify_subcorpus("corpus/en/cuad/ACME-EX-10.txt") == "cuad"
    assert classify_subcorpus("benchmarks/maud.json") == "maud"


def test_unrelated_path_is_unknown():
    assert classify_subcorpus("misc/notes.txt") == "unknown"


def test_quarantined_path_row_is_rejected_by_default():
    for ref in ("contractnli/cuad_nda_12.txt", "contractnli/Maud_Smith_NDA.txt", "privacy_qa/cuad.txt"):
        row = {"query": "q", "relevant_passages": [{"text": "x", "file_path": ref}]}
        assert _row_allowed(row, allowed_subcorpora())[0] is False, ref


def test_nested_contexts_dict_bypass_is_rejected():
    row = {"query": "q", "contexts": [{"corpus": "cuad", "file_path": "contractnli/x.txt"}]}
    assert _row_allowed(row, allowed_subcorpora())[0] is False


def test_clean_label_with_quarantined_ref_nested_deeper_is_rejected():
    # Original code allowed this: the top-level subcorpus label was clean and the nested ref was never inspected.
    row = {"query": "q", "subcorpus": "cuad", "contexts": [{"meta": {"file_path": "contractnli/x.txt"}}]}
    assert _row_allowed(row, allowed_subcorpora())[0] is False


def test_deeply_nested_ground_truth_bypass_is_rejected():
    row = {
        "query": "q",
        "ground_truth": {"outer": [{"inner": {"subcorpus": "cuad", "doc_id": "privacy_qa/policy.txt"}}]},
    }
    assert _row_allowed(row, allowed_subcorpora())[0] is False


def test_nested_clean_refs_are_still_allowed():
    row = {"query": "q", "contexts": [{"corpus": "cuad", "file_path": "cuad/Some_Agreement.txt"}]}
    assert _row_allowed(row, allowed_subcorpora()) == (True, "cuad")


def test_row_with_no_reference_is_rejected():
    assert _row_allowed({"query": "q"}, allowed_subcorpora()) == (False, "unknown")
    assert _row_allowed({"query": "q", "relevant_passages": [{"text": "x"}]}, allowed_subcorpora())[0] is False


def test_mixed_row_is_rejected():
    row = {
        "query": "q",
        "relevant_passages": [
            {"file_path": "cuad/Some_Agreement.txt"},
            {"file_path": "contractnli/Beta-NDA.txt"},
        ],
    }
    assert _row_allowed(row, allowed_subcorpora())[0] is False


def test_allow_noncommercial_still_allows_the_quarantined_set():
    assert allowed_subcorpora(allow_noncommercial=True) == CLEAN_SUBCORPORA | QUARANTINED_SUBCORPORA
    assert _row_allowed({"subcorpus": "contractnli", "query": "q"}, allowed_subcorpora(allow_noncommercial=True)) == (
        True,
        "contractnli",
    )
    row = {"query": "q", "relevant_passages": [{"file_path": "privacy_qa/policy.txt"}]}
    assert _row_allowed(row, allowed_subcorpora(allow_noncommercial=True))[0] is True
    assert _row_allowed(row, allowed_subcorpora())[0] is False


def test_package_commercial_gate_rejects_quarantined_refs_under_clean_label():
    assert _is_commercial({"subcorpus": "cuad", "licence": "CC-BY-4.0", "query": "q"}) is True
    assert _is_commercial({
        "subcorpus": "cuad",
        "licence": "CC-BY-4.0",
        "query": "q",
        "contexts": [{"corpus": "cuad", "file_path": "contractnli/x.txt"}],
    }) is False
    assert _is_commercial({"subcorpus": "cuad", "licence": "CC-BY-4.0", "query": "q", "notes": "sources=privacy_qa/a.txt"}) is False


def _quarantine_dir():
    return config.DATA_DIR / "quarantine" / "contractnli"


@pytest.mark.local_data  # needs gitignored data/quarantine; CI runners never have it
def test_every_file_in_quarantine_contractnli_is_classified_quarantined():
    qdir = _quarantine_dir()
    assert qdir.is_dir(), f"quarantine directory missing: {qdir} (the test requires it; it is not skipped)"
    files = [p for p in qdir.rglob("*") if p.is_file()]
    assert files, f"no files found under {qdir}; the quarantine check would be vacuous"
    root = config.DATA_DIR
    unclassified = [
        p.relative_to(root).as_posix()
        for p in files
        if classify_subcorpus(p.relative_to(root).as_posix()) not in QUARANTINED
    ]
    assert not unclassified, f"{len(unclassified)} quarantined file(s) not classified as quarantined: {unclassified[:20]}"


@pytest.mark.local_data  # needs gitignored data/raw/legalbench_rag; CI runners never have it
def test_no_raw_legalbench_corpus_file_is_classified_quarantined():
    corpus = config.RAW_DIR / "legalbench_rag" / "corpus"
    assert corpus.is_dir(), f"raw LegalBench-RAG corpus directory missing: {corpus} (the test requires it; it is not skipped)"
    files = [p for p in corpus.rglob("*") if p.is_file()]
    assert files, f"no files found under {corpus}; the quarantine check would be vacuous"
    flagged = [
        p.relative_to(config.RAW_DIR).as_posix()
        for p in files
        if classify_subcorpus(p.relative_to(config.RAW_DIR).as_posix()) in QUARANTINED
    ]
    assert not flagged, f"{len(flagged)} raw corpus file(s) classified quarantined: {flagged[:20]}"
