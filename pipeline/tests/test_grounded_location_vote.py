"""Location grounding: accepted(...) applied to the pooled mean of the samples. Ungrounded or a mean under the cut gives
None; invalid labels and empty samples raise."""
import pytest

from pipeline.defects import CUTS, accepted, pool

LABELS = {"c1", "c2", "missing_protection", "ungrounded"}
CUT = CUTS["location"]


def decide(sample):
    return accepted(sample, LABELS, {"ungrounded"}, CUT)


def loc(**probs):
    """A valid sample: the argmax label is the choice, unspecified labels get 0. Callers keep the probabilities summing to 1."""
    return {"choice": max(probs, key=probs.get), "probabilities": {k: probs.get(k, 0.0) for k in LABELS}}


def test_single_sample_at_or_above_the_cut_is_grounded():
    assert pool([loc(c1=.5, c2=.3, ungrounded=.2)], decide, None).decision == "c1"
    assert pool([loc(c1=.49, c2=.3, ungrounded=.21)], decide, None).decision is None


def test_ungrounded_is_none():
    assert pool([loc(ungrounded=.9, c1=.1)], decide, None).decision is None


def test_decision_is_taken_on_the_pooled_mean_not_per_sample():
    # Each sample passes alone (c1 at .55, .52, .34 is the choice of each sample where it leads), but the mean P(c1)
    # is about 0.47, under the cut, so the pooled decision is None.
    samples = [loc(c1=.55, c2=.25, ungrounded=.2), loc(c1=.52, c2=.3, ungrounded=.18), loc(c1=.34, c2=.26, missing_protection=.25, ungrounded=.15)]
    assert accepted(samples[0], LABELS, {"ungrounded"}, CUT) == "c1"
    out = pool(samples, decide, None)
    assert out.decision is None and out.answer["choice"] == "c1"
    assert out.answer["probabilities"]["c1"] == pytest.approx(.47)


def test_majority_missing_protection_is_grounded():
    samples = [loc(missing_protection=.9, ungrounded=.1), loc(missing_protection=.8, ungrounded=.2), loc(c1=.6, ungrounded=.4)]
    assert pool(samples, decide, None).decision == "missing_protection"


def test_invalid_label_raises():
    with pytest.raises(ValueError):
        pool([dict(loc(c1=1.0), choice="c9")], decide, None)
    with pytest.raises(ValueError):
        pool([{"choice": "c1", "probabilities": {"c1": 1.0, "c9": 0.0}}], decide, None)


def test_empty_samples_raise():
    with pytest.raises(ValueError, match="no samples to pool"):
        pool([], decide, None)
