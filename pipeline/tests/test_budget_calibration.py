"""Budget reservation calibration (INV-8): the bound must cover worst-case payloads without the old 1,000x
over-reservation, an unknown request must halt automatic dispatch, and provider usage outside the reservation fails closed.
"""
from __future__ import annotations

import sqlite3

import pytest

from pipeline.eval.budget import BudgetExceeded, BudgetTransport
from pipeline.eval.common import canonical


class _Transport:
    name, model = "jev", "jev-1.14.0"

    def __init__(self, *, used: int = 10, fail: BaseException | None = None):
        self.used, self.fail, self.calls = used, fail, 0

    def post(self, body, tries=1):
        assert tries == 1
        self.calls += 1
        if self.fail is not None:
            raise self.fail
        return {"model": self.model, "usage": {"input_tokens": self.used}}


def _ledger(transport: _Transport, path, limit=5.0, max_calls=60):
    return BudgetTransport(transport, path, limit, max_calls)


def _bound(path) -> int:
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT bound_tokens FROM calls ORDER BY id DESC LIMIT 1").fetchone()[0]


def _expected_bound(body: dict) -> int:
    raw_bytes = len(canonical(body))
    q_count = max(1, len(body.get("questions", {})))
    return max(8192, (raw_bytes + 4096) * 2 + q_count * 512)


def test_bound_covers_all_historical_and_worst_case_payloads(tmp_path):
    # A 10KB payload must no longer reserve the old ~$0.28: the bound is calibrated to the bytes actually sent.
    small = {"state": "x" * 10_000, "questions": {"q": {}}}
    transport = _Transport(used=5_000)
    budget = _ledger(transport, tmp_path / "small.sqlite")
    budget.post(small)
    summary = budget.summary()
    assert summary["reserved_upper_usd"] < 0.28
    assert summary["reserved_upper_usd"] < 0.02
    assert _bound(tmp_path / "small.sqlite") == _expected_bound(small)

    # 60KB x 64 questions is the dense worst case. It must reserve enough that a realistic usage never trips
    # used <= bound, and must not be secretly clamped back to the old 262k ceiling or an undersized floor.
    wide = {"state": "y" * 60_000, "questions": {f"q{i}": {} for i in range(64)}}
    wide_transport = _Transport(used=150_000)
    wide_budget = _ledger(wide_transport, tmp_path / "wide.sqlite")
    response = wide_budget.post(wide)  # must not raise RuntimeError("usage ... exceeds reservation")
    assert response["model"] == "jev-1.14.0"
    bound = _bound(tmp_path / "wide.sqlite")
    assert bound == _expected_bound(wide)
    assert bound >= 150_000  # enough headroom for the dense payload, with no artificial upper clamp
    assert wide_budget.summary()["reported_input_tokens"] == 150_000 <= bound
    assert wide_budget.summary()["reserved_upper_usd"] < 0.28


def test_uncertain_halts_dispatch(tmp_path):
    # A failed/unknown request poisons the ledger: every later automatic dispatch is refused before the network call.
    transport = _Transport(fail=TimeoutError("provider timed out"))
    budget = _ledger(transport, tmp_path / "unknown.sqlite")
    with pytest.raises(TimeoutError):
        budget.post({"state": "x", "questions": {}})
    assert budget.summary()["states"]["unknown"] == 1
    with pytest.raises(BudgetExceeded, match="unknown/failed request"):
        budget.post({"state": "y", "questions": {}})
    assert transport.calls == 1  # the second post never reached the transport


def test_usage_above_the_reservation_fails_closed(tmp_path):
    transport = _Transport(used=10**9)
    budget = _ledger(transport, tmp_path / "over.sqlite")
    with pytest.raises(RuntimeError, match="exceeds reservation"):
        budget.post({"state": "x", "questions": {}})
    assert budget.summary()["states"]["unknown"] == 1


def test_limit_halts_dispatch_before_calling_the_provider(tmp_path):
    transport = _Transport(used=10)
    budget = _ledger(transport, tmp_path / "limit.sqlite", limit=0.000001)
    with pytest.raises(BudgetExceeded, match="limit reached"):
        budget.post({"state": "x", "questions": {}})
    assert transport.calls == 0
