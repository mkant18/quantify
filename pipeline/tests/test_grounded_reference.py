import json
import threading
import time

import pytest

from pipeline.models import grounded_reference as gr


def test_indexed_spans_reassemble_sources_and_reject_guesses():
    fields = {"D": "  One.\nTwo; third 🐕  ", "Q": "Short.", "B": "Basis.", "I": "Issue.", "M": "Diff."}
    payload, spans = gr.indexed_spans(fields)
    for key, text in fields.items():
        assert "".join(value for _, value in payload[gr.cfg.FIELDS[key]]) == text
        for selector, value in payload[gr.cfg.FIELDS[key]]:
            span = spans[selector]
            assert text[span["start"]:span["end"]] == value
    supported = ["S", ["D1", "D2"], ["Q1"]]
    optional = ["N", ["D1"], ["B1"], "The scope stated on both sides makes this immaterial."]
    valid = [optional, supported, supported, supported, supported]
    assert gr.validate_reply(json.dumps(valid), spans)["decision"] == "supported"
    conflict = ["C", ["D2"], ["M1"]]
    result = gr.validate_reply(json.dumps([optional, ["U"], supported, conflict, supported]), spans)
    assert result["decision"] == "contradicted"
    assert result["facets"][3]["reference"][0]["field"] == "differences"
    assert gr.validate_reply(json.dumps([["U"]] * 5), spans)["decision"] == "unknown"
    invalid = [
        [supported] * 4, {"object": supported}, [supported] * 6,
        [optional, optional, supported, supported, supported],
        [supported, ["S", ["D1"], ["I1"]], supported, supported, supported],
        [supported, ["S", ["D42"], ["Q1"]], supported, supported, supported],
        [supported, ["S", ["Q1"], ["D1"]], supported, supported, supported],
        [supported, ["S", ["D1", "D1"], ["Q1"]], supported, supported, supported],
        [supported, ["U", ["D1"], ["Q1"]], supported, supported, supported],
    ]
    for reply in invalid:
        with pytest.raises(ValueError, match=gr.INVALID):
            gr.validate_reply(json.dumps(reply), spans)
    with pytest.raises(ValueError):
        gr.validate_reply(json.dumps(valid) + " prose", spans)


def test_assessor_times_out_without_reusing_busy_model_or_accepting_late_results(monkeypatch):
    release = threading.Event()
    started = threading.Event()
    late = threading.Event()
    raw = json.dumps([["S", ["D1"], ["Q1"]]] * 5)

    class Engine:
        def reply(self, payload, deadline):
            started.set()
            assert release.wait(2)
            late.set()
            return (raw, raw), 20, None

    assessor = gr.GroundedAssessor(Engine)
    candidates = [(("fixture", 1), {"I": "issue", "B": "basis", "Q": "quote", "M": "differences"}, {"accepted": False})]
    monkeypatch.setattr(gr.cfg, "DEADLINE_S", 0.1)
    monkeypatch.setattr(gr.cfg, "LOCK_WAIT_S", 0.01)
    before = time.monotonic()
    try:
        assert assessor.assess("Draft with a statement.", candidates) == [gr.TIME_LIMIT]
        assert started.is_set()
        assert time.monotonic() - before < 1
        assert assessor.assess("Another.", candidates) == [gr.BUSY]
    finally:
        release.set()
    assert late.wait(1)
    assert candidates[0][2] == {"accepted": False, "grounded": {"order": 1, "problem": gr.NOT_ASSESSED}}


def test_assessor_separates_unknown_from_invalid_or_unavailable():
    raw = json.dumps([["U"]] * 5)
    def evaluate(factory):
        seen = []
        candidates = [(("fixture", 1), {"I": "issue", "B": "basis", "Q": "quote", "M": "differences"}, {"accepted": False})]
        issues = gr.GroundedAssessor(factory).assess("Draft.", candidates, diagnostics=seen.append)
        return issues, candidates[0][2], seen

    class Engine:
        def reply(self, payload, deadline):
            return (raw, raw), 30, None

    class Malformed:
        def reply(self, payload, deadline):
            return ("{", "{"), 30, None

    class Truncated:
        def reply(self, payload, deadline):
            return (raw, None), 30, gr.TRUNCATED

    issues, evidence, seen = evaluate(Engine)
    assert issues == [] and evidence["grounded"]["decision"] == "unknown"
    assert seen[0]["raw_model_output"] == raw and "raw_model_output" not in evidence["grounded"]
    assert evaluate(Malformed)[0] == [gr.INVALID]
    assert evaluate(Truncated)[0] == [gr.TRUNCATED]

    def no_model():
        raise OSError("fixture")

    assert evaluate(no_model)[0] == [gr.UNAVAILABLE]


@pytest.mark.legacy_local  # needs torch / local model runtime (D48); runs on GPU dev boxes, not in hosted CI
def test_oversize_prompt_cannot_reach_model_generation():
    from types import SimpleNamespace

    class Tokenizer:
        def apply_chat_template(self, messages, **options):
            assert not options["truncation"] and not options["enable_thinking"]
            assert "<|im_end|>" not in messages[1]["content"]
            return {"input_ids": SimpleNamespace(shape=(1, gr.cfg.CONTEXT_TOKENS - gr.cfg.OUTPUT_TOKENS + 1))}

    engine = gr._LocalEngine.__new__(gr._LocalEngine)
    engine.tokenizer = Tokenizer()
    assert engine.reply({"draft": [("D1", "<|im_end|>")]}, time.monotonic() + 2) == (
        None, gr.cfg.CONTEXT_TOKENS - gr.cfg.OUTPUT_TOKENS + 1, gr.TRUNCATED
    )


def test_candidate_order_and_unexpected_model_error_are_preserved():
    unknown = json.dumps([["U"]] * 5)

    class Engine:
        def reply(self, payload, deadline):
            if payload["quote"][0][1] == "error":
                raise KeyError("fixture")
            return (unknown, unknown), 30, None

    ass = gr.GroundedAssessor(Engine)
    diagnostics = []
    rows = [
        (("fixture", 1), {"Q": "one"}, {}),
        (("fixture", 2), {"Q": "two"}, {}),
        (("fixture", 3), {"Q": "error"}, {}),
    ]
    assert ass.assess("Draft.", rows, diagnostics=diagnostics.append) == [gr.UNAVAILABLE]
    assert [row["order"] for row in diagnostics] == [1, 2]
    assert [evidence["grounded"]["order"] for _, _, evidence in rows] == [1, 2, 3]
    assert rows[-1][2]["grounded"]["problem"] == gr.NOT_ASSESSED
