"""Sniffer report primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .detected_event import DetectedEvent


@dataclass(slots=True)
class SnifferReport:
    """Collected sniffer detections for one packet."""

    packet_id: str | None = None
    events: list[DetectedEvent] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable sniffer report."""
        return asdict(self)
