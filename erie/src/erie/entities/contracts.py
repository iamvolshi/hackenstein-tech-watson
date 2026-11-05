"""Entity engine contracts (ports).

Abstract interfaces only — no implementations, no storage, no adapters.
(OCME-011 §Contracts). Concrete adapters implement these for Firestore,
Storage, etc., behind the boundary.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.entities.models import (
    CanonicalEntity,
    Entity,
    EntityAlias,
    EntityConfidence,
    EntityIdentity,
    EntityProvenance,
)
from erie.entities.validation import ValidationResult

__all__ = [
    "EntityIdentityProvider",
    "EntityValidator",
    "EntityRepository",
    "EntityResolver",
    "CanonicalEntityRepository",
]


class EntityIdentityProvider(ABC):
    """Deterministic, storage-agnostic identity generation for entities."""

    @abstractmethod
    def entity_id(self, name: str | None, entity_type: str) -> str:
        """Deterministic entity id from name + type."""

    @abstractmethod
    def canonical_entity_id(self, name: str | None, entity_type: str) -> str:
        """Deterministic canonical id from name + type."""

    @abstractmethod
    def normalize_name(self, name: str | None) -> str:
        """Normalize an entity name for identity derivation."""

    @abstractmethod
    def normalize_alias(self, alias: str | None) -> str:
        """Normalize an alias for comparison and deduplication."""


class EntityValidator(ABC):
    """Engine-invariant validation of entity records."""

    @abstractmethod
    def validate_entity(self, entity: Entity) -> ValidationResult:
        """True iff the entity's identity and aliases are internally consistent."""

    @abstractmethod
    def validate_canonical_entity(self, canonical: CanonicalEntity) -> ValidationResult:
        """True iff a canonical entity's id, hash, and lineage are consistent."""

    @abstractmethod
    def validate_alias(self, alias: EntityAlias) -> ValidationResult:
        """True iff an alias's normalized form matches its text."""

    @abstractmethod
    def validate_provenance(self, provenance: EntityProvenance | None) -> ValidationResult:
        """True iff entity provenance has required fields (origin, acquisition_method)."""

    @abstractmethod
    def validate_confidence(self, confidence: EntityConfidence | None) -> ValidationResult:
        """True iff confidence level and weight are in [0, 1]."""


class EntityRepository(ABC):
    """Port for durable entity records (implementation is an adapter concern)."""

    @abstractmethod
    def get(self, entity_id: str) -> Entity | None: ...

    @abstractmethod
    def get_canonical(self, canonical_id: str) -> CanonicalEntity | None: ...

    @abstractmethod
    def add(self, entity: Entity) -> Entity: ...

    @abstractmethod
    def add_canonical(self, canonical: CanonicalEntity) -> CanonicalEntity: ...

    @abstractmethod
    def find_by_type(self, entity_type: str) -> tuple[Entity, ...]: ...

    @abstractmethod
    def find_by_alias(self, alias: str) -> tuple[Entity, ...]: ...


class EntityResolver(ABC):
    """Port for resolving candidate entities against canonicals."""

    @abstractmethod
    def resolve(
        self, candidate: Entity
    ) -> tuple[EntityIdentity, ...]:
        """Resolve a candidate entity to existing canonical entities.

        Returns matching canonical ids (empty if independent).
        """

    @abstractmethod
    def identities(self, candidate: Entity) -> tuple[EntityIdentity, ...]:
        """Return all identity bundles that match the candidate."""


class CanonicalEntityRepository(ABC):
    """Port for durable canonical entity records (implementation is an adapter concern).

    Idempotent by deterministic canonical_id: re-writes with the same canonical_id
    replace, never duplicate. No storage-specific semantics leak into the engine.
    """

    @abstractmethod
    def get_canonical(self, canonical_id: str) -> CanonicalEntity | None:
        """Return the canonical entity with ``canonical_`` id, or None."""

    @abstractmethod
    def add_canonical(self, canonical: CanonicalEntity) -> CanonicalEntity:
        """Add a canonical entity; idempotent by deterministic canonical_id."""

    @abstractmethod
    def find_by_type(self, entity_type: str) -> tuple[CanonicalEntity, ...]:
        """Find canonical entities by entity type."""

    @abstractmethod
    def find_by_alias(self, alias: str) -> tuple[CanonicalEntity, ...]:
        """Find canonical entities whose aliases match the given alias."""

    @abstractmethod
    def merge(
        self, primary: CanonicalEntity, secondary: CanonicalEntity
    ) -> CanonicalEntity:
        """Merge two canonical entities into one (deterministic merge semantics)."""
