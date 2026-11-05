"""Runtime Persistence-domain contracts.

Defines runtime interfaces only — what the Persistence layer requires of any
registry/storage backend. No implementations.

Persistences consume the Runtime. They model preservation semantics — they
never write or read storage and never serialize data.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.persistence.models import (
    Persistence,
    PersistenceIdentity,
    PersistenceRecovery,
    PersistenceRetention,
    PersistenceSnapshot,
    PersistenceSummary,
)

__all__ = [
    "PersistenceRegistry",
    "PersistenceRepository",
    "PersistenceValidator",
    "PersistenceIdentityProvider",
    "create_persistence_for_runtime",
    "get_persistence",
    "upsert_persistence",
    "is_persistence_id",
    "canonical_persistence_id",
    "PersistenceIdentity",
]


def is_persistence_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a persistence id (``persistence_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith("persistence_")


def canonical_persistence_id(
    runtime_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.persistence.identity import canonical_persistence_id as _cid

    return _cid(runtime_id, schema_version=schema_version)


def create_persistence_for_runtime(
    registry: "PersistenceRegistry",
    runtime_id: str,
) -> Persistence:
    """Create a deterministic persistence for a runtime."""
    return registry.create_persistence(runtime_id)


def get_persistence(
    repo: "PersistenceRepository", persistence_id: str
) -> Persistence | None:
    """Fetch a persistence by its deterministic ``persistence_`` id."""
    if not is_persistence_id(persistence_id):
        from erie.persistence.exceptions import PersistenceIdentityError

        raise PersistenceIdentityError(
            f"{persistence_id!r} is not a valid canonical persistence id."
        )
    return repo.get_persistence(persistence_id)


def upsert_persistence(
    repo: "PersistenceRepository", persistence: Persistence
) -> Persistence:
    """Upsert a persistence (idempotent by deterministic canonical id)."""
    return repo.upsert_persistence(persistence)


@runtime_checkable
class PersistenceRegistry(Protocol):
    """Registry contract for the ERIE persistence layer.

    Implementations must be deterministic: identical inputs must produce
    identical Persistences (same persistence_id and derived summary).
    """

    @abstractmethod
    def create_persistence(self, runtime_id: str) -> Persistence:
        """Create a deterministic persistence."""

    @abstractmethod
    def add_snapshot(
        self,
        persistence: Persistence,
        runtime_snapshot_id: str,
        runtime_state: str,
    ) -> Persistence:
        """Return a new persistence with a snapshot captured."""

    @abstractmethod
    def create_checkpoint(
        self, persistence: Persistence, snapshot_id: str
    ) -> Persistence:
        """Return a new persistence with a checkpoint created."""

    @abstractmethod
    def record_recovery(
        self,
        persistence: Persistence,
        recovery: PersistenceRecovery,
    ) -> Persistence:
        """Return a new persistence with a recovery recorded."""

    @abstractmethod
    def change_retention(
        self, persistence: Persistence, retention: PersistenceRetention
    ) -> Persistence:
        """Return a new persistence with ``retention``."""

    @abstractmethod
    def derive_summary(self, persistence: Persistence) -> PersistenceSummary:
        """Derive the immutable persistence summary."""


@runtime_checkable
class PersistenceRepository(Protocol):
    """Storage contract the Persistence layer requires of any backend.

    All reads are by deterministic persistence id.
    """

    @abstractmethod
    def get_persistence(self, persistence_id: str) -> Persistence | None:
        """Return the persistence with ``persistence_`` id, or None."""

    @abstractmethod
    def upsert_persistence(self, persistence: Persistence) -> Persistence:
        """Insert or replace ``persistence`` (idempotent by id)."""

    @abstractmethod
    def list_persistences(self) -> tuple[Persistence, ...]:
        """Return all registered persistences."""


@runtime_checkable
class PersistenceValidator(Protocol):
    """Validation contract for persistence objects."""

    @abstractmethod
    def validate_persistence(self, persistence: Persistence) -> bool:
        """Return True if the persistence passes validation."""

    @abstractmethod
    def validate_snapshot(self, snapshot: PersistenceSnapshot) -> bool:
        """Return True if the snapshot is valid."""


@runtime_checkable
class PersistenceIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for persistences."""

    @abstractmethod
    def canonical_persistence_id(
        self,
        runtime_id: str,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic persistence id from the runtime id."""
