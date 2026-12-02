"""System One client (Jev, Laya, OpenRouter decisions): request shape, answer parsing, key handling. No network."""
import pytest

from pipeline.models import systemone as so
from pipeline.models.interfaces import BackendUnavailable


class FakeTransport:
    name, model = "fake", "fake-1"

    def __init__(self, answers):
        self.answers, self.sent = answers, []

    def post(self, body):
        self.sent.append(body)
        return {"model": self.model, "answers": self.answers, "usage": {"input_tokens": 10, "output_tokens": 0}}


def test_choice_question_shape_and_labels():
    q = so.choice("Which type?", ["efforts", "termination"], {"efforts": "an efforts standard"})
    assert q == {"type": "choice", "instructions": "Which type?", "criteria": {"efforts": "an efforts standard", "termination": ""}}


def test_classifier_returns_label_score_backend_and_counts_tokens():
    t = FakeTransport({"clause_type": {"type": "choice", "choice": "termination", "confidence": 0.8,
                                       "probabilities": {"efforts": 0.1, "termination": 0.9}}})
    c = so.SystemOneClassifier(so.SystemOne(t))
    r = c.classify("Either party may terminate on 30 days' notice.", ["efforts", "termination"])
    assert r == {"label": "termination", "score": 0.9, "confidence": 0.8, "backend": "fake:fake-1"}
    assert t.sent[0]["questions"]["clause_type"]["type"] == "choice"
    assert t.sent[0]["state"] == {"clause": "Either party may terminate on 30 days' notice."}
    assert c.client.usage == {"requests": 1, "input_tokens": 10, "output_tokens": 0}


def test_classifier_rejects_label_outside_list():
    t = FakeTransport({"clause_type": {"type": "choice", "choice": "other", "confidence": 1, "probabilities": {"other": 1}}})
    with pytest.raises(ValueError):
        so.SystemOneClassifier(so.SystemOne(t)).classify("x", ["a", "b"])


def test_presence_is_noul_probability():
    t = FakeTransport({"q": {"type": "noul", "noul": 0.97}})
    assert so.SystemOne(t).noul("Does the clause cap liability?", {"clause": "x"}) == 0.97


def test_http_transports_skip_without_key(monkeypatch):
    for k in ("TYPESAFE_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(BackendUnavailable, match="TYPESAFE_API_KEY"):
        so.get_client("jev")
    with pytest.raises(BackendUnavailable, match="OPENROUTER_API_KEY"):
        so.get_client("scaledown-classify")


def test_laya_render_options_noul_is_false_then_true():
    from pipeline.models import laya
    assert laya.render_options({"t": "noul", "crit": None})[1].startswith("true:")
    assert laya.render_options({"t": "choice", "crit": {"a": "", "b": "B text"}}) == ["a", "b: B text"]
    assert laya.render_options({"t": "score", "crit": ["low", "high"]}) == ["level 0: low", "level 1: high"]


def test_presence_scores():
    from pipeline.models.bakeoff_cls import presence_scores
    r = presence_scores([True, True, False, False], [0.9, 0.6, 0.4, 0.6])
    assert r["accuracy"] == 0.75 and r["auroc"] == 0.875 and abs(r["brier"] - (0.01 + 0.16 + 0.16 + 0.36) / 4) < 1e-9


def test_scaledown_state_unwraps_single_key_dict():
    assert so._scaledown_state({"clause": "hello"}) == "hello"
    assert so._scaledown_state("raw") == "raw"
    assert so._scaledown_state({"text": "a", "document": "b"}) == {"text": "a", "document": "b"}
    assert so._scaledown_state({"a": "1", "b": "2"}) == '{"a": "1", "b": "2"}'
