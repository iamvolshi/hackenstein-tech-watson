"""SidePlate entry primitive."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from .beat import DeliveryBeat


@dataclass(slots=True)
class SidePlateEntry:
    sideplate_id: str = field(default_factory=lambda: str(uuid4()))
    source_cache_id: str | None = None
    thought_id: str | None = None
    reason: str = ""
    beats: list[DeliveryBeat] = field(default_factory=list)
    reentry_hint: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "sideplate_id": self.sideplate_id,
            "source_cache_id": self.source_cache_id,
            "thought_id": self.thought_id,
            "reason": self.reason,
            "beats": [beat.as_dict() for beat in self.beats],
            "reentry_hint": self.reentry_hint,
            "metadata": self.metadata,
        }
