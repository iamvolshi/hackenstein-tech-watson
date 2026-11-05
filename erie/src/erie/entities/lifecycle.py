"""Entity lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no timestamps generated
by the engine (occurred_at, when provided, is caller-supplied provenance
*data* and never participates in identity derivation).

Canonicalization operations live in :mod:`erie.entities.canonicalization`.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from erie.entities.aliases import (
    deduplicate_aliases,
    make_alias,
)
from erie.entities.canonicalization import (
    canonicalize_entity,
    canonicalize_with_provenance,
)
from erie.entities.exceptions import (
    AliasConflictError,
    EntityIdentityError,
    EntityMergeError,
    EntityValidationError,
)
from erie.entities.identity import (
    canonical_entity_id,
    entity_id,
    is_valid_entity_type,
    normalize_name,
)
from erie.entities.models import (
    AliasKind,
    CanonicalEntity,
    ChainEntry,
    Entity,
    EntityAlias,
    EntityConfidence,
    EntityProvenance,
    EntityStatus,
    EntityType,
)
from erie.entities.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canonical_entity,
    validate_entity,
    validate_entity_provenance,
)

__all__ = [
    "add_alias",
    "append_custody_event",
    "attach_provenance",
    "canonicalize_entity",
    "canonicalize_with_provenance",
    "create_entity",
    "create_identity",
    "merge_entities",
    "split_entity",
    "update_confidence",
    "validate",
]


def create_identity(
    name: str | None,
    entity_type: str | EntityType,
) -> tuple[str, str]:
    """Compute the deterministic ``entity_id`` and ``canonical_id`` for an entity.

    ``entity_type`` may be a built-in :class:`EntityType` or a registered
    extension string (see :func:`register_entity_type`).

    Raises :class:`EntityIdentityError` if the name is not stable (empty or
    whitespace-only) or the type is unknown.
    """
    if not name or not str(name).strip():
        raise EntityIdentityError("Entity name is required for identity derivation.")
    if not is_valid_entity_type(entity_type):
        raise EntityIdentityError(
            f"Unknown entity type {entity_type!r}. "
            "Register it with register_entity_type first."
        )
    return entity_id(name, entity_type), canonical_entity_id(name, entity_type)


def create_entity(
    name: str,
    entity_type: str | EntityType,
    *,
    canonical_name: str | None = None,
    raw_aliases: tuple[str, ...] | None = None,
    status: EntityStatus = EntityStatus.ACTIVE,
    confidence: EntityConfidence | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: EntityProvenance | None = None,
) -> Entity:
    """Create a deterministic :class:`Entity` from a name and type.

    ``canonical_name`` defaults to the trimmed ``name``. ``raw_aliases`` are
    converted into normalized :class:`EntityAlias` objects. The ``entity_id``
    is derived from the canonical name + type (never a UUID, timestamp, or
    storage id).

    ``entity_type`` may be a built-in :class:`EntityType` or a registered
    extension string (see :func:`register_entity_type`).
    """
    if not name or not str(name).strip():
        raise EntityValidationError("Entity name is required.")

    if not is_valid_entity_type(entity_type):
        raise EntityValidationError(
            f"Unknown entity type {entity_type!r}. "
            "Register it with register_entity_type first."
        )

    display_name = str(name).strip()
    if canonical_name and str(canonical_name).strip():
        canonical_display = str(canonical_name).strip()
    else:
        canonical_display = display_name

    type_value = str(entity_type)
    eid = entity_id(canonical_display, type_value)
    aliases = _build_aliases(raw_aliases or ())

    entity = Entity(
        entity_id=eid,
        type=EntityType(type_value) if type_value in EntityType._value2member_map_ else type_value,
        canonical_name=canonical_display,
        aliases=aliases,
        status=status,
        confidence=confidence,
        metadata=deepcopy(metadata or {}),
        provenance=provenance,
    )

    result = validate_entity(entity)
    if not result.valid:
        raise EntityValidationError("; ".join(i.message for i in result.issues))
    return entity


def _build_aliases(raw: tuple[str, ...]) -> tuple[EntityAlias, ...]:
    """Convert raw alias strings into normalized, deduplicated EntityAlias tuple."""
    aliases: list[EntityAlias] = []
    for text in raw:
        if not text or not str(text).strip():
            continue
        aliases.append(make_alias(text))
    return deduplicate_aliases(tuple(aliases))


def _rebuild_entity(
    entity: Entity,
    **overrides: Any,
) -> Entity:
    """Return a new Entity with selected fields overridden (immutable rebuild)."""
    return Entity(
        entity_id=overrides.get("entity_id", entity.entity_id),
        type=overrides.get("type", entity.type),
        canonical_name=overrides.get("canonical_name", entity.canonical_name),
        aliases=overrides.get("aliases", entity.aliases),
        status=overrides.get("status", entity.status),
        confidence=overrides.get("confidence", entity.confidence),
        metadata=deepcopy(overrides.get("metadata", entity.metadata)),
        provenance=overrides.get("provenance", entity.provenance),
    )


def add_alias(
    entity: Entity,
    alias_text: str,
    *,
    kind: AliasKind | None = None,
) -> Entity:
    """Return a new :class:`Entity` with an alias added (immutable).

    Raises :class:`AliasConflictError` if the alias conflicts with an existing
    canonical name or alias (same normalized form), or
    :class:`EntityValidationError` for invalid input.
    """
    if alias_text is None or not str(alias_text).strip():
        raise EntityValidationError("Alias text must be non-empty.")

    normalized = normalize_name(alias_text)
    canonical_norm = normalize_name(entity.canonical_name)
    if normalized == canonical_norm:
        raise AliasConflictError(
            f"Alias {alias_text!r} conflicts with the canonical name "
            f"{entity.canonical_name!r}."
        )

    for existing in entity.aliases:
        if existing.normalized == normalized:
            raise AliasConflictError(
                f"Alias {alias_text!r} duplicates existing alias "
                f"{existing.alias!r}."
            )

    alias_kind = kind if kind is not None else AliasKind.ALIAS
    new_alias = make_alias(alias_text, alias_kind)
    new_aliases = deduplicate_aliases((*entity.aliases, new_alias))

    new_entity = _rebuild_entity(
        entity, aliases=new_aliases,
    )

    result = validate_entity(new_entity)
    if not result.valid:
        raise EntityValidationError("; ".join(i.message for i in result.issues))
    return new_entity


def merge_entities(
    primary: Entity,
    secondary: Entity,
    *,
    into: Entity | None = None,
) -> Entity:
    """Merge two entities into one, preserving all aliases and metadata.

    The merge target is ``into`` if provided, otherwise ``primary``. The losing
    entity's aliases are folded into the winner. Types must match; conflicting
    types raise :class:`EntityMergeError`.

    The winning entity's canonical name and entity_id are retained; aliases
    from both are unioned and deduplicated.
    """
    if primary is None or secondary is None:
        raise EntityMergeError("Cannot merge a None entity.")

    target = into if into is not None else primary

    if target.type != secondary.type:
        raise EntityMergeError(
            f"Cannot merge entities of different types: "
            f"{target.type} vs {secondary.type}."
        )

    merged_aliases = deduplicate_aliases(
        (*target.aliases, *primary.aliases, *secondary.aliases)
    )

    existing_lineage: tuple[str, ...] = ()
    if target.provenance is not None:
        existing_lineage = target.provenance.merge_lineage
    secondary_lineage: tuple[str, ...] = (
        *(() if secondary.provenance is None else secondary.provenance.merge_lineage),
        secondary.entity_id,
    )

    all_lineage = (*existing_lineage, *secondary_lineage)
    merged_provenance: EntityProvenance | None = None
    if target.provenance is not None or secondary.provenance is not None:
        base_prov = target.provenance or secondary.provenance
        assert base_prov is not None
        merged_provenance = EntityProvenance(
            origin=base_prov.origin,
            acquisition_method=base_prov.acquisition_method,
            chain_of_custody=base_prov.chain_of_custody,
            supporting_references=base_prov.supporting_references,
            supporting_relationships=base_prov.supporting_relationships,
            merge_lineage=all_lineage,
            confidence=base_prov.confidence,
            confidence_method=base_prov.confidence_method,
            metadata=deepcopy(base_prov.metadata),
        )
    elif all_lineage:
        merged_provenance = EntityProvenance(
            origin=str(target.canonical_name).strip(),
            acquisition_method="merge",
            chain_of_custody=(),
            merge_lineage=all_lineage,
        )

    merged = Entity(
        entity_id=target.entity_id,
        type=target.type,
        canonical_name=target.canonical_name,
        aliases=merged_aliases,
        status=target.status,
        confidence=_merge_confidence(target, secondary),
        metadata={**secondary.metadata, **target.metadata},
        provenance=merged_provenance,
    )

    result = validate_entity(merged)
    if not result.valid:
        raise EntityValidationError("; ".join(i.message for i in result.issues))
    return merged


def _merge_confidence(primary: Entity, secondary: Entity) -> EntityConfidence | None:
    """Combine confidence from two entities during a merge.

    The more confident of the two surviving confidences wins. If neither has
    confidence, returns ``None``.
    """
    if primary.confidence is None and secondary.confidence is None:
        return None
    if primary.confidence is None:
        return secondary.confidence
    if secondary.confidence is None:
        return primary.confidence
    return primary.confidence if primary.confidence.level >= secondary.confidence.level else secondary.confidence


def split_entity(
    entity: Entity,
    split_into: tuple[Entity, ...],
) -> Entity:
    """Split an entity into one of its sub-entities (canonical split).

    The original entity is retired (status=``RETIRED``); the first element of
    ``split_into`` becomes the surviving entity. This is a semantic operation:
    the surviving entity retains its identity, and the split is recorded in
    the merge lineage so every canonical entity remains explainable.

    Raises :class:`EntityMergeError` if ``split_into`` is empty, or
    :class:`EntityValidationError` if any split target is invalid.
    """
    if entity is None:
        raise EntityMergeError("Cannot split a None entity.")
    if not split_into:
        raise EntityMergeError("split_entity requires at least one target entity.")

    surviving = split_into[0]

    for target in split_into:
        result = validate_entity(target)
        if not result.valid:
            raise EntityValidationError(
                "; ".join(i.message for i in result.issues)
            )

    if surviving.provenance is None:
        surviving_provenance = EntityProvenance(
            origin=str(entity.canonical_name).strip() if entity.canonical_name else "unknown",
            acquisition_method="split",
            chain_of_custody=(),
            merge_lineage=(entity.entity_id,),
        )
    else:
        surviving_provenance = EntityProvenance(
            origin=surviving.provenance.origin,
            acquisition_method=surviving.provenance.acquisition_method,
            chain_of_custody=surviving.provenance.chain_of_custody,
            supporting_references=surviving.provenance.supporting_references,
            supporting_relationships=surviving.provenance.supporting_relationships,
            merge_lineage=(*surviving.provenance.merge_lineage, entity.entity_id),
            confidence=surviving.provenance.confidence,
            confidence_method=surviving.provenance.confidence_method,
            metadata=deepcopy(surviving.provenance.metadata),
        )

    return _rebuild_entity(
        surviving,
        provenance=surviving_provenance,
    )


def update_confidence(
    entity: Entity,
    level: float,
    *,
    method: str = "explicit",
    evidence_ids: tuple[str, ...] | None = None,
    claim_ids: tuple[str, ...] | None = None,
    weight: float | None = None,
    sources: tuple[str, ...] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Entity:
    """Return a new :class:`Entity` with updated confidence (immutable).

    Replaces the entity's ``confidence`` with a new
    :class:`EntityConfidence`. When ``evidence_ids``, ``claim_ids``,
    ``weight``, or ``sources`` are ``None``, they inherit from the existing
    confidence (or defaults). ``metadata`` replaces the existing metadata
    entirely when provided.

    Raises :class:`ValueError` if ``level`` is outside [0, 1].
    """
    if level < 0.0 or level > 1.0:
        raise ValueError(
            f"Confidence level must be in [0, 1], got {level}."
        )

    existing = entity.confidence
    base = existing if existing is not None else EntityConfidence()

    if weight is not None and (weight < 0.0 or weight > 1.0):
        raise ValueError(
            f"Confidence weight must be in [0, 1], got {weight}."
        )

    new_confidence = EntityConfidence(
        level=level,
        method=method,
        evidence_ids=tuple(evidence_ids) if evidence_ids is not None else base.evidence_ids,
        claim_ids=tuple(claim_ids) if claim_ids is not None else base.claim_ids,
        weight=weight if weight is not None else base.weight,
        sources=tuple(sources) if sources is not None else base.sources,
        metadata=deepcopy(dict(metadata) if metadata is not None else dict(base.metadata)),
    )

    new_entity = _rebuild_entity(entity, confidence=new_confidence)

    result = validate_entity(new_entity)
    if not result.valid:
        raise EntityValidationError("; ".join(i.message for i in result.issues))
    return new_entity


def attach_provenance(
    entity: Entity,
    provenance: EntityProvenance,
) -> Entity:
    """Return a new :class:`Entity` with provenance attached (immutable).

    If the entity already has provenance, the new provenance replaces it.
    Raises :class:`EntityValidationError` for invalid provenance.
    """
    result = validate_entity_provenance(provenance)
    if not result.valid:
        raise EntityValidationError(
            "; ".join(i.message for i in result.issues)
        )

    return _rebuild_entity(entity, provenance=provenance)


def validate(entity: Entity | CanonicalEntity | None) -> ValidationResult:
    """Validate an entity or canonical entity (convenience wrapper).

    Returns :class:`ValidationResult`. For :class:`Entity`, validates via
    :func:`validate_entity`; for :class:`CanonicalEntity`, via
    :func:`validate_canonical_entity`. ``None`` is always invalid.
    """
    if entity is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_entity", message="Entity must not be null.")
        )
    if isinstance(entity, CanonicalEntity):
        return validate_canonical_entity(entity)
    return validate_entity(entity)


def append_custody_event(
    entity: Entity,
    stage: str,
    actor: str,
    *,
    description: str = "",
    occurred_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
) -> Entity:
    """Return a new :class:`Entity` with a custody event appended to provenance (immutable).

    If the entity has no provenance, a new one is created with the entity's
    canonical name as the origin.
    """
    if not stage or not str(stage).strip():
        raise EntityValidationError("Custody event stage is required.")
    if not actor or not str(actor).strip():
        raise EntityValidationError("Custody event actor is required.")

    entry = ChainEntry(
        stage=stage.strip(),
        actor=actor.strip(),
        description=description,
        occurred_at=occurred_at,
        metadata=deepcopy(metadata or {}),
    )

    if entity.provenance is None:
        provenance = EntityProvenance(
            origin=str(entity.canonical_name).strip(),
            acquisition_method=stage.strip(),
            chain_of_custody=(entry,),
            metadata=deepcopy(metadata or {}),
        )
    else:
        provenance = EntityProvenance(
            origin=entity.provenance.origin,
            acquisition_method=entity.provenance.acquisition_method,
            chain_of_custody=tuple(entity.provenance.chain_of_custody) + (entry,),
            supporting_references=entity.provenance.supporting_references,
            supporting_relationships=entity.provenance.supporting_relationships,
            merge_lineage=entity.provenance.merge_lineage,
            confidence=entity.provenance.confidence,
            confidence_method=entity.provenance.confidence_method,
            metadata=deepcopy(entity.provenance.metadata),
        )

    result = validate_entity_provenance(provenance)
    if not result.valid:
        raise EntityValidationError("; ".join(i.message for i in result.issues))

    return _rebuild_entity(entity, provenance=provenance)
