"""Chronos-domain contracts.

Defines engine interfaces only — the persistence boundary the Chronos engine
requires of any storage backend. No implementations.

Chronos is ERIE's persistent knowledge memory. The domain models persistence
— a world, its objects, their lifecycles, and their synchronization state. It
never writes or reads storage itself: applications choose the backend, and
reference adapters arrive in later milestones. Everything the engine needs
from storage is expressed here as protocols.

Reads are by deterministic world id; writes are idempotent upserts keyed by
the deterministic world id, so the same world always maps to the same slot.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.chronos.identity import is_world_id
from erie.chronos.models import ChronosWorld, KnowledgeObject

__all__ = [
    "ChronosRepository",
    "is_world_id",
    "get_world",
    "upsert_world",
]


def get_world(repo: "ChronosRepository", world_id: str) -> ChronosWorld | None:
    """Fetch a world by its deterministic ``world_`` id."""
    if not is_world_id(world_id):
        from erie.chronos.exceptions import ChronosIdentityError

        raise ChronosIdentityError(f"{world_id!r} is not a valid canonical world id.")
    return repo.get_world(world_id)


def upsert_world(repo: "ChronosRepository", world: ChronosWorld) -> ChronosWorld:
    """Upsert a world (idempotent by deterministic canonical id)."""
    return repo.upsert_world(world)


@runtime_checkable
class ChronosRepository(Protocol):
    """Storage contract the Chronos engine requires of any backend.

    Persistence is the adapter's responsibility — the engine never performs
    I/O. All reads are by deterministic world id. Implementations must be
    deterministic: identical inputs must produce identical worlds.
    """

    @abstractmethod
    def get_world(self, world_id: str) -> ChronosWorld | None:
        """Return the world with ``world_`` id, or None."""

    @abstractmethod
    def upsert_world(self, world: ChronosWorld) -> ChronosWorld:
        """Insert or replace ``world`` (idempotent by world id)."""

    @abstractmethod
    def get_object(self, world_id: str, object_id: str) -> KnowledgeObject | None:
        """Return the object with ``object_`` id inside a world, or None."""
