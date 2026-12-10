"""Kev as a switchable System One backend for the defect detector: routing, pricing, ledger behaviour. No network."""
import pytest

from pipeline.eval import budget as b
from pipeline.eval.budget import BudgetExceeded, BudgetTransport
from pipeline.models import systemone as so
from pipeline.models.interfaces import BackendUnavailable


class Inner:
    def __init__(self, name, model, fail=None, usage_key="input_tokens"):
        self.name, self.model, self.fail, self.usage_key, self.calls = name, model, fail, usage_key, 0

    def post(self, body, tries):
        self.calls += 1
        if self.fail and self.calls in self.fail:
            raise self.fail[self.calls]
        return {"model": self.model, "answers": {}, "usage": {self.usage_key: 1000}}


def test_backends_registered():
    assert so.BACKENDS["kev"] == ("https://openrouter.ai/api/alpha/decisions", "OPENROUTER_API_KEY", "jaredpalmer/kev-4b")
    assert so.BACKENDS["kev-local"][0].endswith("/v1/systemone")
    assert set(so.DEFECT_BACKENDS) == {"jev", "kev", "kev-local"}


def test_kev_needs_openrouter_key_but_local_does_not(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("KEV_API_KEY", raising=False)
    with pytest.raises(BackendUnavailable, match="OPENROUTER_API_KEY"):
        so.get_client("kev")
    assert so.get_client("kev-local").name == "kev-local:kev-latest"


def test_kev_priced_like_jev_and_reports_backend(tmp_path):
    t = BudgetTransport(Inner("kev", "jaredpalmer/kev-4b", usage_key="prompt_tokens"), tmp_path / "l.sqlite", 1, max_calls=5)
    t.post({"state": "x", "questions": {"q": {}}})
    s = t.summary()
    assert s["backend"] == "kev:jaredpalmer/kev-4b" and s["reported_input_tokens"] == 1000
    assert s["estimated_usd"] == pytest.approx(1000 * .042 / 1e6)
    assert "openrouter.ai" in s["price_source"]


def test_unqualified_kev_model_refused(tmp_path):
    with pytest.raises(ValueError, match="not qualified"):
        BudgetTransport(Inner("kev", "jaredpalmer/kev-27b"), tmp_path / "l.sqlite", 1)


def test_local_kev_is_free_but_call_limited(tmp_path):
    t = BudgetTransport(Inner("kev-local", "kev-latest"), tmp_path / "l.sqlite", 1, max_calls=2)
    t.post({"state": "x", "questions": {}})
    t.post({"state": "y", "questions": {}})
    assert t.summary()["charged_or_reserved_usd"] == 0
    with pytest.raises(BudgetExceeded):
        t.post({"state": "z", "questions": {}})


def test_kev_rejected_request_fails_case_but_run_continues(tmp_path):
    inner = Inner("kev", "jaredpalmer/kev-4b", fail={1: so.RequestRejected("HTTP 400: context too long")})
    t = BudgetTransport(inner, tmp_path / "l.sqlite", 1, max_calls=5)
    with pytest.raises(so.RequestRejected):
        t.post({"state": "long", "questions": {"q": {}}})
    t.post({"state": "short", "questions": {"q": {}}})
    assert t.summary()["states"] == {"rejected": 1, "completed": 1}


def test_jev_still_halts_on_rejected_request(tmp_path):
    inner = Inner("jev", "jev-1.14.0", fail={1: so.RequestRejected("HTTP 400")})
    t = BudgetTransport(inner, tmp_path / "l.sqlite", 5, max_calls=5)
    with pytest.raises(so.RequestRejected):
        t.post({"state": "x", "questions": {"q": {}}})
    with pytest.raises(BudgetExceeded):
        t.post({"state": "y", "questions": {"q": {}}})


def test_make_client_rejects_unknown_backend(tmp_path):
    with pytest.raises(ValueError):
        b.make_client(1, tmp_path / "l.sqlite", 5, "scaledown-classify")


def test_cli_passes_backend(monkeypatch, tmp_path):
    from pipeline.eval import __main__ as cli
    seen = {}

    def fake(limit, ledger, max_calls, backend):
        seen["backend"] = backend
        raise SystemExit(0)
    monkeypatch.setattr(cli, "make_client", fake)
    with pytest.raises(SystemExit):
        cli.main(["run", "--cache", str(tmp_path), "--limit", "1", "--budget-usd", "1", "--backend", "kev"])
    assert seen["backend"] == "kev"


def test_kev_batches_16_questions_jev_64():
    """DefectDetector.ask batches by client.max_questions: SystemOne defaults to 64 (Jev), while
    Kev declares 16. The old expectation of 32 for Jev predated the 64-question default."""
    from pipeline.defects import DefectDetector

    class T:
        def __init__(self, name):
            self.name, self.model, self.sizes = name, "m", []

        def post(self, body):
            self.sizes.append(len(body["questions"]))
            return {"model": "m", "answers": {k: {} for k in body["questions"]}, "usage": {}}
    qs = {f"q{i}": {} for i in range(40)}
    for name, want in (("jev", [40]), ("kev", [16, 16, 8])):
        t = T(name)
        d = DefectDetector.__new__(DefectDetector)
        d.client = so.SystemOne(t)
        DefectDetector.ask(d, {"x": 1}, qs)
        assert t.sizes == want
