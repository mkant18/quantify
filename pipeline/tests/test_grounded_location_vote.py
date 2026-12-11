"""Location grounding under adaptive voting: majority of per-sample decisions, not a cut on the pooled mean."""
import pytest

from pipeline.defects import CUTS, grounded_location

ALLOWED = {"c1", "c2", "missing_protection", "ungrounded"}


def s(choice, **probs):
    full = {k: 0.0 for k in ALLOWED}
    full.update(probs)
    rest = 1 - sum(full.values())
    full["ungrounded"] += rest  # keep each sample a valid distribution
    return {"choice": choice, "probabilities": full}


def test_single_sample_is_exactly_the_pre_adaptive_rule():
    assert grounded_location([s("c1", c1=0.6)], ALLOWED, CUTS["location"])[0] == "c1"
    assert grounded_location([s("c1", c1=0.49, c2=0.3)], ALLOWED, CUTS["location"]) is None
    assert grounded_location([s("ungrounded", ungrounded=0.9)], ALLOWED, CUTS["location"]) is None


def test_unanimous_location_is_grounded_even_when_pooled_mean_is_under_the_cut():
    # val B-0198 shape: c1 chosen 3/3, mean P(c1) 0.47 -- the old mean cut rejected it
    samples = [s("c1", c1=0.55, c2=0.25), s("c1", c1=0.52, c2=0.3), s("c1", c1=0.34, c2=0.26, missing_protection=0.25)]
    loc, mean = grounded_location(samples, ALLOWED, CUTS["location"])
    assert loc == "c1" and mean < CUTS["location"]


def test_needs_a_strict_majority_of_passing_samples():
    samples = [s("c1", c1=0.6), s("c1", c1=0.45, c2=0.4), s("c2", c2=0.7)]
    assert grounded_location(samples, ALLOWED, CUTS["location"]) is None  # 1 of 3 passes for c1, 1 of 3 for c2


def test_split_between_real_locations_is_not_grounded():
    assert grounded_location([s("c1", c1=0.6), s("c2", c2=0.6)], ALLOWED, CUTS["location"]) is None


def test_majority_missing_protection_is_grounded():
    samples = [s("missing_protection", missing_protection=0.8), s("missing_protection", missing_protection=0.7), s("c1", c1=0.6)]
    assert grounded_location(samples, ALLOWED, CUTS["location"])[0] == "missing_protection"


def test_invalid_sample_raises_instead_of_being_skipped():
    with pytest.raises(ValueError):
        grounded_location([s("c9", c1=0.6)], ALLOWED, CUTS["location"])
    with pytest.raises(ValueError):
        grounded_location([], ALLOWED, CUTS["location"])
