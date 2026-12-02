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
