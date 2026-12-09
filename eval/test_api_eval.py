"""Protocol, provenance, and request-correlation checks; these never call the API or load final examples."""

from unittest.mock import patch
from pathlib import Path
import tempfile

import pytest

from eval import api_eval


@pytest.fixture
def m_tmp_path():
    with tempfile.TemporaryDirectory(dir=api_eval.EVAL_ROOT / "eval") as path:
        yield Path(path)


def test_modes_are_fixed_valid_and_unique():
    assert api_eval.parse_modes("embedding,type_only,keyword") == api_eval.DEFAULT_MODES
    for invalid in ("", "embedding,,keyword", "embedding,embedding", "embedding,other"):
        with pytest.raises(ValueError):
            api_eval.parse_modes(invalid)


def test_baseline_requires_immutable_head_and_clean_application_tree(m_tmp_path):
    with patch.object(api_eval.subprocess, "check_output", side_effect=[api_eval.BASELINE_COMMIT + "\n", ""]):
        assert api_eval.validate_source_tag(m_tmp_path, "baseline") == api_eval.BASELINE_COMMIT
    with patch.object(api_eval.subprocess, "check_output", return_value="different\n"):
        with pytest.raises(RuntimeError, match="Baseline source must be"):
            api_eval.validate_source_tag(m_tmp_path, "baseline")
    with patch.object(api_eval.subprocess, "check_output", side_effect=[api_eval.BASELINE_COMMIT + "\n", " M api/main.py"]):
        with pytest.raises(RuntimeError, match="must be clean"):
            api_eval.validate_source_tag(m_tmp_path, "baseline")


def test_final_protocol_binds_split_modes_ids_and_endpoints():
    provenance = {
        "source_root": "M:/project", "head": "sha", "source_sha256": "src", "configuration": {},
        "index": {}, "models": {}, "runner_sha256": "runner", "evaluator_sha256": "eval",
        "application_modules": {},
    }
    examples = [
        {"id": "ex_1", "task": "precedent_retrieval"},
        {"id": "ex_2", "task": "contract_evidence_distinction"},
    ]
    lock = api_eval.final_protocol(provenance, examples, api_eval.DEFAULT_MODES, "candidate")
    assert lock["split"] == "test"
    assert lock["modes"] == list(api_eval.DEFAULT_MODES)
    assert lock["example_count"] == 2
    api_eval.verify_final_protocol(lock, dict(lock))
    changed = dict(lock, request_plan_sha256="different")
    with pytest.raises(RuntimeError, match="request_plan_sha256"):
        api_eval.verify_final_protocol(lock, changed)
    with pytest.raises(ValueError, match="fixed mode order"):
        api_eval.final_protocol(provenance, examples, ("keyword",), "candidate")
    with pytest.raises(ValueError, match="unique"):
        api_eval.final_protocol(provenance, [examples[0], examples[0]], api_eval.DEFAULT_MODES, "candidate")


def test_final_marker_is_global_per_tag_not_output_path(m_tmp_path):
    assert api_eval.final_marker_path("candidate", m_tmp_path) == m_tmp_path / "eval/results/final-candidate.started"
    assert api_eval.final_marker_path("baseline", m_tmp_path) != api_eval.final_marker_path("candidate", m_tmp_path)


def test_evaluator_digest_covers_shared_code_inputs_and_research_pack(m_tmp_path):
    (m_tmp_path / "eval").mkdir()
    (m_tmp_path / "docs/research/litigation-2026-12-03/analogous").mkdir(parents=True)
    (m_tmp_path / "eval/api_eval.py").write_text("runner", encoding="utf-8")
    (m_tmp_path / "eval/manifest.json").write_text("manifest", encoding="utf-8")
    research = m_tmp_path / "docs/research/litigation-2026-12-03/analogous/review.json"
    research.write_text("review-a", encoding="utf-8")
    first = api_eval.evaluator_fingerprint(m_tmp_path)
    assert "eval/api_eval.py" in first["files"] and "eval/manifest.json" in first["files"]
    assert "docs/research/litigation-2026-12-03/analogous/review.json" in first["files"]
    research.write_text("review-b", encoding="utf-8")
    assert api_eval.evaluator_fingerprint(m_tmp_path)["sha256"] != first["sha256"]


def test_model_digest_covers_onnx_tokenizer_embedder_weights_and_ref(m_tmp_path):
    project = m_tmp_path / "project"
    data = m_tmp_path / "data"
    encoder = project / "api/models/legal-bert-cuad-int8"
    encoder.mkdir(parents=True)
    (encoder / "model.onnx").write_bytes(b"onnx")
    (encoder / "vocab.txt").write_text("tokens", encoding="utf-8")
    snapshot = data / "hf_cache/hub/models--Qwen--Qwen3-Embedding-0.6B/snapshots/revision-a"
    snapshot.mkdir(parents=True)
    (snapshot / "model.safetensors").write_bytes(b"weights")
    (snapshot / "tokenizer.json").write_text("{}", encoding="utf-8")
    ref = data / "hf_cache/hub/models--Qwen--Qwen3-Embedding-0.6B/refs/main"
    ref.parent.mkdir(parents=True)
    ref.write_text("revision-a", encoding="utf-8")

    result = api_eval.model_fingerprints(project, data)
    assert result["encoder_backend"] == "onnx"
    assert "encoder/api/models/legal-bert-cuad-int8/model.onnx" in result["files"]
    assert "encoder/api/models/legal-bert-cuad-int8/vocab.txt" in result["files"]
    assert "embedder/hf_cache/hub/models--Qwen--Qwen3-Embedding-0.6B/snapshots/revision-a/model.safetensors" in result["files"]
    assert "embedder_refs/hf_cache/hub/models--Qwen--Qwen3-Embedding-0.6B/refs/main" in result["files"]


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return list(self.rows)


class _Connection:
    def __init__(self, traces=(), spends=()):
        self.traces = list(traces)
        self.spends = list(spends)

    def execute(self, query, params=None):
        if query == "SELECT run_id FROM run_trace":
            return _Cursor([(run_id,) for run_id, _ in self.traces])
        if query == "SELECT run_id, trace FROM run_trace":
            return _Cursor(self.traces)
        if "FROM spend_event WHERE run_id = %s" in query:
            return _Cursor([row[1:] if len(row) == 8 else row for row in self.spends
                            if self.spends and row[0] == params[0]])
        raise AssertionError(f"Unexpected query: {query}")


class _Response:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class _Client:
    def __init__(self, response, conn=None, add_trace=None, add_spend=None):
        self.response, self.conn, self.add_trace, self.add_spend = response, conn, add_trace, add_spend

    def post(self, endpoint, json):
        if self.add_trace is not None:
            self.conn.traces.append(self.add_trace)
        if self.add_spend is not None:
            self.conn.spends.append(self.add_spend)
        return self.response

    def get(self, endpoint):
        return self.response


def _example(task="precedent_retrieval"):
    return {"task": task, "input": {"text": "reviewed fixture", "contract_id": 7}}


def test_api_request_correlates_response_and_temp_trace_and_preserves_completeness():
    run_id = "run-1"
    trace = {"run_id": run_id, "clauses": [{"steps": [{"step": "precedent_retrieval", "ms": 4}]}]}
    spend = {"run_id": run_id, "calls": 0, "cost_usd": 0, "cost_complete": True, "pending_stages": []}
    conn = _Connection()
    result = api_eval.api_request(
        _Client(_Response({"trace": trace, "spend": spend}), conn, (run_id, trace)), conn,
        _example(), "/score",
    )
    assert result["trace_status"] == "captured" and result["trace_correlation"] == "matched_run_id"
    assert result["trace_row_written"] is True and result["retrieval_ms"] == 4
    assert result["spend"] == spend and result["spend_completeness_status"] == "complete"
    assert result["spend_ledger_status"] == "no_paid_calls"


def test_api_request_does_not_reuse_stale_trace_and_marks_missing_spend():
    old_trace = {"run_id": "old", "clauses": []}
    conn = _Connection([("old", old_trace)])
    response = _Response({"detail": "failed"})
    response.status_code = 500
    result = api_eval.api_request(_Client(response), conn, _example(), "/score")
    assert result["trace"] is None and result["trace_status"] == "missing"
    assert result["trace_correlation"] == "missing"
    assert result["spend"] is None and result["spend_status"] == "missing"
    assert result["spend_completeness_status"] == "missing"


def test_api_request_uses_correlated_temp_ledger_after_error():
    run_id = "run-2"
    trace = {"run_id": run_id, "clauses": []}
    ledger = (run_id, "typesafe", "jev", 1, 2, 3, 0.25, "reported")
    conn = _Connection()
    response = _Response({"run_id": run_id, "detail": "model unavailable"})
    response.status_code = 503
    result = api_eval.api_request(_Client(response, conn, (run_id, trace), ledger), conn, _example(), "/score")
    assert result["trace_run_id"] == run_id and result["trace_status"] == "captured"
    assert result["spend_run_id"] == run_id and result["spend_status"] == "ledger_fallback"
    assert result["spend_ledger_status"] == "captured"
    assert result["spend_rows"][0]["cost_usd"] == 0.25
    assert result["spend_completeness_status"] == "missing"


def test_unmetered_lookup_marks_trace_and_spend_not_applicable():
    result = api_eval.api_request(
        _Client(_Response({"status": "unknown"})), _Connection(),
        _example("contract_evidence_distinction"), "/lookup",
    )
    assert result["trace_status"] == "not_applicable" and result["trace"] is None
    assert result["spend_status"] == "not_applicable"
    assert result["spend_ledger_status"] == "not_applicable"
    assert result["retrieval_ms"] is None


def test_analyze_normalization_rejects_empty_or_malformed_clause_results():
    empty = api_eval.normalize_analyze({"clauses": []}, {"clauses": []})
    assert empty["matched"] is None and empty["precedents"] is None
    assert empty["response_shape_errors"] == ["missing_or_empty_clauses"]
    missing_flag = api_eval.normalize_analyze({"clauses": [{"position": 0}]}, {"clauses": []})
    assert missing_flag["matched"] is None and "clause_0_missing_flag_object" in missing_flag["response_shape_errors"]


def test_analyze_normalization_preserves_cross_clause_precedents_and_abstain_reason():
    precedent = {"case_key": "case-1", "clause_id": 2}
    body = {"clauses": [
        {"position": 0, "matched": False, "flag": {"matched": False, "precedents": [precedent]}},
        {"position": 1, "matched": False, "flag": {"matched": False, "precedents": [precedent]}},
    ]}
    trace = {"clauses": [
        {"position": 0, "outcome": {"abstain_reason": "no_family_of_type"}},
        {"position": 1, "outcome": {"abstain_reason": "no_family_above_cut"}},
    ]}
    output = api_eval.normalize_analyze(body, trace)
    assert output["matched"] is False
    assert output["allow_repeated_cases"] is True
    assert output["precedents"] == [precedent, precedent]
    assert output["abstain_reason"] is None  # multiple clause outcomes cannot be collapsed into one


def test_analyze_normalization_flags_duplicate_case_within_one_clause():
    precedent = {"case_key": "case-1"}
    body = {"clauses": [{"position": 0, "matched": False,
                           "flag": {"matched": False, "precedents": [precedent, precedent]}}]}
    output = api_eval.normalize_analyze(body, {"clauses": []})
    assert output["precedents"] is None
    assert output["precedent_shape_errors"] == ["clause_0_duplicate_case"]


def test_analyze_normalization_extracts_single_clause_abstain_reason():
    body = {"clauses": [{"position": 0, "matched": False, "flag": {"matched": False, "precedents": []}}]}
    trace = {"clauses": [{"position": 0, "outcome": {"abstain_reason": "below_floor_any_type"}}]}
    assert api_eval.normalize_analyze(body, trace)["abstain_reason"] == "below_floor_any_type"
