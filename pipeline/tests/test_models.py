"""No network, no GPU, no keys."""
import numpy as np
import pytest

from pipeline.models import bakeoff
from pipeline.models.classify import CentroidClassifier, LLMClassifier
from pipeline.models.explain import TemplateExplainer
from pipeline.models.extract import RegexExtractor
from pipeline.models.interfaces import BackendUnavailable, number_in_source, span_verbatim
from pipeline.models.link import TemplateLinker, _finish
from pipeline.models.registry import available_backends


class FakeEmbedder:
    """Bag of letters: deterministic, similar strings land close together."""
    name = "fake"

    def embed(self, texts, kind="doc"):
        v = np.array([[t.lower().count(c) for c in "abcdefghijklmnopqrstuvwxyz0123456789"] for t in texts], float)
        return v / np.clip(np.linalg.norm(v, axis=1, keepdims=True), 1e-9, None)


def test_span_verbatim():
    src = "The Seller  shall pay “liquidated damages” of $5,000\nper day."
    assert span_verbatim('"liquidated damages" of $5,000 per day', src)
    assert not span_verbatim("liquidated damage of $5,000", src)
    assert not span_verbatim("", src)


def test_number_in_source():
    src = "Damages of $1,250,000.50 and 30 days."
    assert number_in_source("$1,250,000.50", src) and number_in_source("30", src)
    assert not number_in_source("$1,250,000", src)  # prefix of a longer figure
    assert not number_in_source("$3,000", src)


def test_link_forces_false_without_verbatim_span():
    r = _finish({"linked": True, "evidence_span": "made up quote", "clause_span": "the Seller"}, "dispute text", "the Seller pays", "t")
    assert r["linked"] is False and r["span_verbatim"] is False and r["clause_span_verbatim"] is True


def test_template_link_span_is_verbatim():
    d = "The buyer refused delivery of the goods. The seller claims damages for late delivery of the goods."
    c = "The seller shall deliver the goods within thirty days of the order."
    r = TemplateLinker().link(d, c, min_shared=2)
    assert r["span_verbatim"] and r["clause_span_verbatim"] and r["linked"]


def test_regex_extract_flags_amounts():
    r = RegexExtractor().extract("The court awarded $2,500,000 in damages and $40 in costs.")
    assert [a["value"] for a in r["amounts"]] == ["$2,500,000", "$40"] and all(a["in_source"] for a in r["amounts"])


def test_template_explainer():
    assert "30" in TemplateExplainer().explain("pay within 60 days", "pay within 30 days")["text"]
    assert TemplateExplainer().explain("same", "same")["text"].startswith("Matches")


def test_centroid_classifier():
    c = CentroidClassifier(FakeEmbedder()).fit({"num": ["1111 2222 333"], "words": ["abcabc defdef"]})
    assert c.classify("1112 223")["label"] == "num"


def test_keyless_llm_backends_skip(monkeypatch):
    monkeypatch.setattr("pipeline.config.key", lambda n: None)
    with pytest.raises(BackendUnavailable, match="ANTHROPIC_API_KEY"):
        LLMClassifier("anthropic")
    st = available_backends()
    assert st["link"]["anthropic"].endswith("not set") and st["link"]["template"] == "ok"


def test_pair_metrics_with_fake_embedder():
    f = FakeEmbedder()
    a = ["pay within 30 days of notice", "pay within 30 days of notice", "the seller may terminate", "the seller may terminate", "late fee of 5 percent"]
    b = ["pay within  30 days of notice", "pay within 90 days of notice", "the seller may terminate", "buyer owes 99 days", "late fee of 5 percent "]
    same = np.array([True, False, True, False, True])
    ttype = np.array(["same_filer", "synth_num", "same_filer", "real_diff", "same_filer"])
    ident = np.array([False, False, True, False, False])
    m = bakeoff.pair_metrics(bakeoff.cos_pairs(f.embed(a), f.embed(b)), same, ttype, ident)
    assert m["pair_ap_nonident_all"] == 1.0 and m["n_synth"] == 1 and m["n_identical_same"] == 1


def test_retrieval_and_triplet():
    f = FakeEmbedder()
    cids = ["c1", "c2", "c3"]
    ce = f.embed(["governing law new york", "audit rights records", "assignment consent"])
    qe = f.embed(["new york governing law"])
    r = bakeoff.retrieval_metrics(qe, ce, ["q"], cids, {"q": {"c1": 3, "c2": 0}})
    assert r["acord_ndcg10_graded"] == 1.0
    o, p, n = f.embed(["pay within 30 days"]), f.embed(["pay within 30  days"]), f.embed(["never pay anything at all"])
    assert bakeoff.triplet_accuracy(o, p, n) == 1.0


def test_cluster_agreement_runs():
    f = FakeEmbedder()
    a = [f"clause {i} " + "x" * i for i in range(20)]
    b = a[:10] + [t + " y" for t in a[10:]]
    same = np.array([True] * 10 + [False] * 10)
    r = bakeoff.cluster_agreement(f.embed(a), f.embed(b), same, a, b, [str(i) for i in range(20)])
    assert -1 <= r["cluster_ari"] <= 1 and r["cluster_n_items"] > 0


def test_triplet_report_ties_and_trivial():
    f = FakeEmbedder()
    x = ["pay within 30 days", "pay within 30 days"]
    y = ["pay within 30 days", "pay  within 30 days "]
    z = ["pay within 31 days", "pay within 30 days"]  # second is a tie with y: an edit the embedder cannot see
    r = bakeoff.triplet_report(f.embed(x), f.embed(y), f.embed(z), np.array([True, False]))
    assert r["minpair_acc_all"] == 0.5 and r["minpair_acc_nontrivial"] == 0.0 and r["minpair_ties"] == 1


def test_local_explainer_keeps_verbatim_quotes_and_falls_back():
    from pipeline.models.explain import LocalExplainer
    clause, base = "Liability is capped at fees paid in 12 months.", "Liability is capped at fees paid in 24 months."
    good = LocalExplainer(generate=lambda prompt: '{"text": "The cap period is shorter.", "quotes": ["12 months", "24 months"]}')
    r = good.explain(clause, base)
    assert r["backend"] == "local:qwen3-1.7b" and r["quotes"] == ["12 months", "24 months"]
    bad = LocalExplainer(generate=lambda prompt: '{"text": "Adds a fraud carve-out.", "quotes": ["except for fraud"]}')
    r = bad.explain(clause, base)
    assert r["backend"] == "template" and r["fallback_reason"].startswith("quote not in source")
    assert LocalExplainer(generate=lambda p: "not json").explain(clause, base)["fallback_reason"] == "invalid JSON"


def test_get_embedder_accepts_repo_id(monkeypatch):
    from pipeline.models import embed
    seen = []
    monkeypatch.setitem(embed.REGISTRY, "qwen3-0.6b", lambda n: seen.append(n) or n)
    assert embed.get_embedder(embed.LOCAL["qwen3-0.6b"]) == "qwen3-0.6b" and seen == ["qwen3-0.6b"]


def test_bakeoff_type_score_counts_abstain_as_right_only_out_of_scope():
    from pipeline.models.bakeoff_type import score, vote
    gold = ["A", "A", "B", "Z", "Z"]          # Z has no families
    pred = ["A", "B", None, "A", "Z"]         # right, wrong type, in-scope abstain, false flag, unindexed label = abstain
    m = score(pred, gold, {"A", "B"}, also=[{"A"}, {"A", "B"}, {"B"}, {"Z"}, {"Z"}])
    assert m["right"] == 2 / 5 and m["in_scope_right"] == 1 / 3 and m["in_scope_wrong_type"] == 1 / 3
    assert m["in_scope_abstain"] == 1 / 3 and m["out_of_scope_false_flag"] == 0.5 and m["right_lenient"] == 3 / 5
    assert vote([["A", "B"], ["C", "C"], ["C", None]]) == ["C", "B"]  # plurality; a tie goes to the first arm


def test_bakeoff_flaws_inverts_protective_questions_and_labels_are_well_formed():
    from pipeline.models import bakeoff_flaws as bf

    class Client:
        def ask(self, state, questions):
            assert list(questions) == [k for k, *_ in bf.FLAWS] and "clause" in state
            return {k: {"noul": 0.9} for k in questions}

    assert bf.ask(Client(), "x") == [0.9, 0.9, 1 - 0.9, 1 - 0.9, 1 - 0.9]  # the last three ask for the protective term
    assert all(len(g) == len(bf.FLAWS) and set(g) <= {"0", "1"} for _, g in bf.CASES) and bf.CASES[0][1] == "11111"
    assert bf.keyword(bf.CASES[0][0]) == [1.0, 1.0, 1.0, 1.0, 0.0]  # the regex reads "without refund" as a refund: its known miss
    perfect = [[float(c) for c in g] for _, g in bf.CASES]
    assert bf.report(perfect)["accuracy"] == 1.0 and bf.report(perfect)["test_clause_flaws_found"] == 5
