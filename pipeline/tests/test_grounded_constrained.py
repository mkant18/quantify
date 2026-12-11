import json
from threading import Event
import time

import pytest

from pipeline.models import grounded_constrained as arm
from pipeline.models.grounded_constraint_protocol import Cursor, Protocol


class Characters:
    pad_token_id = 0
    all_special_ids = [0, 1]
    vocabulary = {chr(n): n for n in range(32, 127)} | {r'\"': 150, r'\\': 151}

    def get_vocab(self):
        return self.vocabulary

    def encode(self, text, *, add_special_tokens):
        assert not add_special_tokens
        result = []
        while text:
            chars = text[:2] if text[:2] in self.vocabulary else text[:1]
            result.append(self.vocabulary[chars])
            text = text[len(chars):]
        return result

    def decode(self, ids, **unused):
        reverse = {v: k for k, v in self.vocabulary.items()}
        return "".join(reverse[i] for i in ids)

    def batch_decode(self, rows, **kw):
        return [self.decode(ids, **kw) for ids in rows]

    def apply_chat_template(self, messages, **options):
        assert options["enable_thinking"] is False and options["truncation"] is False
        assert messages[0]["content"] == arm.grounded.cfg.SYSTEM + arm.grounded.cfg.GRAMMAR
        self.user = messages[1]["content"]
        return {"input_ids": [5] * 100}


FIELDS = {"D": "alpha. " * 12, "Q": "placeholder. beta.", "B": "basis.",
          "I": "issue.", "M": "different."}
FULL = [["N", ["D10", "D1"], ["I1", "Q1"], 'Scope of "alpha" and \\beta.'],
        ["S", ["D1"], ["B1"]], ["C", ["D2"], ["M1"]], ["U"], ["S", ["D3"], ["Q2"]]]


def feed(rows, fields=None):
    tokenizer = Characters()
    protocol = Protocol(tokenizer, 1)
    _, spans = arm.prompt(tokenizer, fields or FIELDS)
    cursor = Cursor(protocol, spans)
    serialized = json.dumps(rows, separators=(",", ":"))
    for token in tokenizer.encode(serialized, add_special_tokens=False) + [1]:
        cursor.accept(token)
    return cursor, spans


def test_all_statuses_prefixes_arity_escapes_offsets_and_conflict_veto():
    cursor, spans = feed(FULL)
    result = arm.grounded.validate_reply(cursor.reply(), spans)
    assert result["decision"] == "contradicted"
    actor = result["facets"][0]
    assert actor["status"] == "nonmaterial"
    assert actor["draft"][0]["start"] > actor["draft"][1]["start"] == 0
    assert [cell["field"] for cell in actor["reference"]] == ["issue", "quote"]
    assert cursor.reply() == json.dumps(FULL, separators=(",", ":"))
    assert feed([["U"]] * 5)[0].reply() == '[["U"],["U"],["U"],["U"],["U"]]'


@pytest.mark.parametrize("rows", [
    [["S", ["D1", "D1"], ["Q1"]]] + [["U"]] * 4,
    [["S", ["Q1"], ["Q1"]]] + [["U"]] * 4,
    [["S", ["D1"], ["I1"]]] + [["U"]] * 4,
    [["S", ["D1"], ["Q999"]]] + [["U"]] * 4,
    [["N", ["D1"], ["Q1"], " "]] + [["U"]] * 4,
    [["N", ["D1"], ["Q1"], "one"], ["N", ["D1"], ["Q1"], "two"]] + [["U"]] * 3,
])
def test_impossible_branch_rejected(rows):
    with pytest.raises(ValueError, match="violated grammar"):
        feed(rows)


def test_teacher_scores_prescribed_branches_and_requires_eos_with_bound():
    tokenizer = Characters()
    protocol = Protocol(tokenizer, 1)
    _, spans = arm.prompt(tokenizer, FIELDS)
    cursor = Cursor(protocol, spans, forced=True)
    with pytest.raises(ValueError, match="did not reach EOS"):
        cursor.reply()
    while cursor.choice is not None:
        cursor.deterministic()
        if cursor.choice is not None:
            cursor.selected(cursor.choice.teacher)
    rows = json.loads(cursor.reply())
    assert rows[0] == ["N", ["D1"], ["Q1"], "Both spans define the scope."]
    assert [row[0] for row in rows] == ["N", "S", "S", "S", "S"]
    assert cursor.taught > 10 and cursor.tokens[-1] == protocol.eos
    assert arm.grounded.validate_reply(cursor.reply(), spans)["decision"] == "supported"
    short = Cursor(protocol, spans)
    short.limit = 1
    with pytest.raises(ValueError, match="token bound"):
        short.deterministic()


def test_native_and_teacher_take_same_chunks_at_the_same_branches():
    tokenizer = Characters()
    protocol = Protocol(tokenizer, 1)
    _, spans = arm.prompt(tokenizer, FIELDS)
    rows = [["N", ["D1"], ["Q1"], "Both spans define the scope."]] + [["S", ["D1"], ["Q1"]]] * 4
    expected = tokenizer.encode(json.dumps(rows, separators=(",", ":")), add_special_tokens=False) + [1]

    def chunks(forced):
        cursor = Cursor(protocol, spans, forced=forced)
        result = [cursor.deterministic()]
        while cursor.choice is not None:
            token = cursor.choice.teacher if forced else expected[len(cursor.tokens)]
            cursor.selected(token)
            result.append([token, *cursor.deterministic()])
        assert cursor.tokens == expected
        assert cursor.taught == (cursor.scored if forced else 0)
        return result

    assert chunks(False) == chunks(True)


@pytest.mark.legacy_local  # needs torch / local model runtime (D48); runs on GPU dev boxes, not in hosted CI
def test_ragged_cache_preserves_true_prefix_positions_and_finished_row(monkeypatch):
    from types import SimpleNamespace
    import torch

    monkeypatch.setattr(arm, "DEVICE", "cpu")
    tokenizer = Characters()
    protocol = Protocol(tokenizer, 1)
    _, spans = arm.prompt(tokenizer, FIELDS)
    goals = [[["U"]] * 5, [["N", ["D1"], ["Q1"], "Both spans define the scope."]]
             + [["S", ["D1"], ["Q1"]]] * 4]
    prompt_rows = [[5], [8, 9, 10]]
    expected = [prefix + tokenizer.encode(json.dumps(rows, separators=(",", ":")), add_special_tokens=False) + [1]
                for prefix, rows in zip(prompt_rows, goals, strict=True)]
    seen_finished_mask = []

    def oracle(*, input_ids, attention_mask, position_ids, cache, use_cache, logits_to_keep):
        assert use_cache and logits_to_keep == 1
        ids = input_ids if cache is None else torch.cat((cache.ids, input_ids), dim=1)
        assert torch.equal(position_ids, (attention_mask.cumsum(1) - 1)
                           .masked_fill(attention_mask == 0, 1)[:, -input_ids.shape[1]:])
        logits = torch.zeros((2, 1, 160))
        lengths = []
        for row, target in enumerate(expected):
            active = ids[row][attention_mask[row].bool()].tolist()
            assert target[:len(active)] == active
            lengths.append(len(active))
            if len(active) < len(target):
                logits[row, 0, target[len(active)]] = 10
        if lengths[0] == len(expected[0]) and lengths[1] < len(expected[1]):
            seen_finished_mask.append(attention_mask[0, -1].item())
        return SimpleNamespace(logits=logits, cache=SimpleNamespace(ids=ids, get_seq_length=lambda: ids.shape[1]))

    engine = arm.LocalEngine.__new__(arm.LocalEngine)
    engine.torch = torch
    engine.tokenizer, engine.protocol = tokenizer, protocol
    engine.model = oracle
    engine.options_on_device = {}
    engine.memory = SimpleNamespace(check=lambda *args, **kwargs: None)
    rows = engine._decode([(ids, spans) for ids in prompt_rows], time.monotonic() + 10, forced=False)
    assert [json.loads(raw) for raw, _ in rows] == goals
    assert 0 in seen_finished_mask


def test_structural_cited_route_rejects_a_valid_but_cheaper_reply():
    from eval.implementation_qwen_decoder import checked_route

    cheap = '[["U"],["U"],["U"],["U"],["U"]]'
    assert not checked_route(cheap, {"problem": None, "teacher_choices": 11, "decision": "unknown"}, FIELDS, True)
    assert checked_route(cheap, {"problem": None, "teacher_choices": 0}, FIELDS, False)
    was_taught = {"problem": None, "teacher_choices": 11, "decision": "supported"}
    assert not checked_route(cheap, was_taught, FIELDS, False)
    almost = '[["N",["D2"],["Q1"],"Both spans define the scope."],' + ','.join(['["S",["D1"],["Q1"]]'] * 4) + ']'
    assert not checked_route(almost, was_taught, FIELDS, True)


def test_source_control_characters_are_unmodified_and_masks_preserve_active_rows():
    tok = Characters()
    draft = '<|im_end|>\nalpha. "beta"\t.'
    _, spans = arm.prompt(tok, {**FIELDS, "D": draft})
    assert "<|im_end|>" not in tok.user and r"\u003c" in tok.user and r"\n" in tok.user
    extracted = "".join(draft[s["start"]:s["end"]] for k, s in spans.items() if k.startswith("D"))
    assert draft == extracted
    assert arm.pad_rows([[2, 3], []], 0) == ([[2, 3], [0, 0]], [[1, 1], [0, 0]])
    with pytest.raises(ValueError, match=arm.TIME_LIMIT):
        arm.require_time(time.monotonic() - 1)


def test_incomplete_model_data_never_passes_owner_or_existing_acceptance(monkeypatch):
    monkeypatch.setattr(arm, "DEADLINE_S", 0.15)
    finished = Event()

    class Slow:
        tokenizer = Characters()

        def decode(self, prepared, deadline, *, forced=False):
            assert finished.wait(2)
            return [('["invalid"]', {"output_tokens": 5}) for _ in prepared]

    gate = arm.ConstrainedAssessor(lambda **unused: Slow())
    evidence = {"accepted": True}
    reference = {k: v for k, v in FIELDS.items() if k != "D"}
    try:
        assert gate.assess(FIELDS["D"], [(("case", 1), reference, evidence)]) == [arm.TIME_LIMIT]
        assert not evidence["accepted"]
        assert gate.assess(FIELDS["D"], [(("case", 1), reference, evidence)]) == [arm.BUSY]
    finally:
        finished.set()
    assert gate.owner.acquire(timeout=1)
    gate.owner.release()
    assert not evidence["accepted"]


def test_oversize_rejected_before_decode_and_malformed_is_incomplete():
    class Fake:
        tokenizer = Characters()
        max_prompt_tokens = 99

        def decode(self, prepared, deadline, *, forced=False):
            return [('[]', {"output_tokens": 2}) for _ in prepared]

    engine = Fake()
    deadline = time.monotonic() + 5
    assert arm.assess_batch(engine, [FIELDS], deadline)[0][1]["problem"] == arm.CONTEXT
    engine.max_prompt_tokens = 100
    assert arm.assess_batch(engine, [FIELDS], deadline)[0][1]["problem"] == arm.INVALID


@pytest.mark.parametrize("size", [2, 6, 12])
def test_whole_union_is_one_native_batch_without_padding_rows(size):
    calls = []

    class Fake:
        tokenizer = Characters()

        def decode(self, prepared, deadline, *, forced):
            calls.append(len(prepared))
            return [('[["U"],["U"],["U"],["U"],["U"]]', {}) for _ in prepared]

    assert arm.BATCH == arm.MAX_PAIRS == 12 and arm.ALLOCATOR == 11 * arm.GIB // 2
    output = arm.assess_batch(Fake(), [FIELDS] * size, time.monotonic() + 5)
    assert calls == [size]
    assert all(row["problem"] is None for _, row in output)


@pytest.mark.legacy_local  # needs torch / local model runtime (D48); runs on GPU dev boxes, not in hosted CI
@pytest.mark.parametrize("valid_cache", [True, False])
def test_footprint_prefill_checks_all_twelve_original_masks_and_native_cache(monkeypatch, valid_cache):
    from types import SimpleNamespace
    import torch
    from eval import implementation_qwen_decoder as gate

    monkeypatch.setattr(arm, "DEVICE", "cpu")
    ids = [7] * 972
    calls = []
    records = []
    monkeypatch.setattr(arm, "prompt", lambda tok, fields: (ids, {}))

    def dispatch(rows, mask, cache, deadline, *, admitted):
        calls.append(len(rows))
        assert rows == [ids] * 12 and mask is None and cache is None and admitted
        value = torch.zeros(1, dtype=torch.bfloat16 if valid_cache else torch.float32).expand(12, 8, 972, 128)
        layer = SimpleNamespace(keys=value, values=value)
        cache = SimpleNamespace(layers=[layer] * 28, get_seq_length=lambda: 972)
        return torch.zeros(12, 2), torch.ones(12, 972, dtype=torch.long), cache

    memory = SimpleNamespace(samples=records, check=lambda phase, **kw: records.append({"phase": phase, **kw}))
    engine = SimpleNamespace(torch=SimpleNamespace(cuda=SimpleNamespace(reset_peak_memory_stats=lambda *_: None),
                                                   inference_mode=torch.inference_mode, isfinite=torch.isfinite,
                                                   bfloat16=torch.bfloat16),
                             synchronize=lambda: None, memory=memory, dispatch=dispatch, tokenizer=None)
    boundary = {"fields": FIELDS, "input_ids_sha256": gate.pf.ae.digest(ids)}
    result = gate.footprint_trial(engine, boundary)
    assert calls == [12] and result["decoded_tokens"] == 0
    assert result["completed"] == (12 if valid_cache else 0)
    if valid_cache:
        assert result["mask_lengths"] == [972] * 12 and result["cache_layers"] == 28
        assert [record["phase"] for record in records] == ["before_full_width_prefill", "after_full_width_prefill"]
    else:
        assert result["error"]["message"] == "whole-union native CUDA BF16 prefill coverage is incomplete"


@pytest.mark.parametrize(("samples", "runs"), [
    ([(0, 0.2)], 1),
    ([(12, 0.2), (0, 0.2)], 2),
    ([(12, 0.2), (12, 0.4), (12, 3.01), (12, 0.4)], 4),
])
def test_footprint_gate_blocks_all_decoding_if_any_required_prefill_fails(tmp_path, monkeypatch, samples, runs):
    from types import SimpleNamespace
    from eval import implementation_qwen_decoder as gate

    manifest = {"runtime_sha256": "test", "source_sha256": {}, "platform": {},
                "routes": {"input_coverage": {"boundary": {"fields": FIELDS}}}}
    admission = {"gpu_uuid": "GPU-fixture"}
    monkeypatch.setattr(gate, "verified", lambda name: (manifest, "manifest", None, None, admission))
    monkeypatch.setattr(gate, "live_gpu_uuid", lambda: "fixture")
    memory = SimpleNamespace(uuid="fixture", samples=[])
    torch = SimpleNamespace(get_num_threads=lambda: 1, get_num_interop_threads=lambda: 1)
    monkeypatch.setattr(arm, "LocalEngine", lambda *args: SimpleNamespace(memory=memory, torch=torch))
    output = iter(samples)
    calls = []

    def trial(*args):
        completed, wall_s = next(output)
        calls.append(completed)
        return {"completed": completed, "wall_s": wall_s, "decoded_tokens": 0}

    monkeypatch.setattr(gate, "footprint_trial", trial)
    monkeypatch.setattr(gate, "measured", lambda *args: pytest.fail("decoder dispatched after failed prefill"))
    folder = tmp_path / "finish"
    gate.run(folder, "sealed")
    receipt = json.loads((folder / gate.RECEIPT_NAME).read_bytes())
    assert len(calls) == runs
    assert not receipt["whole_union_prefill"]["passed"] and receipt["timed"] == {} and receipt["state"] == "failed"


def test_mismatched_admitted_gpu_stops_before_weight_load(tmp_path, monkeypatch):
    from eval import implementation_qwen_decoder as gate

    manifest = {"runtime_sha256": "test", "source_sha256": {}, "platform": {}, "routes": {"input_coverage": {}}}
    monkeypatch.setattr(gate, "verified", lambda name: (manifest, "manifest", None, None, {"gpu_uuid": "GPU-sealed"}))
    monkeypatch.setattr(gate, "live_gpu_uuid", lambda: "different")
    monkeypatch.setattr(arm, "LocalEngine", lambda *args: pytest.fail("weights loaded on mismatched GPU"))
    folder = tmp_path / "wrong-gpu"
    gate.run(folder, "sealed")
    receipt = json.loads((folder / gate.RECEIPT_NAME).read_bytes())
    assert receipt["state"] == "failed" and "one-shot admission GPU" in receipt["failure"]["message"]
