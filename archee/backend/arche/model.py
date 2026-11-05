"""
LLM interface primitives for ARCHEngine.

TRUST Balancer selects or describes a cognition route.
The model layer receives a constrained model request and returns a candidate
response for Delivery Room.

This layer does not own governance, state/mode authority, delivery shaping, or
archive learning.

These objects are structural only. They do not select providers, call APIs,
stream tokens, or execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .core import ResponseSeed
from .delivery import CandidateResponse
from .persona_communication_packet import PersonaCommunicationPacket
from .trust_balancer import CognitionRoute, TrustBalanceDecision


MODEL_INTERFACE_VERSION = "0.2.0"

MODEL_REQUEST_STATUSES = (
    "pending",
    "authorized",
    "blocked",
    "completed",
    "failed",
)


@dataclass(slots=True)
class ModelRequest:
    """Constrained request passed to a model provider later."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    response_seed: ResponseSeed | None = None
    persona_communication_packet: PersonaCommunicationPacket | None = None
    trust_decision: TrustBalanceDecision | None = None
    route: CognitionRoute | None = None
    constraints: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable model request."""
        return asdict(self)


@dataclass(slots=True)
class ModelResult:
    """Result returned by a model provider later."""

    result_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    packet_id: str | None = None
    candidate_response: CandidateResponse = field(default_factory=CandidateResponse)
    status: str = "pending"
    usage: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable model result."""
        return asdict(self)


@dataclass(slots=True)
class ModelTrace:
    """Operator-visible model interface trace."""

    packet_id: str | None = None
    request: ModelRequest = field(default_factory=ModelRequest)
    result: ModelResult = field(default_factory=ModelResult)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable model trace."""
        return asdict(self)
