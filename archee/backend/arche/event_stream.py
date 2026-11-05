"""
Event stream primitives for ARCHEngine.

The event stream preserves ordered records for replay, reflection, and trainer
review.

It does not reconstruct memory, assign meaning, decide behavior, authorize
action, or mutate archives. Preservation serves wisdom, not reconstruction.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


EVENT_STREAM_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for event-stream records."""
    return datetime.now(UTC).isoformat()


class StreamEventKind(str, Enum):
    """Kinds of events preserved in a stream."""

    OUTCOME = "outcome"
    OBSERVATION = "observation"
    REFLECTION = "reflection"
    LESSON = "lesson"
    TRUST_SHIFT = "trust_shift"
    MEANING_UPDATE = "meaning_update"
    CUSTOM = "custom"


@dataclass(slots=True)
class StreamEvent:
    """One append-only stream event."""

    event_id: str = field(default_factory=lambda: str(uuid4()))
    sequence: int = 0
    kind: StreamEventKind = StreamEventKind.CUSTOM
    subject: str = ""
    source: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable stream event."""
        return asdict(self)


@dataclass(slots=True)
class ReplayCursor:
    """Cursor marking a replay position in an event stream."""

    cursor_id: str = field(default_factory=lambda: str(uuid4()))
    position: int = 0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable replay cursor."""
        return asdict(self)


@dataclass(slots=True)
class EventStream:
    """Append-only event stream boundary."""

    stream_id: str = field(default_factory=lambda: str(uuid4()))
    events: list[StreamEvent] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable stream snapshot."""
        return {
            "stream_id": self.stream_id,
            "event_count": len(self.events),
            "metadata": dict(self.metadata),
        }

    def append(
        self,
        kind: StreamEventKind,
        subject: str,
        *,
        source: str | None = None,
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> StreamEvent:
        """Append a stream event without interpreting it."""
        event = StreamEvent(
            sequence=len(self.events) + 1,
            kind=kind,
            subject=subject,
            source=source,
            payload=dict(payload or {}),
            metadata=dict(metadata or {}),
        )
        self.events.append(event)
        return event

    def cursor(self, *, position: int | None = None, metadata: dict[str, Any] | None = None) -> ReplayCursor:
        """Create a replay cursor at a stream position."""
        return ReplayCursor(
            position=len(self.events) if position is None else position,
            metadata=dict(metadata or {}),
        )

    def replay(
        self,
        *,
        cursor: ReplayCursor | None = None,
        kind: StreamEventKind | None = None,
        source: str | None = None,
        limit: int | None = None,
    ) -> list[StreamEvent]:
        """Replay stream events after a cursor with optional filters."""
        start = cursor.position if cursor is not None else 0
        replay_events = [event for event in self.events if event.sequence > start]
        if kind is not None:
            replay_events = [event for event in replay_events if event.kind == kind]
        if source is not None:
            replay_events = [event for event in replay_events if event.source == source]
        if limit is not None:
            replay_events = replay_events[:limit]
        return replay_events

    def get_events(self) -> list[dict[str, Any]]:
        """Return stream events for operator-visible diagnostics."""
        return [event.as_dict() for event in self.events]


def create_event_stream(*, metadata: dict[str, Any] | None = None) -> EventStream:
    """Create an append-only event stream."""
    return EventStream(metadata=dict(metadata or {}))


def create_stream_event(
    kind: StreamEventKind,
    subject: str,
    *,
    sequence: int = 0,
    source: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> StreamEvent:
    """Create a standalone stream event without appending it."""
    return StreamEvent(
        sequence=sequence,
        kind=kind,
        subject=subject,
        source=source,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )
