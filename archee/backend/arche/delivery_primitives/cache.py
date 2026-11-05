"""Expression cache primitive."""

from __future__ import annotations

from typing import Any

from .beat import DeliveryBeat
from .cache_entry import ExpressionCacheEntry
from .thought import DeliveryThought


class ExpressionCache:
    """Store paused or unreleased expression."""

    def __init__(self) -> None:
        self.entries: list[ExpressionCacheEntry] = []

    def cache(
        self,
        *,
        thought: DeliveryThought,
        reason: str,
        released_beats: list[DeliveryBeat] | None = None,
        remaining_beats: list[DeliveryBeat] | None = None,
        resume_hint: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ExpressionCacheEntry:
        entry = ExpressionCacheEntry(
            thought_id=thought.thought_id,
            reason=reason,
            released_beats=released_beats or [],
            remaining_beats=remaining_beats if remaining_beats is not None else [beat for beat in thought.beats if not beat.released],
            resume_hint=resume_hint,
            metadata=metadata or {},
        )
        self.entries.append(entry)
        return entry

    def latest(self) -> ExpressionCacheEntry | None:
        return self.entries[-1] if self.entries else None

    def as_list(self) -> list[dict[str, Any]]:
        return [entry.as_dict() for entry in self.entries]
