"""PRESSURE128 packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class PRESSURE128Packet:
    """Behavioral pressure packet."""

    pressure_id: str = field(default_factory=lambda: str(uuid4()))
    linked_packet_id: str | None = None
    family: str = "PRESSURE128"
    pressure_level: float = 0.0
    novelty_pressure: float = 0.0
    threat_pressure: float = 0.0
    social_pressure: float = 0.0
    reward_pressure: float = 0.0
    drift_pressure: float = 0.0
    release_recommendation: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable PRESSURE128 packet."""
        return asdict(self)
