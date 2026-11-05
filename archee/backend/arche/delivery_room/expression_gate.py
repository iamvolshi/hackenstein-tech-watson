"""
Expression Gate primitive.

Expression Gate decides whether prepared output may be expressed now, held,
interrupted, cached, resumed, or suppressed. It is the final behavioral gate
before user-facing delivery.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


EXPRESSION_GATE_VERSION = "0.1.0"


@dataclass(slots=True)
class ExpressionGateState:
    gate_open: bool = True
    user_is_typing: bool = False
    user_interrupted: bool = False
    voice_channel_active: bool = False
    partial_response_cached: bool = False
    cached_text: str | None = None
    last_event_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ExpressionGateRequest:
    request_id: str = field(default_factory=lambda: str(uuid4()))
    text: str = ""
    gate_state: ExpressionGateState = field(default_factory=ExpressionGateState)
    expression_risk: float = 0.0
    urgency_weight: float = 0.0
    allow_interrupt: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ExpressionGateDecision:
    decision_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    action: str = "express"
    text: str = ""
    cache_text: str | None = None
    gate_open: bool = True
    reason: str = "safe to express"
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_expression_gate(request: ExpressionGateRequest) -> ExpressionGateDecision:
    """Evaluate whether output may pass through the final expression gate."""
    state = request.gate_state
    text = (request.text or "").strip()

    if request.expression_risk >= 0.9:
        return ExpressionGateDecision(
            request_id=request.request_id,
            action="suppress",
            text="",
            cache_text=text,
            gate_open=False,
            reason="expression risk too high; output suppressed and cached",
            metadata={"expression_gate_version": EXPRESSION_GATE_VERSION, **request.metadata},
        )

    if request.allow_interrupt and (state.user_interrupted or state.user_is_typing):
        return ExpressionGateDecision(
            request_id=request.request_id,
            action="cache_partial",
            text="",
            cache_text=text,
            gate_open=False,
            reason="user activity interrupted expression; response cached",
            metadata={"expression_gate_version": EXPRESSION_GATE_VERSION, **request.metadata},
        )

    if not state.gate_open and request.urgency_weight < 0.9:
        return ExpressionGateDecision(
            request_id=request.request_id,
            action="hold",
            text="",
            cache_text=text,
            gate_open=False,
            reason="expression gate closed; holding response",
            metadata={"expression_gate_version": EXPRESSION_GATE_VERSION, **request.metadata},
        )

    if state.partial_response_cached and state.cached_text:
        merged = f"{state.cached_text}\n\n{text}" if text else state.cached_text
        return ExpressionGateDecision(
            request_id=request.request_id,
            action="resume",
            text=merged.strip(),
            cache_text=None,
            gate_open=True,
            reason="cached partial response resumed",
            metadata={"expression_gate_version": EXPRESSION_GATE_VERSION, **request.metadata},
        )

    return ExpressionGateDecision(
        request_id=request.request_id,
        action="express",
        text=text,
        cache_text=None,
        gate_open=True,
        reason="safe to express",
        metadata={"expression_gate_version": EXPRESSION_GATE_VERSION, **request.metadata},
    )
