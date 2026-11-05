"""SidePlate delivery primitive."""

from __future__ import annotations

from typing import Any

from .cache_entry import ExpressionCacheEntry
from .sideplate_entry import SidePlateEntry


class SidePlate:
    """Hold deferred thought for later conversational re-entry."""

    def __init__(self) -> None:
        self.entries: list[SidePlateEntry] = []

    def defer(
        self,
        *,
        cache_entry: ExpressionCacheEntry,
        reason: str,
        reentry_hint: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SidePlateEntry:
        entry = SidePlateEntry(
            source_cache_id=cache_entry.cache_id,
            thought_id=cache_entry.thought_id,
            reason=reason,
            beats=cache_entry.remaining_beats,
            reentry_hint=reentry_hint,
            metadata=metadata or {},
        )
        self.entries.append(entry)
        return entry

    def latest(self) -> SidePlateEntry | None:
        return self.entries[-1] if self.entries else None

    def as_list(self) -> list[dict[str, Any]]:
        return [entry.as_dict() for entry in self.entries]
