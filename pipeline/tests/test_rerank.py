import numpy as np
import pytest

from pipeline.models import bakeoff_rerank as br
from pipeline.models import rerank
from pipeline.models.interfaces import BackendUnavailable


def test_qwen_prompt_template():
    p = rerank.qwen_prompt("Q?", "DOC", "INSTR")
    assert p.startswith("<|im_start|>system\nJudge whether the Document meets")
    assert "<Instruct>: INSTR\n\n<Query>: Q?\n\n<Document>: DOC<|im_end|>\n" in p
    assert p.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")


def test_p_yes():
    # equal logits -> 0.5; yes much larger -> near 1
    out = rerank.p_yes(np.array([0.0, 0.0, 10.0]), np.array([0.0, 5.0, 0.0]))
    assert out[0] == pytest.approx(0.5) and out[1] < 0.01 and out[2] > 0.99


@pytest.mark.legacy_local
def test_qwen_last_token_projection_matches_full_logits_with_left_padding():
    torch = pytest.importorskip("torch")
    from transformers import Qwen3Config, Qwen3ForCausalLM

    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(13)
        config = Qwen3Config(vocab_size=48, hidden_size=16, intermediate_size=32, num_hidden_layers=1,
                             num_attention_heads=2, num_key_value_heads=1, head_dim=8, pad_token_id=0)
        model = Qwen3ForCausalLM(config).eval()
    encoded = {"input_ids": torch.tensor([[0, 0, 3, 4, 5], [0, 6, 7, 8, 9]]),
               "attention_mask": torch.tensor([[0, 0, 1, 1, 1], [0, 1, 1, 1, 1]])}
    with torch.inference_mode():
        full = model(**encoded, logits_to_keep=0, use_cache=False).logits
    expected = full[:, -1, 12] - full[:, -1, 13]
    shapes = []
    with model.lm_head.register_forward_pre_hook(lambda _module, args: shapes.append(tuple(args[0].shape))):
        actual = rerank.qwen_last_token_margins(model, encoded, yes=12, no=13)
    assert shapes == [(2, 1, config.hidden_size)]
    torch.testing.assert_close(torch.from_numpy(actual), expected)
    for index, start in ((0, 2), (1, 1)):
        unpadded = {key: value[index:index + 1, start:] for key, value in encoded.items()}
        separate = rerank.qwen_last_token_margins(model, unpadded, yes=12, no=13)
        assert actual[index] == pytest.approx(separate[0], abs=1e-6)


def test_qwen_pair_inputs_include_wrapper_and_reject_oversize():
    class Tokenizer:
        def __call__(self, bodies, **kwargs):
            assert kwargs["truncation"] is False and kwargs["add_special_tokens"] is False
            assert len(bodies) <= 2
            return {"input_ids": [[2] * 3 for _ in bodies]}

    model = rerank.QwenReranker.__new__(rerank.QwenReranker)
    model.tok, model.pre, model.suf, model.batch, model.max_len = Tokenizer(), [1, 1], [3, 3], 2, 6
    pairs = list(model.pair_inputs("0", ["1", "2", "3"]))
    assert pairs == [[1, 1, 2, 2, 2, 3, 3]] * 3
    with pytest.raises(ValueError, match="exceeds"):
        model.pair_logits(pairs[:1])


def test_kanon_needs_key(monkeypatch):
    monkeypatch.setattr(rerank.config, "key", lambda n: None)
    with pytest.raises(BackendUnavailable, match="ISAACUS_API_KEY not set"):
        rerank.get_reranker("kanon-2-reranker")


def test_unknown_reranker():
    with pytest.raises(KeyError):
        rerank.get_reranker("nope")


def test_ndcg_pool_and_recall():
    cids = ["a", "b", "c", "d"]
    qrel = {"a": 3, "c": 1}
    sims = np.array([0.1, 0.9, 0.8, 0.0])  # first stage: b, c, a, d
    cand = br.top_k(sims, 3)
    assert list(cand) == [1, 2, 0]
    assert br.recall_at(cand, cids, qrel) == 1.0
    assert br.recall_at(br.top_k(sims, 2), cids, qrel) == 0.5
    # a reranker that puts the grade-3 clause first beats the first stage ordering
    g_first, _ = br.ndcg_scores(cids, qrel, cand, sims[cand])
    g_re, b_re = br.ndcg_scores(cids, qrel, cand, np.array([0.0, 0.1, 1.0]))
    assert g_re > g_first and b_re == pytest.approx(1.0)
    # a relevant clause outside the pool still counts in the ideal ranking
    g_cut, _ = br.ndcg_scores(cids, qrel, br.top_k(sims, 1), np.array([1.0]))
    assert g_cut < g_first


def test_pool_mask_keeps_only_rated_clauses():
    import numpy as np
    from pipeline.models.bakeoff_rerank import pool_mask
    m = pool_mask(np.array([[0.9, 0.8, 0.7]]), ["q"], ["a", "b", "c"], {"q": {"b": 0, "c": 3}})
    assert np.isneginf(m[0, 0]) and m[0, 1] == 0.8 and m[0, 2] == 0.7
