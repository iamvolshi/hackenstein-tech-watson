"""Raw input packet primitive for ARCHEngine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


PACKET_VERSION = "0.2.0"

PACKET_ORIGINS = (
    "user_text",
    "user_voice",
    "sensor",
    "system",
    "admin",
    "archive",
    "seed",
)


@dataclass(slots=True)
class RawInput:
    """Observed input before Packet Broker normalization."""

    input_id: str = field(default_factory=lambda: str(uuid4()))
    origin: str = "user_text"
    content: Any = None
    received_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable raw input."""
        return asdict(self)
