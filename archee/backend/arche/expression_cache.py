"""
Expression cache primitives for ARCHEngine.

ExpressionCache owns immediacy. It is not long-term memory, recall, archive,
or truth. It supports delivery interruption, stream pauses, mid-sentence
cancellation, and short-lived expression reuse.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


EXPRESSION_CACHE_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for expression cache records."""
    return datetime.now(UTC).isoformat()


class ExpressionCacheStatus(str, Enum):
    """Lifecycle state for a cached expression entry."""

    ACTIVE = "active"
    PAUSED = "paused"
    INTERRUPTED = "interrupted"
    DELIVERED = "delivered"
    EVICTED = "evicted"


@dataclass(slots=True)
class ExpressionFragment:
    """One short-lived piece of expression."""

    fragment_id: str = field(default_factory=lambda: str(uuid4()))
    content: str = ""
    index: int = 0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable expression fragment snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ExpressionEntry:
    """Short-lived expression buffer entry."""

    entry_id: str = field(default_factory=lambda: str(uuid4()))
    source_id: str | None = None
    status: ExpressionCacheStatus = ExpressionCacheStatus.ACTIVE
    fragments: list[ExpressionFragment] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    modified_at: str = field(default_factory=now_utc_iso)
    expires_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable expression entry snapshot."""
        return asdict(self)

    def append_fragment(
        self,
        content: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> ExpressionFragment:
        """Append an expression fragment to this entry."""
        fragment = ExpressionFragment(
            content=content,
            index=len(self.fragments),
            metadata=dict(metadata or {}),
        )
        self.fragments.append(fragment)
        self.touch()
        return fragment

    def text(self) -> str:
        """Return the concatenated expression text."""
        return "".join(fragment.content for fragment in self.fragments)

    def pause(self) -> None:
        """Mark delivery as paused."""
        self.status = ExpressionCacheStatus.PAUSED
        self.touch()

    def interrupt(self) -> None:
        """Mark delivery as interrupted."""
        self.status = ExpressionCacheStatus.INTERRUPTED
        self.touch()

    def mark_delivered(self) -> None:
        """Mark delivery as completed."""
        self.status = ExpressionCacheStatus.DELIVERED
        self.touch()

    def evict(self) -> None:
        """Mark the entry as evicted without preserving it."""
        self.status = ExpressionCacheStatus.EVICTED
        self.touch()

    def touch(self) -> None:
        """Mark the entry as changed."""
        self.modified_at = now_utc_iso()


@dataclass(slots=True)
class ExpressionCache:
    """Short-lived delivery buffer.

    The cache does not preserve, archive, retrieve, or judge expression. It only
    holds immediate fragments long enough to support delivery behavior.
    """

    cache_id: str = field(default_factory=lambda: str(uuid4()))
    entries: list[ExpressionEntry] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    modified_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable expression cache snapshot."""
        return asdict(self)

    def remember(
        self,
        content: str,
        *,
        source_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ExpressionEntry:
        """Create a short-lived cache entry with an initial fragment."""
        entry = ExpressionEntry(source_id=source_id, metadata=dict(metadata or {}))
        entry.append_fragment(content)
        self.entries.append(entry)
        self.touch()
        return entry

    def latest(self) -> ExpressionEntry | None:
        """Return the latest cache entry, if any."""
        if not self.entries:
            return None
        return self.entries[-1]

    def find(self, entry_id: str) -> ExpressionEntry | None:
        """Find a cache entry by id."""
        for entry in self.entries:
            if entry.entry_id == entry_id:
                return entry
        return None

    def evict(self, entry_id: str) -> ExpressionEntry | None:
        """Evict a cache entry without deleting the trace object."""
        entry = self.find(entry_id)
        if entry is None:
            return None
        entry.evict()
        self.touch()
        return entry

    def clear(self) -> None:
        """Evict all entries and clear the cache list."""
        for entry in self.entries:
            entry.evict()
        self.entries.clear()
        self.touch()

    def touch(self) -> None:
        """Mark the cache as changed."""
        self.modified_at = now_utc_iso()


def create_expression_fragment(
    content: str,
    *,
    index: int = 0,
    metadata: dict[str, Any] | None = None,
) -> ExpressionFragment:
    """Create a short-lived expression fragment."""
    return ExpressionFragment(content=content, index=index, metadata=dict(metadata or {}))


def create_expression_entry(
    *,
    source_id: str | None = None,
    fragments: list[ExpressionFragment] | None = None,
    status: ExpressionCacheStatus = ExpressionCacheStatus.ACTIVE,
    metadata: dict[str, Any] | None = None,
) -> ExpressionEntry:
    """Create a short-lived expression entry."""
    return ExpressionEntry(
        source_id=source_id,
        fragments=list(fragments or []),
        status=status,
        metadata=dict(metadata or {}),
    )


def create_expression_cache(
    *,
    entries: list[ExpressionEntry] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExpressionCache:
    """Create a short-lived expression cache."""
    return ExpressionCache(entries=list(entries or []), metadata=dict(metadata or {}))
