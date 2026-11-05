"""Temporal-domain contracts.

Defines interfaces only — what the Tempus engine requires of any storage
or ordering backend. No implementations.

Consumers supply storage/ordering via these contracts, keeping ERIE's
architecture independent of Chronos, Firestore, and application code.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.tempus.exceptions import (
    TimelineConflictError,
    TimelineIdentityError,
    TimelineNotFoundError,
    TimelineValidationError,
)
from erie.tempus.models import (
    CanonicalTimelineEvent,
    EventTimestamp,
    TemporalEventType,
    TemporalPhase,
    TimelineAnchor,
    TimelineEvent,
    TimelineSegment,
)

__all__ = [
    "TimelineOrderingStrategy",
    "TimelineRepository",
    "TimelineValidator",
    "get_event_by_id",
    "insert_canonical_event",
    "insert_event",
    "is_canonical_event_id",
    "is_event_id",
    "resolve_canonical_event",
    "upsert_canonical_event",
    "upsert_event",
]


def is_event_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an engine event id (``event_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith("event_")


def is_canonical_event_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a canonical event id (``canonical_event_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("canonical_event_")


def get_event_by_id(repo: TimelineRepository, eid: str) -> TimelineEvent | None:
    """Fetch a timeline event by its deterministic ``event_`` id."""
    if not is_event_id(eid):
        raise TimelineIdentityError(
            f"{eid!r} is not a valid event id (must start with 'event_')."
        )
    return repo.get_event_by_id(eid)


def _validate_event_for_write(event: TimelineEvent) -> None:
    from erie.tempus.validation import validate_timeline_event

    result = validate_timeline_event(event)
    if not result.valid:
        raise TimelineValidationError("; ".join(issue.message for issue in result.issues))


def _validate_canonical_for_write(canonical: CanonicalTimelineEvent) -> None:
    from erie.tempus.validation import validate_canonical_timeline_event

    result = validate_canonical_timeline_event(canonical)
    if not result.valid:
        raise TimelineValidationError("; ".join(issue.message for issue in result.issues))


def insert_event(repo: TimelineRepository, event: TimelineEvent) -> TimelineEvent:
    """Insert a new valid event (engine-level create, not upsert)."""
    _validate_event_for_write(event)
    if repo.get_event_by_id(event.event_id) is not None:
        raise TimelineConflictError(
            f"Event {event.event_id!r} already exists in repository."
        )
    return repo.upsert_event(event)


def upsert_event(repo: TimelineRepository, event: TimelineEvent) -> TimelineEvent:
    """Upsert a valid timeline event (idempotent by deterministic id)."""
    _validate_event_for_write(event)
    return repo.upsert_event(event)


def insert_canonical_event(
    repo: TimelineRepository, canonical: CanonicalTimelineEvent
) -> CanonicalTimelineEvent:
    """Insert a new valid canonical event (engine-level create, not upsert)."""
    _validate_canonical_for_write(canonical)
    if repo.get_canonical_event_by_id(canonical.canonical_event_id) is not None:
        raise TimelineConflictError(
            f"Canonical event {canonical.canonical_event_id!r} already exists."
        )
    return repo.upsert_canonical_event(canonical)


def upsert_canonical_event(
    repo: TimelineRepository, canonical: CanonicalTimelineEvent
) -> CanonicalTimelineEvent:
    """Upsert a valid canonical event (idempotent by deterministic canonical id)."""
    _validate_canonical_for_write(canonical)
    return repo.upsert_canonical_event(canonical)


def resolve_canonical_event(
    repo: TimelineRepository, eid: str
) -> CanonicalTimelineEvent:
    """Resolve an event id to its canonical timeline event.

    Raises :class:`TimelineNotFoundError` if no canonical exists.
    """
    event = get_event_by_id(repo, eid)
    if event is None:
        raise TimelineNotFoundError(f"Event {eid!r} not found.")
    from erie.tempus.identity import canonical_event_id as _canonical_event_id

    cid = _canonical_event_id(event.event_type, event.source_ref, event.timestamp)
    canonical = repo.get_canonical_event_by_id(cid)
    if canonical is None:
        raise TimelineNotFoundError(
            f"No canonical event for {eid!r} (expected {cid!r})."
        )
    return canonical


@runtime_checkable
class TimelineRepository(Protocol):
    """Storage contract the Tempus engine requires of any timeline backend.

    All reads are by deterministic id. All writes upsert (idempotent).
    """

    @abstractmethod
    def get_event_by_id(self, eid: str) -> TimelineEvent | None:
        """Return the event with ``event_`` id ``eid``, or None."""
        ...

    @abstractmethod
    def upsert_event(self, event: TimelineEvent) -> TimelineEvent:
        """Insert or replace ``event`` (idempotent by deterministic id)."""
        ...

    @abstractmethod
    def get_canonical_event_by_id(
        self, cid: str
    ) -> CanonicalTimelineEvent | None:
        """Return the canonical event with ``canonical_event_`` id ``cid``, or None."""
        ...

    @abstractmethod
    def upsert_canonical_event(
        self, canonical: CanonicalTimelineEvent
    ) -> CanonicalTimelineEvent:
        """Insert or replace ``canonical`` (idempotent by deterministic canonical id)."""
        ...

    @abstractmethod
    def list_canonical_events(
        self,
        *,
        event_type: TemporalEventType | None = None,
        phase: TemporalPhase | None = None,
        source_ref: str | None = None,
        from_epoch_millis: int | None = None,
        to_epoch_millis: int | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[CanonicalTimelineEvent, ...]:
        """List canonical events matching the given filters (immutable snapshot)."""
        ...

    @abstractmethod
    def get_anchors(self, *, event_id: str | None = None) -> tuple[TimelineAnchor, ...]:
        """Return timeline anchors (optionally filtered by event)."""
        ...

    @abstractmethod
    def list_segments(self) -> tuple[TimelineSegment, ...]:
        """Return all timeline segments."""
        ...


@runtime_checkable
class TimelineValidator(Protocol):
    """Validation contract for temporal objects."""

    @abstractmethod
    def validate_timestamp(self, ts: EventTimestamp) -> bool:
        """Return True if the timestamp passes temporal validation."""
        ...

    @abstractmethod
    def validate_interval(self, start: EventTimestamp, end: EventTimestamp) -> bool:
        """Return True if the interval [start, end] is chronologically valid."""
        ...

    @abstractmethod
    def validate_event(self, event: TimelineEvent) -> bool:
        """Return True if the event passes full temporal validation."""
        ...


@runtime_checkable
class TimelineOrderingStrategy(Protocol):
    """Ordering contract — the engine requires deterministic ordering.

    Any implementation must be a pure function of event content, never
    depending on insertion order, runtime state, or storage id.
    """

    @abstractmethod
    def order_events(
        self, events: list[TimelineEvent]
    ) -> tuple[str, ...]:
        """Return event_ids in deterministic chronological order."""
        ...
