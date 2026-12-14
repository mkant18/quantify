"""Phase 2 Track C — property-based and state-chart verification suite for the stage-adaptive kernel and the
hybrid proof-carrying symbolic engine (Master Spec §2.2 + §3 Phase 2).

Zero network, zero cost, fully deterministic: every trial is seeded and every "model" is a scripted client.

Invariants under test
---------------------
INV-1  `model_state()` stays byte-identical; no proof/graph payload ever reaches a provider.
INV-2  `THRESHOLD`, `CUTS["defect"]` and `STAGE_CONFIG["defects"]["cut"]` pin the defect threshold at 0.50.
INV-3  Zero Silent Lies under `STAGE_CONFIG` escalation and `ProofCertificate` conflicts.
INV-5  `decision_radius_for` is sound for every stage predicate (10,000 seeded trials).
INV-6  Present findings keep verified original-text offsets while resampling happens.

Mandated tests (Master Spec §3 Phase 2, "CREATE pipeline/tests/test_stage_adaptive_kernel.py")
----------------------------------------------------------------------------------------------
  test_defect_threshold_pinned_at_half
  test_stage_config_structure_and_fingerprint
  test_radius_sound_for_all_stage_predicates
  test_state_chart_10000_worlds_with_stage_config_and_proof_conflicts
  test_symbolic_escalation_never_mutates_model_state
  test_clause_graph_transitive_closure
  test_verify_deterministic_claims_and_symbolic_disagrees
"""
from __future__ import annotations

import copy
import json
import math
import random
import re
import socket

import pytest
from pydantic import ValidationError

import pipeline.symbolic_verifiers as symbolic_verifiers
from pipeline import defects
from pipeline.defects import (CUTS, GATE_LABELS, THRESHOLD, DefectDetector, DefectInput, Pooled, STAGE_CONFIG,
                              accepted, assert_sound, decision_radius_for, defect_decision, model_state, selected)
from pipeline.eval.common import clauses, digest
from pipeline.symbolic_verifiers import (ClauseEdge, ClauseGraph, ProofCertificate, build_clause_graph,
                                         symbolic_disagrees, verify_deterministic_claims)

# --- Phase 2 stage table, exactly as pinned by the Master Spec -----------------------------------------------

STAGE_EXPECTED = {
    "applicability": {"radius": 0.10, "max_samples": 3, "cut": 0.50},
    "defects": {"radius": 0.15, "max_samples": 5, "cut": 0.50},
    "evidence_and_reason": {"radius": 0.22, "max_samples": 5, "cut": 0.50},
    "rule_selection": {"radius": 0.25, "max_samples": 7, "cut": 0.50},
}
MAX_STAGE_SAMPLES = max(int(cfg["max_samples"]) for cfg in STAGE_EXPECTED.values())
OUTCOMES = {"supports_defect", "contradicts_defect", "indeterminate"}
# Raw trace entries keep the production stage name; Phase 2 renames stages to the STAGE_CONFIG keys, older
# spellings stay valid aliases so a test never depends on which spelling a call site kept.
CANONICAL_STAGE = {
    "applicability": "applicability",
    "defect": "defects",
    "defects": "defects",
    "evidence": "evidence_and_reason",
    "evidence_and_reason": "evidence_and_reason",
    "rule-selection": "rule_selection",
    "rule_selection": "rule_selection",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """This suite must stay strictly $0.00: any outbound connection is a test failure, not a flake."""
    def refuse(*args, **kwargs):
        raise AssertionError("the stage-adaptive kernel tests must never touch the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


# --- shared helpers ------------------------------------------------------------------------------------------

def dist(labels, pick: str, p: float) -> dict:
    """A valid typed answer: `pick` at probability `p`, every other label sharing the rest."""
    labels = list(labels)
    rest = (1 - p) / (len(labels) - 1)
    return {"choice": pick, "probabilities": {label: (p if label == pick else rest) for label in labels}}


def random_dist(rng: random.Random, labels: list[str]) -> dict:
    """A seeded, non-degenerate label distribution whose `choice` is its top label."""
    weights = [rng.random() ** rng.choice((1, 3, 5)) for _ in labels]
    total = sum(weights)
    probabilities = {label: weight / total for label, weight in zip(labels, weights)}
    return {"choice": max(labels, key=lambda label: (probabilities[label], label)), "probabilities": probabilities}


class StubClient:
    """Minimal provider name for fingerprint tests; never called."""

    name = "stub"
    max_questions = 64

    def ask(self, state, questions):  # pragma: no cover - the fingerprint path never asks anything
        raise AssertionError("fingerprint tests must not ask the model")


class FixedClient:
    """Answers every question (and every duplicate resample key) with one scripted answer; records every batch."""

    name = "fixed"
    max_questions = 64

    def __init__(self, answer: dict):
        self.answer, self.calls, self.states = answer, [], []

    def ask(self, state, questions):
        self.states.append(state)
        self.calls.append(dict(questions))
        return {key: dict(self.answer) for key in questions}


# --- INV-2: the defect threshold may never move --------------------------------------------------------------

def test_defect_threshold_pinned_at_half():
    """INV-2 / `score.py` parity: 0.50 everywhere the defect stage could decide a verdict."""
    assert THRESHOLD == 0.5
    assert CUTS["defect"] == 0.5
    assert STAGE_CONFIG["defects"]["cut"] == 0.5
    assert all(float(config["cut"]) >= 0.5 for config in STAGE_CONFIG.values()), \
        "no stage cut may drop below the 0.50 parity threshold"


# --- stage table wiring and fingerprint ----------------------------------------------------------------------

def test_stage_config_structure_and_fingerprint(monkeypatch):
    """`STAGE_CONFIG` is the single source of truth for radius/max_samples/cut, the Pooled bound follows it,
    and the detector fingerprint changes whenever the table changes."""
    assert set(STAGE_CONFIG) == set(STAGE_EXPECTED)
    for stage, expected in STAGE_EXPECTED.items():
        config = STAGE_CONFIG[stage]
        assert {"radius", "max_samples", "cut"} <= set(config), (stage, config)
        assert (float(config["radius"]), int(config["max_samples"]), float(config["cut"])) == \
               (expected["radius"], expected["max_samples"], expected["cut"]), (stage, config)
    # Asymmetric resampling: later stages tolerate more noise before re-asking (and pay more samples for it).
    radii = [STAGE_CONFIG[stage]["radius"] for stage in STAGE_EXPECTED]
    assert radii == sorted(radii) and len(set(radii)) == len(radii), radii
    assert [int(STAGE_CONFIG[stage]["max_samples"]) for stage in STAGE_EXPECTED] == [3, 5, 5, 7]

    # `Pooled.samples_used` is bounded by the largest configured stage, not by a stale flat constant.
    assert MAX_STAGE_SAMPLES == 7
    assert Pooled(decision=None, answer={}, samples_used=MAX_STAGE_SAMPLES).samples_used == MAX_STAGE_SAMPLES
    with pytest.raises(ValidationError):
        Pooled(decision=None, answer={}, samples_used=MAX_STAGE_SAMPLES + 1)
    with pytest.raises(ValidationError):
        Pooled(decision=None, answer={}, samples_used=0)

    # The fingerprint is a pure function of the detector inputs ...
    baseline = DefectDetector(StubClient()).fingerprint
    assert DefectDetector(StubClient()).fingerprint == baseline
    # ... and it reflects STAGE_CONFIG: moving one radius must change the published fingerprint.
    moved = {stage: dict(config) for stage, config in STAGE_CONFIG.items()}
    moved["defects"]["radius"] = float(moved["defects"]["radius"]) - 0.01
    monkeypatch.setattr(defects, "STAGE_CONFIG", moved)
    assert DefectDetector(StubClient()).fingerprint != baseline


# --- INV-5: decision_radius_for soundness --------------------------------------------------------------------

def test_decision_radius_for_is_the_exact_distance_to_every_active_boundary():
    """The radius is the minimum L-infinity distance to the cut, to the argmax flip, and to the reject margin."""
    # `noul` (defects) answers are decided only by the cut.
    assert decision_radius_for({"noul": 0.62}, cut=0.5) == pytest.approx(0.12)
    assert decision_radius_for({"noul": 0.35}, cut=0.5) == pytest.approx(0.15)
    assert decision_radius_for({"noul": 0.5}, cut=0.5) == pytest.approx(0.0)

    # Choice answers: the cut, half the lead over the runner-up, and half the gap to the reject margin all bind.
    answer = {"choice": "top", "probabilities": {"top": 0.90, "second": 0.05, "ungrounded": 0.05}}
    assert decision_radius_for(answer, cut=0.5) == pytest.approx(0.4)  # min(|0.90 - 0.50|, (0.90 - 0.05) / 2)
    assert decision_radius_for(answer, cut=0.5, reject_label="ungrounded", reject_margin=0.5) == pytest.approx(0.175)
    assert decision_radius_for(answer, cut=0.5, reject_label="ungrounded", reject_margin=0.0) >= 0.0


RADIUS_KINDS = (2, 3, 4, 6, 12)
RADIUS_CUTS = (0.35, 0.45, 0.50, 0.60)
RADIUS_MARGINS = (0.0, 0.10, 0.15, 0.25)
RADIUS_REJECT = "ungrounded"


def _accepted_predicate(labels, cut):
    allowed = set(labels)
    return lambda answer: accepted(answer, allowed, {RADIUS_REJECT}, cut)


def _margin_predicate(labels, cut, reject_margin):
    """The Phase 3 `accepted_location` shape: cut + explicit ungrounded margin (Phase 2 already sizes for it)."""
    allowed = set(labels)

    def decide(answer):
        label, top = selected(answer, allowed)
        if label == RADIUS_REJECT:
            return None
        return label if top >= cut and (top - answer["probabilities"][RADIUS_REJECT]) >= reject_margin else None

    return decide


def _perturb(rng: random.Random, answer: dict, radius: float):
    """A valid probability-vector perturbation with every |delta| < radius and sum(delta) == 0 (or None)."""
    probabilities = answer["probabilities"]
    labels = list(probabilities)
    cap = radius * 0.49  # keep every coordinate strictly inside the radius even after the sum-zero projection
    low = {label: max(-cap, -0.999 * probabilities[label]) for label in labels}
    high = {label: min(cap, 0.999 * (1.0 - probabilities[label])) for label in labels}
    deltas = {label: rng.uniform(low[label], high[label]) for label in labels}
    for _ in range(16):  # project the deltas onto sum == 0 without leaving [low, high] or the radius
        residual = sum(deltas.values())
        if abs(residual) < 1e-12:
            break
        free = [label for label in labels
                if (residual > 0 and deltas[label] > low[label] + 1e-15)
                or (residual < 0 and deltas[label] < high[label] - 1e-15)]
        if not free:
            return None
        share = residual / len(free)
        for label in free:
            deltas[label] = min(high[label], max(low[label], deltas[label] - share))
    if abs(sum(deltas.values())) > 1e-9 or any(abs(delta) >= radius for delta in deltas.values()):
        return None
    moved = {label: probabilities[label] + deltas[label] for label in labels}
    if any(p < 0.0 or p > 1.0 for p in moved.values()):
        return None
    return {"choice": max(labels, key=lambda label: (moved[label], label)), "probabilities": moved}


def test_radius_sound_for_all_stage_predicates():
    """INV-5: 10,000 seeded trials across K-way label sets, arbitrary cuts and reject margins.

    Any L-infinity probability perturbation strictly inside
    `decision_radius_for(answer, cut=..., reject_label=..., reject_margin=...)` must leave the stage's exact
    decision predicate unchanged (label identity, not just present/absent).
    """
    rng = random.Random("phase2-inv5-decision-radius")
    trials = checked = 0
    for trials in range(1, 10_001):
        k = RADIUS_KINDS[trials % len(RADIUS_KINDS)]
        cut = RADIUS_CUTS[(trials // len(RADIUS_KINDS)) % len(RADIUS_CUTS)]
        margin = RADIUS_MARGINS[(trials // (len(RADIUS_KINDS) * len(RADIUS_CUTS))) % len(RADIUS_MARGINS)]
        labels = [f"c{index}" for index in range(k - 1)] + [RADIUS_REJECT]
        assert len(labels) == k

        answer = random_dist(rng, labels)
        radius = decision_radius_for(answer, cut=cut, reject_label=RADIUS_REJECT, reject_margin=margin)
        assert math.isfinite(radius) and radius >= 0.0, (answer, cut, margin, radius)
        if radius <= 1e-9:
            continue  # already on a boundary: no strictly-inside perturbation exists

        moved = _perturb(rng, answer, radius)
        if moved is None:
            continue
        accepted_before, accepted_after = _accepted_predicate(labels, cut), _accepted_predicate(labels, cut)
        assert accepted_after(moved) == accepted_before(answer), (answer, moved, radius, cut, margin)
        if margin > 0.0:
            margin_before, margin_after = _margin_predicate(labels, cut, margin), _margin_predicate(labels, cut, margin)
            assert margin_after(moved) == margin_before(answer), (answer, moved, radius, cut, margin)
        checked += 1
    assert trials == 10_000
    assert checked >= 9_500, f"only {checked} perturbations exercised the radius"


# --- ask_voted: STAGE_CONFIG-driven, single-batch escalation -------------------------------------------------

def test_ask_voted_batches_every_stage_resample_into_one_call():
    """One initial call, plus at most ONE batched resample of `k#1..k#(m-1)` for the union of radius- and
    proof-escalated keys — never `max_samples - 1` sequential calls (Phase 2 forbidden shortcut 4)."""
    detector = DefectDetector(None)
    keys = ["qa", "qb", "qc"]
    questions = {key: {"type": "fixed"} for key in keys}
    safe = {"noul": 0.95}  # 0.45 from the 0.50 cut: outside every stage radius

    for stage, expected in STAGE_EXPECTED.items():
        samples = int(expected["max_samples"])
        radius = float(expected["radius"])
        deciders = {key: (defect_decision, False) for key in keys}

        # (a) every key sits inside the stage radius: one batched resample for all of them.
        detector.client = FixedClient({"noul": 0.52})
        answers, runs = detector.ask_voted({}, questions, deciders, stage,
                                           radius_fns={key: (lambda answer: 0.01) for key in keys})
        assert len(detector.client.calls) == 2, stage
        assert set(detector.client.calls[1]) == {f"{key}#{i}" for key in keys for i in range(1, samples)}
        assert all(answer.samples_used == samples for answer in answers.values())
        assert len(runs) == 2

        # (b) comfortably outside the radius, but a ProofCertificate conflict forces exactly one extra batch.
        detector.client = FixedClient(safe)
        answers, _ = detector.ask_voted({}, questions, deciders, stage,
                                        radius_fns={key: (lambda answer: radius * 2.0) for key in keys},
                                        escalate_keys={"qb"})
        assert len(detector.client.calls) == 2, stage
        assert set(detector.client.calls[1]) == {f"qb#{i}" for i in range(1, samples)}
        assert answers["qb"].samples_used == samples
        assert answers["qa"].samples_used == answers["qc"].samples_used == 1

        # (c) nothing borderline and no conflict: a single HTTP call.
        detector.client = FixedClient(safe)
        answers, _ = detector.ask_voted({}, questions, deciders, stage,
                                        radius_fns={key: (lambda answer: radius * 2.0) for key in keys})
        assert len(detector.client.calls) == 1, stage
        assert all(answer.samples_used == 1 for answer in answers.values())

        # (d) the stage's own radius is the escalation threshold, not the retired flat RESAMPLE_RADIUS.
        for factor, expected_calls in ((0.99, 2), (1.01, 1)):
            detector.client = FixedClient(safe)
            detector.ask_voted({}, {"qa": {"type": "fixed"}}, {"qa": (defect_decision, False)}, stage,
                               radius_fns={"qa": (lambda answer, factor=factor: radius * factor)})
            assert len(detector.client.calls) == expected_calls, (stage, factor)


# --- 10,000-world state chart: escalation soundness under STAGE_CONFIG + proof conflicts ---------------------

CHART_TEXT = (
    "1. Termination. Either party may terminate for convenience on thirty (30) days' written notice.\n\n"
    "2. Payment. Fees are due within thirty (30) days after receipt, and aggregate liability shall not exceed $250,000."
)
CHART_BRIEF = "Termination for convenience requires at least sixty (60) days prior written notice. Liability shall not exceed $500,000."
CHART_RULES = [
    {"id": "RKALPHA", "basis": "brief", "families": ["termination"], "question": "QALPHA question", "applicability": "a",
     "context_requirements": "c", "reason": "alpha reason", "authority_ids": [], "jurisdictions": [], "title": "Alpha"},
    {"id": "RKBETA", "basis": "brief", "families": ["liability"], "question": "QBETA question", "applicability": "a",
     "context_requirements": "c", "reason": "beta reason", "authority_ids": [], "jurisdictions": [], "title": "Beta"},
    {"id": "RKGAMMA", "basis": "legal", "families": ["warranty"], "question": "QGAMMA question", "applicability": "a",
     "context_requirements": "c", "reason": "gamma reason", "authority_ids": ["AUTH_NY"], "jurisdictions": ["NY"],
     "title": "Gamma"},
]
RULE_MARKERS = {"RKALPHA": "QALPHA", "RKBETA": "QBETA", "RKGAMMA": "QGAMMA"}
CLAUSE_IDS = ("c1", "c2")

GATE_CLASSES = [("assessable", .9), ("assessable", .55), ("not_applicable", .9), ("not_applicable", .55),
                ("insufficient_context", .9)]
NOUL_CLASSES = [.9, .55, .48, .1]
REASON_CLASSES = [("rule_reason", .9), ("unsubstantiated", .9), ("rule_reason", .52)]
LOCATION_CLASSES = [("c1", .9), ("c2", .9), ("missing_protection", .9), ("ungrounded", .9), ("c1", .45)]
SUPPORT_CLASSES = [("none", .9), ("c2", .9), ("c1", .45)]
# Worlds with a forced proof conflict start from answers that no radius would resample, so any escalation
# observed there can only come from the symbolic escalate_keys.
SAFE_CLASSES = (("assessable", .9), .9, ("rule_reason", .9), ("c1", .9), ("none", .9))


@pytest.fixture(scope="module")
def chart_registry(tmp_path_factory):
    root = tmp_path_factory.mktemp("stage-adaptive-kernel-registry")
    (root / "rules.json").write_text(json.dumps({"version": "t", "rules": CHART_RULES}), encoding="utf-8")
    (root / "authorities.json").write_text(json.dumps({"version": "t", "authorities": [
        {"id": "AUTH_NY", "jurisdiction": "NY", "title": "ny"}]}), encoding="utf-8")
    return root


def _pair_from(instructions: str):
    """Recover (rule_id, clause_id) from any stage's instructions, independent of exact prompt wording."""
    rule_id = next((rule for rule, marker in RULE_MARKERS.items() if rule in instructions or marker in instructions), None)
    clause_id = next((cid for cid in CLAUSE_IDS if re.search(rf"\b{cid}\b", instructions)), None)
    return rule_id, clause_id


class ChartWorld:
    """Scripted provider: one answer class per question kind, recording every batch, stage and asked pair."""

    name = "chart"
    max_questions = 64

    def __init__(self, gate, noul, reason, location, support, select=0.9):
        self.gate, self.noul, self.reason = gate, noul, reason
        self.location, self.support, self.select = location, support, select
        self.calls: list[tuple[str, tuple[str, ...]]] = []
        self.states: list[dict] = []
        self.questions: dict[tuple[str, str], dict] = {}
        self.asked_pairs: set[tuple[str, str]] = set()

    @staticmethod
    def _stage(questions: dict) -> str:
        values = list(questions.values())
        if any(question.get("type") == "noul" for question in values):
            return "defects"
        if any(set(question.get("criteria") or []) == set(GATE_LABELS) for question in values):
            return "applicability"
        if any(key.startswith("select_") for key in questions):
            return "rule_selection"
        return "evidence_and_reason"

    def ask(self, state, questions):
        self.states.append(state)
        stage = self._stage(questions)
        self.calls.append((stage, tuple(sorted(questions))))
        for key, question in questions.items():
            self.questions[(stage, key)] = question
        out = {}
        for key, question in questions.items():
            labels = list(question.get("criteria") or [])
            if question["type"] == "noul":
                self.asked_pairs.add(_pair_from(question["instructions"]))
                out[key] = {"noul": self.noul}
            elif set(labels) == set(GATE_LABELS):
                self.asked_pairs.add(_pair_from(question["instructions"]))
                out[key] = dist(labels, *self.gate)
            elif "rule_reason" in labels:
                out[key] = dist(labels, *self.reason)
            elif "none" in labels:
                out[key] = dist(labels, *self.support)
            elif "ungrounded" in labels:
                out[key] = dist(labels, *self.location)
            else:  # rule selection: any top label is a legal pick
                out[key] = dist(labels, labels[0], self.select)
        return out


def _patch_symbolic_disagrees(monkeypatch, fake) -> int:
    """Replace every binding of `symbolic_disagrees` (module attribute, or `from ... import` alias)."""
    original = symbolic_verifiers.symbolic_disagrees
    patched = 0
    for module in (defects, symbolic_verifiers):
        for name, value in list(vars(module).items()):
            if value is original or name == "symbolic_disagrees":
                monkeypatch.setattr(module, name, fake)
                patched += 1
    monkeypatch.setattr(symbolic_verifiers, "symbolic_disagrees", fake, raising=False)
    monkeypatch.setattr(defects, "symbolic_disagrees", fake, raising=False)
    return patched


def test_state_chart_10000_worlds_with_stage_config_and_proof_conflicts(chart_registry, monkeypatch):
    """10,000 deterministic worlds walk the whole stage-adaptive state chart.

    Properties, in every world:
      * `assert_sound` accepts a completed result, and no `present`/`absent` verdict exists for a pair no model
        was asked about (INV-3) — a `ProofCertificate` can never stand in for a model answer;
      * each stage makes at most 2 HTTP calls: 1 initial + at most 1 *batched* resample of `k#1..k#(m-1)`;
      * pooled `samples_used` is 1 or exactly that stage's `max_samples`;
      * a forced ProofCertificate conflict resamples even when no radius is borderline.
    """
    detector = DefectDetector(None, chart_registry)
    parts = clauses(CHART_TEXT)
    assert len(parts) == 2
    spans = {(part["start"], part["end"]) for part in parts}

    conflict = {"on": False}
    assert _patch_symbolic_disagrees(monkeypatch, lambda *args, **kwargs: bool(conflict["on"])) >= 1
    rng = random.Random("phase2-inv3-stage-adaptive-state-chart")

    statuses, conflict_worlds = set(), 0
    for world_index in range(10_000):
        proof_conflict = world_index % 8 == 0
        conflict["on"] = proof_conflict
        if proof_conflict:
            # Safe answers plus a fully routed document, so any resample can only be the symbolic escalation.
            classes, brief, jurisdiction = SAFE_CLASSES, CHART_BRIEF, "NY"
        else:
            classes = (rng.choice(GATE_CLASSES), rng.choice(NOUL_CLASSES), rng.choice(REASON_CLASSES),
                       rng.choice(LOCATION_CLASSES), rng.choice(SUPPORT_CLASSES))
            brief = CHART_BRIEF if world_index % 5 else ""
            jurisdiction = "NY" if world_index % 3 else ("CA" if world_index % 7 == 1 else "")
        world = ChartWorld(*classes)
        detector.client = world
        result = detector.analyze(DefectInput(text=CHART_TEXT, brief=brief, jurisdiction=jurisdiction))
        statuses.add(result["status"])
        assert result["status"] == "completed", (world_index, classes, result["findings"][:2])
        assert result["threshold"] == 0.5

        # --- one finding per rule x clause, and never a verdict nothing answered (INV-3) ----------------
        findings = result["findings"]
        keys = [(finding["rule_id"], finding["clause_id"]) for finding in findings]
        assert len(keys) == len(set(keys)) == len(CHART_RULES) * len(parts), world_index
        assert_sound(findings, world.asked_pairs, detector.rules, parts, CHART_TEXT)
        for finding in findings:
            if finding["status"] in ("absent", "present"):
                assert (finding["rule_id"], finding["clause_id"]) in world.asked_pairs, (world_index, finding)
            if finding["status"] == "absent":
                assert finding.get("probability") is None or finding["probability"] < THRESHOLD
            if finding["status"] == "present":
                assert finding["probability"] >= THRESHOLD and finding["evidence"], finding
                assert all((span["start"], span["end"]) in spans for span in finding["evidence"])

        # --- per-stage HTTP budget: 1 initial call + at most 1 batched duplicate call --------------------
        by_stage: dict[str, list[tuple[str, ...]]] = {}
        for stage, batch in world.calls:
            by_stage.setdefault(stage, []).append(batch)
        # Phase 0: a resample larger than max_questions is split exactly like the first pass, so no request exceeds the
        # limit. The "one batched resample" contract is about the logical batch, so merge its chunks before checking it.
        for stage, batches in list(by_stage.items()):
            assert all(len(batch) <= world.max_questions for batch in batches), (world_index, stage, [len(b) for b in batches])
            initial = tuple(k for batch in batches if all("#" not in k for k in batch) for k in batch)
            resample = tuple(k for batch in batches if any("#" in k for k in batch) for k in batch)
            by_stage[stage] = [initial] + ([resample] if resample else [])
        for stage, batches in by_stage.items():
            # One initial call plus at most ONE batched resample of `k#1..k#(m-1)` (Phase 2 forbidden
            # shortcut 4: never `max_samples - 1` sequential calls, never one call per escalated key).
            assert len(batches) <= 2, (world_index, stage, batches)
            stage_samples = int(STAGE_CONFIG[stage]["max_samples"])
            first_batch = batches[0]
            assert all("#" not in key for key in first_batch), (world_index, stage, first_batch)
            if len(batches) == 2:
                duplicates: dict[str, set[int]] = {}
                for key in batches[1]:
                    base, separator, index = key.partition("#")
                    assert separator == "#" and index.isdigit(), (world_index, stage, key)
                    duplicates.setdefault(base, set()).add(int(index))
                assert set(duplicates) <= set(first_batch), (world_index, stage, duplicates)
                for base, indexes in duplicates.items():
                    assert indexes == set(range(1, stage_samples)), (world_index, stage, base, indexes)
                assert len(batches[1]) == len(duplicates) * (stage_samples - 1), (world_index, stage, batches[1])

        # --- pooled sample counts come from STAGE_CONFIG, and match the observed batches ---------------
        for entry in result["raw"]:
            stage = CANONICAL_STAGE.get(entry.get("stage"))
            if stage is None:
                continue
            stage_samples = int(STAGE_CONFIG[stage]["max_samples"])
            for key, answer in (entry.get("answers") or {}).items():
                if not isinstance(answer, dict) or "samples_used" not in answer:
                    continue
                assert answer["samples_used"] in (1, stage_samples), (world_index, stage, key, answer["samples_used"])
                if answer["samples_used"] > 1:
                    assert len(by_stage.get(stage, [])) == 2, (world_index, stage, key)

        # --- ProofCertificate conflicts escalate without any borderline radius -------------------------
        if proof_conflict:
            conflict_worlds += 1
            assert any(len(batches) == 2 for batches in by_stage.values()), (world_index, world.calls)
            for stage, batches in by_stage.items():
                if len(batches) != 2:
                    continue
                stage_samples = int(STAGE_CONFIG[stage]["max_samples"])
                for base in {key.partition("#")[0] for key in batches[1]}:
                    entry_samples = [answer["samples_used"]
                                     for entry in result["raw"] if CANONICAL_STAGE.get(entry.get("stage")) == stage
                                     for key, answer in (entry.get("answers") or {}).items()
                                     if key == base and isinstance(answer, dict) and "samples_used" in answer]
                    assert entry_samples == [stage_samples], (world_index, stage, base, entry_samples)

    assert statuses == {"completed"}
    assert conflict_worlds == 1_250


def test_real_proof_conflict_resamples_the_defects_stage_without_a_borderline_radius(chart_registry):
    """End-to-end wiring: a genuine `ProofCertificate` that contradicts the model's first answer escalates the
    defects stage on its own. Every scripted answer is comfortably outside its stage radius, so the one batched
    resample can only come from the certificate — never a stub, never a monkeypatch."""
    detector = DefectDetector(None, chart_registry)
    parts = clauses(CHART_TEXT)
    document = {"text": CHART_TEXT, "brief": CHART_BRIEF, "jurisdiction": "NY", "facts": {}}
    notice_rule = next(rule for rule in detector.rules if "termination" in rule["families"])
    certificates = verify_deterministic_claims(document, parts, notice_rule, parts[0])
    assert any(cert.outcome == "supports_defect" for cert in certificates), \
        "the 30-day clause against the 60-day brief must be a deterministic supports_defect proof"

    # A confident negative answer: 0.1 is 0.40 from the cut, far outside the 0.15 defects-stage radius.
    assert decision_radius_for({"noul": 0.1}, cut=STAGE_CONFIG["defects"]["cut"]) > STAGE_CONFIG["defects"]["radius"]
    world = ChartWorld(("assessable", .9), .1, ("rule_reason", .9), ("c1", .9), ("none", .9))
    detector.client = world
    result = detector.analyze(DefectInput(text=CHART_TEXT, brief=CHART_BRIEF, jurisdiction="NY"))
    assert result["status"] == "completed", result["findings"][:3]

    by_stage: dict[str, list[tuple[str, ...]]] = {}
    for stage, batch in world.calls:
        by_stage.setdefault(stage, []).append(batch)
    # No other stage may have a borderline answer, so only the proof conflict can resample anything.
    assert all(len(batches) == 1 for stage, batches in by_stage.items() if stage != "defects"), by_stage
    defects_batches = by_stage.get("defects", [])
    defects_samples = int(STAGE_CONFIG["defects"]["max_samples"])
    assert len(defects_batches) == 2, ("a ProofCertificate conflict must trigger exactly one batched resample",
                                      world.calls)
    first_batch, resample = defects_batches
    escalated: dict[str, set[int]] = {}
    for key in resample:
        base, separator, index = key.partition("#")
        assert separator == "#" and index.isdigit(), key
        escalated.setdefault(base, set()).add(int(index))
    assert escalated, "the resample batch must carry duplicate keys"
    assert set(escalated) <= set(first_batch), escalated
    for base, indexes in escalated.items():
        assert indexes == set(range(1, defects_samples)), (base, indexes)
    # The escalated pair is the one whose clause contradicts the brief.
    escalated_pairs = {_pair_from(world.questions[("defects", base)]["instructions"])
                       for base in escalated if ("defects", base) in world.questions}
    assert (notice_rule["id"], parts[0]["id"]) in escalated_pairs, escalated_pairs
    for finding in result["findings"]:
        if finding["status"] == "present":
            assert finding["probability"] >= THRESHOLD and finding["evidence"]
        if (finding["rule_id"], finding["clause_id"]) in escalated_pairs:
            # The conflicting certificate only forces more samples; the verdict still comes from the model.
            assert finding["status"] != "present", finding
            assert finding.get("probability") is None or finding["probability"] < THRESHOLD, finding


# --- INV-1: symbolic proofs never reach (or mutate) the model-visible state ---------------------------------

MODEL_TEXT = ("1. Termination. Either party may terminate for convenience on thirty (30) days' written notice.\n\n"
              "2. Liability. Aggregate liability shall not exceed $250,000.")
MODEL_BRIEF = "Termination for convenience requires at least sixty (60) days prior written notice. Liability shall not exceed $500,000."
MODEL_RULE = {"id": "RKALPHA", "basis": "brief", "families": ["termination"], "question": "QALPHA question",
              "applicability": "a", "context_requirements": "c", "reason": "alpha reason", "authority_ids": [],
              "jurisdictions": []}
FORBIDDEN_STATE_KEYS = {
    "symbolic_checks", "proofs", "proof", "graph", "clause_graph", "clause_edges", "proof_certificates",
    "verification_proofs", "symbolic_disagrees", "escalate_keys", "closure", "fenced_text", "document_notice",
}


def _all_keys(value) -> set[str]:
    """Every dict key anywhere in a (possibly nested) JSON-shaped value."""
    keys: set[str] = set()
    if isinstance(value, dict):
        keys |= set(value)
        for child in value.values():
            keys |= _all_keys(child)
    elif isinstance(value, (list, tuple, set)):
        for child in value:
            keys |= _all_keys(child)
    return keys


def test_symbolic_escalation_never_mutates_model_state(chart_registry):
    """INV-1: `model_state()` is a pure function, symbolic proofs stay outside it, and no proof/graph payload
    is ever visible to a provider — before or after `verify_deterministic_claims`, the `ClauseGraph`, or a full
    `DefectDetector.analyze()` run."""
    document = {"text": MODEL_TEXT, "brief": MODEL_BRIEF, "jurisdiction": "NY", "facts": {}, "client_side": ""}
    parts = clauses(MODEL_TEXT)
    authorities = [{"id": "AUTH_NY", "jurisdiction": "NY", "title": "ny"}]
    snapshot = copy.deepcopy((document, parts, authorities))

    def state_digest() -> str:
        return digest(model_state(copy.deepcopy(document), copy.deepcopy(parts), copy.deepcopy(authorities)))

    before = state_digest()
    graph = build_clause_graph(copy.deepcopy(parts))
    assert isinstance(graph, ClauseGraph)
    certificates = []
    for part in parts:
        certificates += verify_deterministic_claims(copy.deepcopy(document), copy.deepcopy(parts), MODEL_RULE, part)
    assert certificates and all(isinstance(cert, ProofCertificate) for cert in certificates)
    for cert in certificates:  # reasoning over certificates must not touch the provider payload either
        symbolic_disagrees([cert], {"choice": "no", "probabilities": {"no": 0.9, "yes": 0.1}}, "defects")
    assert state_digest() == before
    assert (document, parts, authorities) == snapshot, "symbolic extraction mutated its own inputs"

    # Full analyze: every state handed to the provider is exactly the baseline model_state, byte for byte.
    world = ChartWorld(*SAFE_CLASSES)
    detector = DefectDetector(world, chart_registry)
    payload = DefectInput(text=MODEL_TEXT, brief=MODEL_BRIEF, jurisdiction="NY")
    document_model = payload.model_dump()
    applicable = [authority for authority in detector.authorities["authorities"]
                  if authority.get("jurisdiction") == document_model["jurisdiction"]]
    baseline = digest(model_state(document_model, clauses(document_model["text"]), applicable))

    result = detector.analyze(payload)
    assert result["status"] == "completed"
    assert world.states, "the detector never asked the model"
    for state in world.states:
        assert digest(state) == baseline, "analyze() sent a state that is not the pinned model_state"
        assert set(state) == {"text", "client_side", "brief", "jurisdiction", "facts", "clauses", "authorities"}
        for clause in state["clauses"]:
            assert set(clause) == {"id", "start", "end", "text"}
        leaked = _all_keys(state) & FORBIDDEN_STATE_KEYS
        assert leaked == set(), f"symbolic payload leaked into model_state(): {leaked}"
    assert digest(model_state(document_model, clauses(document_model["text"]), applicable)) == baseline


# --- hybrid proof engine: ClauseGraph closure ----------------------------------------------------------------

GRAPH_TEXT = (
    "1. Termination. Either party may terminate this Agreement as provided in Section 4.\n\n"
    '2. Definitions. "Confidential Information" means all non-public information disclosed by either party.\n\n'
    "3. Order of Precedence. Notwithstanding anything to the contrary in this Agreement, Section 4 controls over Section 5.\n\n"
    "4. Notice. Notice of termination under Section 1 must follow the procedure in Section 9.\n\n"
    "5. Procedure. Notice must be delivered in writing within ten (10) business days.\n\n"
    "6. Confidentiality. Recipient shall protect Confidential Information and Article 2 survives termination.\n\n"
    "7. Payment. Fees are due within thirty (30) days after receipt of an invoice.\n\n"
    "8. Liability. Aggregate liability shall not exceed $250,000.\n\n"
    "9. Survival. Section 5 survives termination. This Agreement is governed by the law of New York."
)


def test_clause_graph_transitive_closure():
    """`build_clause_graph` + `ClauseGraph.closure` resolve multi-hop cross-references across sections/articles,
    collect definition and precedence clauses, and are deterministic and idempotent."""
    parts = clauses(GRAPH_TEXT)
    assert [part["id"] for part in parts] == [f"c{index}" for index in range(1, 10)]
    id_by_number = {index + 1: part["id"] for index, part in enumerate(parts)}

    graph = build_clause_graph(parts)
    assert isinstance(graph, ClauseGraph)
    assert graph.clause_ids == [part["id"] for part in parts]
    assert build_clause_graph(parts).model_dump() == graph.model_dump()
    assert all(isinstance(edge, ClauseEdge) for edge in graph.edges)
    assert all(edge.kind in {"cross_ref", "definition", "precedence"} for edge in graph.edges)
    assert all(edge.matched_text.strip() for edge in graph.edges), "every edge records the text that matched"

    # Multi-hop cross-references: Clause 1 -> Section 4 -> Section 9.
    edges = {(edge.source_id, edge.target_id, edge.kind) for edge in graph.edges}
    assert (id_by_number[1], id_by_number[4], "cross_ref") in edges
    assert (id_by_number[4], id_by_number[9], "cross_ref") in edges
    assert (id_by_number[9], id_by_number[5], "cross_ref") in edges
    assert (id_by_number[1], id_by_number[4], "cross_ref") in edges
    # "Clause Y" / "Article Z" spellings resolve to the same clauses as "Section Y".
    assert (id_by_number[6], id_by_number[2], "cross_ref") in edges, "Article 2 reference"

    # Definition clauses ("Confidential Information" means ...) and precedence clauses (Notwithstanding ...).
    assert id_by_number[2] in graph.definition_clauses, graph.definition_clauses
    assert id_by_number[1] not in graph.definition_clauses
    assert id_by_number[3] in graph.precedence_clauses, graph.precedence_clauses
    assert any(edge.kind == "definition" and id_by_number[2] in (edge.source_id, edge.target_id) for edge in graph.edges)
    assert any(edge.kind == "precedence" and id_by_number[3] in (edge.source_id, edge.target_id) for edge in graph.edges)

    closure = graph.closure({id_by_number[1]})
    assert isinstance(closure, set) and closure <= set(graph.clause_ids)
    assert {id_by_number[1], id_by_number[4], id_by_number[9]} <= closure, "closure must follow every hop"
    assert id_by_number[2] in closure, "closure always includes definition clauses"
    assert id_by_number[3] in closure, "closure always includes precedence clauses"
    assert graph.closure(closure) == closure, "closure is idempotent"
    assert graph.closure(set()) <= set(graph.clause_ids)
    assert graph.closure(set(graph.clause_ids)) == set(graph.clause_ids)
    closure_from_9 = graph.closure({id_by_number[9]})
    assert {id_by_number[9], id_by_number[5]} <= closure_from_9
    # The closure must not become "everything": an unreferenced payment clause stays out.
    assert id_by_number[7] not in closure, closure

    # Degenerate documents never raise and keep their identity.
    plain = [{"id": "p1", "start": 0, "end": 10, "text": "No numbering here."},
             {"id": "p2", "start": 11, "end": 20, "text": "Still none."}]
    empty_graph = build_clause_graph(plain)
    assert empty_graph.clause_ids == ["p1", "p2"]
    assert empty_graph.closure({"p1"}) <= {"p1", "p2"}
    assert build_clause_graph([]).clause_ids == []


# --- hybrid proof engine: deterministic math/statutory certificates and symbolic disagreement ----------------

def _rule(rule_id: str, basis: str, families: list[str]) -> dict:
    return {"id": rule_id, "basis": basis, "families": families, "title": rule_id, "question": f"{rule_id} question",
            "applicability": "a", "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": []}


def _document(text: str, brief: str, jurisdiction: str = "NY") -> dict:
    return {"text": text, "brief": brief, "jurisdiction": jurisdiction, "facts": {}}


def _certificates(text: str, brief: str, rule: dict, target: str | int = 0, jurisdiction: str = "NY"):
    parts = clauses(text)
    part = parts[target] if isinstance(target, int) else next(p for p in parts if p["id"] == target)
    return verify_deterministic_claims(_document(text, brief, jurisdiction), parts, rule, part)


def _supports(certificates) -> bool:
    return any(cert.outcome == "supports_defect" for cert in certificates)


def _with_outcome(cert: ProofCertificate, outcome: str) -> ProofCertificate:
    return ProofCertificate(verifier=cert.verifier, clause_id=cert.clause_id, claim=cert.claim, outcome=outcome,
                            evidence_values=dict(cert.evidence_values))


def test_verify_deterministic_claims_and_symbolic_disagrees():
    """Deterministic arithmetic/statutory proofs, keyed by rule basis + families (never by rule ID), plus the
    high-precision disagreement that feeds `ask_voted(..., escalate_keys=...)`."""
    # --- notice-day arithmetic: a short calendar notice is a defect -------------------------------
    notice_rule = _rule("RKNOTICE", "brief", ["termination"])
    notice_text = ("1. Termination. Either party may terminate for convenience on thirty (30) days' written notice.\n\n"
                   "2. Cure. Either party may cure a breach within ten (10) days after written notice.")
    short_notice = _certificates(notice_text, "Termination requires at least sixty (60) days prior written notice.",
                                 notice_rule, 0)
    assert short_notice, "a 30-day notice against a 60-day brief must produce a ProofCertificate"
    assert all(isinstance(cert, ProofCertificate) for cert in short_notice)
    assert all(cert.outcome in OUTCOMES for cert in short_notice)
    assert all(cert.clause_id == "c1" for cert in short_notice)
    assert all(isinstance(cert.evidence_values, dict) for cert in short_notice)
    assert all(isinstance(cert.verifier, str) and cert.verifier for cert in short_notice)
    assert _supports(short_notice)

    long_notice_text = "1. Termination. Either party may terminate for convenience on ninety (90) days' written notice."
    assert not _supports(_certificates(long_notice_text, "Termination requires at least thirty (30) days notice.",
                                      notice_rule, 0))

    # --- calendar vs business days: 22 business days is at least 30 calendar days, so not short ----
    business_text = "1. Termination. Either party may terminate for convenience on 22 business days' written notice."
    business_certs = _certificates(business_text, "Termination requires at least thirty (30) days prior written notice.",
                                   notice_rule, 0)
    assert not _supports(business_certs), \
        "business days must be normalized to calendar days before comparing (22 business days >= 30 calendar days)"
    assert business_certs and all(cert.outcome in OUTCOMES for cert in business_certs)

    # --- liability cap arithmetic ------------------------------------------------------------------
    liability_rule = _rule("RKLIAB", "brief", ["liability"])
    cap_doc_brief = "Liability shall not exceed $500,000."
    low_cap = "1. Liability. Aggregate liability shall not exceed $250,000."
    assert _supports(_certificates(low_cap, cap_doc_brief, liability_rule, 0))
    high_cap = "1. Liability. Aggregate liability shall not exceed $750,000."
    assert _supports(_certificates(high_cap, cap_doc_brief, liability_rule, 0)), \
        "any cap that differs from the brief's figure is provable arithmetic, not a silent pass"
    equal_cap = "1. Liability. Aggregate liability shall not exceed $500,000."
    assert not _supports(_certificates(equal_cap, cap_doc_brief, liability_rule, 0))
    # A cap expressed as a fee-period multiple is compared on the same basis it is written in.
    months_cap = "1. Liability. Liability is limited to the fees paid in the twelve (12) months preceding the claim."
    months_certs = _certificates(months_cap, cap_doc_brief, liability_rule, 0)
    assert all(cert.outcome in OUTCOMES for cert in months_certs)

    # --- cure + immediate termination coexistence --------------------------------------------------
    cure_text = ("1. Cure. Either party may cure a breach within ten (10) days after written notice.\n\n"
                 "2. Termination. Provider may terminate this Agreement immediately upon written notice without opportunity to cure.")
    drafting_rule = _rule("RKCURE", "drafting", ["termination"])
    assert _supports(_certificates(cure_text, "Either party has a cure period before termination.", drafting_rule, 1)), \
        "an immediate termination clause beside a cure period must be provable"
    assert not _supports(_certificates(cure_text, "Either party has a cure period before termination.", drafting_rule, 0))

    # --- statutory literal-text markers (merchantability / as-is / exclusivity) --------------------
    statutory_rule = _rule("RKWARR", "legal", ["warranty"])
    as_is_text = ("1. Warranty. THE SOFTWARE IS PROVIDED AS IS AND LICENSOR DISCLAIMS ALL IMPLIED WARRANTIES INCLUDING "
                  "MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE.")
    statutory = _certificates(as_is_text, "Licensor warrants that the software is merchantable.", statutory_rule, 0,
                              jurisdiction="NY")
    assert statutory, "as-is/merchantability wording must produce a ProofCertificate"
    assert all(cert.outcome in OUTCOMES for cert in statutory)
    plain_text = "1. Miscellaneous. The parties shall meet quarterly to review performance."
    assert not _supports(_certificates(plain_text, "Licensor warrants merchantability.", statutory_rule, 0))

    # --- symbolic_disagrees: high-precision conflict detection ------------------------------------
    base = next(cert for cert in short_notice if cert.outcome == "supports_defect")
    supports = base
    contradicts = _with_outcome(base, "contradicts_defect")
    indeterminate = _with_outcome(base, "indeterminate")

    # Canonical typed-answer shapes: the model's choice/probabilities or a yes-probability.
    negative = {"choice": "no", "probabilities": {"no": 0.9, "yes": 0.1}}
    positive = {"choice": "yes", "probabilities": {"yes": 0.9, "no": 0.1}}
    assert symbolic_disagrees([supports], negative, "defects") is True
    assert symbolic_disagrees([supports], positive, "defects") is False
    assert symbolic_disagrees([contradicts], positive, "defects") is True
    assert symbolic_disagrees([contradicts], negative, "defects") is False
    assert symbolic_disagrees([supports], {"p_yes": 0.1}, "defects") is True
    assert symbolic_disagrees([supports], {"p_yes": 0.9}, "defects") is False
    assert symbolic_disagrees([contradicts], {"p_yes": 0.9}, "defects") is True
    assert symbolic_disagrees([contradicts], {"p_yes": 0.1}, "defects") is False
    # Indeterminate certificates never disagree, and neither does agreement.
    assert symbolic_disagrees([indeterminate], negative, "defects") is False
    assert symbolic_disagrees([indeterminate], positive, "defects") is False
    assert symbolic_disagrees([], negative, "defects") is False
    assert symbolic_disagrees([supports, indeterminate], positive, "defects") is False
    assert symbolic_disagrees([indeterminate, contradicts], positive, "defects") is True
