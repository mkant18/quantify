"""Verification suite for the reliability redesign: seeded fuzzing of the decision kernel, an exhaustive walk of the
detector's discrete state chart against an independent oracle, determinism, and data-access guards."""
import itertools
import json
import random
from pathlib import Path

import pytest

from pipeline import defects
from pipeline.defects import (CUTS, GATE_LABELS, MAX_SAMPLES, RESAMPLE_RADIUS, THRESHOLD, DefectDetector, DefectInput,
                              accepted, decision_radius, defect_decision, gate_decision, mean_answer, pool, selected)
from pipeline.eval.common import canonical, clauses

ROOT = Path(__file__).resolve().parents[2]


def dist(labels, pick, p):
    labels = list(labels)
    rest = (1 - p) / (len(labels) - 1)
    return {"choice": pick, "probabilities": {l: (p if l == pick else rest) for l in labels}}


def random_answer(rng, labels):
    w = [rng.random() ** 3 for _ in labels]
    probs = {l: x / sum(w) for l, x in zip(labels, w)}
    return {"choice": max(labels, key=lambda l: (probs[l], l)), "probabilities": probs}


DECIDERS = {
    "gate": (GATE_LABELS, gate_decision),  # conservative None in kernel tests; the detector passes insufficient_context
    "location": (("c1", "c2", "c3", "missing_protection", "ungrounded"),
                 lambda a: accepted(a, {"c1", "c2", "c3", "missing_protection", "ungrounded"}, {"ungrounded"}, CUTS["location"])),
    "reason": (("rule_reason", "unsubstantiated"),
               lambda a: accepted(a, {"rule_reason", "unsubstantiated"}, {"unsubstantiated"}, CUTS["reason"])),
}


# --- decision kernel ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("stage", sorted(DECIDERS))
def test_pool_is_a_function_of_the_sample_multiset(stage):
    labels, decide = DECIDERS[stage]
    rng = random.Random(f"order-{stage}")
    for _ in range(400):
        samples = [random_answer(rng, labels) for _ in range(rng.randint(1, MAX_SAMPLES))]
        outs = {canonical(pool(list(p), decide, None).model_dump()) for p in itertools.permutations(samples)}
        assert len(outs) == 1


def test_noul_pool_is_order_invariant():
    rng = random.Random("order-noul")
    for _ in range(400):
        samples = [{"noul": rng.random()} for _ in range(rng.randint(1, MAX_SAMPLES))]
        assert len({canonical(pool(list(p), defect_decision, False).model_dump()) for p in itertools.permutations(samples)}) == 1


def test_one_sample_pool_is_the_single_sample_decision():
    rng = random.Random("single")
    for stage, (labels, decide) in DECIDERS.items():
        for _ in range(300):
            a = random_answer(rng, labels)
            assert pool([a], decide, None).decision == decide(a)


@pytest.mark.parametrize("stage", sorted(DECIDERS))
def test_no_perturbation_inside_the_radius_changes_a_decision(stage):
    """decision_radius is sound: any per-label shift smaller than it leaves the single-sample decision unchanged."""
    labels, decide = DECIDERS[stage]
    rng = random.Random(f"radius-{stage}")
    checked = 0
    while checked < 3000:
        a = random_answer(rng, labels)
        r = decision_radius(a)
        if r <= 1e-6:
            continue
        shifted = {l: min(1.0, max(0.0, p + rng.uniform(-r, r) * 0.999)) for l, p in a["probabilities"].items()}
        if abs(sum(shifted.values()) - 1) > .05:
            continue
        b = {"choice": max(labels, key=lambda l: (shifted[l], l)), "probabilities": shifted}
        assert decide(b) == decide(a), (a, b, r)
        checked += 1


def test_radius_is_sound_for_any_cut():
    rng = random.Random("radius-any-cut")
    labels = ("c1", "c2", "c3", "ungrounded")
    checked = 0
    while checked < 3000:
        cut = rng.uniform(.2, .8)
        decide = lambda a: accepted(a, set(labels), {"ungrounded"}, cut)  # noqa: E731
        a = random_answer(rng, labels)
        r = decision_radius(a, cut)
        if r <= 1e-6:
            continue
        shifted = {l: min(1.0, max(0.0, p + rng.uniform(-r, r) * 0.999)) for l, p in a["probabilities"].items()}
        if abs(sum(shifted.values()) - 1) > .05:
            continue
        assert decide({"choice": max(labels, key=lambda l: (shifted[l], l)), "probabilities": shifted}) == decide(a)
        checked += 1


def _single_label_answer(labels, pick, p):
    rest = (1 - p) / (len(labels) - 1)
    return {"choice": pick, "probabilities": {l: (p if l == pick else rest) for l in labels}}


class _FixedClient:
    """Answers every question (and every duplicate resample key) with the same fixed answer."""

    name = "fixed"
    max_questions = 64

    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def ask(self, state, questions):
        self.calls.append(set(questions))
        return {key: dict(self.answer) for key in questions}


STAGE_CUT_CASES = (
    ("applicability", "gate", GATE_LABELS, "assessable", gate_decision),
    ("applicability", "not_applicable", GATE_LABELS, "not_applicable", gate_decision),
    ("defect", "defect", None, None, defect_decision),
    ("evidence", "location", ("c1", "c2", "c3", "missing_protection", "ungrounded"), "c1",
     lambda a: accepted(a, {"c1", "c2", "c3", "missing_protection", "ungrounded"}, {"ungrounded"}, CUTS["location"])),
    ("evidence", "support", ("c1", "c2", "c3", "none"), "c1",
     lambda a: accepted(a, {"c1", "c2", "c3", "none"}, {"none"}, CUTS["support"])),
    ("evidence", "reason", ("rule_reason", "unsubstantiated"), "rule_reason",
     lambda a: accepted(a, {"rule_reason", "unsubstantiated"}, {"unsubstantiated"}, CUTS["reason"])),
    ("rule-selection", "select", ("r1", "r2", "several_distinct"), "r1",
     lambda a: accepted(a, {"r1", "r2", "several_distinct"}, {"several_distinct"}, CUTS["select"])),
)


def test_resampling_uses_the_cut_every_stage_decides_at():
    """ask_voted must resample at exactly the radius its stage's decider uses. A hardcoded 0.5 silently stops
    resampling (or resamples needlessly) as soon as one stage cut moves away from 0.5."""
    from pipeline.defects import _stage_config

    detector = DefectDetector(None)
    grid = [x / 20 for x in range(21)]
    for stage, cut_key, labels, pick, decide in STAGE_CUT_CASES:
        cut = CUTS[cut_key]
        cfg = _stage_config(stage)
        stage_radius = float(cfg["radius"])
        stage_max = int(cfg["max_samples"])
        for p in grid:
            if labels is not None and p < 1 / len(labels):
                continue  # the chosen label must remain a top label, or selected() rightly rejects the sample
            answer = {"noul": p} if labels is None else _single_label_answer(labels, pick, p)
            radius = decision_radius(answer, cut)
            expected = {f"q#{i}" for i in range(1, stage_max)} if radius < stage_radius else set()
            client = _FixedClient(answer)
            detector.client = client
            detector.ask_voted({}, {"q": {"type": "fixed"}}, {"q": (decide, None)}, stage)
            observed = client.calls[1] if len(client.calls) > 1 else set()
            assert observed == expected, (stage, cut_key, p, cut, radius)


def test_defect_threshold_pinned_at_half():
    """INV-2: score.py parity depends on the defect threshold never moving below 0.5."""
    assert THRESHOLD == 0.5 and CUTS["defect"] == 0.5


def test_noul_radius_is_distance_to_the_cut():
    for p in (0.0, 0.3, 0.45, 0.5, 0.62, 1.0):
        assert decision_radius({"noul": p}) == pytest.approx(abs(p - CUTS["defect"]))


def test_resample_radius_covers_measured_noise():
    calib = json.loads((ROOT / "docs/evidence/2026-12-11-phase3-val/noise-calibration.json").read_text())
    assert calib["n"] > 10000 and RESAMPLE_RADIUS >= calib["p99"]


def test_selected_rejects_a_choice_below_the_top_probability():
    with pytest.raises(ValueError):
        selected({"choice": "a", "probabilities": {"a": .3, "b": .7}}, {"a", "b"})


def test_mean_answer_breaks_probability_ties_by_label_not_arrival():
    a = {"choice": "a", "probabilities": {"a": .5, "b": .5}}
    b = {"choice": "b", "probabilities": {"a": .5, "b": .5}}
    assert mean_answer([a, b]) == mean_answer([b, a]) and mean_answer([a, b])["choice"] == "b"


def test_tied_gate_means_are_never_a_verdict():
    """Every pair of samples whose mean ties at the top: the gate stays insufficient_context unless all tied labels agree."""
    grid = [x / 20 for x in range(21)]
    for a, b in itertools.product(itertools.product(grid, repeat=2), repeat=2):
        samples = []
        for pa, pn in (a, b):
            pi = round(1 - pa - pn, 10)
            if pi < 0:
                break
            probs = {"assessable": pa, "not_applicable": pn, "insufficient_context": pi}
            samples.append({"choice": max(sorted(probs), key=lambda l: probs[l]), "probabilities": probs})
        else:
            m = mean_answer(samples)["probabilities"]
            if sorted(m.values())[-1] == sorted(m.values())[-2]:
                assert pool(samples, gate_decision, "insufficient_context").decision == "insufficient_context", samples


# --- exhaustive state chart --------------------------------------------------------------------------------------

TEXT = "1. Termination. Either party may terminate on notice.\n\n2. Payment. Fees are due within thirty days."
RULES = [
    {"id": "LEG", "basis": "legal", "families": ["warranty"], "question": "QLEG", "applicability": "a", "context_requirements": "c",
     "reason": "leg", "authority_ids": ["AUTH_NY"], "jurisdictions": ["NY"], "title": "Legal"},
    {"id": "BRF", "basis": "brief", "families": ["termination"], "question": "QBRF", "applicability": "a", "context_requirements": "c",
     "reason": "brf", "authority_ids": [], "jurisdictions": [], "title": "Brief"},
    {"id": "DRF", "basis": "drafting", "families": ["payment"], "question": "QDRF", "applicability": "a", "context_requirements": "c",
     "reason": "drf", "authority_ids": [], "jurisdictions": [], "title": "Drafting"},
]
GATE_CLASSES = [("assessable", .9), ("assessable", .55), ("not_applicable", .9), ("not_applicable", .55), ("insufficient_context", .9)]
NOUL_CLASSES = [.9, .55, .45, .1]
REASON_CLASSES = [("rule_reason", .9), ("unsubstantiated", .9), ("rule_reason", .52)]
LOCATION_CLASSES = [("c1", .9), ("missing_protection", .9), ("ungrounded", .9), ("c2", .45)]
SUPPORT_CLASSES = [("none", .9), ("c2", .9)]


@pytest.fixture(scope="module")
def registry(tmp_path_factory):
    root = tmp_path_factory.mktemp("reg")
    (root / "rules.json").write_text(json.dumps({"version": "t", "rules": RULES}), encoding="utf-8")
    (root / "authorities.json").write_text(json.dumps({"version": "t", "authorities": [
        {"id": "AUTH_NY", "jurisdiction": "NY", "title": "ny"}]}), encoding="utf-8")
    return root


class World:
    """Answers every question of a kind with one scripted class; records which pairs each stage assessed."""
    name = "fixture"

    def __init__(self, gate, noul, reason, location, support, fail_at=None):
        self.gate, self.noul, self.reason, self.location, self.support, self.fail_at = gate, noul, reason, location, support, fail_at
        self.asked = {"gate": set(), "noul": set(), "location": set()}

    def ask(self, state, questions):
        out = {}
        for k, q in questions.items():
            labels, text = list(q.get("criteria") or []), q["instructions"]
            if q["type"] == "noul":
                kind = "noul"
                rule = next(r["id"] for r in RULES if r["question"] in text)
                self.asked["noul"].add((rule, text.split("For target ")[1].split(",")[0]))
                out[k] = {"noul": self.noul}
            elif set(labels) == set(GATE_LABELS):
                kind = "gate"
                self.asked["gate"].add((text.split("Assess rule ")[1].split(" ")[0], text.split("ONLY for target ")[1].split(".")[0]))
                out[k] = dist(labels, *self.gate)
            elif "rule_reason" in labels:
                kind = "reason"
                out[k] = dist(labels, *self.reason)
            elif "none" in labels:
                kind = "support"
                out[k] = dist(labels, *self.support)
            elif "ungrounded" in labels:
                kind = "location"
                rid = text.split("defect ")[1].split(" ")[0]
                self.asked["location"].add((rid, text.split("attributed to target ")[1].split(":")[0]))
                out[k] = dist(labels, *self.location)
            else:
                kind = "select"
                out[k] = dist(labels, labels[0], .9)
            if kind == self.fail_at:
                raise RuntimeError("provider fault")
        return out


def oracle(rule, jurisdiction, brief, w):
    """Per-pair verdict before cross-rule selection/dedupe, straight from the plan's state chart."""
    if rule["basis"] == "legal" and jurisdiction not in rule["jurisdictions"]:
        return "insufficient_context" if not jurisdiction else "unsupported"
    if rule["basis"] == "brief" and not brief:
        return "insufficient_context"
    gate, p = w.gate
    if not (gate == "assessable" and p >= .5):
        return "absent" if gate == "not_applicable" and p >= .5 else "insufficient_context"
    if w.noul < .5:
        return "absent"
    # defects-2.5: TEXT holds no cross-clause conflict candidate, so a drafting positive is unscreened and needs the higher reason cut.
    reason_cut = .5 if rule["basis"] != "drafting" else defects.UNSCREENED_REASON_CUT
    if not (w.reason[0] == "rule_reason" and w.reason[1] >= reason_cut):
        return "absent"  # defects-2.7 REJECT_STATUS
    if w.location[0] == "ungrounded" or w.location[1] < .5:
        return "absent"
    return "present"


WORLDS = list(itertools.product(["", "NY", "CA"], ["", "a brief"], GATE_CLASSES, NOUL_CLASSES, REASON_CLASSES,
                                LOCATION_CLASSES, SUPPORT_CLASSES))


def test_state_chart_exhaustively(registry):
    parts = clauses(TEXT)
    assert len(parts) == 2
    spans = {(p["start"], p["end"]) for p in parts}
    det = DefectDetector(None, registry)
    seen_statuses = set()
    for jur, brief, *classes in WORLDS:
        w = World(*classes)
        det.client = w
        result = det.analyze(DefectInput(text=TEXT, brief=brief, jurisdiction=jur))
        assert result["status"] == "completed"
        got = {(f["rule_id"], f["clause_id"]): f for f in result["findings"]}
        assert len(got) == len(result["findings"]) == len(RULES) * len(parts)
        for rule in RULES:
            expected = oracle(rule, jur, brief, w)
            for part in parts:
                f = got[(rule["id"], part["id"])]
                seen_statuses.add(f["status"])
                if expected == "present":
                    # cross-rule selection and dedupe may only demote a model-established present to absent
                    assert f["status"] in ("present", "absent")
                else:
                    assert f["status"] == expected, (jur, brief, classes, rule["id"], f)
                if f["status"] in ("absent", "present"):
                    assert (rule["id"], part["id"]) in w.asked["gate"]
                if f["status"] == "present":
                    assert (rule["id"], part["id"]) in w.asked["noul"] and (rule["id"], part["id"]) in w.asked["location"]
                    assert f["probability"] >= .5 and f["evidence"]
                    assert all((s["start"], s["end"]) in spans for s in f["evidence"])
                    assert rule["basis"] != "legal" or f["authority_ids"] == ["AUTH_NY"]
    assert seen_statuses == {"present", "absent", "insufficient_context", "unsupported"}


@pytest.mark.parametrize("fail_at", ["gate", "noul", "location", "reason", "support", "select"])
def test_provider_fault_at_any_stage_never_leaves_unchecked_verdicts(registry, fail_at):
    det = DefectDetector(None, registry)
    for gate in GATE_CLASSES:
        w = World(gate, .9, ("rule_reason", .9), ("c1", .9), ("none", .9), fail_at=fail_at)
        det.client = w
        result = det.analyze(DefectInput(text=TEXT, brief="a brief", jurisdiction="NY"))
        for f in result["findings"]:
            if f["status"] in ("absent", "present"):
                assert (f["rule_id"], f["clause_id"]) in w.asked["gate"]
        if result["status"] == "error":
            assert not any(f["reason"].endswith("not assessed.") or f["status"] == "unsupported" for f in result["findings"])


def test_identical_answers_give_byte_identical_results(registry):
    det = DefectDetector(None, registry)
    outs = set()
    for _ in range(3):
        det.client = World(("assessable", .55), .55, ("rule_reason", .9), ("c1", .9), ("c2", .9))
        outs.add(canonical(det.analyze(DefectInput(text=TEXT, brief="a brief", jurisdiction="NY"))))
    assert len(outs) == 1


def test_router_never_asserts_a_verdict():
    rng = random.Random("router")
    det = DefectDetector(None)
    for _ in range(200):
        words = rng.sample("terminate payment fee warranty indemnify control merger arbitration confidential cap notice "
                           "lorem ipsum dolor sit amet".split(), rng.randint(1, 8))
        text = " ".join(words).capitalize() + "."
        doc = {"text": text, "brief": rng.choice(["", "keep notice"]), "jurisdiction": rng.choice(["", "NY", "CA", "TX"]),
               "facts": {}}
        findings, routed = det.route_rules(doc, clauses(text))
        assert {f["status"] for f in findings if f["reason"] != defects.FAMILY_SKIP_REASON} <= {"insufficient_context", "unsupported"}


# --- data-access guards ------------------------------------------------------------------------------------------

def test_no_cache_ever_recorded_holdout_access():
    caches = [p for p in (ROOT / ".cache").glob("**/holdout-access.jsonl")] if (ROOT / ".cache").exists() else []
    assert caches == []


def test_tune_runs_cannot_write_holdout_access(tmp_path):
    from pipeline.eval.__main__ import main
    with pytest.raises(SystemExit):
        main(["run", "--split", "holdout", "--cache", str(tmp_path)])
    assert not (tmp_path / "holdout-access.jsonl").exists()