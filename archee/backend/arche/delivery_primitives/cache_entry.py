"""Expression cache entry primitive."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from .beat import DeliveryBeat


@dataclass(slots=True)
class ExpressionCacheEntry:
    cache_id: str = field(default_factory=lambda: str(uuid4()))
    thought_id: str | None = None
    reason: str = ""
    remaining_beats: list[DeliveryBeat] = field(default_factory=list)
    released_beats: list[DeliveryBeat] = field(default_factory=list)
    resume_hint: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "cache_id": self.cache_id,
            "thought_id": self.thought_id,
            "reason": self.reason,
            "remaining_beats": [beat.as_dict() for beat in self.remaining_beats],
            "released_beats": [beat.as_dict() for beat in self.released_beats],
            "resume_hint": self.resume_hint,
            "metadata": self.metadata,
        }
