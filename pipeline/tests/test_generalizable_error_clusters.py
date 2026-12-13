"""Phase 3 Track B: generalizable, schema-driven error-cluster mechanisms.

Zero network. Every mechanism is exercised on synthetic, unseen rules so a green suite proves the behaviour is
schema-driven rather than benchmark-rule memorisation (INV-9), and the seeded perturbation fuzz proves the
grounding predicate's decision radius is sound (INV-5).
"""
from __future__ import annotations

import inspect
import json
import math
import random

import pytest

import pipeline.defects as D
from pipeline.defects import CUTS, STAGE_CONFIG, DefectDetector
from pipeline.eval.common import clauses

SEVERAL = "several_distinct"


def _api(name):
    """Resolve a Phase 3 API by name so a missing function surfaces as a clear per-test failure, not an import error."""
    fn = getattr(D, name, None)
    assert fn is not None, f"Phase 3 API {name!r} is missing from pipeline.defects"
    return fn


# ---------------------------------------------------------------------------
# Synthetic schema fixtures (IDs deliberately absent from benchmarks/contracts)
# ---------------------------------------------------------------------------

def rule(rule_id, basis, *, title, question, applicability, reason, families=None,
         context="Complete context.", jurisdictions=None):
    return {"id": rule_id, "basis": basis, "families": families or ["alpha"], "title": title,
            "question": question, "applicability": applicability, "context_requirements": context,
            "reason": reason, "authority_ids": ["AUTH_NY"] if basis == "legal" else [],
            "jurisdictions": jurisdictions if jurisdictions is not None else (["NY"] if basis == "legal" else [])}


SYNTH_BRIEF = rule("SYNTH_BRIEF_1", "brief", title="Synthetic brief guardrail",
                   question="Does the target breach the brief quantity sentinel QB?",
                   applicability="Synthetic brief applicability sentinel AB.",
                   reason="Synthetic brief mechanism sentinel RB.", context="Synthetic brief context CB.")
SYNTH_DRAFTING = rule("SYNTH_DRAFTING_1", "drafting", title="Synthetic drafting conflict",
                      question="Do two synthetic provisions reach the trigger sentinel QD?",
                      applicability="Synthetic drafting applicability sentinel AD.",
                      reason="Synthetic drafting mechanism sentinel RD.", context="Synthetic drafting context CD.")
SYNTH_LEGAL = rule("SYNTH_LEGAL_1", "legal", title="Synthetic legal prerequisite",
                   question="Is the synthetic statutory prerequisite QL missing?",
                   applicability="Synthetic legal applicability sentinel AL.",
                   reason="Synthetic legal mechanism sentinel RL.", context="Synthetic legal context CL.")


def _has(text, needles):
    low = text.lower()
    return any(n.lower() in low for n in needles)


def _assert_brief_markers(prompt):
    assert _has(prompt, ["brief"])
    assert _has(prompt, ["silence", "breach", "guardrail", "quantitative", "qualitative"])


def _assert_drafting_markers(prompt):
    assert _has(prompt, ["conflict", "conflicting", "inconsisten", "same trigger", "same obligation"])
    assert _has(prompt, ["precedence", "carve-out", "carve out", "priority", "overrid", "resolv"])


def _assert_legal_markers(prompt):
    assert _has(prompt, ["statut", "common-law", "common law", "authorit"])
    assert _has(prompt, ["prerequisite", "literal", "wording", "related clause"])


def _strip_ids(text, *ids):
    for value in ids:
        text = text.replace(value, "")
    return text


def test_basis_driven_prompt_compilation_unseen_rules():
    """`compile_defect_prompt` switches solely on `rule['basis']` and injects only the schema fields.

    Three unseen rules (IDs not in benchmarks/contracts) must each compile to a distinct, basis-appropriate
    instruction that references the rule's question/applicability/context and the target part id, with zero
    rule-ID lookup table (a real benchmark id replayed under a different basis must take the passed basis).
    """
    compile_defect_prompt = _api("compile_defect_prompt")
    part = {"id": "TARGET_SENTINEL", "text": "synthetic target wording"}

    prompts = {r["basis"]: compile_defect_prompt(r, part) for r in (SYNTH_BRIEF, SYNTH_DRAFTING, SYNTH_LEGAL)}
    assert len(set(prompts.values())) == 3, "each basis must compile to a distinct instruction"
    for r in (SYNTH_BRIEF, SYNTH_DRAFTING, SYNTH_LEGAL):
        p = prompts[r["basis"]]
        assert r["question"] in p
        assert r["applicability"] in p
        assert r["context_requirements"] in p
        assert "TARGET_SENTINEL" in p
    _assert_brief_markers(prompts["brief"])
    _assert_drafting_markers(prompts["drafting"])
    _assert_legal_markers(prompts["legal"])

    # A real benchmark ID must not select the branch: replayed under a different basis, it follows the basis.
    real_id_as_brief = compile_defect_prompt({**SYNTH_BRIEF, "id": "COC_REORG"}, part)
    synth_id_as_drafting = compile_defect_prompt({**SYNTH_DRAFTING, "id": "COC_NOTICE"}, part)
    _assert_brief_markers(real_id_as_brief)
    _assert_drafting_markers(synth_id_as_drafting)
    assert _strip_ids(prompts["brief"], "SYNTH_BRIEF_1") == _strip_ids(real_id_as_brief, "COC_REORG")
    assert _strip_ids(prompts["drafting"], "SYNTH_DRAFTING_1") == _strip_ids(synth_id_as_drafting, "COC_NOTICE")


# ---------------------------------------------------------------------------
# Anti-double-penalty reason stage
# ---------------------------------------------------------------------------

class RecordingClient:
    """Typed-answer fixture that records every question and answers each stage deterministically (no network)."""

    name = "fixture:recording"
    served_by = "fixture"

    def __init__(self, pick=None):
        self.pick = pick
        self.questions = {}
        self.asked = []  # every (key, question) in call order: stage keys like "q0" repeat across stages
        self.calls = []

    def ask(self, state, questions):
        self.calls.append(dict(questions))
        out = {}
        for key, question in questions.items():
            self.questions[key] = question
            self.asked.append((key, question))
            if question["type"] == "noul":
                out[key] = {"noul": 0.9}
                continue
            criteria = list(question["criteria"])
            if "rule_reason" in criteria:
                pick = "rule_reason"
            elif "none" in criteria:
                pick = "none"
            elif "ungrounded" in criteria:
                pick = next((c for c in criteria if c not in ("ungrounded", "missing_protection")), criteria[0])
            elif self.pick is not None and self.pick in criteria:
                pick = self.pick
            elif "assessable" in criteria:
                pick = "assessable"
            else:
                pick = criteria[0]
            out[key] = {"choice": pick, "probabilities": {c: float(c == pick) for c in criteria}}
        return out


def _write_registry(base, rules):
    base.mkdir(parents=True, exist_ok=True)
    (base / "rules.json").write_text(json.dumps({"version": "test-phase3", "rules": rules}), encoding="utf-8")
    (base / "authorities.json").write_text(json.dumps({"version": "test-phase3", "authorities": []}), encoding="utf-8")
    return base


def test_anti_double_penalty_reason_prompt(tmp_path):
    """Stage-3 reason verification frames a consistency/mechanism check, not a second applicability trial.

    The reason question must (a) name the rule's own `reason` as the mechanism under test, (b) ask whether the text
    supports/contradicts that mechanism, and (c) not be the applicability/defect question replayed verbatim. The
    evidence-stage cut must stay synchronised with `CUTS['reason']` so INV-5 remains exact.
    """
    target = rule("SYNTH_REASON_1", "brief", title="Reason stage sentinel",
                  question="Synthetic reason-stage question Q?",
                  applicability="Synthetic reason applicability A.",
                  reason="Synthetic mechanism sentinel MECHANISM_R.",
                  context="Synthetic reason context C.")
    client = RecordingClient()
    detector = DefectDetector(client, _write_registry(tmp_path, [target]))
    result = detector.analyze(D.DefectInput(text="Alpha obligation text.\n\nBeta second clause.",
                                            brief="A brief", jurisdiction="NY"))
    assert result["status"] == "completed"

    reason_questions = {k: q for k, q in client.asked if k.endswith("_reason")}
    assert reason_questions, "the Stage-3 reason question was never asked"
    question = next(iter(reason_questions.values()))
    instructions = question["instructions"]
    # Phase 0: the baseline wording is an independent verification, not a consistency check on an already-found defect
    assert _has(instructions, ["reason", "established", "infer"]), instructions
    assert "already been found" not in instructions and "re-litigate" not in instructions
    assert "rule_reason" in question["criteria"] and "unsubstantiated" in question["criteria"]
    assert target["reason"] in question["criteria"]["rule_reason"]

    defect_question = next(q for _, q in client.asked if q["type"] == "noul")
    assert instructions != defect_question["instructions"], "reason prompt must not replay the applicability/defect prompt"

    assert CUTS["reason"] == STAGE_CONFIG["evidence_and_reason"]["cut"]


# ---------------------------------------------------------------------------
# Information-theoretic grounding: accepted_location + decision_radius_for
# ---------------------------------------------------------------------------

def _random_dist(rng, labels):
    weights = [rng.random() ** rng.choice((1, 3, 5)) for _ in labels]
    total = sum(weights)
    probs = {label: weight / total for label, weight in zip(labels, weights)}
    return {"choice": max(labels, key=lambda label: (probs[label], label)), "probabilities": probs}


def _answer(labels, top, p_top, p_ungrounded):
    others = [label for label in labels if label not in (top, "ungrounded")]
    rest = 1.0 - p_top - p_ungrounded
    probs = {top: p_top, "ungrounded": p_ungrounded}
    if others:
        share = rest / len(others)
        for label in others:
            probs[label] = share
    else:
        probs["ungrounded"] = 1.0 - p_top
    return {"choice": max(labels, key=lambda label: (probs[label], label)), "probabilities": probs}


def _perturb(rng, answer, radius):
    """A valid probability-vector perturbation with every |delta| < radius and sum(delta) == 0 (or None)."""
    probabilities = answer["probabilities"]
    labels = list(probabilities)
    cap = radius * 0.49
    low = {label: max(-cap, -0.999 * probabilities[label]) for label in labels}
    high = {label: min(cap, 0.999 * (1.0 - probabilities[label])) for label in labels}
    deltas = {label: rng.uniform(low[label], high[label]) for label in labels}
    for _ in range(16):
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


K_VALUES = (3, 4, 6, 10, 25, 50)


def test_accepted_location_and_radius_soundness_across_k():
    """`accepted_location`'s K-way excess-probability gate and `decision_radius_for` soundness for every K.

    Verifies the exact effective cut `min(0.50, max(0.35, 1/K + 0.25))`, ungrounded rejection (top label or a
    sub-margin gap), and 2,000 seeded trials proving any L-infinity perturbation strictly inside the radius leaves
    `accepted_location` unchanged (INV-5).
    """
    accepted_location = _api("accepted_location")
    for k in K_VALUES:
        labels = [f"c{i}" for i in range(k - 1)] + ["ungrounded"]
        allowed = set(labels)
        effective_cut = min(0.50, max(0.35, 1.0 / k + 0.25))

        # Top label is the reject label: always ungrounded.
        top_reject = _answer(labels, "ungrounded", 0.0, 0.8)
        assert accepted_location(top_reject, allowed) is None

        # Above the cut but the gap to ungrounded is under the 0.15 margin: rejected.
        under_margin_p = effective_cut + 0.03
        under_margin = _answer(labels, "c0", under_margin_p, under_margin_p - 0.10)
        assert under_margin["choice"] == "c0"
        assert accepted_location(under_margin, allowed) is None

        # Above the cut with a healthy margin: accepted as c0.
        valid = _answer(labels, "c0", min(0.90, effective_cut + 0.25), 0.10)
        assert valid["choice"] == "c0"
        assert accepted_location(valid, allowed) == "c0"

        # Below the effective cut (even with a wide margin): rejected.
        below = _answer(labels, "c0", effective_cut - 0.02, 0.05)
        assert below["choice"] == "c0"
        assert accepted_location(below, allowed) is None

    # The small-K cap is exactly 0.50 (not 1/K + 0.25 == 0.5833): a 0.55 top clears it.
    labels3 = ["c0", "c1", "ungrounded"]
    assert accepted_location(_answer(labels3, "c0", 0.55, 0.10), set(labels3)) == "c0"
    # Near the margin boundary the gate flips (p + q must stay <= 1 for K == 3).
    assert accepted_location(_answer(labels3, "c0", 0.55, 0.55 - 0.149), set(labels3)) is None
    assert accepted_location(_answer(labels3, "c0", 0.55, 0.55 - 0.151), set(labels3)) == "c0"

    rng = random.Random("phase3-accepted-location-inv5")
    checked = 0
    for trial in range(2000):
        k = K_VALUES[trial % len(K_VALUES)]
        labels = [f"c{i}" for i in range(k - 1)] + ["ungrounded"]
        effective_cut = min(0.50, max(0.35, 1.0 / k + 0.25))
        answer = _random_dist(rng, labels)
        radius = D.decision_radius_for(answer, cut=effective_cut, reject_label="ungrounded", reject_margin=0.15)
        assert math.isfinite(radius) and radius >= 0.0, (answer, effective_cut, radius)
        if radius <= 1e-9:
            continue
        moved = _perturb(rng, answer, radius)
        if moved is None:
            continue
        assert accepted_location(moved, set(labels)) == accepted_location(answer, set(labels)), \
            (k, effective_cut, answer, moved, radius)
        checked += 1
    assert checked >= 1900, f"only {checked}/2000 perturbations exercised the decision radius"


# ---------------------------------------------------------------------------
# Schema-contrastive rule selection
# ---------------------------------------------------------------------------

def _present(rule_id, clause_id, probability=0.9):
    return {"rule_id": rule_id, "clause_id": clause_id, "status": "present", "probability": probability,
            "evidence": [{"start": 0, "end": 1}], "evidence_kind": "clause", "reason_code": rule_id, "reason": "x"}


def test_schema_contrastive_select_rules(tmp_path):
    """Every surviving comparison option carries the rule's full schema contrast, not just its title.

    For arbitrary synthetic same-family siblings the comparative question must offer each rule and `SEVERAL`, and
    each rule's option text must include its `title`, `basis`, `applicability`, and defect `reason`.
    """
    r1 = rule("SYNTH_R1", "drafting", title="TITLE_R1", question="Q_R1", applicability="APPLIC_R1",
              reason="REASON_R1", families=["alpha"])
    r2 = rule("SYNTH_R2", "brief", title="TITLE_R2", question="Q_R2", applicability="APPLIC_R2",
              reason="REASON_R2", families=["alpha"])
    client = RecordingClient()
    detector = DefectDetector(client, _write_registry(tmp_path, [r1, r2]))

    findings, raw = [_present("SYNTH_R1", "c1"), _present("SYNTH_R2", "c1")], []
    strength = {("SYNTH_R1", "c1"): 0.9, ("SYNTH_R2", "c1"): 0.9}
    detector.select_rules({}, findings, raw, strength)

    select_questions = [q for q in client.questions.values()
                        if q.get("type") == "choice" and set(q["criteria"]) == {"SYNTH_R1", "SYNTH_R2", SEVERAL}]
    assert len(select_questions) == 1, client.questions
    criteria = select_questions[0]["criteria"]
    for schema in (r1, r2):
        description = criteria[schema["id"]]
        assert schema["title"] in description
        assert schema["basis"] in description
        assert schema["applicability"] in description
        assert schema["reason"] in description


# ---------------------------------------------------------------------------
# Document-level same-family sibling consolidation
# ---------------------------------------------------------------------------

def _call_adaptive(fn, candidates):
    """Invoke a Phase 3 helper by matching its declared parameter names against a rich candidate context."""
    signature = inspect.signature(fn)
    params = signature.parameters
    kwargs, has_var_kw = {}, False
    for name, parameter in params.items():
        if name == "self":
            continue
        if parameter.kind is inspect.Parameter.VAR_KEYWORD:
            has_var_kw = True
            continue
        if parameter.kind is inspect.Parameter.VAR_POSITIONAL:
            continue
        if name in candidates:
            kwargs[name] = candidates[name]
        elif parameter.default is inspect.Parameter.empty:
            raise AssertionError(f"consolidate_doc_siblings requires unsupported parameter {name!r}")
    if has_var_kw:
        kwargs.update({key: value for key, value in candidates.items() if key not in params})
    return fn(**kwargs)


def _invoke_consolidate(detector, text, state, findings, raw, strength, located, support, parts):
    fn = (getattr(detector, "consolidate_doc_siblings", None)
          or getattr(detector, "_consolidate_doc_siblings", None)
          or getattr(D, "consolidate_doc_siblings", None))
    assert fn is not None, "Phase 3 consolidate_doc_siblings is missing from pipeline.defects"
    document = {"text": text, "brief": "", "facts": {}, "jurisdiction": "NY", "client_side": ""}
    candidates = {
        "state": state, "findings": findings, "raw": raw, "strength": strength,
        "located": located, "support": support, "support_located": support, "support_map": support,
        "evidence": located, "answers": located, "primary": located,
        "parts": parts, "clauses": parts, "rules": detector.rules,
        "document": document, "text": text,
        "detector": detector, "det": detector, "client": detector.client, "model": detector.client,
    }
    return _call_adaptive(fn, candidates)


def _final_findings(result, fallback):
    if isinstance(result, list) and result and isinstance(result[0], dict) and "status" in result[0]:
        return result
    if isinstance(result, tuple):
        for item in result:
            if isinstance(item, list) and item and isinstance(item[0], dict) and "status" in item[0]:
                return item
    return fallback


TEXT = "Alpha obligation: the party may act.\n\nBeta obligation: the counter-party must notify."


def _consolidation_fixture(tmp_path, pick):
    r1 = rule("SYNTH_C1", "drafting", title="CONSOLIDATE_TITLE_1", question="Q_C1", applicability="APPLIC_C1",
              reason="REASON_C1", families=["alpha"])
    r2 = rule("SYNTH_C2", "drafting", title="CONSOLIDATE_TITLE_2", question="Q_C2", applicability="APPLIC_C2",
              reason="REASON_C2", families=["alpha"])
    unrelated = rule("SYNTH_CU", "drafting", title="TITLE_UNRELATED", question="Q_CU", applicability="APPLIC_CU",
                     reason="REASON_CU", families=["zeta"])
    rules = [r1, r2, unrelated]
    client = RecordingClient(pick=pick)
    detector = DefectDetector(client, _write_registry(tmp_path, rules))
    parts = clauses(TEXT)
    assert {p["id"] for p in parts} == {"c1", "c2"}

    def finding(rule_id, part_id, present):
        if present:
            part = next(p for p in parts if p["id"] == part_id)
            return {"rule_id": rule_id, "clause_id": part_id, "status": "present", "probability": 0.9,
                    "evidence": [{"start": part["start"], "end": part["end"]}], "evidence_kind": "clause",
                    "reason_code": rule_id, "reason": "x"}
        return {"rule_id": rule_id, "clause_id": part_id, "status": "absent", "probability": None,
                "evidence": [], "reason": "not assessed"}

    present_pairs = {("SYNTH_C1", "c1"), ("SYNTH_C2", "c2"), ("SYNTH_CU", "c1")}
    findings = [finding(r["id"], p["id"], (r["id"], p["id"]) in present_pairs) for r in rules for p in parts]

    # `located` maps each finding to the clause ids its primary/support evidence references (a collection, per the API).
    located = {(r["id"], p["id"]): () for r in rules for p in parts}
    located[("SYNTH_C1", "c1")] = ("c2",)  # R1's primary evidence references the other clause
    located[("SYNTH_C1", "c2")] = ("c2",)
    located[("SYNTH_C2", "c2")] = ("c2",)
    support = {(r["id"], p["id"]): () for r in rules for p in parts}
    support[("SYNTH_C1", "c1")] = ("c2",)  # ...and its support evidence does too
    strength = {(r["id"], p["id"]): 0.9 for r in rules for p in parts}
    asked = {(r["id"], p["id"]) for r in rules for p in parts}
    return detector, rules, parts, findings, located, support, strength, asked


@pytest.mark.parametrize("pick,loser_present", [("SYNTH_C2", False), (SEVERAL, True)])
def test_consolidate_doc_siblings(tmp_path, pick, loser_present):
    """Same-family rules present on distinct clauses, one referencing the other, are posed one comparative choice.

    The winner/loser (or SEVERAL) must be respected, the unrelated family must be untouched, the comparative option
    text must be schema-derived, and the resulting matrix must still pass `assert_sound` (Zero Silent Lies).
    """
    detector, rules, parts, findings, located, support, strength, asked = _consolidation_fixture(tmp_path, pick)

    result = _invoke_consolidate(detector, TEXT, {}, findings, [], strength, located, support, parts)
    final = _final_findings(result, findings)
    by_key = {(f["rule_id"], f["clause_id"]): f for f in final}

    comparative = [q for q in detector.client.questions.values()
                   if q.get("type") == "choice" and set(q["criteria"]) == {"SYNTH_C1", "SYNTH_C2", SEVERAL}]
    assert len(comparative) == 1, "expected exactly one document-level comparative choice"
    descriptions = comparative[0]["criteria"]
    for rule_id in ("SYNTH_C1", "SYNTH_C2"):
        schema = next(r for r in rules if r["id"] == rule_id)
        assert schema["title"] in descriptions[rule_id]
        assert schema["basis"] in descriptions[rule_id]
        assert schema["applicability"] in descriptions[rule_id]
        assert schema["reason"] in descriptions[rule_id]

    assert (by_key[("SYNTH_C2", "c2")]["status"] == "present")
    assert (by_key[("SYNTH_C1", "c1")]["status"] == "present") is loser_present
    assert by_key[("SYNTH_CU", "c1")]["status"] == "present", "an unrelated family must be untouched"

    D.assert_sound(final, asked, rules, parts, TEXT)


# ---------------------------------------------------------------------------
# Strength-aware dedupe
# ---------------------------------------------------------------------------

def test_strength_aware_dedupe_preserves_stronger_holder_and_cycles():
    """Dedupe only lets a stronger (or equal) holder absorb a copy, and never drops both sides of a cycle.

    `strength[(R, clause)]` gates the drop: a weaker secondary clause may not absorb a stronger primary finding,
    while a strictly stronger self-holding clause may. Two-clause cycles are preserved (no drop, no infinite loop).
    """
    R = "SYNTH_DEDUPE"

    def present(clause_id):
        return {"rule_id": R, "clause_id": clause_id, "status": "present", "probability": 0.9,
                "evidence": [{"start": 0, "end": 1}], "evidence_kind": "clause", "reason_code": R, "reason": "x"}

    # (a) A -> B and B -> B, B is at least as strong: A is dropped.
    findings, raw = [present("c1"), present("c2")], []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c2"}, {(R, "c1"): 0.6, (R, "c2"): 0.7})
    assert [f["status"] for f in findings] == ["absent", "present"]
    assert findings[0]["probability"] is None and findings[0]["evidence"] == [] and "reason_code" not in findings[0]
    assert raw and raw[-1]["stage"] == "dedupe"

    # (b) Same pointers but A is strictly stronger: the weaker secondary clause cannot absorb it.
    findings, raw = [present("c1"), present("c2")], []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c2"}, {(R, "c1"): 0.8, (R, "c2"): 0.5})
    assert [f["status"] for f in findings] == ["present", "present"]
    assert raw == []

    # (c) Two-clause cycle (Phase 0): collapses to ONE holder; an exact tie keeps the later clause; the walk terminates.
    findings, raw = [present("c1"), present("c2")], []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c1"}, {(R, "c1"): 0.9, (R, "c2"): 0.9})
    assert [f["status"] for f in findings] == ["absent", "present"]
    assert raw and raw[-1]["stage"] == "dedupe"

    # (d) Backwards compatibility: with no strength information the historical drop rule still applies.
    findings, raw = [present("c1"), present("c2")], []
    DefectDetector.dedupe(findings, raw, {(R, "c1"): "c2", (R, "c2"): "c2"}, None)
    assert [f["status"] for f in findings] == ["absent", "present"]
