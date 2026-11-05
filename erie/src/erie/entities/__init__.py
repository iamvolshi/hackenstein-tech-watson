"""ERIE Entity Domain.

The canonical, storage-agnostic entity layer for all ERIE workflows. Entities
are the named things — people, organizations, locations, concepts, systems,
artifacts — that evidence and claims refer to. Every entity carries
provenance so every conclusion stays explainable and traceable.

Architecture (ERIE owns this):
  - ``erie.api.entities`` — public entity *contracts* (if needed by consumers;
    entity models are also defined directly here). Stable surface.
  - ``erie.entities`` (this package) — engine *domain* implementation:
    deterministic identity, immutable provenance, hash/integrity, alias
    normalization, resolution classification, validation, canonicalization
    lifecycle, and abstract ports.

Identity is deterministic (sha256-derived; no UUIDs, no timestamps, no
Firestore ids). See :mod:`erie.entities.identity` for the canonical strategy.
"""

from __future__ import annotations

from erie.entities.aliases import (
    deduplicate_aliases,
    make_alias,
    normalize_alias,
    resolve_alias_to_canonical,
    select_preferred_alias,
)
from erie.entities.canonicalization import (
    attach_aliases,
    canonicalize_with_provenance,
)
from erie.entities.contracts import (
    CanonicalEntityRepository,
    EntityIdentityProvider,
    EntityRepository,
    EntityResolver,
    EntityValidator,
)
from erie.entities.exceptions import (
    AliasConflictError,
    CanonicalizationError,
    EntityError,
    EntityIdentityError,
    EntityMergeError,
    EntityValidationError,
)
from erie.entities.identity import (
    IDENTITY_HASH_LENGTH,
    canonical_entity_id,
    entity_id,
    entity_identity,
    is_name_stable,
    is_valid_entity_type,
    normalize_name,
    register_entity_type,
)
from erie.entities.lifecycle import (
    add_alias,
    append_custody_event,
    attach_provenance,
    canonicalize_entity,
    create_entity,
    create_identity,
    merge_entities,
    split_entity,
    update_confidence,
    validate,
)
from erie.entities.models import (
    AliasKind,
    CanonicalEntity,
    ChainEntry,
    Entity,
    EntityAlias,
    EntityConfidence,
    EntityIdentity,
    EntityProvenance,
    EntityStatus,
    EntityType,
    ResolutionKind,
)
from erie.entities.resolution import (
    EntityResolution,
    classify_resolution,
)
from erie.entities.validation import (
    ValidationIssue,
    ValidationResult,
    validate_alias,
    validate_canonical_entity,
    validate_entity,
    validate_entity_provenance,
)

__all__ = [
    # Re-exported public models.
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
    "EntityResolution",
    # Identity.
    "IDENTITY_HASH_LENGTH",
    "canonical_entity_id",
    "create_identity",
    "entity_id",
    "entity_identity",
    "is_name_stable",
    "is_valid_entity_type",
    "normalize_alias",
    "normalize_name",
    "register_entity_type",
    # Alias operations.
    "deduplicate_aliases",
    "make_alias",
    "resolve_alias_to_canonical",
    "select_preferred_alias",
    # Alias/Canonicalization helpers.
    "attach_aliases",
    "canonicalize_with_provenance",
    # Lifecycle.
    "add_alias",
    "append_custody_event",
    "attach_provenance",
    "canonicalize_entity",
    "create_entity",
    "merge_entities",
    "split_entity",
    "update_confidence",
    "validate",
    # Resolution.
    "classify_resolution",
    # Validation.
    "ValidationIssue",
    "ValidationResult",
    "validate_alias",
    "validate_canonical_entity",
    "validate_entity",
    "validate_entity_provenance",
    # Contracts (abstract ports).
    "CanonicalEntityRepository",
    "EntityIdentityProvider",
    "EntityRepository",
    "EntityResolver",
    "EntityValidator",
    # Exceptions.
    "AliasConflictError",
    "CanonicalizationError",
    "EntityError",
    "EntityIdentityError",
    "EntityMergeError",
    "EntityValidationError",
]
