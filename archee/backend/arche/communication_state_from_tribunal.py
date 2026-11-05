"""Bridge Tribunal state recommendations into canonical communication state guards.

The Tribunal owns state change suggestions and authorization. This module does not
score candidates or choose a winning state. It translates an already-issued
Tribunal verdict into the canonical communication-state transition boundary while
preserving member rationale, confidence, pressure, admissibility, and urgency.

Tribunal suggests. Transition guards validate movement. Cartridge expresses.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .communication_state import (
    CommunicationStateDefinition,
    get_communication_state,
    get_communication_state_by_slot,
)
from .communication_state_transition import (
    StateEvidence,
    TransitionDecision,
    TransitionPolicy,
    TransitionRequest,
    evaluate_transition,
)
from .governance import TribunalMemberAuthority, TribunalVerdict


COMMUNICATION_STATE_TRIBUNAL_BRIDGE_VERSION = "0.1.0"


@dataclass(frozen=True, slots=True)
class TribunalStateRecommendation:
    """Canonical state recommendation already selected by the Tribunal."""

    state: CommunicationStateDefinition
    supporting_evidence: tuple[StateEvidence, ...] = ()
    opposing_evidence: tuple[StateEvidence, ...] = ()
    confidence: float = 0.0
    pressure: float = 0.0
    urgent: bool = False
    source: str = "tribunal"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _resolve_state(identifier: str) -> CommunicationStateDefinition:
    """Resolve either a readable communication-state id or canonical St0-St9 slot."""
    try:
        return get_communication_state(identifier)
    except KeyError:
        return get_communication_state_by_slot(identifier)


def _member_matches_state(
    member: TribunalMemberAuthority,
    state: CommunicationStateDefinition,
) -> bool:
    return member.recommended_state in {state.state_id, state.canonical_slot}


def _member_evidence(member: TribunalMemberAuthority) -> StateEvidence:
    rationale = dict(member.rationale_packet)
    signal = str(
        rationale.get("signal")
        or rationale.get("reason")
        or rationale.get("rationale")
        or f"{member.member} recommends communication state"
    )
    weight = max(0.0, min(1.0, float(member.pressure)))
    confidence = max(0.0, min(1.0, float(member.confidence)))
    return StateEvidence(
        signal=signal,
        weight=weight,
        confidence=confidence,
        source=member.member,
        metadata={
            **rationale,
            "watched_domains": member.watched_domains,
            "admissible": member.admissible,
            "recommended_state": member.recommended_state,
        },
    )


def recommendation_from_tribunal_verdict(
    verdict: TribunalVerdict,
) -> TribunalStateRecommendation:
    """Translate an explicit Tribunal-selected state into canonical recommendation.

    ``verdict.selected_state`` must already be set by Tribunal deliberation. The
    bridge never derives a winner from member recommendations.
    """
    if not verdict.selected_state:
        raise ValueError("tribunal verdict has no selected_state")

    state = _resolve_state(verdict.selected_state)
    supporting: list[StateEvidence] = []
    opposing: list[StateEvidence] = []

    for member in verdict.authority.member_recommendations:
        if member.admissible is False:
            continue
        evidence = _member_evidence(member)
        if _member_matches_state(member, state):
            supporting.append(evidence)
        elif member.recommended_state:
            opposing.append(evidence)

    confidence = max(
        (item.confidence for item in verdict.authority.member_recommendations if item.admissible is not False),
        default=0.0,
    )
    pressure = max(
        (item.pressure for item in verdict.authority.member_recommendations if item.admissible is not False),
        default=0.0,
    )
    urgent = bool(
        verdict.authority.emergency_authorized
        or verdict.authority.forced_transition
    )

    return TribunalStateRecommendation(
        state=state,
        supporting_evidence=tuple(supporting),
        opposing_evidence=tuple(opposing),
        confidence=confidence,
        pressure=pressure,
        urgent=urgent,
        metadata={
            **verdict.metadata,
            "packet_id": verdict.packet_id,
            "tribunal_admissible": verdict.admissible,
            "state_authorized": verdict.authority.state_authorized,
            "consensus_level": verdict.authority.consensus_level,
        },
    )


def transition_request_from_tribunal(
    *,
    verdict: TribunalVerdict,
    current_state_id: str,
    turns_in_current_state: int = 0,
) -> TransitionRequest:
    """Create a guarded transition request from an explicit Tribunal recommendation."""
    recommendation = recommendation_from_tribunal_verdict(verdict)
    current = _resolve_state(current_state_id)
    return TransitionRequest(
        current_state_id=current.state_id,
        candidate_state_id=recommendation.state.state_id,
        supporting_evidence=recommendation.supporting_evidence,
        opposing_evidence=recommendation.opposing_evidence,
        turns_in_current_state=turns_in_current_state,
        urgent=recommendation.urgent,
        source="tribunal",
        metadata={
            **recommendation.metadata,
            "tribunal_confidence": recommendation.confidence,
            "tribunal_pressure": recommendation.pressure,
            "selected_slot": recommendation.state.canonical_slot,
        },
    )


def evaluate_tribunal_state_change(
    *,
    verdict: TribunalVerdict,
    current_state_id: str,
    turns_in_current_state: int = 0,
    policy: TransitionPolicy | None = None,
) -> TransitionDecision:
    """Run an explicit Tribunal suggestion through communication transition guards."""
    request = transition_request_from_tribunal(
        verdict=verdict,
        current_state_id=current_state_id,
        turns_in_current_state=turns_in_current_state,
    )
    return evaluate_transition(request, policy=policy)
