"""Chronos-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no retrieval, no
databases, no ingestion.

Chronos is ERIE's persistent knowledge memory. The core (CHRONOS-001)
establishes the world, the knowledge object, the guarded lifecycles, and the
synchronization model. Nothing acquires knowledge: objects enter the world
through explicit operations only.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
    ChronosValidationError,
)
from erie.chronos.identity import (
    canonical_change_id,
    canonical_checksum,
    canonical_refinement_id,
    normalize_object_key,
)
from erie.chronos.identity import (
    canonical_object_id as _canonical_object_id,
)
from erie.chronos.identity import (
    canonical_world_id as _canonical_world_id,
)
from erie.chronos.models import (
    MATURITY_MAX,
    MATURITY_MIN,
    ChangeKind,
    ChangeRecord,
    ChronosSummary,
    ChronosWorld,
    ConceptRefinement,
    EvolutionState,
    KnowledgeObject,
    MaterializationState,
    ObjectState,
    ObjectSyncState,
    WorldState,
)
from erie.chronos.ontology import is_canonical_concept_id
from erie.chronos.validation import (
    OBJECT_STATE_TRANSITIONS,
    SYNC_STATE_TRANSITIONS,
    WORLD_STATE_TRANSITIONS,
    compute_summary,
    validate_change_record,
    validate_knowledge_object,
    validate_state_transition,
    validate_world,
)

__all__ = [
    "activate_world",
    "admit_object",
    "archive_world",
    "change_object_state",
    "change_world_state",
    "create_world",
    "derive_summary",
    "get_object",
    "mark_conflicted",
    "mark_dirty",
    "mark_synced",
    "pause_world",
    "record_evidence",
    "record_occurrences",
    "refine_concept",
    "resolve_conflict",
    "retire_object",
    "seal_world",
    "update_object",
    "validate",
]

_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})
_SYNC_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE, WorldState.PAUSED})


def create_world(
    world_name: str,
    *,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> ChronosWorld:
    """Create a deterministic :class:`ChronosWorld` from a world name.

    The world is the persistent knowledge memory container. It starts empty,
    in state ``created``.
    """
    if not world_name or not str(world_name).strip():
        raise ChronosCompositionError("A world name is required to create a world.")

    world_id = _canonical_world_id(world_name, schema_version=schema_version)
    normalized = world_name.lower().strip()

    world = ChronosWorld(
        world_id=world_id,
        world_name=normalized,
        state=WorldState.CREATED,
        objects=(),
        summary=ChronosSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )
    return _finalize(world)


def _rebuild_world(world: ChronosWorld, **overrides: Any) -> ChronosWorld:
    """Return a new ChronosWorld with selected fields overridden (immutable)."""
    return ChronosWorld(
        world_id=overrides.get("world_id", world.world_id),
        world_name=overrides.get("world_name", world.world_name),
        state=overrides.get("state", world.state),
        objects=overrides.get("objects", world.objects),
        relationships=overrides.get("relationships", world.relationships),
        events=overrides.get("events", world.events),
        expansion_requests=overrides.get(
            "expansion_requests", world.expansion_requests
        ),
        summary=overrides.get("summary", world.summary),
        metadata=deepcopy(overrides.get("metadata", world.metadata)),
        schema_version=overrides.get("schema_version", world.schema_version),
    )


def _finalize(world: ChronosWorld) -> ChronosWorld:
    """Rebuild a world with its derived summary and validate it."""
    rebuilt = _rebuild_world(world, summary=compute_summary(world))

    result = validate_world(rebuilt)
    if not result.valid:
        raise ChronosValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def _require_world_state(world: ChronosWorld, allowed: frozenset[WorldState]) -> None:
    if world.state not in allowed:
        raise ChronosStateError(
            f"World state {world.state.value!r} does not permit this operation."
        )


def change_world_state(
    world: ChronosWorld,
    state: WorldState,
) -> ChronosWorld:
    """Return a new :class:`ChronosWorld` advanced to ``state`` (immutable).

    Transitions are validated; terminal states are never regressed.
    """
    if world is None:
        raise ChronosCompositionError("Cannot change state on None.")

    transition = validate_state_transition(
        world.state, state, transitions=WORLD_STATE_TRANSITIONS
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    return _finalize(_rebuild_world(world, state=state))


def activate_world(world: ChronosWorld) -> ChronosWorld:
    """Return a new world advanced to ``active`` (immutable)."""
    return change_world_state(world, WorldState.ACTIVE)


def pause_world(world: ChronosWorld) -> ChronosWorld:
    """Return a new world advanced to ``paused`` (immutable)."""
    return change_world_state(world, WorldState.PAUSED)


def seal_world(world: ChronosWorld) -> ChronosWorld:
    """Return a new world advanced to ``sealed`` (immutable).

    A sealed world is final: knowledge may no longer change, but it remains
    readable and may still be archived.
    """
    return change_world_state(world, WorldState.SEALED)


def archive_world(world: ChronosWorld) -> ChronosWorld:
    """Return a new world advanced to ``archived`` (immutable, terminal).

    Archiving never deletes the world or its objects.
    """
    return change_world_state(world, WorldState.ARCHIVED)


def _change_record(
    object_id: str,
    version: int,
    kind: ChangeKind,
    *,
    description: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ChangeRecord:
    record = ChangeRecord(
        change_id=canonical_change_id(object_id, version, kind),
        object_id=object_id,
        version=version,
        kind=kind,
        description=description or "",
        metadata=deepcopy(metadata or {}),
    )
    result = validate_change_record(record)
    if not result.valid:
        raise ChronosCompositionError("; ".join(i.message for i in result.issues))
    return record


def _find_object(world: ChronosWorld, object_id: str) -> KnowledgeObject:
    for obj in world.objects:
        if obj.object_id == object_id:
            return obj
    raise ChronosNotFoundError(f"Knowledge object {object_id!r} not found.")


def _replace_object(world: ChronosWorld, obj: KnowledgeObject) -> ChronosWorld:
    new_objects = tuple(
        obj if existing.object_id == obj.object_id else existing
        for existing in world.objects
    )
    return _finalize(_rebuild_world(world, objects=new_objects))


def admit_object(
    world: ChronosWorld,
    object_key: str,
    *,
    concept: str | None = None,
    display_name: str = "",
    occurrence_count: int = 0,
    maturity: int = 1,
    evidence_count: int = 0,
    content: str = "",
    description: str | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> ChronosWorld:
    """Return a new :class:`ChronosWorld` with an object admitted (immutable).

    Admission records existence only — no knowledge acquisition happens here.
    ``concept`` optionally classifies the object with a canonical ontology
    concept id (the category of reality it represents); when omitted the
    object is admitted unclassified. Classification is ontology-only: customer
    instances never appear as concepts.

    ``display_name`` carries original casing; ``occurrence_count`` records
    observed appearances (informational only, never confidence); ``maturity``
    is the object's knowledge maturity (every discovered noun begins at 1:
    it exists, nothing more).

    The object starts active, unsynchronized, at version 1, with its admission
    change record. A duplicate object key is rejected.
    """
    if world is None:
        raise ChronosCompositionError("Cannot admit into a None world.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    normalized = normalize_object_key(object_key)
    if not normalized:
        raise ChronosCompositionError("An object key is required to admit an object.")

    resolved_concept = concept or ""
    if resolved_concept and not is_canonical_concept_id(resolved_concept):
        raise ChronosCompositionError(
            f"Concept {resolved_concept!r} is not a canonical ontology concept."
        )

    if occurrence_count < 0:
        raise ChronosCompositionError(
            f"Occurrence count must be non-negative, got {occurrence_count}."
        )
    if maturity < MATURITY_MIN or maturity > MATURITY_MAX:
        raise ChronosCompositionError(
            f"Maturity must be in [{MATURITY_MIN}, {MATURITY_MAX}], got {maturity}."
        )
    if evidence_count < 0:
        raise ChronosCompositionError(
            f"Evidence count must be non-negative, got {evidence_count}."
        )

    for existing in world.objects:
        if existing.object_key == normalized:
            raise ChronosCompositionError(
                f"Object key {normalized!r} already exists in this world."
            )

    object_id = _canonical_object_id(
        world.world_id, normalized, schema_version=schema_version
    )
    admission = _change_record(
        object_id,
        1,
        ChangeKind.ADMITTED,
        description=description or "Object admitted.",
        metadata=metadata,
    )
    obj = KnowledgeObject(
        object_id=object_id,
        object_key=normalized,
        concept=resolved_concept,
        display_name=display_name,
        occurrence_count=occurrence_count,
        maturity=maturity,
        evolution_state=EvolutionState.DORMANT,
        evolution_generation=0,
        advancement_count=0,
        stable_runs=0,
        refinements=(),
        materialization_state=MaterializationState.EXISTENCE_ONLY,
        materialization_reason="",
        evidence_count=evidence_count,
        content=content,
        checksum=canonical_checksum(content),
        version=1,
        state=ObjectState.ACTIVE,
        sync_state=ObjectSyncState.UNSYNCHRONIZED,
        changes=(admission,),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    obj_result = validate_knowledge_object(obj)
    if not obj_result.valid:
        raise ChronosCompositionError("; ".join(i.message for i in obj_result.issues))

    new_objects = world.objects + (obj,)
    return _finalize(_rebuild_world(world, objects=new_objects))


def update_object(
    world: ChronosWorld,
    object_id: str,
    content: str,
    *,
    note: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ChronosWorld:
    """Return a new :class:`ChronosWorld` with an object's content updated.

    Version increments, the checksum is recomputed, and the object is marked
    dirty. Updating with identical content is a no-op. Retired objects are
    never updated.
    """
    if world is None:
        raise ChronosCompositionError("Cannot update a None world.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    if target.state == ObjectState.RETIRED:
        raise ChronosStateError("A retired object may never be updated.")

    new_checksum = canonical_checksum(content)
    if new_checksum == target.checksum:
        return world

    update_record = _change_record(
        object_id,
        target.version + 1,
        ChangeKind.UPDATED,
        description=note or "Content updated.",
        metadata=metadata,
    )
    updated = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=content,
        checksum=new_checksum,
        version=target.version + 1,
        state=target.state,
        sync_state=ObjectSyncState.DIRTY,
        changes=target.changes + (update_record,),
        metadata=deepcopy(metadata or target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, updated)


def record_occurrences(
    world: ChronosWorld,
    object_id: str,
    additional: int,
) -> ChronosWorld:
    """Return a new world with an object's occurrence count increased.

    Occurrence counts are informational: they record observed appearances
    across organizational knowledge and never imply confidence or importance.
    Counting is not a content change — the version, checksum, and change
    history are untouched. A delta of zero is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot record occurrences on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    if additional < 0:
        raise ChronosCompositionError(
            f"Occurrence delta must be non-negative, got {additional}."
        )
    if additional == 0:
        return world

    target = _find_object(world, object_id)
    if target.state == ObjectState.RETIRED:
        raise ChronosStateError("A retired object may never record occurrences.")

    counted = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count + additional,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=target.sync_state,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, counted)


def record_evidence(
    world: ChronosWorld,
    object_id: str,
    additional: int,
) -> ChronosWorld:
    """Return a new world with an object's evidence count increased.

    Evidence counts are informational: each synchronized observation of the
    object adds one. Counting is not a content change — the version, checksum,
    and change history are untouched. A delta of zero is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot record evidence on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    if additional < 0:
        raise ChronosCompositionError(
            f"Evidence delta must be non-negative, got {additional}."
        )
    if additional == 0:
        return world

    target = _find_object(world, object_id)
    if target.state == ObjectState.RETIRED:
        raise ChronosStateError("A retired object may never record evidence.")

    counted = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count + additional,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=target.sync_state,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, counted)


def refine_concept(
    world: ChronosWorld,
    object_id: str,
    concept: str,
) -> ChronosWorld:
    """Refine an object's ontology classification (immutable).

    Refinement increases understanding and never recreates the noun: the
    object's identity stays stable while its classification matures
    (Thing -> Organization -> Company). Every refinement is recorded in the
    object's append-only refinement history. Refining to the current concept
    is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot refine concept on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if not concept or not is_canonical_concept_id(concept):
        raise ChronosCompositionError(
            f"Concept {concept!r} is not a canonical ontology concept."
        )

    target = _find_object(world, object_id)
    if target.state == ObjectState.RETIRED:
        raise ChronosStateError("A retired object may never be refined.")
    if target.concept == concept:
        return world

    refinement = ConceptRefinement(
        refinement_id=canonical_refinement_id(
            object_id, len(target.refinements), target.concept, concept
        ),
        object_id=object_id,
        previous_concept=target.concept,
        new_concept=concept,
    )
    refined = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements + (refinement,),
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=target.sync_state,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, refined)


def change_object_state(
    world: ChronosWorld,
    object_id: str,
    state: ObjectState,
) -> ChronosWorld:
    """Return a new :class:`ChronosWorld` with an object's state changed.

    Transitions are validated; the retired (terminal) state is never
    regressed. Suspension and reactivation are state-only — they are not
    recorded as content changes.
    """
    if world is None:
        raise ChronosCompositionError("Cannot change object state on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    if target.state == state:
        return world

    transition = validate_state_transition(
        target.state, state, transitions=OBJECT_STATE_TRANSITIONS
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    changed = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=state,
        sync_state=target.sync_state,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, changed)


def retire_object(
    world: ChronosWorld,
    object_id: str,
    *,
    note: str | None = None,
) -> ChronosWorld:
    """Return a new :class:`ChronosWorld` with an object retired (immutable).

    Retirement is terminal and never deletes the object or its history. It is
    recorded as a change.
    """
    if world is None:
        raise ChronosCompositionError("Cannot retire from a None world.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    if target.state == ObjectState.RETIRED:
        return world

    retirement = _change_record(
        object_id,
        target.version,
        ChangeKind.RETIRED,
        description=note or "Object retired.",
    )
    retired = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=ObjectState.RETIRED,
        sync_state=target.sync_state,
        changes=target.changes + (retirement,),
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, retired)


def _require_sync_open(world: ChronosWorld) -> None:
    _require_world_state(world, _SYNC_OPEN_STATES)


def _require_not_retired(obj: KnowledgeObject) -> None:
    if obj.state == ObjectState.RETIRED:
        raise ChronosStateError("A retired object may never change sync state.")


def _change_sync_state(
    world: ChronosWorld,
    object_id: str,
    sync_state: ObjectSyncState,
) -> ChronosWorld:
    if world is None:
        raise ChronosCompositionError("Cannot change sync state on None.")
    _require_sync_open(world)

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.sync_state == sync_state:
        return world

    transition = validate_state_transition(
        target.sync_state, sync_state, transitions=SYNC_STATE_TRANSITIONS
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    changed = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=sync_state,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, changed)


def mark_synced(
    world: ChronosWorld,
    object_id: str,
    *,
    note: str | None = None,
) -> ChronosWorld:
    """Return a new world with an object marked synchronized (clean).

    Synchronization is bookkeeping — it never writes storage. The event is
    recorded as a change.
    """
    if world is None:
        raise ChronosCompositionError("Cannot mark None as synced.")
    _require_sync_open(world)

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.sync_state == ObjectSyncState.CLEAN:
        return world

    transition = validate_state_transition(
        target.sync_state, ObjectSyncState.CLEAN, transitions=SYNC_STATE_TRANSITIONS
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    synced_record = _change_record(
        object_id,
        target.version,
        ChangeKind.SYNCED,
        description=note or "Object synchronized.",
    )
    synced = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=ObjectSyncState.CLEAN,
        changes=target.changes + (synced_record,),
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, synced)


def mark_dirty(
    world: ChronosWorld,
    object_id: str,
    *,
    note: str | None = None,
) -> ChronosWorld:
    """Return a new world with an object marked dirty (immutable)."""
    if world is None:
        raise ChronosCompositionError("Cannot mark None as dirty.")
    _require_sync_open(world)

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.sync_state == ObjectSyncState.DIRTY:
        return world

    transition = validate_state_transition(
        target.sync_state, ObjectSyncState.DIRTY, transitions=SYNC_STATE_TRANSITIONS
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    changed = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=ObjectSyncState.DIRTY,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, changed)


def mark_conflicted(
    world: ChronosWorld,
    object_id: str,
    *,
    note: str | None = None,
) -> ChronosWorld:
    """Return a new world with an object marked conflicted (immutable).

    Conflict is a semantic state — it records divergence without performing
    any comparison or I/O. Resolution happens through :func:`resolve_conflict`.
    """
    if world is None:
        raise ChronosCompositionError("Cannot mark None as conflicted.")
    _require_sync_open(world)

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.sync_state == ObjectSyncState.CONFLICTED:
        return world

    transition = validate_state_transition(
        target.sync_state,
        ObjectSyncState.CONFLICTED,
        transitions=SYNC_STATE_TRANSITIONS,
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    changed = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=ObjectSyncState.CONFLICTED,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, changed)


def resolve_conflict(
    world: ChronosWorld,
    object_id: str,
    content: str,
    *,
    note: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ChronosWorld:
    """Return a new world with an object's conflict resolved (immutable).

    Resolution requires the conflicted state, sets the resolved content as the
    new version, and returns the object to clean. The resolution is recorded
    as a change.
    """
    if world is None:
        raise ChronosCompositionError("Cannot resolve conflict on None.")
    _require_sync_open(world)

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.sync_state != ObjectSyncState.CONFLICTED:
        raise ChronosStateError(
            f"Object {object_id!r} is not conflicted and cannot be resolved."
        )

    resolution = _change_record(
        object_id,
        target.version + 1,
        ChangeKind.CONFLICT_RESOLVED,
        description=note or "Conflict resolved.",
        metadata=metadata,
    )
    resolved = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=content,
        checksum=canonical_checksum(content),
        version=target.version + 1,
        state=target.state,
        sync_state=ObjectSyncState.CLEAN,
        changes=target.changes + (resolution,),
        metadata=deepcopy(metadata or target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, resolved)


def get_object(world: ChronosWorld, object_id: str) -> KnowledgeObject:
    """Return the knowledge object with ``object_id`` in a world.

    Raises :class:`ChronosNotFoundError` if the object is absent.
    """
    if world is None:
        raise ChronosCompositionError("Cannot read from a None world.")
    return _find_object(world, object_id)


def derive_summary(world: ChronosWorld) -> ChronosSummary:
    """Derive the immutable :class:`ChronosSummary` for a world.

    Summary is derived only.
    """
    if world is None:
        raise ChronosCompositionError("Cannot derive a summary for None.")
    return compute_summary(world)


def validate(
    obj: (
        ChronosWorld
        | KnowledgeObject
        | ChangeRecord
        | ChronosSummary
        | None
    ),
) -> Any:
    """Validate a chronos object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.chronos.validation import (
        ValidationIssue,
        ValidationResult,
        validate_chronos_summary,
        validate_knowledge_object,
        validate_world,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, ChronosWorld):
        return validate_world(obj)
    if isinstance(obj, KnowledgeObject):
        return validate_knowledge_object(obj)
    if isinstance(obj, ChangeRecord):
        return validate_change_record(obj)
    if isinstance(obj, ChronosSummary):
        return validate_chronos_summary(obj)
    return ValidationResult.ok()
