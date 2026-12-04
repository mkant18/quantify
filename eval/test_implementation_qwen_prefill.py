import json
import re

import pytest

from eval import implementation_qwen_prefill as helper


class Tokenizer:
    pad_token_id = 0

    def encode(self, text, *, add_special_tokens):
        assert not add_special_tokens
        return re.findall(r"\w+|[^\s\w]", text)

    def apply_chat_template(self, messages, **options):
        assert options == {"enable_thinking": False, "tokenize": True, "truncation": False,
                           "add_generation_prompt": True, "return_dict": True}
        assert messages[0]["content"] == helper.cfg.SYSTEM + helper.cfg.GRAMMAR
        return {"input_ids": self.encode(messages[1]["content"], add_special_tokens=False)}


def test_exact_five_field_profile_and_no_original_text():
    tok = Tokenizer()
    fields = {"D": 'Draft <quote>. Next sentence.', "Q": "One form; another line.",
              "B": "Same trigger.", "I": "One issue.", "M": "Markers; two more."}
    row = helper.placeholders(tok, fields)
    assert row["prompt_tokens"] == row["original_prompt_tokens"]
    assert row["span_count"] == 8
    assert all(set(value.split()) <= {"alpha", "alpha."} for value in row["fields"].values())
    plan = {"pad_token_id": tok.pad_token_id, "unions": {"6": [row] * 6, "12": [row] * 12}}
    assert len(helper.verify_prompts(tok, plan)["12"]) == 12
    row["fields"]["B"] = "semantic words."
    with pytest.raises(ValueError, match="neutral five-field placeholders"):
        helper.verify_prompts(tok, plan)


def test_unpadded_full_tokens_and_positions():
    result = helper.left_pad([[21, 42, 67], [88]], pad=0)
    assert result == {"input_ids": [[21, 42, 67], [0, 0, 88]],
                      "attention_mask": [[1, 1, 1], [0, 0, 1]],
                      "position_ids": [[0, 1, 2], [1, 1, 0]]}


def test_runtime_identity_binds_threads_and_excludes_provider_credentials(monkeypatch):
    monkeypatch.setattr(helper.cfg, "snapshot_identity", lambda path: {"fixture": str(path)})
    monkeypatch.setattr(helper.importlib.metadata, "version", lambda name: "fixture")
    for key, value in helper.RUNTIME_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    baseline = helper.identity()
    assert baseline["environment"] == helper.RUNTIME_ENV
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    assert helper.identity()["environment"]["OMP_NUM_THREADS"] == "2"
    assert "OPENAI_API_KEY" not in baseline["environment"]


def test_prefill_seal_roundtrip_and_metadata_identity_rejections(tmp_path, monkeypatch):
    monkeypatch.setattr(helper.pf, "RUNS", tmp_path)
    source = {"source.py": "checkpoint"}
    runtime = {"python": "fixture", "bounds": [(1, 2)]}
    monkeypatch.setattr(helper, "committed_sources", lambda: source)
    monkeypatch.setattr(helper, "identity", lambda: runtime)
    monkeypatch.setattr(helper, "load_tokenizer", Tokenizer)
    tok = Tokenizer()
    row = helper.placeholders(tok, dict.fromkeys(helper.cfg.FIELDS, "alpha beta. gamma delta."))
    plan = {"source_sha256": source, "pad_token_id": tok.pad_token_id,
            "unions": {"6": [row] * 6, "12": [row] * 12}}
    metadata = tmp_path / "metadata-01"
    metadata.mkdir()
    shape_path = metadata / "shapes.json"
    helper.pf.write_new(shape_path, plan)
    sealed = tmp_path / "sealed-01"
    helper.seal(sealed, metadata.name)
    assert helper.verify_seal(sealed.name)[1]["unions"] == plan["unions"]
    runtime["bounds"] = [(2, 1)]
    with pytest.raises(ValueError, match="runtime identity changed"):
        helper.verify_seal(sealed.name)
    runtime["bounds"] = [(1, 2)]
    shape_path.write_bytes(json.dumps(plan).encode())
    with pytest.raises(ValueError, match="placeholder metadata changed"):
        helper.verify_seal(sealed.name)
