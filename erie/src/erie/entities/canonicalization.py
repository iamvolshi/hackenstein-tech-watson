"""Entity canonicalization operations.

Pure functions for canonical identity derivation, alias attachment, and the
canonical merge/split lifecycle. Canonicalization is semantic only: no search,
no inference, no retrieval, no storage.

The canonical identity is a deterministic function of the normalized canonical
name + entity type. Identical entities canonicalize to one id regardless of
source, preserving SHERLOCK's content-based identity
(``artifactInventoryModel.js:193-198`` exactDuplicateOf / revisionGroupId).

``CanonicalEntity`` is a *projection* of an ``Entity``: it carries the
deterministic canonical_id alongside the entity_id so that the canonical form
can be referenced by relationships, claims, and evidence.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.entities.exceptions import CanonicalizationError
from erie.entities.identity import (
    canonical_entity_id,
)
from erie.entities.models import (
    CanonicalEntity,
    Entity,
    EntityAlias,
    EntityProvenance,
)
from erie.entities.validation import (
    validate_canonical_entity,
    validate_entity,
    validate_entity_provenance,
)

__all__ = [
    "canonicalize_entity",
    "canonicalize_with_provenance",
    "attach_aliases",
    "attach_provenance",
]


def canonicalize_entity(
    entity: Entity,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: EntityProvenance | None = None,
) -> CanonicalEntity:
    """Canonicalize an :class:`Entity` into a :class:`CanonicalEntity`.

    ``canonical_id`` is derived from the normalized canonical name + type so
    that identical entities canonicalize to one id regardless of source.

    ``exact_duplicate_of`` and ``revision_group_id`` carry optional, caller-
    asserted dedup/revision lineage (never used as identity).

    Raises :class:`CanonicalizationError` if the entity is ``None`` or fails
    validation.
    """
    if entity is None:
        raise CanonicalizationError("Cannot canonicalize a None entity.")

    validation_result = validate_entity(entity)
    if not validation_result.valid:
        raise CanonicalizationError(
            "Cannot canonicalize an invalid entity: "
            + "; ".join(i.message for i in validation_result.issues)
        )

    canonical_id_value = canonical_entity_id(entity.canonical_name, entity.type)

    if is_duplicate_of == canonical_id_value:
        raise CanonicalizationError(
            "Canonical entity must not be an exact duplicate of itself."
        )

    if is_duplicate_of is not None and not is_duplicate_of.startswith("canonical_"):
        raise CanonicalizationError("is_duplicate_of must be a 'canonical_' id.")

    merged_metadata = (
        deepcopy(metadata) if metadata is not None else deepcopy(entity.metadata)
    )

    canonical = CanonicalEntity(
        canonical_id=canonical_id_value,
        entity_id=entity.entity_id,
        type=entity.type,
        canonical_name=entity.canonical_name,
        aliases=entity.aliases,
        status=entity.status,
        confidence=entity.confidence,
        exact_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=merged_metadata,
        provenance=provenance or entity.provenance,
    )

    result = validate_canonical_entity(canonical)
    if not result.valid:
        raise CanonicalizationError(
            "; ".join(i.message for i in result.issues)
        )
    return canonical


def canonicalize_with_provenance(
    entity: Entity,
    provenance: EntityProvenance,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> CanonicalEntity:
    """Canonicalize an entity *with* provenance attached in one step.

    Raises :class:`CanonicalizationError` for invalid entities /
    canonicalization; :class:`EntityValidationError` for invalid provenance.
    """
    from erie.entities.validation import validate_entity_provenance

    prov_result = validate_entity_provenance(provenance)
    if not prov_result.valid:
        from erie.entities.exceptions import EntityValidationError

        raise EntityValidationError(
            "; ".join(i.message for i in prov_result.issues)
        )

    canonical = canonicalize_entity(
        entity,
        is_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=metadata,
        provenance=provenance,
    )
    return canonical


def attach_aliases(
    entity: Entity,
    aliases: tuple[EntityAlias, ...],
) -> Entity:
    """Return a new :class:`Entity` with aliases attached (immutable).

    Existing aliases are preserved; new aliases are merged and deduplicated by
    normalized form. Raises :class:`AliasConflictError` if any alias conflicts
    with the canonical name, :class:`EntityValidationError` for invalid input.
    """
    from erie.entities.aliases import deduplicate_aliases
    from erie.entities.exceptions import AliasConflictError, EntityValidationError
    from erie.entities.identity import normalize_name

    if entity is None:
        raise EntityValidationError("Cannot attach aliases to a None entity.")

    canonical_norm = normalize_name(entity.canonical_name)
    new_aliases: list[EntityAlias] = []
    for alias in aliases:
        if alias.normalized == canonical_norm:
            raise AliasConflictError(
                f"Alias {alias.alias!r} conflicts with canonical name "
                f"{entity.canonical_name!r}."
            )
        new_aliases.append(alias)

    merged = deduplicate_aliases((*entity.aliases, *new_aliases))

    from erie.entities.models import Entity as _Entity
    from erie.entities.validation import validate_entity

    new_entity = _Entity(
        entity_id=entity.entity_id,
        type=entity.type,
        canonical_name=entity.canonical_name,
        aliases=merged,
        status=entity.status,
        confidence=entity.confidence,
        metadata=deepcopy(entity.metadata),
        provenance=entity.provenance,
    )

    result = validate_entity(new_entity)
    if not result.valid:
        raise EntityValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return new_entity


def attach_provenance(
    entity: Entity,
    provenance: EntityProvenance,
) -> Entity:
    """Return a new :class:`Entity` with provenance attached (immutable).

    If the entity already has provenance, the new provenance replaces it.
    Raises :class:`EntityValidationError` for invalid provenance.
    """
    from erie.entities.exceptions import EntityValidationError

    result = validate_entity_provenance(provenance)
    if not result.valid:
        raise EntityValidationError(
            "; ".join(i.message for i in result.issues)
        )

    new_entity = Entity(
        entity_id=entity.entity_id,
        type=entity.type,
        canonical_name=entity.canonical_name,
        aliases=entity.aliases,
        status=entity.status,
        confidence=entity.confidence,
        metadata=deepcopy(entity.metadata),
        provenance=provenance,
    )
    return new_entity
