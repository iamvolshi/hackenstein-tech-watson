"""Chronos-domain validation.

Engine invariants only. No infrastructure validation, no storage/retrieval
checks. Validation recomputes deterministic identity and checks structural
invariants: canonical world/object/change ids, checksum consistency, change
history consistency, guarded state transitions, and summary consistency.

Terminal states (archived, retired) are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import AbstractSet, Mapping, TypeVar

from erie.chronos.identity import (
    CHECKSUM_LENGTH,
)
from erie.chronos.identity import (
    canonical_change_id as _canonical_change_id,
)
from erie.chronos.identity import (
    canonical_checksum as _canonical_checksum,
)
from erie.chronos.identity import (
    canonical_event_checksum as _canonical_event_checksum,
)
from erie.chronos.identity import (
    canonical_event_id as _canonical_event_id,
)
from erie.chronos.identity import (
    canonical_object_id as _canonical_object_id,
)
from erie.chronos.identity import (
    canonical_refinement_id as _canonical_refinement_id,
)
from erie.chronos.identity import (
    canonical_registry_id as _canonical_registry_id,
)
from erie.chronos.identity import (
    canonical_relationship_checksum as _canonical_relationship_checksum,
)
from erie.chronos.identity import (
    canonical_relationship_id as _canonical_relationship_id,
)
from erie.chronos.identity import (
    canonical_request_id as _canonical_request_id,
)
from erie.chronos.identity import (
    canonical_world_id as _canonical_world_id,
)
from erie.chronos.models import (
    MATURITY_MAX,
    MATURITY_MIN,
    PLACEHOLDER,
    ChangeKind,
    ChangeRecord,
    ChronosObjectIdentity,
    ChronosSummary,
    ChronosWorld,
    ChronosWorldIdentity,
    Event,
    EventAction,
    EventEvidence,
    EventField,
    EvolutionState,
    ExpansionReason,
    ExpansionRequest,
    KnowledgeObject,
    MaterializationState,
    NounRecord,
    NounRegistry,
    NounRegistrySummary,
    ObjectState,
    ObjectSyncState,
    PlaceholderProvenance,
    PrimitiveCategory,
    Relationship,
    RelationshipEvidence,
    RelationshipType,
    WorldState,
    is_placeholder,
)
from erie.chronos.ontology import (
    Ontology,
    OntologyConcept,
    is_canonical_concept_id,
)
from erie.chronos.ontology import (
    compute_ontology_summary as _compute_ontology_summary,
)
from erie.chronos.ontology import (
    primitive_category_for as _primitive_category_for,
)

__all__ = [
    "EVOLUTION_STATE_TRANSITIONS",
    "MATERIALIZATION_STATE_TRANSITIONS",
    "OBJECT_STATE_TRANSITIONS",
    "SYNC_STATE_TRANSITIONS",
    "WORLD_STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "compute_noun_registry_summary",
    "compute_summary",
    "is_valid_evolution_state_transition",
    "is_valid_materialization_state_transition",
    "is_valid_object_state_transition",
    "is_valid_sync_state_transition",
    "is_valid_world_state_transition",
    "validate_change_record",
    "validate_chronos_summary",
    "validate_expansion_request",
    "validate_knowledge_object",
    "validate_noun_record",
    "validate_noun_registry",
    "validate_object_identity",
    "validate_ontology",
    "validate_relationship",
    "validate_relationship_evidence",
    "validate_state_transition",
    "validate_world",
    "validate_world_identity",
]

EVOLUTION_STATE_TRANSITIONS: dict[EvolutionState, frozenset[EvolutionState]] = {
    EvolutionState.DORMANT: frozenset({EvolutionState.EVOLVING}),
    EvolutionState.EVOLVING: frozenset({EvolutionState.STABLE}),
    EvolutionState.STABLE: frozenset({EvolutionState.EVOLVING}),
}

MATERIALIZATION_STATE_TRANSITIONS: dict[
    MaterializationState, frozenset[MaterializationState]
] = {
    MaterializationState.EXISTENCE_ONLY: frozenset({MaterializationState.MATERIALIZED}),
    MaterializationState.MATERIALIZED: frozenset(
        {MaterializationState.EXISTENCE_ONLY}
    ),
}

WORLD_STATE_TRANSITIONS: dict[WorldState, frozenset[WorldState]] = {
    WorldState.CREATED: frozenset({WorldState.ACTIVE, WorldState.ARCHIVED}),
    WorldState.ACTIVE: frozenset(
        {WorldState.PAUSED, WorldState.SEALED, WorldState.ARCHIVED}
    ),
    WorldState.PAUSED: frozenset(
        {WorldState.ACTIVE, WorldState.SEALED, WorldState.ARCHIVED}
    ),
    WorldState.SEALED: frozenset({WorldState.ARCHIVED}),
    WorldState.ARCHIVED: frozenset(),
}

OBJECT_STATE_TRANSITIONS: dict[ObjectState, frozenset[ObjectState]] = {
    ObjectState.ACTIVE: frozenset({ObjectState.SUSPENDED, ObjectState.RETIRED}),
    ObjectState.SUSPENDED: frozenset({ObjectState.ACTIVE, ObjectState.RETIRED}),
    ObjectState.RETIRED: frozenset(),
}

SYNC_STATE_TRANSITIONS: dict[ObjectSyncState, frozenset[ObjectSyncState]] = {
    ObjectSyncState.UNSYNCHRONIZED: frozenset(
        {ObjectSyncState.CLEAN, ObjectSyncState.DIRTY, ObjectSyncState.CONFLICTED}
    ),
    ObjectSyncState.CLEAN: frozenset({ObjectSyncState.DIRTY, ObjectSyncState.CONFLICTED}),
    ObjectSyncState.DIRTY: frozenset(
        {ObjectSyncState.CLEAN, ObjectSyncState.CONFLICTED}
    ),
    ObjectSyncState.CONFLICTED: frozenset({ObjectSyncState.CLEAN}),
}


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a chronos object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def is_valid_world_state_transition(current: WorldState, next_state: WorldState) -> bool:
    """True if ``next_state`` is a valid world transition from ``current``."""
    return (
        isinstance(current, WorldState)
        and isinstance(next_state, WorldState)
        and next_state in WORLD_STATE_TRANSITIONS[current]
    )


def is_valid_evolution_state_transition(
    current: EvolutionState, next_state: EvolutionState
) -> bool:
    """True if ``next_state`` is a valid evolution transition from ``current``."""
    return (
        isinstance(current, EvolutionState)
        and isinstance(next_state, EvolutionState)
        and next_state in EVOLUTION_STATE_TRANSITIONS[current]
    )


def is_valid_materialization_state_transition(
    current: MaterializationState, next_state: MaterializationState
) -> bool:
    """True if ``next_state`` is a valid materialization transition."""
    return (
        isinstance(current, MaterializationState)
        and isinstance(next_state, MaterializationState)
        and next_state in MATERIALIZATION_STATE_TRANSITIONS[current]
    )


def is_valid_object_state_transition(
    current: ObjectState, next_state: ObjectState
) -> bool:
    """True if ``next_state`` is a valid object transition from ``current``."""
    return (
        isinstance(current, ObjectState)
        and isinstance(next_state, ObjectState)
        and next_state in OBJECT_STATE_TRANSITIONS[current]
    )


def is_valid_sync_state_transition(
    current: ObjectSyncState, next_state: ObjectSyncState
) -> bool:
    """True if ``next_state`` is a valid sync transition from ``current``."""
    return (
        isinstance(current, ObjectSyncState)
        and isinstance(next_state, ObjectSyncState)
        and next_state in SYNC_STATE_TRANSITIONS[current]
    )


_StateT = TypeVar("_StateT")


def validate_state_transition(
    current: _StateT,
    next_state: _StateT,
    *,
    transitions: Mapping[_StateT, AbstractSet[_StateT]],
) -> ValidationResult:
    """Validate a single state transition against a transition table."""
    issues: list[ValidationIssue] = []
    if not transitions:
        return ValidationResult.fail(
            _issue("invalid_state", f"Unknown state {current!r}."),
            _issue("invalid_state", f"Unknown state {next_state!r}."),
        )
    state_type = type(next(iter(transitions)))
    if not isinstance(current, state_type):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, state_type):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))
    if (
        isinstance(current, state_type)
        and isinstance(next_state, state_type)
        and current in transitions
        and next_state in transitions
    ):
        if next_state not in transitions[current]:
            issues.append(
                _issue(
                    "invalid_transition",
                    f"State {current} -> {next_state} is not a valid transition.",
                )
            )
    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_summary(world: ChronosWorld) -> ChronosSummary:
    """Derive the chronos summary deterministically from a world."""
    state_counts: dict[ObjectState, int] = {state: 0 for state in ObjectState}
    sync_counts: dict[ObjectSyncState, int] = {state: 0 for state in ObjectSyncState}
    total_versions = 0

    for obj in world.objects:
        state_counts[obj.state] += 1
        sync_counts[obj.sync_state] += 1
        total_versions += obj.version

    return ChronosSummary(
        world_id=world.world_id,
        world_name=world.world_name,
        state=world.state,
        total_objects=len(world.objects),
        active_objects=state_counts[ObjectState.ACTIVE],
        suspended_objects=state_counts[ObjectState.SUSPENDED],
        retired_objects=state_counts[ObjectState.RETIRED],
        unsynchronized_objects=sync_counts[ObjectSyncState.UNSYNCHRONIZED],
        clean_objects=sync_counts[ObjectSyncState.CLEAN],
        dirty_objects=sync_counts[ObjectSyncState.DIRTY],
        conflicted_objects=sync_counts[ObjectSyncState.CONFLICTED],
        total_versions=total_versions,
        pending_expansions=len(world.expansion_requests),
        total_relationships=len(world.relationships),
        unresolved_relationships=sum(
            1
            for relationship in world.relationships
            if is_placeholder(relationship.source_id)
            or is_placeholder(relationship.target_id)
        ),
        total_events=len(world.events),
        unresolved_events=sum(
            1
            for event in world.events
            if is_placeholder(event.subject_id)
            or is_placeholder(event.object_id)
            or is_placeholder(event.when)
        ),
        state_distribution=tuple(
            sorted(state_counts.items(), key=lambda pair: pair[0].value)
        ),
        sync_distribution=tuple(
            sorted(sync_counts.items(), key=lambda pair: pair[0].value)
        ),
    )


def validate_world_identity(identity: ChronosWorldIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`ChronosWorldIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "ChronosWorldIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.world_id or not identity.world_id.startswith("world_"):
        issues.append(_issue("invalid_world_id", "world_id must be a 'world_' id."))

    if not identity.world_name or not str(identity.world_name).strip():
        issues.append(
            _issue("missing_world_name", "ChronosWorldIdentity.world_name is required.")
        )
    elif identity.world_id.startswith("world_"):
        expected = _canonical_world_id(
            identity.world_name, schema_version=identity.schema_version
        )
        if identity.world_id != expected:
            issues.append(
                _issue(
                    "world_id_mismatch",
                    f"world_id {identity.world_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_object_identity(identity: ChronosObjectIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`ChronosObjectIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "ChronosObjectIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.world_id or not identity.world_id.startswith("world_"):
        issues.append(_issue("invalid_world_id", "world_id must be a 'world_' id."))

    if not identity.object_id or not identity.object_id.startswith("object_"):
        issues.append(_issue("invalid_object_id", "object_id must be an 'object_' id."))

    if not identity.object_key or not str(identity.object_key).strip():
        issues.append(
            _issue("missing_object_key", "ChronosObjectIdentity.object_key is required.")
        )
    elif identity.object_id.startswith("object_"):
        expected = _canonical_object_id(
            identity.world_id, identity.object_key, schema_version=identity.schema_version
        )
        if identity.object_id != expected:
            issues.append(
                _issue(
                    "object_id_mismatch",
                    f"object_id {identity.object_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_change_record(record: ChangeRecord | None) -> ValidationResult:
    """Validate a :class:`ChangeRecord`: id, object, version, kind."""
    if record is None:
        return ValidationResult.fail(
            _issue("missing_change_record", "ChangeRecord must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not record.change_id or not str(record.change_id).strip():
        issues.append(_issue("missing_change_id", "ChangeRecord.change_id is required."))

    if not record.object_id or not str(record.object_id).strip():
        issues.append(_issue("missing_object_id", "ChangeRecord.object_id is required."))

    if record.version < 1:
        issues.append(
            _issue("invalid_version", f"ChangeRecord.version must be >= 1, got {record.version}.")
        )

    if not isinstance(record.kind, ChangeKind):
        issues.append(_issue("invalid_kind", f"Unknown change kind {record.kind!r}."))

    if (
        record.object_id
        and record.version >= 1
        and isinstance(record.kind, ChangeKind)
    ):
        expected = _canonical_change_id(
            record.object_id, record.version, record.kind,
            schema_version=1,
        )
        if record.change_id != expected:
            issues.append(
                _issue(
                    "change_id_mismatch",
                    f"change_id {record.change_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _validate_change_history(obj: KnowledgeObject, issues: list[ValidationIssue]) -> None:
    """Validate change history consistency of a knowledge object."""
    if not obj.changes:
        issues.append(
            _issue("missing_changes", "A knowledge object must have a change history.")
        )
        return

    seen_ids: set[str] = set()
    previous_version = 0
    first = obj.changes[0]

    if first.kind != ChangeKind.ADMITTED or first.version != 1:
        issues.append(
            _issue(
                "invalid_first_change",
                "The first change must be an admission at version 1.",
            )
        )

    for i, record in enumerate(obj.changes):
        record_result = validate_change_record(record)
        for issue in record_result.issues:
            issues.append(_issue(issue.code, f"Change {i}: {issue.message}"))
        if record.change_id in seen_ids:
            issues.append(
                _issue("duplicate_change_id", f"Duplicate change_id {record.change_id!r}.")
            )
        seen_ids.add(record.change_id)
        if record.object_id != obj.object_id:
            issues.append(
                _issue(
                    "change_object_mismatch",
                    f"Change {i} references a different object than its owner.",
                )
            )
        if record.version < previous_version:
            issues.append(
                _issue(
                    "change_version_regression",
                    f"Change {i} regresses the version sequence.",
                )
            )
        previous_version = record.version

    if previous_version != obj.version:
        issues.append(
            _issue(
                "version_history_mismatch",
                "The latest change version must equal the object version.",
            )
        )


def validate_knowledge_object(obj: KnowledgeObject | None) -> ValidationResult:
    """Validate a :class:`KnowledgeObject`: identity, checksum, history."""
    if obj is None:
        return ValidationResult.fail(
            _issue("missing_object", "KnowledgeObject must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not obj.object_id or not obj.object_id.startswith("object_"):
        issues.append(_issue("invalid_object_id", "object_id must be an 'object_' id."))

    if not obj.object_key or not str(obj.object_key).strip():
        issues.append(_issue("missing_object_key", "KnowledgeObject.object_key is required."))

    if obj.version < 1:
        issues.append(
            _issue("invalid_version", f"KnowledgeObject.version must be >= 1, got {obj.version}.")
        )

    if obj.occurrence_count < 0:
        issues.append(
            _issue(
                "negative_occurrence_count",
                f"KnowledgeObject.occurrence_count must be >= 0, got {obj.occurrence_count}.",
            )
        )

    if obj.maturity < MATURITY_MIN or obj.maturity > MATURITY_MAX:
        issues.append(
            _issue(
                "invalid_maturity",
                f"KnowledgeObject.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {obj.maturity}.",
            )
        )

    if not isinstance(obj.evolution_state, EvolutionState):
        issues.append(
            _issue(
                "invalid_evolution_state",
                f"Unknown evolution state {obj.evolution_state!r}.",
            )
        )

    for name in ("evolution_generation", "advancement_count", "stable_runs"):
        val = getattr(obj, name)
        if val < 0:
            issues.append(
                _issue(
                    "negative_evolution_metric",
                    f"KnowledgeObject.{name} must be >= 0, got {val}.",
                )
            )

    if not isinstance(obj.materialization_state, MaterializationState):
        issues.append(
            _issue(
                "invalid_materialization_state",
                f"Unknown materialization state {obj.materialization_state!r}.",
            )
        )

    if obj.evidence_count < 0:
        issues.append(
            _issue(
                "negative_evidence_count",
                f"KnowledgeObject.evidence_count must be >= 0, got {obj.evidence_count}.",
            )
        )

    if not isinstance(obj.state, ObjectState):
        issues.append(_issue("invalid_state", f"Unknown state {obj.state!r}."))

    if not isinstance(obj.sync_state, ObjectSyncState):
        issues.append(
            _issue("invalid_sync_state", f"Unknown sync state {obj.sync_state!r}.")
        )

    if obj.concept and not is_canonical_concept_id(obj.concept):
        issues.append(
            _issue(
                "unknown_concept",
                f"Concept {obj.concept!r} is not a canonical ontology concept.",
            )
        )

    if obj.checksum != _canonical_checksum(obj.content):
        issues.append(
            _issue(
                "checksum_mismatch",
                "KnowledgeObject.checksum must match the canonical content checksum.",
            )
        )

    _validate_change_history(obj, issues)
    _validate_refinement_history(obj, issues)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_chronos_summary(summary: ChronosSummary | None) -> ValidationResult:
    """Validate a :class:`ChronosSummary`: counts and state validity."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.state, WorldState):
        issues.append(_issue("invalid_state", f"Unknown state {summary.state!r}."))

    for name in (
        "total_objects",
        "active_objects",
        "suspended_objects",
        "retired_objects",
        "unsynchronized_objects",
        "clean_objects",
        "dirty_objects",
        "conflicted_objects",
        "total_versions",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"ChronosSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: ChronosSummary, computed: ChronosSummary) -> bool:
    return (
        stored.world_id == computed.world_id
        and stored.world_name == computed.world_name
        and stored.state == computed.state
        and stored.total_objects == computed.total_objects
        and stored.active_objects == computed.active_objects
        and stored.suspended_objects == computed.suspended_objects
        and stored.retired_objects == computed.retired_objects
        and stored.unsynchronized_objects == computed.unsynchronized_objects
        and stored.clean_objects == computed.clean_objects
        and stored.dirty_objects == computed.dirty_objects
        and stored.conflicted_objects == computed.conflicted_objects
        and stored.total_versions == computed.total_versions
        and stored.pending_expansions == computed.pending_expansions
        and stored.total_relationships == computed.total_relationships
        and stored.unresolved_relationships == computed.unresolved_relationships
        and stored.total_events == computed.total_events
        and stored.unresolved_events == computed.unresolved_events
        and stored.state_distribution == computed.state_distribution
        and stored.sync_distribution == computed.sync_distribution
    )


def validate_ontology(ontology: Ontology | None) -> ValidationResult:
    """Validate an :class:`Ontology`: identity, uniqueness, parents, acyclicity,
    deterministic ordering, and summary consistency.

    Ontology definitions are immutable; this validator proves the canonical
    registry satisfies every integrity rule.
    """
    if ontology is None:
        return ValidationResult.fail(
            _issue("missing_ontology", "Ontology must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not ontology.ontology_id or not ontology.ontology_id.startswith("ontology_"):
        issues.append(
            _issue("invalid_ontology_id", "ontology_id must be an 'ontology_' id.")
        )

    if not ontology.name or not str(ontology.name).strip():
        issues.append(_issue("missing_name", "Ontology.name is required."))

    concept_ids: set[str] = set()
    concept_names: set[str] = set()
    by_id: dict[str, OntologyConcept] = {}
    for i, concept in enumerate(ontology.concepts):
        if not concept.concept_id or not concept.concept_id.startswith("concept_"):
            issues.append(
                _issue("invalid_concept_id", f"Concept {i} must have a 'concept_' id.")
            )
        if not concept.name or not str(concept.name).strip():
            issues.append(_issue("missing_name", f"Concept {i} must have a name."))
        if concept.concept_id in concept_ids:
            issues.append(
                _issue(
                    "duplicate_concept_id",
                    f"Duplicate concept_id {concept.concept_id!r}.",
                )
            )
        concept_ids.add(concept.concept_id)
        if concept.name in concept_names:
            issues.append(
                _issue(
                    "duplicate_concept_name",
                    f"Duplicate concept name {concept.name!r}.",
                )
            )
        concept_names.add(concept.name)
        by_id[concept.concept_id] = concept

    # Valid parent relationships: a parent must exist in the ontology.
    for i, concept in enumerate(ontology.concepts):
        if concept.parent_id and concept.parent_id not in by_id:
            issues.append(
                _issue(
                    "unknown_parent",
                    f"Concept {i} references unknown parent {concept.parent_id!r}.",
                )
            )

    # Acyclic hierarchy: walking parent chains must never revisit a concept.
    for concept in ontology.concepts:
        visited: set[str] = set()
        current = concept
        while current.parent_id:
            if current.concept_id in visited:
                issues.append(
                    _issue(
                        "cycle_detected",
                        f"Ontology hierarchy contains a cycle at {current.concept_id!r}.",
                    )
                )
                break
            visited.add(current.concept_id)
            target = by_id.get(current.parent_id)
            if target is None:
                break
            current = target

    # Deterministic ordering: concepts must be ordered by canonical id.
    expected_order = tuple(sorted(concept_ids))
    actual_order = tuple(concept.concept_id for concept in ontology.concepts)
    if actual_order != expected_order:
        issues.append(
            _issue(
                "non_deterministic_order",
                "Ontology concepts must be ordered by canonical concept id.",
            )
        )

    # Summary consistency.
    computed = _compute_ontology_summary(ontology)
    stored = ontology.summary
    if not (
        stored.ontology_id == computed.ontology_id
        and stored.concept_count == computed.concept_count
        and stored.root_count == computed.root_count
        and stored.leaf_count == computed.leaf_count
        and stored.max_depth == computed.max_depth
        and stored.depth_distribution == computed.depth_distribution
    ):
        issues.append(
            _issue(
                "summary_consistency",
                "Ontology.summary must match the derived summary.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_noun_registry_summary(registry: NounRegistry) -> NounRegistrySummary:
    """Derive the noun registry summary deterministically from a registry."""
    classified = 0
    unclassified = 0
    total_occurrences = 0
    total_evidence = 0
    total_advancements = 0
    concept_counts: dict[str, int] = {}
    maturity_counts: dict[int, int] = {}
    evolution_counts: dict[EvolutionState, int] = {
        state: 0 for state in EvolutionState
    }
    materialization_counts: dict[MaterializationState, int] = {
        state: 0 for state in MaterializationState
    }
    primitive_counts: dict[PrimitiveCategory, int] = {
        category: 0 for category in PrimitiveCategory
    }

    for entry in registry.entries:
        total_occurrences += entry.occurrence_count
        total_evidence += entry.evidence_count
        total_advancements += entry.advancement_count
        maturity_counts[entry.maturity] = maturity_counts.get(entry.maturity, 0) + 1
        evolution_counts[entry.evolution_state] += 1
        materialization_counts[entry.materialization_state] += 1
        primitive_counts[entry.primitive_category] += 1
        if entry.concept_id:
            classified += 1
            concept_counts[entry.concept_id] = (
                concept_counts.get(entry.concept_id, 0) + 1
            )
        else:
            unclassified += 1

    return NounRegistrySummary(
        registry_id=registry.registry_id,
        total_nouns=len(registry.entries),
        classified_nouns=classified,
        unclassified_nouns=unclassified,
        total_occurrences=total_occurrences,
        total_evidence=total_evidence,
        dormant_nouns=evolution_counts[EvolutionState.DORMANT],
        evolving_nouns=evolution_counts[EvolutionState.EVOLVING],
        stable_nouns=evolution_counts[EvolutionState.STABLE],
        total_advancements=total_advancements,
        existence_only_nouns=materialization_counts[MaterializationState.EXISTENCE_ONLY],
        materialized_nouns=materialization_counts[MaterializationState.MATERIALIZED],
        person_nouns=primitive_counts[PrimitiveCategory.PERSON],
        place_nouns=primitive_counts[PrimitiveCategory.PLACE],
        thing_nouns=primitive_counts[PrimitiveCategory.THING],
        concept_distribution=tuple(
            sorted(concept_counts.items(), key=lambda pair: pair[0])
        ),
        maturity_distribution=tuple(
            sorted(maturity_counts.items(), key=lambda pair: pair[0])
        ),
        evolution_distribution=tuple(
            sorted(evolution_counts.items(), key=lambda pair: pair[0].value)
        ),
        materialization_distribution=tuple(
            sorted(
                materialization_counts.items(), key=lambda pair: pair[0].value
            )
        ),
        primitive_distribution=tuple(
            sorted(primitive_counts.items(), key=lambda pair: pair[0].value)
        ),
    )


def validate_noun_record(record: NounRecord | None) -> ValidationResult:
    """Validate a :class:`NounRecord`: identity, classification, counts."""
    if record is None:
        return ValidationResult.fail(
            _issue("missing_noun_record", "NounRecord must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not record.noun_id or not record.noun_id.startswith("object_"):
        issues.append(
            _issue("invalid_noun_id", "noun_id must be a knowledge 'object_' id.")
        )

    if not record.canonical_name or not str(record.canonical_name).strip():
        issues.append(
            _issue("missing_canonical_name", "NounRecord.canonical_name is required.")
        )

    if record.concept_id and not is_canonical_concept_id(record.concept_id):
        issues.append(
            _issue(
                "unknown_concept",
                f"Concept {record.concept_id!r} is not a canonical ontology concept.",
            )
        )

    if record.occurrence_count < 0:
        issues.append(
            _issue(
                "negative_occurrence_count",
                f"NounRecord.occurrence_count must be >= 0, got {record.occurrence_count}.",
            )
        )

    if record.maturity < MATURITY_MIN or record.maturity > MATURITY_MAX:
        issues.append(
            _issue(
                "invalid_maturity",
                f"NounRecord.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {record.maturity}.",
            )
        )

    if not isinstance(record.evolution_state, EvolutionState):
        issues.append(
            _issue(
                "invalid_evolution_state",
                f"Unknown evolution state {record.evolution_state!r}.",
            )
        )

    if record.advancement_count < 0:
        issues.append(
            _issue(
                "negative_advancement_count",
                f"NounRecord.advancement_count must be >= 0, got {record.advancement_count}.",
            )
        )

    if record.evidence_count < 0:
        issues.append(
            _issue(
                "negative_evidence_count",
                f"NounRecord.evidence_count must be >= 0, got {record.evidence_count}.",
            )
        )

    if not isinstance(record.materialization_state, MaterializationState):
        issues.append(
            _issue(
                "invalid_materialization_state",
                f"Unknown materialization state {record.materialization_state!r}.",
            )
        )

    if not isinstance(record.primitive_category, PrimitiveCategory):
        issues.append(
            _issue(
                "invalid_primitive_category",
                f"Unknown primitive category {record.primitive_category!r}.",
            )
        )
    elif record.primitive_category != _primitive_category_for(record.concept_id):
        issues.append(
            _issue(
                "primitive_mismatch",
                "NounRecord.primitive_category must be derived from the concept.",
            )
        )

    if (
        len(record.checksum) != CHECKSUM_LENGTH
        or any(char not in "0123456789abcdef" for char in record.checksum)
    ):
        issues.append(
            _issue(
                "invalid_checksum",
                "NounRecord.checksum must be a 64-char hex digest.",
            )
        )

    if not isinstance(record.sync_state, ObjectSyncState):
        issues.append(
            _issue(
                "invalid_sync_state",
                f"Unknown sync state {record.sync_state!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _noun_registry_summary_fields_match(
    stored: NounRegistrySummary, computed: NounRegistrySummary
) -> bool:
    return (
        stored.registry_id == computed.registry_id
        and stored.total_nouns == computed.total_nouns
        and stored.classified_nouns == computed.classified_nouns
        and stored.unclassified_nouns == computed.unclassified_nouns
        and stored.total_occurrences == computed.total_occurrences
        and stored.total_evidence == computed.total_evidence
        and stored.dormant_nouns == computed.dormant_nouns
        and stored.evolving_nouns == computed.evolving_nouns
        and stored.stable_nouns == computed.stable_nouns
        and stored.total_advancements == computed.total_advancements
        and stored.existence_only_nouns == computed.existence_only_nouns
        and stored.materialized_nouns == computed.materialized_nouns
        and stored.person_nouns == computed.person_nouns
        and stored.place_nouns == computed.place_nouns
        and stored.thing_nouns == computed.thing_nouns
        and stored.concept_distribution == computed.concept_distribution
        and stored.maturity_distribution == computed.maturity_distribution
        and stored.evolution_distribution == computed.evolution_distribution
        and stored.materialization_distribution == computed.materialization_distribution
        and stored.primitive_distribution == computed.primitive_distribution
    )


def validate_noun_registry(registry: NounRegistry | None) -> ValidationResult:
    """Validate a :class:`NounRegistry`: identity, ordering, uniqueness, summary."""
    if registry is None:
        return ValidationResult.fail(
            _issue("missing_registry", "NounRegistry must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not registry.registry_id or not registry.registry_id.startswith("registry_"):
        issues.append(
            _issue("invalid_registry_id", "registry_id must be a 'registry_' id.")
        )

    if not registry.world_id or not registry.world_id.startswith("world_"):
        issues.append(_issue("invalid_world_id", "world_id must be a 'world_' id."))

    if registry.registry_id.startswith("registry_"):
        expected = _canonical_registry_id(
            registry.world_id, schema_version=registry.schema_version
        )
        if registry.registry_id != expected:
            issues.append(
                _issue(
                    "registry_id_mismatch",
                    f"registry_id {registry.registry_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Deterministic ordering by (canonical_name, noun_id).
    expected_order = tuple(
        sorted(
            (entry.canonical_name, entry.noun_id) for entry in registry.entries
        )
    )
    actual_order = tuple(
        (entry.canonical_name, entry.noun_id) for entry in registry.entries
    )
    if actual_order != expected_order:
        issues.append(
            _issue(
                "non_deterministic_order",
                "NounRegistry entries must be ordered by canonical name.",
            )
        )

    noun_ids: set[str] = set()
    canonical_names: set[str] = set()
    for i, entry in enumerate(registry.entries):
        entry_result = validate_noun_record(entry)
        for issue in entry_result.issues:
            issues.append(_issue(issue.code, f"Entry {i}: {issue.message}"))
        if entry.noun_id in noun_ids:
            issues.append(
                _issue("duplicate_noun_id", f"Duplicate noun_id {entry.noun_id!r}.")
            )
        noun_ids.add(entry.noun_id)
        if entry.canonical_name in canonical_names:
            issues.append(
                _issue(
                    "duplicate_canonical_name",
                    f"Duplicate canonical name {entry.canonical_name!r}.",
                )
            )
        canonical_names.add(entry.canonical_name)

    computed = compute_noun_registry_summary(registry)
    if not _noun_registry_summary_fields_match(registry.summary, computed):
        issues.append(
            _issue(
                "summary_consistency",
                "NounRegistry.summary must match the derived summary.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_expansion_request(request: ExpansionRequest | None) -> ValidationResult:
    """Validate an :class:`ExpansionRequest`: identity, object, reason.

    The canonical request id depends on the owning world, so the recomputed
    id check is performed by :func:`validate_world`.
    """
    if request is None:
        return ValidationResult.fail(
            _issue("missing_request", "ExpansionRequest must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not request.request_id or not request.request_id.startswith("request_"):
        issues.append(
            _issue("invalid_request_id", "request_id must be a 'request_' id.")
        )

    if not request.object_id or not request.object_id.startswith("object_"):
        issues.append(
            _issue("invalid_object_id", "object_id must be an 'object_' id.")
        )

    if not isinstance(request.reason, ExpansionReason):
        issues.append(_issue("invalid_reason", f"Unknown reason {request.reason!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_relationship_evidence(
    evidence: RelationshipEvidence | None,
) -> ValidationResult:
    """Validate a :class:`RelationshipEvidence`: identity, reference."""
    if evidence is None:
        return ValidationResult.fail(
            _issue("missing_evidence", "RelationshipEvidence must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not evidence.evidence_id or not evidence.evidence_id.startswith("evidence_"):
        issues.append(
            _issue("invalid_evidence_id", "evidence_id must be an 'evidence_' id.")
        )

    if not evidence.reference or not str(evidence.reference).strip():
        issues.append(
            _issue("missing_reference", "RelationshipEvidence.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_relationship(relationship: Relationship | None) -> ValidationResult:
    """Validate a :class:`Relationship`: endpoints, type, evidence, maturity.

    The canonical relationship id depends on the owning world, so the
    recomputed id check is performed by :func:`validate_world`.
    """
    if relationship is None:
        return ValidationResult.fail(
            _issue("missing_relationship", "Relationship must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not relationship.relationship_id or not relationship.relationship_id.startswith(
        "relationship_"
    ):
        issues.append(
            _issue(
                "invalid_relationship_id",
                "relationship_id must be a 'relationship_' id.",
            )
        )

    if not relationship.source_id or not str(relationship.source_id).strip():
        issues.append(
            _issue("invalid_source_id", "source_id must be non-empty.")
        )
    elif not is_placeholder(relationship.source_id) and not relationship.source_id.startswith(
        "object_"
    ):
        issues.append(
            _issue("invalid_source_id", "source_id must be an 'object_' id.")
        )

    if not relationship.target_id or not str(relationship.target_id).strip():
        issues.append(
            _issue("invalid_target_id", "target_id must be non-empty.")
        )
    elif not is_placeholder(relationship.target_id) and not relationship.target_id.startswith(
        "object_"
    ):
        issues.append(
            _issue("invalid_target_id", "target_id must be an 'object_' id.")
        )

    if is_placeholder(relationship.source_id) and is_placeholder(relationship.target_id):
        issues.append(
            _issue(
                "double_placeholder",
                "A relationship may not have two unresolved placeholders.",
            )
        )

    if not isinstance(relationship.relationship_type, RelationshipType):
        issues.append(
            _issue(
                "invalid_relationship_type",
                f"Unknown relationship type {relationship.relationship_type!r}.",
            )
        )

    if not relationship.evidence:
        issues.append(
            _issue(
                "missing_evidence",
                "A relationship must have supporting evidence.",
            )
        )

    evidence_refs: set[str] = set()
    for i, evidence in enumerate(relationship.evidence):
        evidence_result = validate_relationship_evidence(evidence)
        for issue in evidence_result.issues:
            issues.append(_issue(issue.code, f"Evidence {i}: {issue.message}"))
        if evidence.reference in evidence_refs:
            issues.append(
                _issue(
                    "duplicate_evidence_reference",
                    f"Duplicate evidence reference {evidence.reference!r}.",
                )
            )
        evidence_refs.add(evidence.reference)

    if relationship.maturity < MATURITY_MIN or relationship.maturity > MATURITY_MAX:
        issues.append(
            _issue(
                "invalid_maturity",
                f"Relationship.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {relationship.maturity}.",
            )
        )

    if not isinstance(relationship.evolution_state, EvolutionState):
        issues.append(
            _issue(
                "invalid_evolution_state",
                f"Unknown evolution state {relationship.evolution_state!r}.",
            )
        )

    if relationship.advancement_count < 0:
        issues.append(
            _issue(
                "negative_advancement_count",
                f"Relationship.advancement_count must be >= 0, "
                f"got {relationship.advancement_count}.",
            )
        )

    if relationship.stable_runs < 0:
        issues.append(
            _issue(
                "negative_stable_runs",
                f"Relationship.stable_runs must be >= 0, got {relationship.stable_runs}.",
            )
        )

    if relationship.resolution_provenance:
        if relationship.resolution_provenance not in (
            provenance.value for provenance in PlaceholderProvenance
        ):
            issues.append(
                _issue(
                    "invalid_resolution_provenance",
                    f"Unknown resolution provenance "
                    f"{relationship.resolution_provenance!r}.",
                )
            )
        if not relationship.resolution_reference or not str(
            relationship.resolution_reference
        ).strip():
            issues.append(
                _issue(
                    "missing_resolution_reference",
                    "resolution_reference is required when resolution_provenance is set.",
                )
            )
        if (
            is_placeholder(relationship.source_id)
            or is_placeholder(relationship.target_id)
        ):
            issues.append(
                _issue(
                    "resolved_with_placeholder",
                    "A resolved relationship may not retain a placeholder endpoint.",
                )
            )

    if relationship.checksum:
        expected = _canonical_relationship_checksum(
            relationship.source_id,
            relationship.target_id,
            relationship.relationship_type,
            tuple(sorted(evidence.reference for evidence in relationship.evidence)),
        )
        if relationship.checksum != expected:
            issues.append(
                _issue(
                    "checksum_mismatch",
                    "Relationship.checksum must match the canonical payload checksum.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _validate_refinement_history(
    obj: KnowledgeObject, issues: list[ValidationIssue]
) -> None:
    """Validate refinement history consistency of a knowledge object."""
    seen_ids: set[str] = set()
    previous_new: str | None = None
    for i, refinement in enumerate(obj.refinements):
        if not refinement.refinement_id or not refinement.refinement_id.startswith(
            "refinement_"
        ):
            issues.append(
                _issue(
                    "invalid_refinement_id",
                    f"Refinement {i} must have a 'refinement_' id.",
                )
            )
        if refinement.object_id != obj.object_id:
            issues.append(
                _issue(
                    "refinement_object_mismatch",
                    f"Refinement {i} references a different object than its owner.",
                )
            )
        if refinement.refinement_id in seen_ids:
            issues.append(
                _issue(
                    "duplicate_refinement_id",
                    f"Duplicate refinement_id {refinement.refinement_id!r}.",
                )
            )
        seen_ids.add(refinement.refinement_id)

        if i == 0:
            if not str(refinement.previous_concept):
                # Refining from unclassified is the common path.
                pass
        elif previous_new is not None:
            if refinement.previous_concept != previous_new:
                issues.append(
                    _issue(
                        "refinement_chain_break",
                        f"Refinement {i} breaks the concept chain "
                        f"({previous_new!r} -> {refinement.previous_concept!r}).",
                    )
                )
        previous_new = refinement.new_concept

        if refinement.object_id.startswith("object_"):
            expected = _canonical_refinement_id(
                obj.object_id,
                i,
                refinement.previous_concept,
                refinement.new_concept,
                schema_version=refinement.schema_version,
            )
            if refinement.refinement_id != expected:
                issues.append(
                    _issue(
                        "refinement_id_mismatch",
                        f"Refinement {i} does not match its deterministic id.",
                    )
                )

    if obj.refinements:
        if obj.concept != obj.refinements[-1].new_concept:
            issues.append(
                _issue(
                    "concept_history_mismatch",
                    "The object concept must match the latest refinement.",
                )
            )


def validate_event_evidence(evidence: EventEvidence | None) -> ValidationResult:
    """Validate an :class:`EventEvidence`: identity, reference."""
    if evidence is None:
        return ValidationResult.fail(
            _issue("missing_evidence", "EventEvidence must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not evidence.evidence_id or not evidence.evidence_id.startswith("evidence_"):
        issues.append(
            _issue("invalid_evidence_id", "evidence_id must be an 'evidence_' id.")
        )

    if not evidence.reference or not str(evidence.reference).strip():
        issues.append(
            _issue("missing_reference", "EventEvidence.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_event(event: Event | None) -> ValidationResult:
    """Validate an :class:`Event`: participants, action, evidence, maturity.

    The canonical event id depends on the owning world, so the recomputed id
    check is performed by :func:`validate_world`.
    """
    if event is None:
        return ValidationResult.fail(
            _issue("missing_event", "Event must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not event.event_id or not event.event_id.startswith("event_"):
        issues.append(_issue("invalid_event_id", "event_id must be an 'event_' id."))

    if not event.subject_id or not str(event.subject_id).strip():
        issues.append(_issue("invalid_subject_id", "subject_id must be non-empty."))
    elif not is_placeholder(event.subject_id) and not event.subject_id.startswith(
        "object_"
    ):
        issues.append(_issue("invalid_subject_id", "subject_id must be an 'object_' id."))

    if not event.object_id or not str(event.object_id).strip():
        issues.append(_issue("invalid_object_id", "object_id must be non-empty."))
    elif not is_placeholder(event.object_id) and not event.object_id.startswith(
        "object_"
    ):
        issues.append(_issue("invalid_object_id", "object_id must be an 'object_' id."))

    if is_placeholder(event.subject_id) and is_placeholder(event.object_id):
        issues.append(
            _issue(
                "double_placeholder",
                "An event may not have two unresolved participant placeholders.",
            )
        )

    if not isinstance(event.action, EventAction):
        issues.append(_issue("invalid_action", f"Unknown action {event.action!r}."))

    if not event.evidence:
        issues.append(
            _issue("missing_evidence", "An event must have supporting evidence.")
        )

    evidence_refs: set[str] = set()
    for i, evidence in enumerate(event.evidence):
        evidence_result = validate_event_evidence(evidence)
        for issue in evidence_result.issues:
            issues.append(_issue(issue.code, f"Evidence {i}: {issue.message}"))
        if evidence.reference in evidence_refs:
            issues.append(
                _issue(
                    "duplicate_evidence_reference",
                    f"Duplicate evidence reference {evidence.reference!r}.",
                )
            )
        evidence_refs.add(evidence.reference)

    if event.maturity < MATURITY_MIN or event.maturity > MATURITY_MAX:
        issues.append(
            _issue(
                "invalid_maturity",
                f"Event.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {event.maturity}.",
            )
        )

    if not isinstance(event.evolution_state, EvolutionState):
        issues.append(
            _issue(
                "invalid_evolution_state",
                f"Unknown evolution state {event.evolution_state!r}.",
            )
        )

    if event.advancement_count < 0:
        issues.append(
            _issue(
                "negative_advancement_count",
                f"Event.advancement_count must be >= 0, got {event.advancement_count}.",
            )
        )

    if event.stable_runs < 0:
        issues.append(
            _issue(
                "negative_stable_runs",
                f"Event.stable_runs must be >= 0, got {event.stable_runs}.",
            )
        )

    if event.resolution_provenance:
        if event.resolution_provenance not in (
            provenance.value for provenance in PlaceholderProvenance
        ):
            issues.append(
                _issue(
                    "invalid_resolution_provenance",
                    f"Unknown resolution provenance {event.resolution_provenance!r}.",
                )
            )
        if not event.resolution_reference or not str(
            event.resolution_reference
        ).strip():
            issues.append(
                _issue(
                    "missing_resolution_reference",
                    "resolution_reference is required when resolution_provenance is set.",
                )
            )
        if event.resolution_field not in (field.value for field in EventField):
            issues.append(
                _issue(
                    "invalid_resolution_field",
                    f"Unknown resolution field {event.resolution_field!r}.",
                )
            )
        resolved_value = {
            EventField.SUBJECT.value: event.subject_id,
            EventField.OBJECT.value: event.object_id,
            EventField.WHEN.value: event.when,
        }.get(event.resolution_field, "")
        if is_placeholder(resolved_value):
            issues.append(
                _issue(
                    "resolved_with_placeholder",
                    "A resolved event field may not retain a placeholder.",
                )
            )

    if event.checksum:
        expected = _canonical_event_checksum(
            event.subject_id,
            event.action,
            event.object_id,
            event.when,
            tuple(sorted(evidence.reference for evidence in event.evidence)),
        )
        if event.checksum != expected:
            issues.append(
                _issue(
                    "checksum_mismatch",
                    "Event.checksum must match the canonical payload checksum.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_world(world: ChronosWorld | None) -> ValidationResult:
    """Validate a :class:`ChronosWorld`: identity, objects, summary."""
    if world is None:
        return ValidationResult.fail(
            _issue("missing_world", "ChronosWorld must not be null.")
        )
    if not isinstance(world, ChronosWorld):
        return ValidationResult.fail(
            _issue("invalid_world_type", "ChronosWorld has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not world.world_id or not world.world_id.startswith("world_"):
        issues.append(_issue("invalid_world_id", "world_id must be a 'world_' id."))

    if not world.world_name or not str(world.world_name).strip():
        issues.append(_issue("missing_world_name", "ChronosWorld.world_name is required."))

    if world.world_id.startswith("world_"):
        expected = _canonical_world_id(
            world.world_name, schema_version=world.schema_version
        )
        if world.world_id != expected:
            issues.append(
                _issue(
                    "world_id_mismatch",
                    f"world_id {world.world_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(world.state, WorldState):
        issues.append(_issue("invalid_state", f"Unknown state {world.state!r}."))

    # Expansion queue integrity: valid, unique, canonically derived requests.
    request_ids: set[str] = set()
    request_pairs: set[tuple[str, ExpansionReason]] = set()
    summary_inputs_valid = True
    requests = world.expansion_requests
    if not isinstance(requests, tuple):
        issues.append(_issue("invalid_expansion_requests", "ChronosWorld.expansion_requests must be a tuple."))
        summary_inputs_valid = False
        requests = ()
    for i, request in enumerate(requests):
        if request is not None and not isinstance(request, ExpansionRequest):
            summary_inputs_valid = False
            issues.append(_issue("invalid_request_type", "ExpansionRequest has an invalid type."))
            continue
        request_result = validate_expansion_request(request)
        if not request_result.valid:
            summary_inputs_valid = False
        for issue in request_result.issues:
            issues.append(_issue(issue.code, f"ExpansionRequest {i}: {issue.message}"))
        if not isinstance(request, ExpansionRequest):
            continue
        if request.request_id in request_ids:
            issues.append(
                _issue(
                    "duplicate_request_id",
                    f"Duplicate request_id {request.request_id!r}.",
                )
            )
        request_ids.add(request.request_id)
        pair = (request.object_id, request.reason)
        if pair in request_pairs:
            issues.append(
                _issue(
                    "duplicate_expansion_request",
                    f"Duplicate expansion request for object {request.object_id!r}.",
                )
            )
        request_pairs.add(pair)
        if request.request_id.startswith("request_"):
            expected = _canonical_request_id(
                world.world_id,
                request.object_id,
                request.reason,
                schema_version=request.schema_version,
            )
            if request.request_id != expected:
                issues.append(
                    _issue(
                        "request_id_mismatch",
                        f"ExpansionRequest {i} does not match its deterministic id.",
                    )
                )

    # Object integrity: unique ids, unique keys, canonical binding to the world.
    object_ids: set[str] = set()
    object_keys: set[str] = set()
    objects = world.objects
    if not isinstance(objects, tuple):
        issues.append(_issue("invalid_objects", "ChronosWorld.objects must be a tuple."))
        summary_inputs_valid = False
        objects = ()
    for i, obj in enumerate(objects):
        if obj is not None and not isinstance(obj, KnowledgeObject):
            summary_inputs_valid = False
            issues.append(_issue("invalid_obj_type", "KnowledgeObject has an invalid type."))
            continue
        obj_result = validate_knowledge_object(obj)
        if not obj_result.valid:
            summary_inputs_valid = False
        for issue in obj_result.issues:
            issues.append(_issue(issue.code, f"Object {i}: {issue.message}"))
        if not isinstance(obj, KnowledgeObject):
            continue
        if obj.object_id in object_ids:
            issues.append(
                _issue("duplicate_object_id", f"Duplicate object_id {obj.object_id!r}.")
            )
        object_ids.add(obj.object_id)
        if obj.object_key in object_keys:
            issues.append(
                _issue("duplicate_object_key", f"Duplicate object_key {obj.object_key!r}.")
            )
        object_keys.add(obj.object_key)

        if obj.object_id.startswith("object_"):
            bound = _canonical_object_id(
                world.world_id, obj.object_key, schema_version=obj.schema_version
            )
            if obj.object_id != bound:
                issues.append(
                    _issue(
                        "object_world_binding",
                        f"Object {i} is not bound to this world's identity.",
                    )
                )

    # Relationship integrity: existence precedes relationships, unique ids,
    # canonical ids, endpoints bound to the world.
    object_ids_in_world: set[str] = {
        obj.object_id for obj in objects if isinstance(obj, KnowledgeObject)
    }
    relationship_ids: set[str] = set()
    relationships = world.relationships
    if not isinstance(relationships, tuple):
        issues.append(_issue("invalid_relationships", "ChronosWorld.relationships must be a tuple."))
        summary_inputs_valid = False
        relationships = ()
    for i, relationship in enumerate(relationships):
        if relationship is not None and not isinstance(relationship, Relationship):
            summary_inputs_valid = False
            issues.append(_issue("invalid_relationship_type", "Relationship has an invalid type."))
            continue
        relationship_result = validate_relationship(relationship)
        if not relationship_result.valid:
            summary_inputs_valid = False
        for issue in relationship_result.issues:
            issues.append(_issue(issue.code, f"Relationship {i}: {issue.message}"))
        if not isinstance(relationship, Relationship):
            continue
        if relationship.relationship_id in relationship_ids:
            issues.append(
                _issue(
                    "duplicate_relationship_id",
                    f"Duplicate relationship_id {relationship.relationship_id!r}.",
                )
            )
        relationship_ids.add(relationship.relationship_id)
        if not is_placeholder(relationship.source_id):
            if relationship.source_id not in object_ids_in_world:
                issues.append(
                    _issue(
                        "unknown_source",
                        f"Relationship {i} references unknown source object "
                        f"{relationship.source_id!r}.",
                    )
                )
        if not is_placeholder(relationship.target_id):
            if relationship.target_id not in object_ids_in_world:
                issues.append(
                    _issue(
                        "unknown_target",
                        f"Relationship {i} references unknown target object "
                        f"{relationship.target_id!r}.",
                    )
                )
        if relationship.relationship_id.startswith("relationship_"):
            # Identity derivation: a placeholder-born relationship keeps its
            # original id after resolution; everything else must match the
            # canonical derivation of its current endpoints.
            expected_current = _canonical_relationship_id(
                world.world_id,
                relationship.source_id,
                relationship.target_id,
                relationship.relationship_type,
                schema_version=relationship.schema_version,
            )
            if relationship.resolution_provenance:
                expected_placeholder_source = _canonical_relationship_id(
                    world.world_id,
                    PLACEHOLDER,
                    relationship.target_id,
                    relationship.relationship_type,
                    schema_version=relationship.schema_version,
                )
                expected_placeholder_target = _canonical_relationship_id(
                    world.world_id,
                    relationship.source_id,
                    PLACEHOLDER,
                    relationship.relationship_type,
                    schema_version=relationship.schema_version,
                )
                valid_ids = {
                    expected_current,
                    expected_placeholder_source,
                    expected_placeholder_target,
                }
            else:
                valid_ids = {expected_current}
            if relationship.relationship_id not in valid_ids:
                issues.append(
                    _issue(
                        "relationship_id_mismatch",
                        f"Relationship {i} does not match its deterministic id.",
                    )
                )

    # Event integrity: existence precedes events, unique ids, canonical ids
    # (including placeholder-born variants), participants bound to the world.
    event_ids: set[str] = set()
    events = world.events
    if not isinstance(events, tuple):
        issues.append(_issue("invalid_events", "ChronosWorld.events must be a tuple."))
        summary_inputs_valid = False
        events = ()
    for i, event in enumerate(events):
        if event is not None and not isinstance(event, Event):
            summary_inputs_valid = False
            issues.append(_issue("invalid_event_type", "Event has an invalid type."))
            continue
        event_result = validate_event(event)
        if not event_result.valid:
            summary_inputs_valid = False
        for issue in event_result.issues:
            issues.append(_issue(issue.code, f"Event {i}: {issue.message}"))
        if not isinstance(event, Event):
            continue
        if event.event_id in event_ids:
            issues.append(
                _issue(
                    "duplicate_event_id",
                    f"Duplicate event_id {event.event_id!r}.",
                )
            )
        event_ids.add(event.event_id)
        if not is_placeholder(event.subject_id):
            if event.subject_id not in object_ids_in_world:
                issues.append(
                    _issue(
                        "unknown_subject",
                        f"Event {i} references unknown subject object "
                        f"{event.subject_id!r}.",
                    )
                )
        if not is_placeholder(event.object_id):
            if event.object_id not in object_ids_in_world:
                issues.append(
                    _issue(
                        "unknown_object",
                        f"Event {i} references unknown object "
                        f"{event.object_id!r}.",
                    )
                )
        if event.event_id.startswith("event_"):
            expected_current = _canonical_event_id(
                world.world_id,
                event.subject_id,
                event.action,
                event.object_id,
                event.when,
                schema_version=event.schema_version,
            )
            if event.resolution_provenance:
                valid_ids = {
                    expected_current,
                    _canonical_event_id(
                        world.world_id,
                        PLACEHOLDER,
                        event.action,
                        event.object_id,
                        event.when,
                        schema_version=event.schema_version,
                    ),
                    _canonical_event_id(
                        world.world_id,
                        event.subject_id,
                        event.action,
                        PLACEHOLDER,
                        event.when,
                        schema_version=event.schema_version,
                    ),
                    _canonical_event_id(
                        world.world_id,
                        event.subject_id,
                        event.action,
                        event.object_id,
                        PLACEHOLDER,
                        schema_version=event.schema_version,
                    ),
                }
            else:
                valid_ids = {expected_current}
            if event.event_id not in valid_ids:
                issues.append(
                    _issue(
                        "event_id_mismatch",
                        f"Event {i} does not match its deterministic id.",
                    )
                )

    # Summary consistency. Invalid child collections have already produced
    # issues; do not derive a summary from the malformed aggregate.
    if (
        summary_inputs_valid
        and isinstance(world.expansion_requests, tuple)
        and isinstance(world.objects, tuple)
        and isinstance(world.relationships, tuple)
        and isinstance(world.events, tuple)
    ):
        computed_summary = compute_summary(world)
    else:
        computed_summary = None
    if (
        isinstance(world.summary, ChronosSummary)
        and computed_summary is not None
        and not _summary_fields_match(world.summary, computed_summary)
    ):
        issues.append(
            _issue("summary_consistency", "ChronosWorld.summary must match the derived summary.")
        )
    summary_result = validate_chronos_summary(world.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
