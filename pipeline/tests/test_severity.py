"""Severity bands: money at stake in a decision, judged by a System One Score; silver label = largest verbatim dollar figure."""
import pytest

from pipeline.link import severity as sv
from pipeline.tests.test_core import db  # noqa: F401


@pytest.mark.parametrize("s,v", [("$57,536.10", 57536.10), ("$1.2 million", 1.2e6), ("$ 3,000", 3000.0), ("US$2 billion", 2e9),
                                 ("$450 thousand", 450000.0)])
def test_dollars(s, v):
    assert sv.dollars(s) == pytest.approx(v)


def test_band_of_edges():
    assert [sv.band_of(x) for x in (0, 99_999.99, 100_000, 999_999, 1e6, 9_999_999, 1e7)] == [0, 0, 1, 1, 2, 2, 3]
    assert sv.band_of(None) is None


def test_excerpt_is_verbatim_head_and_tail():
    t = "A" * 50 + "B" * 50 + "C" * 50
    e = sv.excerpt(t, head=40, tail=30)
    assert e.startswith("A" * 40) and e.endswith("C" * 30) and len(e) < len(t)
    assert sv.excerpt("short", head=40, tail=30) == "short"


def test_silver_band_uses_largest_figure_or_none():
    assert sv.silver_band("claims $57,536.10 and later $1.5 million in costs") == 2
    assert sv.silver_band("no money mentioned") is None


class FakeClient:
    name = "fake:1"

    def __init__(self, score):
        self.s, self.calls = score, []

    def ask(self, state, questions):
        self.calls.append((state, questions))
        return {"stakes": {"type": "score", "score": self.s, "confidence": 0.7, "probabilities": {"0": 0.1, "1": 0.1, "2": 0.3, "3": 0.5}}}


def test_judge_rounds_score_to_band_and_sends_four_ordered_levels():
    c = FakeClient(2.4)
    r = sv.judge(c, "The appellant seeks $2.1 million.")
    assert r["band"] == 2 and r["score"] == 2.4 and r["confidence"] == 0.7 and r["model"] == "fake:1"
    q = c.calls[0][1]["stakes"]
    assert q["type"] == "score" and len(q["criteria"]) == 4 and q["criteria"] == sv.LEVELS


def test_write_and_latest_band_shows_in_review_queue(db):  # noqa: F811
    from api.repo import PgRepo
    from pipeline.link import propose
    from pipeline.tests.test_patterns import HashEmbedder
    from pipeline.tests.test_propose import FakeClient as LinkClient, _setup

    did = _setup(db)
    propose.propose(db, LinkClient(0.8), HashEmbedder(), [did], version=1, top=1, min_sim=0.0, size=200, stride=100)
    assert sv.run(db, FakeClient(0.9), [did]) == 1
    assert sv.run(db, FakeClient(3.0), [did]) == 1  # a newer judgement wins
    item = PgRepo(db, embedder=HashEmbedder()).review()[0]
    assert item["severity_band"] == sv.LABELS[3] and item["severity_confidence"] == pytest.approx(0.7)
    assert item["severity_uncertain"] is False
    low = FakeClient(1.5)
    low.ask = lambda s, q: {"stakes": {"type": "score", "score": 1.5, "confidence": 0.1}}
    sv.run(db, low, [did])
    assert PgRepo(db, embedder=HashEmbedder()).review()[0]["severity_uncertain"] is True
