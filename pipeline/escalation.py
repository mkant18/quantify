"""Selective escalation (Phase 4): Jev answers first; only the few questions closest to their decision boundary are re-asked
of a second System One client, under a hard per-run cap.

Schema-only (INV-9): a question is chosen by its stage, its answer's exact decision radius and its position in the batch,
never by a rule id. The second model's answer replaces the pooled Jev answer through the SAME decider, so the verdict is still
a model verdict (INV-3). The cap is enforced on a running basis: escalated <= floor(max_rate x questions asked so far), so the
final ratio can never exceed max_rate. Nothing here is on unless a DefectDetector is built with an escalation client+policy.
"""
from __future__ import annotations

import math
import threading
from dataclasses import asdict, dataclass

HARD_MAX_RATE = 0.05  # locked decision: Jev answers >= 95% of questions
ESCALATION_STAGES = ("defects", "evidence_and_reason")  # canonical STAGE_CONFIG names; the gate and rule selection never escalate


@dataclass(frozen=True)
class EscalationPolicy:
    band_radius: float = 0.15  # escalate when the pooled answer's exact decision radius is below this
    max_rate: float = HARD_MAX_RATE
    stages: tuple = ESCALATION_STAGES

    def __post_init__(self):
        for name, v in (("band_radius", self.band_radius), ("max_rate", self.max_rate)):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"{name} must be a finite number")
        if not 0.0 < self.band_radius <= 0.5:
            raise ValueError("band_radius must be in (0, 0.5]")
        if not 0.0 < self.max_rate <= HARD_MAX_RATE:
            raise ValueError(f"max_rate must be in (0, {HARD_MAX_RATE}]: Jev must answer at least 95% of questions")
        if not self.stages or not set(self.stages) <= set(ESCALATION_STAGES):
            raise ValueError(f"stages must be a non-empty subset of {ESCALATION_STAGES}")

    def describe(self) -> dict:
        return {**asdict(self), "stages": list(self.stages)}


class EscalationGovernor:
    """Thread-safe running cap. register() counts questions asked of the first model; grant() hands out escalation slots."""

    def __init__(self, policy: EscalationPolicy):
        self.policy = policy
        self._lock = threading.Lock()
        self.asked = 0
        self.escalated = 0

    def register(self, n: int) -> None:
        with self._lock:
            self.asked += n

    def grant(self, wanted: int) -> int:
        with self._lock:
            allowed = math.floor(round(self.asked * self.policy.max_rate, 9)) - self.escalated
            granted = max(0, min(wanted, allowed))
            self.escalated += granted
            return granted

    def summary(self) -> dict:
        with self._lock:
            return {"asked": self.asked, "escalated": self.escalated,
                    "rate": self.escalated / self.asked if self.asked else 0.0, "policy": self.policy.describe()}
