"""Structural tests for supplemental wording custody and paired scoring."""

import json
import hashlib
from pathlib import Path

from eval.api_eval import normalize_analyze
from eval.prepare_cohort import published_references
import pytest

from eval.wording_eval import (
    _challenge_file_hashes,
    _challenge_worker_preflight,
    _create_once_marker,
    _read_queries,
    _row_metrics,
    _verify_frozen_snapshot,
    _verify_module_provenance,
)


def _query(query_id, mechanism, polarity, split):
    positive = polarity == "positive"
    (case_key, clause_id), evidence = next(iter(published_references().items()))
    source_url = evidence["required_source_url"]
    return {
        "id": query_id,
        "anchor_id": f"anchor-{mechanism}",
        "mechanism": mechanism,
        "polarity": polarity,
        "group_id": f"group-{mechanism}",
        "split": "development" if split in ("dev", "extra_dev") else split,
        "clause_type": "Reviewed type",
        "text": f"Structural fixture only {query_id}",
        "expected_reference_clause_ids": {case_key: [clause_id]} if positive else {},
        "forbidden_case_keys": [] if positive else [case_key],
        "irrelevant_case_keys": [] if positive else [case_key],
        "source_url": source_url,
        "basis": "Structural fixture; never sent to an API.",
    }


def test_development_quarantine_counts_against_budget_but_is_not_scored(tmp_path):
    rows = []
    for mechanism in ("m1", "m2", "m3"):
        rows.append(_query(f"wd-{mechanism}-p", mechanism, "positive", "dev"))
        rows.extend(_query(f"wd-{mechanism}-n{i}", mechanism, "hard_negative", "dev")
                    for i in range(3))
    queries = tmp_path / "dev.json"
    overlay = tmp_path / "overlay.json"
    queries.write_text(json.dumps({"queries": rows}), encoding="utf-8")
    overlay.write_text(json.dumps({"schema_version": 1,
                                   "quarantined": {"wd-m2-n0": "label unresolved"}}), encoding="utf-8")

    _, _, evaluated, exclusions = _read_queries(queries, overlay, "dev")

    assert len(evaluated) == 11
    assert len(evaluated) + len(exclusions) == 12
    assert exclusions == [{"id": "wd-m2-n0", "group_id": "group-m2", "mechanism": "m2",
                           "polarity": "hard_negative", "label_status": "quarantined",
                           "charged_semantic_example": True, "reason": "label unresolved"}]


def test_analyze_normalization_preserves_precedents_from_every_clause():
    body = {"clauses": [
        {"position": 0, "matched": True,
         "flag": {"matched": True, "clause_type": "A", "precedents": [{"case_key": "case-a"}]}},
        {"position": 1, "matched": True,
         "flag": {"matched": True, "clause_type": "B", "precedents": [{"case_key": "case-b"}]}},
    ]}
    trace = {"clauses": [
        {"position": 0, "outcome": {"abstain_reason": None}},
        {"position": 1, "outcome": {"abstain_reason": None}},
    ]}

    normalized = normalize_analyze(body, trace)

    assert normalized["clause_types"] == ["A", "B"]
    assert [row["case_key"] for row in normalized["precedents"]] == ["case-a", "case-b"]


def test_metrics_keep_positive_hits_and_negative_safety_separate():
    positive = {"polarity": "positive", "expected": {"expected_case_keys": ["case-a"]},
                "score": {"missing_case_keys": [], "wrong_reference_case_keys": [],
                          "relevant_case_keys": ["case-a"], "passed": False}}
    safe_negative = {"polarity": "hard_negative", "expected": {"expected_case_keys": []},
                     "score": {"forbidden_case_keys": [], "irrelevant_case_keys": [], "passed": True}}
    unsafe_negative = {"polarity": "hard_negative", "expected": {"expected_case_keys": []},
                       "score": {"forbidden_case_keys": ["rejected-case"],
                                 "irrelevant_case_keys": ["rejected-case"], "passed": False}}

    metrics = _row_metrics([positive, safe_negative, unsafe_negative])

    assert metrics["positive_exact_reference_hits"] == 1
    assert metrics["hard_negative_safe"] == 1
    assert metrics["conservative_full_passes"] == 1


def test_challenge_hash_guard_rejects_wrong_bytes_without_parsing(tmp_path, monkeypatch):
    queries = tmp_path / "challenge.json"
    overlay = tmp_path / "overlay.json"
    queries.write_bytes(b"not-json")
    overlay.write_bytes(b"also-not-json")
    monkeypatch.setattr("eval.wording_eval.json.loads",
                        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("parsed")))

    with pytest.raises(RuntimeError, match="authorized reserved bytes"):
        _challenge_file_hashes(queries, overlay)


def test_challenge_worker_requires_lock_before_reading_query_files(tmp_path):
    with pytest.raises(RuntimeError, match="requires a frozen lock"):
        _challenge_worker_preflight(None, tmp_path / "missing.json", tmp_path / "missing-overlay.json",
                                    "candidate", ("embedding", "type_only", "keyword"),
                                    marker_path=tmp_path / "marker.json")


def test_challenge_worker_requires_parent_marker_even_with_lock(tmp_path, monkeypatch):
    queries = tmp_path / "challenge.json"
    overlay = tmp_path / "overlay.json"
    lock_path = tmp_path / "challenge.lock.json"
    lock = {
        "split": "challenge", "queries_path": str(queries.resolve()),
        "label_overlay_path": str(overlay.resolve()),
        "queries_sha256": "approved-query-hash", "label_overlay_sha256": "approved-overlay-hash",
        "modes": ["embedding", "type_only", "keyword"],
        "candidate": {"source_sha256": "frozen"},
    }
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    monkeypatch.setattr("eval.wording_eval._challenge_file_hashes",
                        lambda *_args: ("approved-query-hash", "approved-overlay-hash"))

    with pytest.raises(RuntimeError, match="no parent create-once marker"):
        _challenge_worker_preflight(lock_path, queries, overlay, "candidate",
                                    ("embedding", "type_only", "keyword"),
                                    marker_path=tmp_path / "missing-marker.json")


def test_challenge_marker_is_create_once(tmp_path):
    marker = tmp_path / "challenge.started"
    _create_once_marker(marker, {"lock_sha256": "locked"})

    with pytest.raises(FileExistsError):
        _create_once_marker(marker, {"lock_sha256": "locked"})


def test_frozen_snapshot_rejects_source_drift():
    expected = {"source_sha256": "locked", "evaluator_sha256": "locked"}

    with pytest.raises(RuntimeError, match="differs from its frozen snapshot"):
        _verify_frozen_snapshot(expected, {**expected, "source_sha256": "changed"}, "candidate")


def test_lazy_module_imports_must_match_frozen_source_file_hashes(tmp_path):
    root = tmp_path / "selected-source"
    (root / "api").mkdir(parents=True)
    first = root / "api" / "main.py"
    lazy = root / "api" / "lazy.py"
    first.write_text("# structural module fixture\n", encoding="utf-8")
    lazy.write_text("# structural lazy module fixture\n", encoding="utf-8")
    source_files = {
        "api/main.py": hashlib.sha256(first.read_bytes()).hexdigest(),
        "api/lazy.py": hashlib.sha256(lazy.read_bytes()).hexdigest(),
    }
    modules = {
        "api.main": {"path": str(first.resolve()), "sha256": source_files["api/main.py"]},
        "api.lazy": {"path": str(lazy.resolve()), "sha256": source_files["api/lazy.py"]},
    }

    _verify_module_provenance(modules, root, source_files, {})
    lazy.write_text("# changed after freeze\n", encoding="utf-8")
    modules["api.lazy"]["sha256"] = hashlib.sha256(lazy.read_bytes()).hexdigest()
    with pytest.raises(RuntimeError, match="Imported module differs from frozen file hash"):
        _verify_module_provenance(modules, root, source_files, {})
