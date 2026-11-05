"""STATE128 packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class STATE128Packet:
    """State/mode compressor packet."""

    state_packet_id: str = field(default_factory=lambda: str(uuid4()))
    linked_packet_id: str | None = None
    family: str = "STATE128"
    state: str | None = None
    mode: str | None = None
    authority_level: int = 0
    compressor: dict[str, Any] = field(default_factory=dict)
    transition_reason: str | None = None
    stability: float = 0.0
    hysteresis: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable STATE128 packet."""
        return asdict(self)
