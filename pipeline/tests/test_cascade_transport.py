"""Backend modernization (Phase 4, Track B): the delisted `kev` backend fails fast, and `CascadeTransport` keeps
high-certainty negatives on the fast model while escalating borderline/positive questions to the strong one.

Everything here is a stub: no transport reaches the network, and the budget cases use real `BudgetTransport` ledgers on
`tmp_path` so "every fast + escalated call is accounted for" is proven against the production reservation code.
"""
from __future__ import annotations

import json

import pytest

from pipeline.eval.budget import BudgetExceeded, BudgetTransport
from pipeline.eval.common import digest
from pipeline.models import systemone as so
from pipeline.models.interfaces import BackendUnavailable

NEG, BORDERLINE, POSITIVE = "neg", "borderline", "positive"


def noul_questions(*keys: str) -> dict:
    return {k: {"type": "noul", "instructions": f"Does the clause show {k}?"} for k in keys}


class Stub:
    """A System One-shaped transport: one answer per asked question, straight from `probs`, plus a call log."""

    def __init__(self, name: str, model: str, probs: dict[str, float]):
        self.name, self.model, self.probs = name, model, probs
        self.sent: list[dict] = []

    @property
    def calls(self) -> int:
        return len(self.sent)

    def post(self, body: dict, tries: int = 3) -> dict:
        assert tries == 3, "the cascade must forward the caller's retry budget unchanged"
        self.sent.append(body)
        answers = {k: {"type": "noul", "noul": self.probs[k]} for k in body["questions"]}
        return {"model": self.model, "answers": answers,
                "usage": {"input_tokens": 100 * len(answers) + 50, "output_tokens": 5 * len(answers)}}


# --- delisted kev: fail fast, never reach OpenRouter ---------------------------------------------------------------

def test_delisted_kev_fails_fast_with_backend_unavailable(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-never-sent")
    attempts = []

    def no_network(*args, **kwargs):
        attempts.append(args)
        raise AssertionError("a delisted backend must not attempt any HTTP request")

    monkeypatch.setattr(so.spend, "http_attempt", no_network)
    for select in (lambda: so.HttpTransport("kev"), lambda: so.get_client("kev")):
        with pytest.raises(BackendUnavailable) as excinfo:
            select()
        message = str(excinfo.value)
        assert "jaredpalmer/kev-4b" in message
        assert "delisted" in message and "HTTP 404" in message
        assert "'jev'" in message and "'kev-local'" in message
    assert attempts == []
    # still registered (pricing/CLI/batching keep naming it) and marked delisted; kev-local stays selectable
    assert so.BACKENDS["kev"][2] == "jaredpalmer/kev-4b"
    assert so.DELISTED_BACKENDS == {"kev": so.DELISTED_BACKENDS["kev"]}
    assert "kev-local" not in so.DELISTED_BACKENDS
    assert so.get_client("kev-local").name == "kev-local:kev-latest"


# --- CascadeTransport: routing -----------------------------------------------------------------------------------

def test_cascade_transport_keeps_clear_negatives_on_fast():
    fast = Stub("fast", "fast-1", {"a": 0.02, "b": 0.10, "c": 0.29})
    strong = Stub("strong", "strong-1", {})
    cascade = so.CascadeTransport(fast, strong)
    assert cascade.name == "cascade:fast->strong" and cascade.model == "strong-1"
    assert cascade.escalate_radius == pytest.approx(0.20)
    body = {"state": {"clause": "Customer may terminate immediately."}, "questions": noul_questions("a", "b", "c")}
    response = cascade.post(body)
    assert strong.calls == 0, "high-certainty negatives must never cost a strong-model call"
    assert fast.sent == [body], "the fast leg gets the caller's own body, unmodified (INV-1)"
    assert set(response["answers"]) == {"a", "b", "c"}
    assert [response["answers"][k]["noul"] for k in ("a", "b", "c")] == [0.02, 0.10, 0.29]
    assert "cascade" not in response
    # the escalation boundary is exactly 0.5 - escalate_radius: 0.29 stays, 0.30 escalates
    assert not so._escalates({"noul": 0.29}, 0.20)
    assert so._escalates({"noul": 0.30}, 0.20)


def test_cascade_transport_escalates_borderline_and_positive_to_strong():
    fast = Stub("fast", "fast-1", {NEG: 0.04, BORDERLINE: 0.42, POSITIVE: 0.85})
    strong = Stub("strong", "strong-1", {NEG: 0.02, BORDERLINE: 0.95, POSITIVE: 0.99})
    cascade = so.CascadeTransport(fast, strong)
    state = {"clause": "Customer may terminate immediately.\n\n" + "Long clause text. " * 40, "brief": "30 days' notice"}
    questions = noul_questions(NEG, BORDERLINE, POSITIVE)
    body = {"state": state, "questions": questions}

    response = cascade.post(body)

    assert fast.calls == 1 and strong.calls == 1, "one batched escalation, never one call per escalated key"
    escalated_body = strong.sent[0]
    assert set(escalated_body["questions"]) == {BORDERLINE, POSITIVE}, "clear negatives are not re-asked"
    assert escalated_body["questions"][BORDERLINE] is questions[BORDERLINE]
    assert escalated_body["state"] is state
    assert json.dumps(escalated_body["state"], sort_keys=True) == json.dumps(body["state"], sort_keys=True)
    assert escalated_body["questions"] != questions
    # merged answers: fast serves the clear negative, strong serves the escalated keys
    assert response["answers"][NEG] == {"type": "noul", "noul": 0.04}
    assert response["answers"][BORDERLINE] == {"type": "noul", "noul": 0.95}
    assert response["answers"][POSITIVE] == {"type": "noul", "noul": 0.99}
    # usage is aggregated transparently across both legs
    assert response["usage"] == {"input_tokens": 350 + 250, "output_tokens": 15 + 10}
    assert response["cascade"] == {"fast": "fast", "strong": "strong",
                                   "escalated": [BORDERLINE, POSITIVE], "kept": [NEG]}
    assert body["questions"] is questions and set(body["questions"]) == {NEG, BORDERLINE, POSITIVE}


def test_cascade_transport_escalates_choice_answers_by_decision_radius():
    ambiguous = {"choice": "assessable", "probabilities": {"assessable": 0.45, "insufficient_context": 0.40,
                                                          "not_applicable": 0.15}}
    decisive = {"choice": "insufficient_context",
                "probabilities": {"assessable": 0.05, "insufficient_context": 0.90, "not_applicable": 0.05}}
    assert so._escalates(ambiguous, 0.20) is True, "p_top within the radius of the cut escalates"
    assert so._escalates(decisive, 0.20) is False, "a decisive argmax far from the cut stays on the fast model"
    assert so._escalates({"probabilities": {"a": 0.55, "b": 0.45}}, 0.20) is True, "a thin margin escalates"
    assert so._escalates({"probabilities": {"a": 0.34, "b": 0.33, "c": 0.33}}, 0.20) is True, "no label dominates"
    assert so._escalates({"score": 2}, 0.20) is True, "an unreadable answer shape fails open to the strong model"
    assert so._escalates(None, 0.20) is True, "a missing answer fails open to the strong model"


# --- CascadeTransport: BudgetTransport accounting ----------------------------------------------------------------

class PricedInner:
    """A stub whose name/model are price-qualified for `BudgetTransport` and whose usage stays inside the reservation."""

    def __init__(self, name: str, model: str, probs: dict[str, float], used: int = 1000):
        self.name, self.model, self.probs, self.used = name, model, probs, used
        self.sent: list[dict] = []

    def post(self, body: dict, tries: int = 1) -> dict:
        assert tries == 1, "BudgetTransport forwards exactly one billable attempt"
        self.sent.append(body)
        answers = {k: {"type": "noul", "noul": self.probs[k]} for k in body["questions"]}
        return {"model": self.model, "answers": answers, "usage": {"input_tokens": self.used}}


def _ledgers(tmp_path, fast_limit=5.0, strong_limit=5.0, max_calls=10):
    fast_inner = PricedInner("kev-local", "kev-latest", {NEG: 0.03, BORDERLINE: 0.42, POSITIVE: 0.85})
    strong_inner = PricedInner("jev", "jev-1.14.0", {NEG: 0.01, BORDERLINE: 0.96, POSITIVE: 0.99})
    fast = BudgetTransport(fast_inner, tmp_path / "fast.sqlite", fast_limit, max_calls=max_calls)
    strong = BudgetTransport(strong_inner, tmp_path / "strong.sqlite", strong_limit, max_calls=max_calls)
    return fast, strong, fast_inner, strong_inner


def test_cascade_transport_budget_accounting(tmp_path):
    fast, strong, fast_inner, strong_inner = _ledgers(tmp_path)
    cascade = so.CascadeTransport(fast, strong)
    state = {"clause": "Customer may terminate immediately."}
    questions = noul_questions(NEG, BORDERLINE, POSITIVE)
    response = cascade.post({"state": state, "questions": questions})

    # both legs are real ledgers: the fast call and the escalated call are each reserved, served and closed
    assert fast.summary()["states"] == {"completed": 1}
    assert strong.summary()["states"] == {"completed": 1}
    assert fast.summary()["calls"] == 1 and strong.summary()["calls"] == 1
    # the escalated leg asked only the escalated keys, of the byte-identical state
    assert set(strong_inner.sent[0]["questions"]) == {BORDERLINE, POSITIVE}
    assert strong_inner.sent[0]["state"] is state
    assert digest(strong_inner.sent[0]) != digest(fast_inner.sent[0])
    # per-ledger pricing: kev-local is self-hosted/free, jev bills its reported input tokens
    assert fast.summary()["charged_or_reserved_usd"] == 0
    assert strong.summary()["estimated_usd"] == pytest.approx(1000 * .042 / 1e6)
    assert response["usage"] == {"input_tokens": 2000}
    assert response["answers"][NEG]["noul"] == 0.03 and response["answers"][POSITIVE]["noul"] == 0.99

    # a second cascade call is a second accounted fast call plus a second accounted escalation
    cascade.post({"state": state, "questions": questions})
    assert fast.summary()["calls"] == 2 and strong.summary()["calls"] == 2
    assert fast.summary()["states"] == {"completed": 2}


def test_cascade_transport_budget_exceeded_halts_escalation_cleanly(tmp_path):
    fast, strong, fast_inner, strong_inner = _ledgers(tmp_path, strong_limit=.000001)
    cascade = so.CascadeTransport(fast, strong)
    body = {"state": {"clause": "x"}, "questions": noul_questions(NEG, BORDERLINE, POSITIVE)}

    with pytest.raises(BudgetExceeded):
        cascade.post(body)

    # the fast answer was served and billed; the escalation was refused *before* dispatch, so the strong ledger is empty
    assert fast.summary()["states"] == {"completed": 1}
    assert strong.summary()["calls"] == 0 and strong.summary()["states"] == {}
    assert strong_inner.sent == [], "nothing may reach the strong provider once its budget refuses the call"
    assert len(fast_inner.sent) == 1
    # no partial merge is returned and the refusal never poisons the fast ledger
    fast.post({"state": {"clause": "y"}, "questions": {NEG: {"type": "noul", "instructions": "?"}}})
    assert fast.summary()["calls"] == 2 and fast.summary()["states"] == {"completed": 2}


def test_cascade_transport_forwards_tries_and_rejects_a_bad_radius():
    fast, strong = Stub("fast", "fast-1", {POSITIVE: .9}), Stub("strong", "strong-1", {POSITIVE: .9})
    with pytest.raises(ValueError):
        so.CascadeTransport(fast, strong, escalate_radius=.75)
    with pytest.raises(ValueError):
        so.CascadeTransport(fast, strong, escalate_radius=True)
    cascade = so.CascadeTransport(fast, strong, escalate_radius=0.0)
    cascade.post({"state": {"clause": "x"}, "questions": noul_questions(POSITIVE)}, tries=3)
    assert fast.calls == 1 and strong.calls == 1


def test_systemone_batches_a_cascade_at_the_tighter_backend_limit():
    fast = Stub("kev-local", "kev-latest", {})
    strong = Stub("tev", "tev-1", {})
    assert so.SystemOne(so.CascadeTransport(fast, strong)).max_questions == 16
    assert so.SystemOne(Stub("jev", "jev-1.14.0", {})).max_questions == 64
