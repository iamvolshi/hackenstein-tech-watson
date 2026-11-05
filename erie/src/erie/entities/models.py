"""Entity domain models.

Frozen, immutable dataclasses for the canonical entity domain. These are the
shapes the entity engine moves; they carry no vendor types and no
persistence concerns.

Identity strategy (deterministic, ERIE-authoritative; no UUIDs, no timestamps,
no storage ids):
  - entity_id     = "entity_"     + sha256(type + ":" + normalized_name)[:16]
  - canonical_id  = "canonical_"  + sha256(normalized_name + ":" + type)[:16]

Normalized form is lowercase + trimmed + whitespace-collapsed, mirroring
SHERLOCK's ``normalizeSpecialistId`` (specialistIdentity.js:124-128) and the
deterministic identity pattern of ``claim_id`` (claimEngine.js:41-43) and
``canonical_id`` (evidence identity.py).

Alias normalization and preferred-alias selection preserve SHERLOCK semantics
from ``specialistIdentity.js``: aliases are normalized (trim + lowercase),
matched case-insensitively, and a canonical name is selected from the alias set
(preferring the canonical kind, then shortest, then alphabetical).

Entity types are extensible (OCME-011 §Entity Types): built-in types plus
runtime registration via :func:`register_entity_type`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


def _normalize_alias(value: str) -> str:
    """Normalize an alias: lowercase, strip, collapse internal whitespace."""
    return " ".join(str(value).lower().strip().split())


class EntityType(StrEnum):
    """Built-in entity types covering the node vocabulary SHERLOCK uses.

    Additional types can be registered at runtime via
    :func:`register_entity_type` (OCME-011 §extensibility) so that engine
    internals never need to change to introduce new vocabulary.
    """

    PERSON = "person"
    ORGANIZATION = "organization"
    LOCATION = "location"
    CONCEPT = "concept"
    ARTIFACT = "artifact"
    SYSTEM = "system"
    SPECIALIST = "specialist"

    @property
    def is_builtin(self) -> bool:
        """True if this type is a built-in (engine-authored) entity type."""
        return True


#: Registry of additional entity types registered at runtime without modifying
#: engine internals (OCME-011 §extensibility).
_EXTENSION_REGISTRY: set[str] = set()


def register_entity_type(name: str) -> str:
    """Register a new entity type without modifying engine internals.

    Returns the normalized (lowercase, stripped, whitespace-collapsed) type
    string so callers can use it directly as an ``EntityType``-compatible value.

    Example::

        ext_type = register_entity_type("cryptocurrency")
        entity = create_entity("Bitcoin", ext_type)
    """
    normalized = " ".join(str(name).lower().strip().split())
    if not normalized:
        raise ValueError("Entity type name must be non-empty.")
    _EXTENSION_REGISTRY.add(normalized)
    return normalized


def is_valid_entity_type(value: str | EntityType) -> bool:
    """True if ``value`` is a known built-in or registered entity type."""
    s = str(value)
    try:
        EntityType(s)
        return True
    except ValueError:
        pass
    return s in _EXTENSION_REGISTRY


def _format_type_value(ent_type: str | EntityType) -> str:
    """Normalize an entity-type value for identity derivation."""
    return str(ent_type)


class AliasKind(StrEnum):
    """The role of an alias on an entity."""

    CANONICAL = "canonical"
    ALIAS = "alias"
    NICKNAME = "nickname"
    CODENAME = "codename"


class EntityStatus(StrEnum):
    """Lifecycle status of an entity."""

    ACTIVE = "active"
    MERGED = "merged"
    RETIRED = "retired"


class ResolutionKind(StrEnum):
    """How a candidate entity relates to existing canonical entities."""

    DUPLICATE = "duplicate"
    REFINED = "refined"
    SUPERSEDED = "superseded"
    CONTRADICTORY = "contradictory"
    INDEPENDENT = "independent"


@dataclass(frozen=True)
class EntityConfidence:
    """Immutable, explainable confidence for an entity's canonical identity.

    ``level`` is in [0, 1]. ``method`` records how confidence was derived
    (e.g., ``"explicit"``, ``"evidence_weighted"``, ``"formula"``,
    ``"inherited"``). The remaining fields record the confidence inputs so
    every entity remains explainable (OCME-011 §Confidence).
    """

    level: float = 1.0
    method: str = "explicit"
    evidence_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    weight: float = 1.0
    sources: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.level < 0.0 or self.level > 1.0:
            raise ValueError("EntityConfidence.level must be in [0, 1].")
        if self.weight < 0.0 or self.weight > 1.0:
            raise ValueError("EntityConfidence.weight must be in [0, 1].")


@dataclass(frozen=True)
class EntityAlias:
    """An alias by which an entity is also known.

    ``normalized`` is the lowercase-trimmed-collapsed form used for identity
    comparison and deduplication, computed at construction time.
    """

    alias: str
    kind: AliasKind = AliasKind.ALIAS
    normalized: str = ""

    def __post_init__(self) -> None:
        if not self.normalized:
            object.__setattr__(self, "normalized", _normalize_alias(self.alias))

    def __str__(self) -> str:
        return self.alias


@dataclass(frozen=True)
class EntityIdentity:
    """The deterministic identity bundle for an entity.

    Bundles ``entity_id`` and ``canonical_id`` so they can be compared,
    validated, and carried through resolution without recomputation.
    ``type`` is ``str`` to support both built-in and registered entity types.
    """

    entity_id: str
    canonical_id: str
    type: str
    normalized_name: str
    alias_count: int = 0


@dataclass(frozen=True)
class ChainEntry:
    """A single, immutable chain-of-custody event for an entity.

    ``occurred_at`` is optional caller-supplied provenance data (not used for
    any identity derivation). ``stage``/``actor`` are required.
    """

    stage: str
    actor: str
    description: str = ""
    occurred_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EntityProvenance:
    """Immutable provenance bound to an entity record.

    The engine never generates timestamps; ``occurred_at`` on chain entries is
    caller-supplied provenance *data* only.

    Fields:
      - origin: where the entity was identified (source descriptor).
      - acquisition_method: how the entity entered ERIE (free-form).
      - chain_of_custody: ordered audit trail of custody events.
      - supporting_references: additional supporting references (URIs, ids,
        or descriptors) that back the entity.
      - supporting_relationships: relationship_ids that connect this entity
        to evidence/claims (provenance traceability).
      - merge_lineage: canonical ids of entities merged into this canonical.
      - confidence: [0, 1] confidence in the entity (recomputed by engine;
        never stored as identity).
      - confidence_method: how confidence was derived.
      - metadata: arbitrary caller-supplied provenance data.
    """

    origin: str
    acquisition_method: str
    chain_of_custody: tuple[ChainEntry, ...] = ()
    supporting_references: tuple[str, ...] = ()
    supporting_relationships: tuple[str, ...] = ()
    merge_lineage: tuple[str, ...] = ()
    confidence: float = 1.0
    confidence_method: str = "explicit"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Entity:
    """A candidate entity extracted from a source.

    ``entity_id`` is deterministic (name + type); identity never changes after
    creation. ``aliases`` holds alternative names; ``provenance`` is attached
    separately via the lifecycle (never mutates the entity in place).
    ``confidence`` captures semantic certainty regarding the entity's canonical
    identity (OCME-011 §Confidence).
    """

    entity_id: str
    type: str
    canonical_name: str
    aliases: tuple[EntityAlias, ...] = ()
    status: EntityStatus = EntityStatus.ACTIVE
    confidence: EntityConfidence | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: EntityProvenance | None = None

    def __str__(self) -> str:
        return self.entity_id


@dataclass(frozen=True)
class CanonicalEntity:
    """A canonical, deduplicated entity in the engine's entity graph.

    ``canonical_id`` is derived from the normalized canonical name + type so
    that the same entity canonicalizes to one id regardless of source.
    ``exact_duplicate_of`` and ``revision_group_id`` carry the dedup/revision
    lineage observed during canonicalization (mirroring SHERLOCK's
    artifactInventoryModel.js ``exactDuplicateOf``/``revisionGroupId``).
    ``confidence`` captures semantic certainty regarding the entity's canonical
    identity (OCME-011 §Confidence).
    """

    canonical_id: str
    entity_id: str
    type: str
    canonical_name: str
    aliases: tuple[EntityAlias, ...] = ()
    status: EntityStatus = EntityStatus.ACTIVE
    confidence: EntityConfidence | None = None
    exact_duplicate_of: str | None = None
    revision_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: EntityProvenance | None = None

    def __str__(self) -> str:
        return self.canonical_id


__all__ = [
    "AliasKind",
    "CanonicalEntity",
    "ChainEntry",
    "Entity",
    "EntityAlias",
    "EntityConfidence",
    "EntityIdentity",
    "EntityProvenance",
    "EntityStatus",
    "EntityType",
    "ResolutionKind",
    "is_valid_entity_type",
    "register_entity_type",
]
