"""Canon-domain contracts.

Defines engine interfaces only — what the Canon engine requires of any storage
or ordering backend. No implementations.

Consumers supply storage/ordering via these contracts, keeping ERIE's
architecture independent of Chronos, Firestore, and application code.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.canon.exceptions import (
    CanonConflictError,
    CanonIdentityError,
)
from erie.canon.models import (
    Canon,
    CanonEvent,
    CanonicalCanonEvent,
    TemporalReference,
    TimeSpan,
)

__all__ = [
    "CanonRepository",
    "CanonValidator",
    "CanonIdentityProvider",
    "get_event_by_id",
    "get_canonical_event_by_id",
    "upsert_event",
    "upsert_canonical_event",
    "insert_event",
    "insert_canonical_event",
    "validate_canon",
]


def is_event_id(eid: str | None) -> bool:
    """True if ``eid`` looks like a canon event id (``event_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith("event_")


def is_canonical_event_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a canonical canon event id (``canon_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("canon_")


def get_event_by_id(repo: "CanonRepository", eid: str) -> CanonEvent | None:
    """Fetch a canon event by its deterministic ``event_`` id."""
    if not is_event_id(eid):
        raise CanonIdentityError(
            f"{eid!r} is not a valid event id (must start with 'event_')."
        )
    return repo.get_event_by_id(eid)


def get_canonical_event_by_id(
    repo: "CanonRepository", cid: str
) -> CanonicalCanonEvent | None:
    """Fetch a canonical canon event by its deterministic ``canon_`` id."""
    if not is_canonical_event_id(cid):
        raise CanonIdentityError(
            f"{cid!r} is not a valid canonical id (must start with 'canon_')."
        )
    return repo.get_canonical_event_by_id(cid)


def upsert_event(repo: "CanonRepository", event: CanonEvent) -> CanonEvent:
    """Upsert a canon event (idempotent by deterministic id)."""
    return repo.upsert_event(event)


def upsert_canonical_event(
    repo: "CanonRepository", canonical: CanonicalCanonEvent
) -> CanonicalCanonEvent:
    """Upsert a canonical canon event (idempotent by deterministic canonical id)."""
    return repo.upsert_canonical_event(canonical)


def insert_event(repo: "CanonRepository", event: CanonEvent) -> CanonEvent:
    """Insert a new event (engine-level create, not upsert)."""
    if repo.get_event_by_id(event.event_id) is not None:
        raise CanonConflictError(
            f"Event {event.event_id!r} already exists in repository."
        )
    return repo.upsert_event(event)


def insert_canonical_event(
    repo: "CanonRepository", canonical: CanonicalCanonEvent
) -> CanonicalCanonEvent:
    """Insert a canonical event (engine-level create, not upsert)."""
    if repo.get_canonical_event_by_id(canonical.canonical_id) is not None:
        raise CanonConflictError(
            f"Canonical event {canonical.canonical_id!r} already exists."
        )
    return repo.upsert_canonical_event(canonical)


def validate_canon(repo: "CanonRepository", canon: Canon) -> bool:
    """Validate a canon against the repository (delegates to canonical validator)."""
    return repo.validate_canon(canon)


@runtime_checkable
class CanonRepository(Protocol):
    """Storage contract the Canon engine requires of any backend.

    All reads are by deterministic id. All writes upsert (idempotent).
    """

    @abstractmethod
    def get_event_by_id(self, eid: str) -> CanonEvent | None:
        """Return the event with ``event_`` id ``eid``, or None."""
        ...

    @abstractmethod
    def upsert_event(self, event: CanonEvent) -> CanonEvent:
        """Insert or replace ``event`` (idempotent by deterministic id)."""
        ...

    @abstractmethod
    def get_canonical_event_by_id(self, cid: str) -> CanonicalCanonEvent | None:
        """Return the canonical event with ``canon_`` id ``cid``, or None."""
        ...

    @abstractmethod
    def upsert_canonical_event(
        self, canonical: CanonicalCanonEvent
    ) -> CanonicalCanonEvent:
        """Insert or replace ``canonical`` (idempotent by deterministic canonical id)."""
        ...

    @abstractmethod
    def list_canonical_events(
        self,
        *,
        event_type: str | None = None,
        source: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[CanonicalCanonEvent, ...]:
        """List canonical events matching the given filters (immutable snapshot)."""
        ...

    @abstractmethod
    def validate_canon(self, canon: Canon) -> bool:
        """Validate a canon structure against engine invariants."""
        ...


@runtime_checkable
class CanonValidator(Protocol):
    """Validation contract for canon objects."""

    @abstractmethod
    def validate_event(self, event: CanonEvent) -> bool:
        """Return True if the event passes canon validation."""
        ...

    @abstractmethod
    def validate_canonical_event(
        self, canonical: CanonicalCanonEvent
    ) -> bool:
        """Return True if the canonical event passes canon validation."""
        ...

    @abstractmethod
    def validate_temporal_reference(
        self, ts: TemporalReference
    ) -> bool:
        """Return True if the temporal reference is valid."""
        ...

    @abstractmethod
    def validate_time_span(self, span: TimeSpan) -> bool:
        """Return True if the time span is chronologically valid."""
        ...


@runtime_checkable
class CanonIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity generation for canon events."""

    @abstractmethod
    def event_id(
        self,
        event_type: str,
        description: str,
        ts: TemporalReference | None,
    ) -> str:
        """Return the deterministic ``event_`` id for the given semantics."""

    @abstractmethod
    def canonical_event_id(
        self,
        event_type: str,
        description: str,
        ts: TemporalReference | None,
    ) -> str:
        """Return the deterministic ``canon_`` id for the given semantics."""

    @abstractmethod
    def normalize_description(self, desc: str | None) -> str:
        """Normalize an event description for identity derivation."""

    @abstractmethod
    def normalize_temporal_ref(self, ts: TemporalReference | None) -> str:
        """Normalize a temporal reference into its deterministic key."""
