"""
Delivery Room facade and trace containers for ARCHEngine.

This module is the outer delivery surface used by FullTurnTrace and future turn
execution. The active Delivery Room internals live in backend.arche.delivery_room:

    Midwife
        -> MetroGnome
        -> Expression Gate

The classes here preserve the older trace shape while pointing it at the real
Delivery Room primitives instead of competing with them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .delivery_policy import build_delivery_policy
from .delivery_primitives import ExpressionGate, Midwife, MetroGnome


DELIVERY_VERSION = "0.2.0"


@dataclass(slots=True)
class CandidateResponse:
    """Candidate response produced before delivery shaping."""

    response_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    content: Any = None
    source: str = "llm"
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable candidate response."""
        return asdict(self)


@dataclass(slots=True)
class DeliveryEnvelope:
    """Compatibility envelope for Midwife output."""

    request_id: str | None = None
    text: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PaceDecision:
    """Compatibility pacing decision for MetroGnome output."""

    request_id: str | None = None
    pace: str = "normal"
    beats: list[Any] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ExpressionGateDecision:
    """Compatibility expression gate decision."""

    request_id: str | None = None
    text: str = ""
    action: str = "release"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class DeliveryPlan:
    """Combined Delivery Room plan for candidate response shaping."""

    packet_id: str | None = None
    midwife: DeliveryEnvelope = field(default_factory=DeliveryEnvelope)
    metronome: PaceDecision = field(default_factory=PaceDecision)
    expression_gate: ExpressionGateDecision = field(default_factory=ExpressionGateDecision)
    constraints: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable delivery plan."""
        return asdict(self)


@dataclass(slots=True)
class DeliveredExpression:
    """Final user-visible expression after delivery shaping."""

    expression_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    content: Any = None
    delivery_plan: DeliveryPlan = field(default_factory=DeliveryPlan)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable delivered expression."""
        return asdict(self)


@dataclass(slots=True)
class DeliveryTrace:
    """Operator-visible Delivery Room trace."""

    packet_id: str | None = None
    candidate: CandidateResponse = field(default_factory=CandidateResponse)
    plan: DeliveryPlan = field(default_factory=DeliveryPlan)
    expression: DeliveredExpression = field(default_factory=DeliveredExpression)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable delivery trace snapshot."""
        return asdict(self)


# Backwards-compatible aliases for older code that expected plan-shaped names.
MetroGnomePlan = PaceDecision
MidwifePlan = DeliveryEnvelope


def create_delivery_trace(
    *,
    raw_text: str = "",
    packet_id: str | None = None,
    request_id: str | None = None,
    state_id: str | None = None,
    mode_id: str | None = None,
    resource_posture: str = "free_first",
    urgency_weight: float = 0.0,
    expression_state: Any | None = None,
    expression_risk: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> DeliveryTrace:
    """Run a no-model Delivery Room pass over already-produced text."""
    active_metadata = metadata or {}
    active_request_id = request_id or str(uuid4())
    policy = build_delivery_policy(
        state=state_id,
        mode=mode_id,
        metadata={
            **active_metadata,
            "resource_posture": resource_posture,
            "urgency_weight": urgency_weight,
            "expression_risk": expression_risk,
        },
    )

    shaped_text = Midwife().shape(raw_text, policy=policy)
    beats = MetroGnome().make_beats(shaped_text, policy=policy)
    gate = ExpressionGate()
    if expression_state is not None and hasattr(expression_state, "state"):
        gate.state = expression_state.state
    can_release = gate.can_release()
    expression_text = shaped_text if can_release else ""
    expression_action = "release" if can_release else "hold"

    candidate = CandidateResponse(
        packet_id=packet_id,
        content=raw_text,
        metadata={"delivery_version": DELIVERY_VERSION, **active_metadata},
    )

    envelope = DeliveryEnvelope(
        request_id=active_request_id,
        text=shaped_text,
        metadata={"delivery_version": DELIVERY_VERSION, **active_metadata},
    )
    pace = PaceDecision(
        request_id=active_request_id,
        pace=policy.pacing_profile.value,
        beats=beats,
        metadata={"typing_speed": policy.typing_speed, "beat_pause_ms": policy.beat_pause_ms},
    )
    expression = ExpressionGateDecision(
        request_id=active_request_id,
        text=expression_text,
        action=expression_action,
        metadata={"gate_open": can_release},
    )

    plan = DeliveryPlan(
        packet_id=packet_id,
        midwife=envelope,
        metronome=pace,
        expression_gate=expression,
        metadata={"delivery_version": DELIVERY_VERSION},
    )

    delivered = DeliveredExpression(
        packet_id=packet_id,
        content=expression.text,
        delivery_plan=plan,
        metadata={"expression_action": expression.action},
    )

    trace_metadata = {"delivery_version": DELIVERY_VERSION}
    if active_metadata:
        trace_metadata.update(active_metadata)

    return DeliveryTrace(
        packet_id=packet_id,
        candidate=candidate,
        plan=plan,
        expression=delivered,
        notes=[
            "Midwife prepared delivery envelope.",
            f"MetroGnome selected {pace.pace} pacing.",
            f"Expression Gate action: {expression.action}.",
        ],
        metadata=trace_metadata,
    )
