"""Communication state transition primitives for ARCHEngine.

This module governs how the engine may move between canonical communication
states. It does not infer user emotion, select a persona voice, call a model, or
render language. It provides deterministic containers and guard logic for
future Tribunal, reflection, and cartridge integration.

State is posture. Transition is governed movement between postures.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Iterable

from .communication_state import (
    CommunicationStateDefinition,
    get_communication_state,
)


COMMUNICATION_STATE_TRANSITION_VERSION = "0.1.0"


class TransitionDisposition(str, Enum):
    """Outcome of evaluating one proposed communication state transition."""

    HOLD = "hold"
    ENTER = "enter"
    ESCALATE = "escalate"


@dataclass(frozen=True, slots=True)
class StateEvidence:
    """One normalized signal supporting or opposing a state transition."""

    signal: str
    weight: float
    source: str = "engine"
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.signal.strip():
            raise ValueError("signal must be non-empty")
        if not 0.0 <= self.weight <= 1.0:
            raise ValueError("weight must be between 0 and 1")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")

    @property
    def effective_weight(self) -> float:
        return self.weight * self.confidence


@dataclass(frozen=True, slots=True)
class TransitionPolicy:
    """Engine-owned guardrails for movement between communication states."""

    minimum_score: float = 0.55
    minimum_margin: float = 0.15
    minimum_dwell_turns: int = 1
    emergency_threshold: float = 0.85
    allow_direct_high_pressure_entry: bool = False

    def __post_init__(self) -> None:
        for name, value in (
            ("minimum_score", self.minimum_score),
            ("minimum_margin", self.minimum_margin),
            ("emergency_threshold", self.emergency_threshold),
        ):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.minimum_dwell_turns < 0:
            raise ValueError("minimum_dwell_turns must be >= 0")


@dataclass(frozen=True, slots=True)
class TransitionRequest:
    """A proposed state movement before guard evaluation."""

    current_state_id: str
    candidate_state_id: str
    supporting_evidence: tuple[StateEvidence, ...] = ()
    opposing_evidence: tuple[StateEvidence, ...] = ()
    turns_in_current_state: int = 0
    urgent: bool = False
    source: str = "engine"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        get_communication_state(self.current_state_id)
        get_communication_state(self.candidate_state_id)
        if self.turns_in_current_state < 0:
            raise ValueError("turns_in_current_state must be >= 0")


@dataclass(frozen=True, slots=True)
class TransitionDecision:
    """Deterministic result of transition guard evaluation."""

    from_state: CommunicationStateDefinition
    to_state: CommunicationStateDefinition
    disposition: TransitionDisposition
    support_score: float
    opposition_score: float
    margin: float
    reasons: tuple[str, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def entered(self) -> bool:
        return self.disposition in {
            TransitionDisposition.ENTER,
            TransitionDisposition.ESCALATE,
        }

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _bounded_sum(evidence: Iterable[StateEvidence]) -> float:
    return min(1.0, sum(item.effective_weight for item in evidence))


def _is_high_pressure(state: CommunicationStateDefinition) -> bool:
    return state.pressure == "high"


def evaluate_transition(
    request: TransitionRequest,
    *,
    policy: TransitionPolicy | None = None,
) -> TransitionDecision:
    """Evaluate one proposed transition using deterministic engine guards.

    Rules:
    - Remaining in the same state is always a HOLD, not a new entry.
    - Evidence must clear both an absolute score and a support/opposition margin.
    - Dwell time prevents rapid posture oscillation.
    - Direct entry into high-pressure states requires either explicit policy
      permission or urgent evidence above the emergency threshold.
    - Urgency may authorize an ESCALATE result, but never bypass evidence.
    """

    active_policy = policy or TransitionPolicy()
    current = get_communication_state(request.current_state_id)
    candidate = get_communication_state(request.candidate_state_id)
    support = _bounded_sum(request.supporting_evidence)
    opposition = _bounded_sum(request.opposing_evidence)
    margin = support - opposition
    reasons: list[str] = []

    if current.state_id == candidate.state_id:
        reasons.append("candidate matches current state")
        return TransitionDecision(
            from_state=current,
            to_state=candidate,
            disposition=TransitionDisposition.HOLD,
            support_score=support,
            opposition_score=opposition,
            margin=margin,
            reasons=tuple(reasons),
        )

    if support < active_policy.minimum_score:
        reasons.append("support score below minimum")

    if margin < active_policy.minimum_margin:
        reasons.append("support margin below minimum")

    dwell_satisfied = request.turns_in_current_state >= active_policy.minimum_dwell_turns
    emergency_override = request.urgent and support >= active_policy.emergency_threshold
    if not dwell_satisfied and not emergency_override:
        reasons.append("minimum dwell time not satisfied")

    if _is_high_pressure(candidate):
        high_pressure_allowed = (
            active_policy.allow_direct_high_pressure_entry or emergency_override
        )
        if not high_pressure_allowed:
            reasons.append("high-pressure entry requires escalation authority")

    if reasons:
        return TransitionDecision(
            from_state=current,
            to_state=candidate,
            disposition=TransitionDisposition.HOLD,
            support_score=support,
            opposition_score=opposition,
            margin=margin,
            reasons=tuple(reasons),
        )

    disposition = (
        TransitionDisposition.ESCALATE
        if emergency_override or _is_high_pressure(candidate)
        else TransitionDisposition.ENTER
    )
    return TransitionDecision(
        from_state=current,
        to_state=candidate,
        disposition=disposition,
        support_score=support,
        opposition_score=opposition,
        margin=margin,
        reasons=("transition guards satisfied",),
        metadata={"source": request.source},
    )
