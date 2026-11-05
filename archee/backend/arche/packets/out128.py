"""OUT128 packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class OUT128Packet:
    """Outcome and consequence packet.

    OUT128 says what happened after ARCHE acted.
    """

    outcome_id: str = field(default_factory=lambda: str(uuid4()))
    linked_packet_id: str | None = None
    family: str = "OUT128"
    outcome_class: str = "unknown"
    result: str = "partial"
    user_reaction: str | None = None
    risk_delta: float = 0.0
    trust_delta: float = 0.0
    confidence_delta: float = 0.0
    state_delta: str | None = None
    mode_delta: str | None = None
    lesson_candidate: bool = False
    recovery_needed: bool = False
    archive_id: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable OUT128 packet."""
        return asdict(self)
