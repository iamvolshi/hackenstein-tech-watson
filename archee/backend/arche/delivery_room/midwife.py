"""
Midwife delivery primitive.

Midwife prepares the response for final human-facing delivery. It does not create
model content. It wraps, labels, and carries delivery metadata.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


MIDWIFE_VERSION = "0.1.0"


@dataclass(slots=True)
class DeliveryRequest:
    request_id: str = field(default_factory=lambda: str(uuid4()))
    raw_text: str = ""
    state_id: str | None = None
    mode_id: str | None = None
    audience: str = "user"
    delivery_intent: str = "answer"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DeliveryEnvelope:
    envelope_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    text: str = ""
    audience: str = "user"
    delivery_intent: str = "answer"
    state_id: str | None = None
    mode_id: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def prepare_delivery(request: DeliveryRequest) -> DeliveryEnvelope:
    """Prepare raw model/core text for downstream pacing and expression gates."""
    text = (request.raw_text or "").strip()
    return DeliveryEnvelope(
        request_id=request.request_id,
        text=text,
        audience=request.audience,
        delivery_intent=request.delivery_intent,
        state_id=request.state_id,
        mode_id=request.mode_id,
        metadata={
            "midwife_version": MIDWIFE_VERSION,
            **request.metadata,
        },
    )
