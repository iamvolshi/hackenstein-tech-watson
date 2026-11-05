"""Stable engine packet primitive for ARCHEngine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class EnginePacket:
    """Stable packet identity for one engine-facing moment."""

    packet_id: str = field(default_factory=lambda: str(uuid4()))
    input_id: str | None = None
    origin: str = "user_text"
    payload: Any = None
    packet_type: str = "INPUT"
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    trace_ids: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable engine packet."""
        return asdict(self)
