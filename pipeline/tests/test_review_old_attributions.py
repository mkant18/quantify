"""Model review gate for old-graph attributions: strict verdict parsing, cache-first (0 paid calls on rerun), no model call for
rows that do not resolve, transient retries, and the cap."""
from __future__ import annotations

import json

import httpx
import pytest

from pipeline import spend
from pipeline.link import review_old_attributions as rv
from pipeline.tests.test_rebuild_graph import DECISION, good_conn, old_row

VERDICT = {"verdict": "approve", "role": "primary", "evidence_supports_link": True, "confidence": 0.9, "reason": "turns on it"}


@pytest.fixture(autouse=True)
def _gateway_env(monkeypatch):
    monkeypatch.setenv("EMBED_API_URL", "https://gateway.example/v1")
    monkeypatch.setenv("VERCEL_API_GATEWAY_KEY", "test-key")
    monkeypatch.setattr(spend, "retry_wait", lambda s: True)


class Transport:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def __call__(self, url, *, json, headers, timeout):
        self.calls.append((url, json))
        status, content = self.responses.pop(0)
        body = {"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))


def ok(v=VERDICT):
    return (200, "Here is my review:\n" + json.dumps(v))


@pytest.mark.parametrize("content", ["no json", json.dumps({**VERDICT, "verdict": "maybe"}), json.dumps({**VERDICT, "role": "x"}),
                                     json.dumps({**VERDICT, "evidence_supports_link": "yes"}), json.dumps({**VERDICT, "confidence": 2})])
def test_parse_verdict_rejects_anything_malformed(content):
    with pytest.raises(ValueError):
        rv.parse_verdict(content)


def test_parse_verdict_allows_a_missing_confidence():
    v = {k: x for k, x in VERDICT.items() if k != "confidence"}
    assert rv.parse_verdict(json.dumps(v))["confidence"] is None


def test_review_sends_clause_evidence_and_context_and_caches_the_verdict(tmp_path):
    cache = tmp_path / "reviews.json"
    t = Transport(ok())
    reviewer = rv.GatewayReviewer(transport=t)
    report = rv.review_old_attributions(good_conn(), [old_row()], reviewer=reviewer, cache_path=cache)
    assert report["counts"] == {"model_approved": 1} and report["paid_calls"] == 1
    url, payload = t.calls[0]
    assert url == "https://gateway.example/v1/chat/completions" and payload["model"] == rv.REVIEW_MODEL
    user = payload["messages"][1]["content"]
    assert DECISION[5:-5] in user and "clause text" in user and "PROPOSED ROLE: primary" in user
    p_in, p_out = spend.PRICES[(rv.PROVIDER, rv.REVIEW_MODEL)]
    assert report["usd"] == pytest.approx((1000 * p_in + 100 * p_out) / 1e6)
    # rerun: cache hit, no transport call, same verdict
    again = rv.review_old_attributions(good_conn(), [old_row()], reviewer=rv.GatewayReviewer(transport=Transport()), cache_path=cache)
    assert again["paid_calls"] == 0 and again["verdicts"] == report["verdicts"]
    offline = rv.review_old_attributions(good_conn(), [old_row()], reviewer=None, cache_path=cache)
    assert offline["counts"] == {"model_approved": 1}


def test_unresolvable_rows_are_never_sent_and_uncached_rows_stay_pending_offline(tmp_path):
    t = Transport()
    report = rv.review_old_attributions(good_conn(), [old_row(dispute_ref="asbca:OTHER")], reviewer=rv.GatewayReviewer(transport=t),
                                        cache_path=tmp_path / "c.json")
    assert t.calls == [] and report["rows"][0]["outcome"] == "unresolvable" and report["rows"][0]["reason"] == "dispute_not_found"
    pending = rv.review_old_attributions(good_conn(), [old_row()], reviewer=None, cache_path=tmp_path / "c.json")
    assert pending["counts"] == {"pending_review": 1} and pending["verdicts"] == {}


def test_rejection_is_recorded_and_not_approved(tmp_path):
    report = rv.review_old_attributions(good_conn(), [old_row()], reviewer=rv.GatewayReviewer(transport=Transport(ok({**VERDICT, "verdict": "reject", "role": "none"}))),
                                        cache_path=tmp_path / "c.json")
    assert report["counts"] == {"model_rejected": 1}
    assert not rv.approved(next(iter(report["verdicts"].values())))


def test_transient_failures_retry_and_permanent_ones_raise(tmp_path):
    t = Transport((503, "busy"), (429, "slow"), ok())
    report = rv.review_old_attributions(good_conn(), [old_row()], reviewer=rv.GatewayReviewer(transport=t), cache_path=tmp_path / "a.json")
    assert len(t.calls) == 3 and report["counts"] == {"model_approved": 1}
    with pytest.raises(RuntimeError, match="401"):
        rv.review_old_attributions(good_conn(), [old_row()], reviewer=rv.GatewayReviewer(transport=Transport((401, "no"))),
                                   cache_path=tmp_path / "b.json")


def test_cap_stops_paid_review(tmp_path):
    reviewer = rv.GatewayReviewer(transport=Transport(ok()), cap_usd=0.0)
    with pytest.raises(spend.AdmissionClosed):
        rv.review_old_attributions(good_conn(), [old_row()], reviewer=reviewer, cache_path=tmp_path / "c.json")
