"""Relationship-domain contracts.

Defines engine-only interfaces (ports) — abstract, no implementation.
Consumers supply storage, identity resolution, and validation via these
contracts. (OCME-010 §Contracts.)

Interfaces:
  - :class:`RelationshipIdentityProvider` — deterministic identity generation.
  - :class:`RelationshipValidator` — engine-invariant relationship validation.
  - :class:`RelationshipRepository` — durable relationship persistence.

Helper functions for dedup lineage operate against
:class:`IRelationshipStore` (a lower-level storage Protocol).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable

from erie.relationships.exceptions import (
    RelationshipConflictError,
    RelationshipIdentityError,
    RelationshipNotFoundError,
)
from erie.relationships.models import (
    CanonicalRelationship,
    EndpointRef,
    Relationship,
    RelationshipDirection,
    RelationshipIdentity,
    RelationshipProvenance,
)
from erie.relationships.validation import ValidationResult

__all__ = [
    "IRelationshipStore",
    "RelationshipIdentityProvider",
    "RelationshipRepository",
    "RelationshipValidator",
    "dedup_canonical_relationship",
    "find_canonical_relationship",
    "get_relationship_by_id",
    "insert_canonical_relationship",
    "insert_relationship",
    "is_canonical_id",
    "is_relationship_id",
    "resolve_canonical_relationship",
    "upsert_canonical_relationship",
    "upsert_relationship",
]


def is_relationship_id(rid: str | None) -> bool:
    """Return True if ``rid`` looks like an engine relationship id."""
    return bool(rid) and isinstance(rid, str) and rid.startswith("rel_")


def is_canonical_id(cid: str | None) -> bool:
    """Return True if ``cid`` looks like a canonical relationship id."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("canonical_rel_")


class RelationshipIdentityProvider(ABC):
    """Deterministic, storage-agnostic identity generation for relationships."""

    @abstractmethod
    def relationship_id(
        self,
        source: EndpointRef,
        target: EndpointRef,
        rel_type: str,
        direction: RelationshipDirection,
    ) -> str:
        """Compute the deterministic ``rel_`` id for a relationship."""

    @abstractmethod
    def canonical_id(
        self,
        source: EndpointRef,
        target: EndpointRef,
        rel_type: str,
        direction: RelationshipDirection,
    ) -> str:
        """Compute the deterministic ``canonical_rel_`` id for a relationship."""

    @abstractmethod
    def identity(
        self,
        source: EndpointRef,
        target: EndpointRef,
        rel_type: str,
        direction: RelationshipDirection,
    ) -> RelationshipIdentity:
        """Compute the full identity bundle for a relationship."""


class RelationshipValidator(ABC):
    """Engine-invariant validation of relationship records."""

    @abstractmethod
    def validate_relationship(self, rel: Relationship) -> ValidationResult:
        """Validate engine invariants of a :class:`Relationship`."""

    @abstractmethod
    def validate_canonical_relationship(
        self, canonical: CanonicalRelationship
    ) -> ValidationResult:
        """Validate engine invariants of a :class:`CanonicalRelationship`."""

    @abstractmethod
    def validate_provenance(
        self, provenance: RelationshipProvenance | None
    ) -> ValidationResult:
        """Validate engine invariants of a :class:`RelationshipProvenance`."""

    @abstractmethod
    def validate_endpoint(self, ref: EndpointRef | None) -> ValidationResult:
        """Validate an :class:`EndpointRef`."""


class RelationshipRepository(ABC):
    """Port for durable relationship records (implementation is an adapter concern).

    Idempotent by deterministic id: re-writes with the same id replace, never
    duplicate. No storage-specific semantics leak into the engine.
    """

    @abstractmethod
    def get_relationship(self, relationship_id: str) -> Relationship | None:
        """Return the relationship with ``rel_`` id, or None."""

    @abstractmethod
    def get_canonical(self, canonical_id: str) -> CanonicalRelationship | None:
        """Return the canonical relationship with ``canonical_rel_`` id, or None."""

    @abstractmethod
    def add(self, rel: Relationship) -> Relationship:
        """Add a relationship; idempotent by deterministic id."""

    @abstractmethod
    def add_canonical(self, canonical: CanonicalRelationship) -> CanonicalRelationship:
        """Add a canonical relationship; idempotent by deterministic canonical_id."""

    @abstractmethod
    def find_canonical(
        self,
        source: EndpointRef,
        target: EndpointRef,
        rel_type: str,
        direction: RelationshipDirection,
    ) -> CanonicalRelationship | None:
        """Look up a canonical relationship by its deterministic identity."""


def get_relationship_by_id(store: IRelationshipStore, rid: str) -> Relationship | None:
    """Fetch a relationship by its deterministic ``rel_`` id from the store."""
    if not is_relationship_id(rid):
        raise RelationshipIdentityError(
            f"{rid!r} is not a valid relationship id (must start with 'rel_')."
        )
    return store.get_relationship_by_id(rid)


def insert_relationship(store: IRelationshipStore, rel: Relationship) -> Relationship:
    """Insert a new relationship into the store (engine-level upsert)."""
    if store.get_relationship_by_id(rel.relationship_id) is not None:
        raise RelationshipConflictError(
            f"Relationship {rel.relationship_id!r} already exists in store."
        )
    return store.upsert_relationship(rel)


def upsert_relationship(store: IRelationshipStore, rel: Relationship) -> Relationship:
    """Upsert a relationship (insert or replace)."""
    return store.upsert_relationship(rel)


def find_canonical_relationship(
    store: IRelationshipStore,
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str,
    direction: RelationshipDirection,
) -> CanonicalRelationship | None:
    """Look up a canonical relationship by its deterministic identity."""
    from erie.relationships.identity import canonical_relationship_id

    cid = canonical_relationship_id(source, target, rel_type, direction)
    return store.get_canonical_relationship_by_id(cid)


def insert_canonical_relationship(
    store: IRelationshipStore, canonical: CanonicalRelationship
) -> CanonicalRelationship:
    """Insert a canonical relationship (engine-level create)."""
    if store.get_canonical_relationship_by_id(canonical.canonical_id) is not None:
        raise RelationshipConflictError(
            f"Canonical relationship {canonical.canonical_id!r} already exists."
        )
    return store.upsert_canonical_relationship(canonical)


def upsert_canonical_relationship(
    store: IRelationshipStore, canonical: CanonicalRelationship
) -> CanonicalRelationship:
    """Upsert a canonical relationship (insert or replace)."""
    return store.upsert_canonical_relationship(canonical)


def dedup_canonical_relationship(
    store: IRelationshipStore, canonical: CanonicalRelationship
) -> CanonicalRelationship | None:
    """Determine whether ``canonical`` is a duplicate of an existing canonical.

    Returns the existing :class:`CanonicalRelationship` if this is a duplicate
    (same deterministic ``canonical_id``), otherwise returns ``canonical`` itself
    unchanged (to be stored as new).
    """
    existing = store.get_canonical_relationship_by_id(canonical.canonical_id)
    if existing is not None:
        return None
    return canonical


def resolve_canonical_relationship(
    store: IRelationshipStore, rid: str
) -> CanonicalRelationship:
    """Resolve a relationship id to its canonical canonical-relationship.

    Raises :class:`RelationshipNotFoundError` if no canonical exists.
    """
    rel = get_relationship_by_id(store, rid)
    if rel is None:
        raise RelationshipNotFoundError(f"Relationship {rid!r} not found.")
    from erie.relationships.identity import canonical_relationship_id

    cid = canonical_relationship_id(rel.source, rel.target, rel.type, rel.direction)
    canonical = store.get_canonical_relationship_by_id(cid)
    if canonical is None:
        raise RelationshipNotFoundError(
            f"No canonical relationship for {rid!r} (expected {cid!r})."
        )
    return canonical


@runtime_checkable
class IRelationshipStore(Protocol):
    """Storage contract the ERIE engine requires of any relationship backend.

    Implementations may back this with Firestore, Postgres, in-memory dicts,
    or any other store. The engine never depends on storage — only on this
    contract.

    All reads are by deterministic id. All writes upsert (idempotent).
    """

    @abstractmethod
    def get_relationship_by_id(self, rid: str) -> Relationship | None:
        """Return the relationship with ``rel_`` id ``rid``, or None."""
        ...

    @abstractmethod
    def upsert_relationship(self, rel: Relationship) -> Relationship:
        """Insert or replace ``rel`` (idempotent by deterministic id)."""
        ...

    @abstractmethod
    def get_canonical_relationship_by_id(self, cid: str) -> CanonicalRelationship | None:
        """Return the canonical relationship with ``canonical_rel_`` id ``cid``, or None."""
        ...

    @abstractmethod
    def upsert_canonical_relationship(
        self, canonical: CanonicalRelationship
    ) -> CanonicalRelationship:
        """Insert or replace ``canonical`` (idempotent by deterministic canonical_id)."""
        ...

    @abstractmethod
    def list_canonical_relationships(
        self,
        *,
        source: EndpointRef | None = None,
        target: EndpointRef | None = None,
        rel_type: str | None = None,
        direction: RelationshipDirection | None = None,
        exact_duplicate_of: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[CanonicalRelationship, ...]:
        """List canonical relationships matching the given filters (immutable snapshot)."""
        ...
