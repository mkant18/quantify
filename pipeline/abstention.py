"""Calibrated abstention for a gate answer that missed every cut (defects-2.4).

`gate_decision` resolves a gate answer to assessable (P >= 0.5), absent (not_applicable, P >= 0.5) or insufficient_context.
The last was also the fall-through for every fragmented answer, e.g. assessable .44 / not_applicable .42 / insufficient_context
.14, which asserts "context is missing" although the model's own insufficient_context mass is small and the record names no gap.
On dev-fast, 3-4 of 25 clean contracts per pass failed exactness exactly this way. `resolve_shortfall` decides what a
shortfall really is:

* insufficient_context keeps its claim only with support: a majority of the gate's own probability, or a deterministic
  missing-record/document signal (`pipeline.context_signals`) together with a minimum of model agreement;
* with no support, a not_applicable plurality is absent (the rule does not govern the clause);
* with no support and an assessable plurality, the clause is probed with the ordinary defect question: P(defect) below
  `DEFECT_ABSENT_CUT` is absent, anything else stays insufficient_context. A probe can therefore never create a finding.

Pure functions; no rule ids (INV-9); no model calls.
"""
from __future__ import annotations

IC_MAJORITY = 0.50          # insufficient_context needs this much of the gate's own mass when nothing else supports it
IC_SIGNALLED_FLOOR = 0.25   # ...or this much when the record itself states a gap
DEFECT_ABSENT_CUT = 0.25    # a probed clause is absent only when the defect probability is below this
ABSENT = "absent"
IC = "insufficient_context"
PROBE = "probe"


def resolve_shortfall(probabilities: dict[str, float], *, signalled: bool) -> str:
    """insufficient_context | absent | probe, for a gate answer that did not clear the assessable or not_applicable cut."""
    p_ic = float(probabilities.get("insufficient_context", 0.0))
    p_na = float(probabilities.get("not_applicable", 0.0))
    p_ok = float(probabilities.get("assessable", 0.0))
    if p_ic >= IC_MAJORITY or (signalled and p_ic >= IC_SIGNALLED_FLOOR):
        return IC
    return PROBE if p_ok > p_na else ABSENT


def probed_decision(defect_probability: float) -> str:
    """Outcome of the defect probe on a clause the gate could not place: absent only when clearly defect-free."""
    return ABSENT if defect_probability < DEFECT_ABSENT_CUT else IC
