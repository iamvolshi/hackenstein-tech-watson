"""TRUST128 packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class TRUST128Packet:
    """Trust-state packet."""

    trust_id: str = field(default_factory=lambda: str(uuid4()))
    linked_packet_id: str | None = None
    family: str = "TRUST128"
    trust_score: float = 0.0
    direction: str = "neutral"
    relationship_reliability: float = 0.0
    source_reliability: float = 0.0
    route_permission: str | None = None
    freshness: float = 1.0
    sidecar_id: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable TRUST128 packet."""
        return asdict(self)
