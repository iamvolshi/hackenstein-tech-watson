"""Memory-domain contracts.

Defines engine interfaces only — what the Memory engine requires of any
storage backend. No implementations.

The Memory engine is the engine's canonical representation of persistent
semantic knowledge. It defines what the engine remembers; applications decide
how to store it.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.memory.models import (
    Memory,
    MemoryEntry,
    MemoryIdentity,
    MemoryRetention,
    MemoryScope,
    MemorySummary,
)

__all__ = [
    "MemoryEngine",
    "MemoryRepository",
    "MemoryValidator",
    "MemoryIdentityProvider",
    "create_memory_for_scope",
    "get_memory",
    "upsert_memory",
    "is_memory_id",
    "canonical_memory_id",
    "MemoryIdentity",
]


def is_memory_id(mid: str | None) -> bool:
    """True if ``mid`` looks like a memory id (``memory_`` prefix)."""
    return bool(mid) and isinstance(mid, str) and mid.startswith("memory_")


def canonical_memory_id(
    scope: MemoryScope,
    *,
    schema_version: int = 1,
) -> str:
    from erie.memory.identity import canonical_memory_id as _cid

    return _cid(scope, schema_version=schema_version)


def create_memory_for_scope(
    engine: "MemoryEngine",
    scope: MemoryScope,
) -> Memory:
    """Create a deterministic memory for a scope."""
    return engine.create_memory(scope)


def get_memory(repo: "MemoryRepository", memory_id: str) -> Memory | None:
    """Fetch a memory by its deterministic ``memory_`` id."""
    if not is_memory_id(memory_id):
        from erie.memory.exceptions import MemoryIdentityError

        raise MemoryIdentityError(f"{memory_id!r} is not a valid canonical memory id.")
    return repo.get_memory(memory_id)


def upsert_memory(repo: "MemoryRepository", memory: Memory) -> Memory:
    """Upsert a memory (idempotent by deterministic canonical id)."""
    return repo.upsert_memory(memory)


@runtime_checkable
class MemoryEngine(Protocol):
    """State backend contract for the ERIE memory layer.

    Implementations must be deterministic: identical inputs must produce
    identical Memories (same memory_id and derived summary).
    """

    @abstractmethod
    def create_memory(self, scope: MemoryScope) -> Memory:
        """Create a deterministic memory for a scope."""

    @abstractmethod
    def add_entry(self, memory: Memory, entry: MemoryEntry) -> Memory:
        """Return a new memory with an entry added (immutable)."""

    @abstractmethod
    def change_retention(
        self,
        memory: Memory,
        entry_id: str,
        retention: MemoryRetention,
    ) -> Memory:
        """Return a new memory with an entry's retention changed."""

    @abstractmethod
    def derive_summary(self, memory: Memory) -> MemorySummary:
        """Derive the immutable memory summary."""


@runtime_checkable
class MemoryRepository(Protocol):
    """Storage contract the Memory engine requires of any backend.

    All reads are by deterministic memory id.
    """

    @abstractmethod
    def get_memory(self, memory_id: str) -> Memory | None:
        """Return the memory with ``memory_`` id, or None."""

    @abstractmethod
    def upsert_memory(self, memory: Memory) -> Memory:
        """Insert or replace ``memory`` (idempotent by memory id)."""

    @abstractmethod
    def get_memory_by_scope(self, scope: MemoryScope) -> Memory | None:
        """Return the memory for a scope, or None."""


@runtime_checkable
class MemoryValidator(Protocol):
    """Validation contract for memory objects."""

    @abstractmethod
    def validate_memory(self, memory: Memory) -> bool:
        """Return True if the memory passes engine validation."""

    @abstractmethod
    def validate_entry(self, entry: MemoryEntry) -> bool:
        """Return True if the entry is valid."""


@runtime_checkable
class MemoryIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for memories."""

    @abstractmethod
    def canonical_memory_id(
        self, scope: MemoryScope, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic memory id from scope."""
