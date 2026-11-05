"""Chronos relationship discovery.

CHRONOS-008 — the first knowledge acquisition capability. Chronos already
knows what exists; it now learns how those things are connected:

> Existence precedes relationships.

Relationships are discovered only between canonical knowledge objects that
already exist in the world — Chronos never infers relationships involving
unknown objects.

- ``discover_relationship`` is demand-driven: it creates a relationship
  (maturity 1, dormant) or enriches an existing one with new evidence.
  Repeated discovery never duplicates; discovery with no new evidence is a
  no-op. Every relationship is evidence-grounded — Chronos never creates an
  unsupported relationship.
- Relationships participate in the same 1-9 maturity model as objects and
  evolve independently of the connected objects via
  ``begin_relationship_evolution``, ``advance_relationship_maturity``, and
  ``stabilize_relationship``.
- ``relationships_between`` answers "How are these two things connected?";
  ``relationships_of`` lists everything connected to an object.

No verbs, timelines, causality, reasoning, or summaries are implemented here —
the vocabulary is architectural, and discovery semantics arrive in later
milestones.
"""

from __future__ import annotations

from typing import Iterable

from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.identity import (
    canonical_evidence_id,
    canonical_relationship_checksum,
    canonical_relationship_id,
    normalize_object_key,
)
from erie.chronos.lifecycle import (
    _finalize,
    _find_object,
    _rebuild_world,
    _require_world_state,
)
from erie.chronos.models import (
    MATURITY_MAX,
    PLACEHOLDER,
    ChronosWorld,
    EvolutionState,
    PlaceholderProvenance,
    Relationship,
    RelationshipEvidence,
    RelationshipType,
    WorldState,
    is_placeholder,
)
from erie.chronos.validation import (
    EVOLUTION_STATE_TRANSITIONS,
    validate_relationship,
    validate_relationship_evidence,
    validate_state_transition,
)

__all__ = [
    "PLACEHOLDER",
    "PlaceholderProvenance",
    "RelationshipType",
    "advance_relationship_maturity",
    "begin_relationship_evolution",
    "discover_relationship",
    "relationships_between",
    "relationships_of",
    "resolve_placeholder",
    "stabilize_relationship",
    "unresolved_relationships",
]

_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})


def _find_relationship(world: ChronosWorld, relationship_id: str) -> Relationship:
    for relationship in world.relationships:
        if relationship.relationship_id == relationship_id:
            return relationship
    raise ChronosNotFoundError(
        f"Relationship {relationship_id!r} not found."
    )


def _replace_relationship(world: ChronosWorld, relationship: Relationship) -> ChronosWorld:
    new_relationships = tuple(
        relationship if existing.relationship_id == relationship.relationship_id
        else existing
        for existing in world.relationships
    )
    return _finalize(_rebuild_world(world, relationships=new_relationships))


def _evidence_for(reference: str, description: str = "") -> RelationshipEvidence:
    evidence = RelationshipEvidence(
        evidence_id=canonical_evidence_id(reference),
        reference=reference,
        description=description,
    )
    result = validate_relationship_evidence(evidence)
    if not result.valid:
        raise ChronosCompositionError("; ".join(i.message for i in result.issues))
    return evidence


def _normalize_evidence(
    evidence: Iterable[str | RelationshipEvidence] | None,
) -> list[RelationshipEvidence]:
    if not evidence:
        raise ChronosCompositionError(
            "At least one piece of evidence is required to discover a relationship."
        )
    normalized: list[RelationshipEvidence] = []
    for item in evidence:
        if item is None:
            raise ChronosCompositionError("Evidence must not be None.")
        if isinstance(item, RelationshipEvidence):
            reference = item.reference
            description = item.description
        else:
            reference = str(item)
            description = ""
        ref = normalize_object_key(reference)
        if not ref:
            raise ChronosCompositionError(
                "An evidence reference is required for a relationship."
            )
        normalized.append(_evidence_for(reference, description))
    return normalized


def discover_relationship(
    world: ChronosWorld,
    source_id: str,
    target_id: str,
    relationship_type: RelationshipType,
    evidence: Iterable[str | RelationshipEvidence] | None = None,
) -> ChronosWorld:
    """Discover a relationship between two existing objects (immutable).

    Existence precedes relationships: both real endpoints must exist in the
    world. Either endpoint may be the canonical placeholder (``________``) —
    a partial structure such as ``Alice works_for ________`` is valid
    knowledge, not malformed — but never both. A new relationship starts at
    maturity 1 (dormant) with its supporting evidence and canonical checksum.
    Discovering an existing relationship enriches it with new evidence only —
    never recreating, never duplicating, and no-op when nothing is new.
    """
    if world is None:
        raise ChronosCompositionError("Cannot discover relationships on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if not isinstance(relationship_type, RelationshipType):
        raise ChronosCompositionError(
            f"Unknown relationship type {relationship_type!r}."
        )

    if is_placeholder(source_id) and is_placeholder(target_id):
        raise ChronosCompositionError(
            "A relationship may not have two unresolved placeholders."
        )
    if not is_placeholder(source_id):
        _find_object(world, source_id)
    if not is_placeholder(target_id):
        _find_object(world, target_id)

    evidence_items = _normalize_evidence(evidence)
    references = [item.reference for item in evidence_items]

    relationship_id = canonical_relationship_id(
        world.world_id, source_id, target_id, relationship_type
    )

    existing: Relationship | None = None
    for relationship in world.relationships:
        if relationship.relationship_id == relationship_id:
            existing = relationship
            break

    if existing is None:
        relationship = Relationship(
            relationship_id=relationship_id,
            source_id=source_id,
            target_id=target_id,
            relationship_type=relationship_type,
            evidence=tuple(evidence_items),
            maturity=1,
            evolution_state=EvolutionState.DORMANT,
            advancement_count=0,
            stable_runs=0,
            checksum=canonical_relationship_checksum(
                source_id, target_id, relationship_type, tuple(references)
            ),
        )
    else:
        known = {item.reference for item in existing.evidence}
        fresh = [item for item in evidence_items if item.reference not in known]
        if not fresh:
            return world  # nothing new: never recreate, never duplicate
        combined = existing.evidence + tuple(fresh)
        relationship = Relationship(
            relationship_id=existing.relationship_id,
            source_id=existing.source_id,
            target_id=existing.target_id,
            relationship_type=existing.relationship_type,
            evidence=combined,
            maturity=existing.maturity,
            evolution_state=existing.evolution_state,
            advancement_count=existing.advancement_count,
            stable_runs=existing.stable_runs,
        resolution_provenance=existing.resolution_provenance,
        resolution_reference=existing.resolution_reference,
            checksum=canonical_relationship_checksum(
                source_id,
                target_id,
                relationship_type,
                tuple(item.reference for item in combined),
            ),
        )

    result = validate_relationship(relationship)
    if not result.valid:
        raise ChronosCompositionError("; ".join(i.message for i in result.issues))

    if existing is None:
        return _finalize(
            _rebuild_world(world, relationships=world.relationships + (relationship,))
        )
    return _replace_relationship(world, relationship)


def _require_relationship_evolving(
    relationship: Relationship, relationship_id: str
) -> None:
    if relationship.evolution_state != EvolutionState.EVOLVING:
        raise ChronosStateError(
            f"Relationship {relationship_id!r} must be evolving to perform "
            f"this operation (state: {relationship.evolution_state.value})."
        )


def begin_relationship_evolution(
    world: ChronosWorld,
    relationship_id: str,
) -> ChronosWorld:
    """Start or resume evolution of a relationship (immutable).

    Reawakening a stable relationship preserves all accumulated evidence,
    maturity, and counts. Already evolving is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot begin relationship evolution on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_relationship(world, relationship_id)
    if target.evolution_state == EvolutionState.EVOLVING:
        return world

    transition = validate_state_transition(
        target.evolution_state,
        EvolutionState.EVOLVING,
        transitions=EVOLUTION_STATE_TRANSITIONS,
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    evolved = Relationship(
        relationship_id=target.relationship_id,
        source_id=target.source_id,
        target_id=target.target_id,
        relationship_type=target.relationship_type,
        evidence=target.evidence,
        maturity=target.maturity,
        evolution_state=EvolutionState.EVOLVING,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        resolution_provenance=target.resolution_provenance,
        resolution_reference=target.resolution_reference,
        checksum=target.checksum,
        schema_version=target.schema_version,
    )
    return _replace_relationship(world, evolved)


def advance_relationship_maturity(
    world: ChronosWorld,
    relationship_id: str,
) -> ChronosWorld:
    """Advance a relationship's maturity by exactly one stage (immutable).

    Relationships evolve independently from the connected objects; maturity
    levels are never skipped, and advancement requires an active evolution
    cycle.
    """
    if world is None:
        raise ChronosCompositionError(
            "Cannot advance relationship maturity on None."
        )
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_relationship(world, relationship_id)
    _require_relationship_evolving(target, relationship_id)
    if target.maturity >= MATURITY_MAX:
        raise ChronosStateError(
            f"Relationship {relationship_id!r} is already at maximum maturity "
            f"({MATURITY_MAX})."
        )

    evolved = Relationship(
        relationship_id=target.relationship_id,
        source_id=target.source_id,
        target_id=target.target_id,
        relationship_type=target.relationship_type,
        evidence=target.evidence,
        maturity=target.maturity + 1,
        evolution_state=target.evolution_state,
        advancement_count=target.advancement_count + 1,
        stable_runs=target.stable_runs,
        resolution_provenance=target.resolution_provenance,
        resolution_reference=target.resolution_reference,
        checksum=target.checksum,
        schema_version=target.schema_version,
    )
    return _replace_relationship(world, evolved)


def stabilize_relationship(
    world: ChronosWorld,
    relationship_id: str,
) -> ChronosWorld:
    """Complete a relationship investigation: evolve -> stable (immutable).

    Processing stops and the accumulated relationship knowledge is preserved.
    Stable does not mean immutable — a future investigation may resume
    evolution at any time.
    """
    if world is None:
        raise ChronosCompositionError("Cannot stabilize relationship on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_relationship(world, relationship_id)
    _require_relationship_evolving(target, relationship_id)

    evolved = Relationship(
        relationship_id=target.relationship_id,
        source_id=target.source_id,
        target_id=target.target_id,
        relationship_type=target.relationship_type,
        evidence=target.evidence,
        maturity=target.maturity,
        evolution_state=EvolutionState.STABLE,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs + 1,
        resolution_provenance=target.resolution_provenance,
        resolution_reference=target.resolution_reference,
        checksum=target.checksum,
        schema_version=target.schema_version,
    )
    return _replace_relationship(world, evolved)


def unresolved_relationships(
    world: ChronosWorld,
    relationship_type: RelationshipType | None = None,
) -> tuple[Relationship, ...]:
    """All relationships with an unresolved placeholder endpoint.

    Deterministic search over the frontier of understanding — answers
    questions such as "What employers remain unresolved?" or "Which assets
    have no location?" Optionally filtered by relationship type.
    """
    if world is None:
        raise ChronosCompositionError("Cannot query unresolved relationships on None.")
    return tuple(
        sorted(
            (
                relationship
                for relationship in world.relationships
                if is_placeholder(relationship.source_id)
                or is_placeholder(relationship.target_id)
            )
            if relationship_type is None
            else (
                relationship
                for relationship in world.relationships
                if relationship.relationship_type == relationship_type
                and (
                    is_placeholder(relationship.source_id)
                    or is_placeholder(relationship.target_id)
                )
            ),
            key=lambda relationship: relationship.relationship_id,
        )
    )


def resolve_placeholder(
    world: ChronosWorld,
    relationship_id: str,
    resolved_object_id: str,
    provenance: PlaceholderProvenance,
    reference: str,
) -> ChronosWorld:
    """Resolve a relationship's unresolved placeholder (immutable).

    Chronos fills the existing placeholder — it never recreates the
    relationship. Identity, accumulated evidence, and all prior knowledge are
    preserved. Resolution is an advancement: maturity increases by one stage
    and the relationship stabilizes.

    Only evidence may resolve a placeholder automatically; user-supplied
    values are recorded separately via the provenance kind. Every resolution
    is fully traceable through its provenance reference. Placeholders are
    never replaced through inference.
    """
    if world is None:
        raise ChronosCompositionError("Cannot resolve placeholder on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if not isinstance(provenance, PlaceholderProvenance):
        raise ChronosCompositionError(
            f"Unknown resolution provenance {provenance!r}."
        )
    if not reference or not str(reference).strip():
        raise ChronosCompositionError(
            "A resolution reference is required for traceability."
        )
    if is_placeholder(resolved_object_id):
        raise ChronosCompositionError(
            "A placeholder may not be resolved to another placeholder."
        )

    target = _find_relationship(world, relationship_id)
    if not (
        is_placeholder(target.source_id) or is_placeholder(target.target_id)
    ):
        raise ChronosStateError(
            f"Relationship {relationship_id!r} has no unresolved placeholder."
        )

    _find_object(world, resolved_object_id)

    if is_placeholder(target.source_id):
        new_source = resolved_object_id
        new_target = target.target_id
    else:
        new_source = target.source_id
        new_target = resolved_object_id

    resolved = Relationship(
        relationship_id=target.relationship_id,  # identity preserved
        source_id=new_source,
        target_id=new_target,
        relationship_type=target.relationship_type,
        evidence=target.evidence,
        maturity=min(target.maturity + 1, MATURITY_MAX),
        evolution_state=EvolutionState.STABLE,
        advancement_count=target.advancement_count + 1,
        stable_runs=target.stable_runs,
        resolution_provenance=provenance.value,
        resolution_reference=reference,
        checksum=canonical_relationship_checksum(
            new_source,
            new_target,
            target.relationship_type,
            tuple(item.reference for item in target.evidence),
        ),
        schema_version=target.schema_version,
    )
    return _replace_relationship(world, resolved)


def relationships_between(
    world: ChronosWorld,
    object_a: str,
    object_b: str,
) -> tuple[Relationship, ...]:
    """All relationships connecting two objects, in either direction.

    Answers "How are these two things connected?" — deterministic order by
    relationship id. No explanation of what happened between them. A
    placeholder endpoint participates like any other endpoint.
    """
    if world is None:
        raise ChronosCompositionError("Cannot query relationships on None.")
    return tuple(
        sorted(
            (
                relationship
                for relationship in world.relationships
                if (relationship.source_id == object_a and relationship.target_id == object_b)
                or (relationship.source_id == object_b and relationship.target_id == object_a)
            ),
            key=lambda relationship: relationship.relationship_id,
        )
    )


def relationships_of(
    world: ChronosWorld,
    object_id: str,
) -> tuple[Relationship, ...]:
    """All relationships involving an object (as source or target)."""
    if world is None:
        raise ChronosCompositionError("Cannot query relationships on None.")
    return tuple(
        sorted(
            (
                relationship
                for relationship in world.relationships
                if relationship.source_id == object_id
                or relationship.target_id == object_id
            ),
            key=lambda relationship: relationship.relationship_id,
        )
    )
