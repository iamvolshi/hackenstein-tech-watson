"""Detected event primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class DetectedEvent:
    """Event detected by a sniffer.

    This is observation-level evidence. It says something happened, not what it
    means.
    """

    event_id: str = field(default_factory=lambda: str(uuid4()))
    event_type: str = "unknown"
    source: str = "unknown"
    packet_id: str | None = None
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable detected event."""
        return asdict(self)
