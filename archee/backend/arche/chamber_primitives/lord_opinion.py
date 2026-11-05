"""Lord opinion primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from ..pressure import PressurePacket


@dataclass(slots=True)
class LordOpinion:
    """Weighted position from one Lord of the Chamber."""

    opinion_id: str = field(default_factory=lambda: str(uuid4()))
    lord: str = "unknown"
    domain: str = "unknown"
    packet_id: str | None = None
    weight: float = 0.0
    confidence: float = 0.0
    pressure_packet: PressurePacket | None = None
    position: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Lord opinion."""
        return asdict(self)
