"""Chronos-domain models.

Chronos is ERIE's persistent knowledge memory. It answers one question:

  "What does the organization know, and how well is it known?"

Chronos is an engine subsystem — it is not storage, not a database, and not
retrieval. It represents the persistent knowledge world the engine remembers:
immutable knowledge objects held in a world, each with deterministic identity,
a guarded lifecycle, and an explicit synchronization state.

CHRONOS-001 establishes the core only:

- the world (the persistent knowledge memory container)
- the knowledge object (minimal; ontology arrives in CHRONOS-002)
- the guarded lifecycle state machines
- the synchronization model (checksums, versions, sync states, change records)

No knowledge acquisition exists yet. Objects enter the world through explicit
lifecycle operations; nothing ingests, extracts, or discovers on its own.

Chronos references nothing outside itself and owns no copies of other engine
domains. All models are frozen dataclasses with ``__post_init__`` bounds
checking. Identity never depends on UUIDs, timestamps, runtime state, or
storage ids. States and sync states are semantic — they never trigger behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class WorldState(StrEnum):
    """Semantic lifecycle state of a chronos world.

    State never triggers behavior. Terminal states are never regressed.
    """

    CREATED = "created"
    ACTIVE = "active"
    PAUSED = "paused"
    SEALED = "sealed"
    ARCHIVED = "archived"


class ObjectState(StrEnum):
    """Semantic lifecycle state of a knowledge object.

    RETIRED is terminal — retirement never deletes the object or its history.
    """

    ACTIVE = "active"
    SUSPENDED = "suspended"
    RETIRED = "retired"


class ObjectSyncState(StrEnum):
    """Semantic synchronization state of a knowledge object.

    Sync state is an engine meaning — it never performs I/O. It records how a
    persisted view relates to the world's local knowledge.
    """

    UNSYNCHRONIZED = "unsynchronized"
    CLEAN = "clean"
    DIRTY = "dirty"
    CONFLICTED = "conflicted"


class EvolutionState(StrEnum):
    """Semantic evolution state of a knowledge object.

    Evolution describes learning behavior, not time: whether understanding is
    currently deepening, resting, or sufficiently understood for the current
    investigation. It is independent of lifecycle state — a stable object
    remains fully capable of future evolution.
    """

    DORMANT = "dormant"
    EVOLVING = "evolving"
    STABLE = "stable"


class MaterializationState(StrEnum):
    """Semantic materialization state of a knowledge object.

    Existence and materialization are different concepts. Every discovered
    identity exists; only objects worth expanding carry richer representation.
    Materialization is deterministic, reversible, and never affects existence,
    identity, ontology, or maturity.
    """

    EXISTENCE_ONLY = "existence_only"
    MATERIALIZED = "materialized"


class ExpansionReason(StrEnum):
    """Deterministic reasons that justify demand-driven expansion.

    Expansion happens because someone or something needed it — never on a
    schedule, never probabilistically.
    """

    INVESTIGATION = "investigation"
    SYNCHRONIZATION = "synchronization"
    NEIGHBOR_EVOLUTION = "neighbor_evolution"


class RelationshipType(StrEnum):
    """The deterministic relationship vocabulary.

    Architectural and extensible: the vocabulary defines how objects may be
    connected; discovery semantics arrive in later milestones. Relationships
    are discovered only between canonical knowledge objects — existence
    always precedes relationships.
    """

    OWNS = "owns"
    BELONGS_TO = "belongs_to"
    CONTAINS = "contains"
    REFERENCES = "references"
    LOCATED_AT = "located_at"
    MANAGED_BY = "managed_by"
    REPORTS_TO = "reports_to"
    WORKS_FOR = "works_for"


class ProcessorKind(StrEnum):
    """The deterministic cognitive processor vocabulary.

    Every processor owns exactly one cognitive concern and evolves the shared
    world — processors never own knowledge. The vocabulary is architectural
    and extensible: future processors (contradiction, provenance, confidence,
    claim consolidation, knowledge health, recommendation) register
    independently without changes to existing processors.
    """

    DISCOVERY = "discovery"
    FRONTIER = "frontier"
    SUMMARY = "summary"
    RELATIONSHIP = "relationship"
    EVENT = "event"
    TIMELINE = "timeline"
    EVOLUTION = "evolution"
    SEMANTIC_NEIGHBORHOOD = "semantic_neighborhood"


class ProcessorSchedule(StrEnum):
    """Deterministic scheduling modes for cognitive processors.

    Scheduling is declarative and deterministic; execution order never
    changes the resulting world state.
    """

    IMMEDIATE = "immediate"
    ON_DEMAND = "on_demand"
    AFTER_SYNCHRONIZATION = "after_synchronization"
    PERIODIC = "periodic"
    CONTINUOUS = "continuous"


# Universal knowledge maturity scale (CHRONOS-004). Knowledge objects occupy
# 1-9; 0 is reserved for knowledge that has not been established.
MATURITY_MIN = 1
MATURITY_MAX = 9

# The single canonical unresolved placeholder. A value is expected here but
# has not yet been resolved. Known unknowns are first-class knowledge: the
# placeholder is never invented away, never inferred over, and never hidden.
PLACEHOLDER = "________"


def is_placeholder(value: str | None) -> bool:
    """True if ``value`` is the canonical unresolved placeholder."""
    return value == PLACEHOLDER


class PlaceholderProvenance(StrEnum):
    """Provenance of a placeholder resolution.

    Resolution is fully traceable: only evidence may resolve a placeholder
    automatically; user-supplied values remain separate from evidence-derived
    values.
    """

    EVIDENCE = "evidence"
    INVESTIGATOR = "investigator"
    EXTERNAL_SYNCHRONIZATION = "external_synchronization"


class PrimitiveCategory(StrEnum):
    """The intentionally primitive noun categories.

    The highest level of understanding: every discovered noun belongs to
    exactly one primitive category. More specific ontology classifications
    occur later as knowledge matures — refinement never changes the noun's
    identity.
    """

    PERSON = "person"
    PLACE = "place"
    THING = "thing"


class EventAction(StrEnum):
    """The deterministic event action vocabulary.

    Architectural and extensible: actions describe change (what happened),
    not state. Events are the evidence from which relationships are later
    projected. Discovery semantics arrive with the acquisition milestones.
    """

    CREATED = "created"
    JOINED = "joined"
    LEFT = "left"
    HIRED = "hired"
    PROMOTED = "promoted"
    TERMINATED = "terminated"
    STARTED = "started"
    STOPPED = "stopped"
    ACQUIRED = "acquired"
    RELEASED = "released"
    PUBLISHED = "published"
    UPDATED = "updated"


class EventField(StrEnum):
    """A field of an event that may hold a placeholder."""

    SUBJECT = "subject"
    OBJECT = "object"
    WHEN = "when"


@dataclass(frozen=True)
class EventEvidence:
    """A single piece of supporting evidence for an event.

    Events are evidence: Chronos never records an unsupported event. The
    deterministic ``evidence_id`` is derived from the normalized reference.
    """

    evidence_id: str
    reference: str
    description: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.evidence_id or not str(self.evidence_id).strip():
            raise ValueError("EventEvidence.evidence_id is required.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("EventEvidence.reference is required.")


@dataclass(frozen=True)
class Event:
    """A first-class, deterministic event in a chronos world.

    Events are change: ``subject`` performed ``action`` on ``object`` at
    ``when``. Any of subject, object, or when may be the canonical placeholder
    — events may be partially known. Participants must exist (existence
    precedes events) unless a placeholder stands in for them. Events carry
    their own evidence, 1-9 maturity, and evolution state, evolving
    independently of the nouns they connect.

    Resolution is in-place and traceable: a resolved event keeps its original
    identity and records its provenance (field, kind, reference).
    """

    event_id: str
    subject_id: str
    action: EventAction
    object_id: str
    when: str = ""
    evidence: tuple[EventEvidence, ...] = ()
    maturity: int = 1
    evolution_state: EvolutionState = EvolutionState.DORMANT
    advancement_count: int = 0
    stable_runs: int = 0
    resolution_provenance: str = ""
    resolution_reference: str = ""
    resolution_field: str = ""
    checksum: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.event_id or not str(self.event_id).strip():
            raise ValueError("Event.event_id is required.")
        if not self.subject_id or not str(self.subject_id).strip():
            raise ValueError("Event.subject_id is required.")
        if not self.object_id or not str(self.object_id).strip():
            raise ValueError("Event.object_id is required.")
        if is_placeholder(self.subject_id) and is_placeholder(self.object_id):
            raise ValueError(
                "An event may not have two unresolved participant placeholders."
            )
        if not isinstance(self.action, EventAction):
            raise ValueError(f"Event.action is invalid: {self.action!r}.")
        if not self.evidence:
            raise ValueError("Event.evidence must not be empty.")
        if self.maturity < MATURITY_MIN or self.maturity > MATURITY_MAX:
            raise ValueError(
                f"Event.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {self.maturity}."
            )
        if not isinstance(self.evolution_state, EvolutionState):
            raise ValueError(
                f"Event.evolution_state is invalid: {self.evolution_state!r}."
            )
        if self.advancement_count < 0:
            raise ValueError(
                f"Event.advancement_count must be >= 0, got {self.advancement_count}."
            )
        if self.stable_runs < 0:
            raise ValueError(
                f"Event.stable_runs must be >= 0, got {self.stable_runs}."
            )
        if self.resolution_provenance and self.resolution_provenance not in (
            provenance.value for provenance in PlaceholderProvenance
        ):
            raise ValueError(
                f"Event.resolution_provenance is invalid: "
                f"{self.resolution_provenance!r}."
            )
        if self.resolution_provenance and not str(self.resolution_reference).strip():
            raise ValueError(
                "Event.resolution_reference is required when "
                "resolution_provenance is set."
            )
        if self.resolution_provenance and self.resolution_field not in (
            field.value for field in EventField
        ):
            raise ValueError(
                f"Event.resolution_field is invalid: {self.resolution_field!r}."
            )
        if self.resolution_provenance:
            resolved_value = {
                EventField.SUBJECT.value: self.subject_id,
                EventField.OBJECT.value: self.object_id,
                EventField.WHEN.value: self.when,
            }.get(self.resolution_field, "")
            if is_placeholder(resolved_value):
                raise ValueError(
                    "A resolved event field may not retain a placeholder."
                )


@dataclass(frozen=True)
class ConceptRefinement:
    """A single deterministic concept refinement of a knowledge object.

    Refinement increases understanding and never recreates the noun: the
    object's identity stays stable while its ontology classification matures
    (Thing -> Organization -> Company). The history is append-only and fully
    traceable.
    """

    refinement_id: str
    object_id: str
    previous_concept: str
    new_concept: str
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.refinement_id or not str(self.refinement_id).strip():
            raise ValueError("ConceptRefinement.refinement_id is required.")
        if not self.object_id or not str(self.object_id).strip():
            raise ValueError("ConceptRefinement.object_id is required.")
        if not self.new_concept or not str(self.new_concept).strip():
            raise ValueError("ConceptRefinement.new_concept is required.")


class ChangeKind(StrEnum):
    """Kind of change a knowledge object change record describes."""

    ADMITTED = "admitted"
    UPDATED = "updated"
    SYNCED = "synced"
    CONFLICT_RESOLVED = "conflict_resolved"
    RETIRED = "retired"


@dataclass(frozen=True)
class ChangeRecord:
    """A single immutable entry in a knowledge object's change history.

    Change history is content history only: admission, content updates,
    synchronization events, conflict resolutions, and retirement. Suspension
    and reactivation are state-only and are not recorded as changes.
    """

    change_id: str
    object_id: str
    version: int
    kind: ChangeKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.change_id or not str(self.change_id).strip():
            raise ValueError("ChangeRecord.change_id is required.")
        if not self.object_id or not str(self.object_id).strip():
            raise ValueError("ChangeRecord.object_id is required.")
        if self.version < 1:
            raise ValueError(f"ChangeRecord.version must be >= 1, got {self.version}.")
        if not isinstance(self.kind, ChangeKind):
            raise ValueError(f"ChangeRecord.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class KnowledgeObject:
    """A single immutable knowledge object in a chronos world.

    The object carries its deterministic identity (derived from its world id
    and object key), an optional ontology classification (``concept`` — the
    canonical concept id, or empty while unclassified), its canonical content
    with checksum, its guarded lifecycle and synchronization state, and its
    change history. Objects are never deleted — retirement preserves them.

    Classification is deterministic and ontology-only: ``concept`` identifies
    the category of reality the object represents, never a customer instance.

    Noun semantics: discovered nouns carry a ``display_name`` (original
    casing), an informational ``occurrence_count`` (observed appearances —
    never confidence or importance), and a ``maturity`` (every discovered
    noun begins at maturity 1: it exists, nothing more).

    Evolution semantics: ``evolution_state`` describes learning behavior
    (dormant/evolving/stable) independent of lifecycle state; ``evolution_generation``
    counts evolution cycles, ``advancement_count`` counts maturity advancements,
    and ``stable_runs`` counts how often the object was stabilized. Knowledge
    is never permanently complete — a stable object may always resume evolution.

    Materialization semantics: ``materialization_state`` distinguishes
    existence from representation — every discovered identity exists
    (existence_only) and only objects worth expanding are materialized.
    ``materialization_reason`` records operational provenance (why
    materialization occurred, never importance), and ``evidence_count`` counts
    synchronized evidence observations. Materialization never affects
    existence, identity, ontology, or maturity.
    """

    object_id: str
    object_key: str
    concept: str = ""
    display_name: str = ""
    occurrence_count: int = 0
    maturity: int = 1
    evolution_state: EvolutionState = EvolutionState.DORMANT
    evolution_generation: int = 0
    advancement_count: int = 0
    stable_runs: int = 0
    refinements: tuple[ConceptRefinement, ...] = ()
    materialization_state: MaterializationState = MaterializationState.EXISTENCE_ONLY
    materialization_reason: str = ""
    evidence_count: int = 0
    content: str = ""
    checksum: str = ""
    version: int = 1
    state: ObjectState = ObjectState.ACTIVE
    sync_state: ObjectSyncState = ObjectSyncState.UNSYNCHRONIZED
    changes: tuple[ChangeRecord, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.object_id or not str(self.object_id).strip():
            raise ValueError("KnowledgeObject.object_id is required.")
        if not self.object_key or not str(self.object_key).strip():
            raise ValueError("KnowledgeObject.object_key is required.")
        if self.version < 1:
            raise ValueError(
                f"KnowledgeObject.version must be >= 1, got {self.version}."
            )
        if self.occurrence_count < 0:
            raise ValueError(
                f"KnowledgeObject.occurrence_count must be >= 0, got {self.occurrence_count}."
            )
        if self.maturity < MATURITY_MIN or self.maturity > MATURITY_MAX:
            raise ValueError(
                f"KnowledgeObject.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {self.maturity}."
            )
        if not isinstance(self.evolution_state, EvolutionState):
            raise ValueError(
                f"KnowledgeObject.evolution_state is invalid: {self.evolution_state!r}."
            )
        if self.evolution_generation < 0:
            raise ValueError(
                f"KnowledgeObject.evolution_generation must be >= 0, "
                f"got {self.evolution_generation}."
            )
        if self.advancement_count < 0:
            raise ValueError(
                f"KnowledgeObject.advancement_count must be >= 0, "
                f"got {self.advancement_count}."
            )
        if self.stable_runs < 0:
            raise ValueError(
                f"KnowledgeObject.stable_runs must be >= 0, got {self.stable_runs}."
            )
        if not isinstance(self.materialization_state, MaterializationState):
            raise ValueError(
                f"KnowledgeObject.materialization_state is invalid: "
                f"{self.materialization_state!r}."
            )
        if self.evidence_count < 0:
            raise ValueError(
                f"KnowledgeObject.evidence_count must be >= 0, got {self.evidence_count}."
            )
        if not isinstance(self.state, ObjectState):
            raise ValueError(f"KnowledgeObject.state is invalid: {self.state!r}.")
        if not isinstance(self.sync_state, ObjectSyncState):
            raise ValueError(
                f"KnowledgeObject.sync_state is invalid: {self.sync_state!r}."
            )

    def __str__(self) -> str:
        return self.object_key


@dataclass(frozen=True)
class ChronosWorldIdentity:
    """The deterministic identity bundle for a chronos world."""

    world_id: str
    world_name: str
    schema_version: int = 1


@dataclass(frozen=True)
class ChronosObjectIdentity:
    """The deterministic identity bundle for a knowledge object."""

    world_id: str
    object_id: str
    object_key: str
    schema_version: int = 1


@dataclass(frozen=True)
class RelationshipEvidence:
    """A single piece of supporting evidence for a relationship.

    Chronos never creates an unsupported relationship. Evidence references
    the material that supports the connection; the deterministic
    ``evidence_id`` is derived from the normalized reference.
    """

    evidence_id: str
    reference: str
    description: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.evidence_id or not str(self.evidence_id).strip():
            raise ValueError("RelationshipEvidence.evidence_id is required.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("RelationshipEvidence.reference is required.")


@dataclass(frozen=True)
class Relationship:
    """A first-class, deterministic relationship between two knowledge objects.

    Existence precedes relationships: a relationship may only connect objects
    that exist in the same world. Each relationship carries its source and
    target objects, its vocabulary type, its supporting evidence, its own
    1-9 maturity (evolving independently from the connected objects), and a
    canonical checksum. Repeated discovery never duplicates it — new evidence
    enriches the existing relationship.
    """

    relationship_id: str
    source_id: str
    target_id: str
    relationship_type: RelationshipType
    evidence: tuple[RelationshipEvidence, ...] = ()
    maturity: int = 1
    evolution_state: EvolutionState = EvolutionState.DORMANT
    advancement_count: int = 0
    stable_runs: int = 0
    resolution_provenance: str = ""
    resolution_reference: str = ""
    checksum: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.relationship_id or not str(self.relationship_id).strip():
            raise ValueError("Relationship.relationship_id is required.")
        if not self.source_id or not str(self.source_id).strip():
            raise ValueError("Relationship.source_id is required.")
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("Relationship.target_id is required.")
        if is_placeholder(self.source_id) and is_placeholder(self.target_id):
            raise ValueError(
                "A relationship may not have two unresolved placeholders."
            )
        if not isinstance(self.relationship_type, RelationshipType):
            raise ValueError(
                f"Relationship.relationship_type is invalid: {self.relationship_type!r}."
            )
        if not self.evidence:
            raise ValueError("Relationship.evidence must not be empty.")
        if self.maturity < MATURITY_MIN or self.maturity > MATURITY_MAX:
            raise ValueError(
                f"Relationship.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {self.maturity}."
            )
        if not isinstance(self.evolution_state, EvolutionState):
            raise ValueError(
                f"Relationship.evolution_state is invalid: {self.evolution_state!r}."
            )
        if self.advancement_count < 0:
            raise ValueError(
                f"Relationship.advancement_count must be >= 0, got {self.advancement_count}."
            )
        if self.stable_runs < 0:
            raise ValueError(
                f"Relationship.stable_runs must be >= 0, got {self.stable_runs}."
            )
        if self.resolution_provenance and self.resolution_provenance not in (
            provenance.value for provenance in PlaceholderProvenance
        ):
            raise ValueError(
                f"Relationship.resolution_provenance is invalid: "
                f"{self.resolution_provenance!r}."
            )
        if self.resolution_provenance and not str(self.resolution_reference).strip():
            raise ValueError(
                "Relationship.resolution_reference is required when "
                "resolution_provenance is set."
            )
        if self.resolution_provenance and (
            is_placeholder(self.source_id) or is_placeholder(self.target_id)
        ):
            raise ValueError(
                "A resolved relationship may not retain a placeholder endpoint."
            )


@dataclass(frozen=True)
class FrontierProposal:
    """A single evidence-backed resolution proposal for the frontier.

    The Frontier Processor resolves placeholders only through proposals like
    this — evidence references supplied by synchronization or investigation.
    It never performs inference. A proposal names the target relationship,
    the resolved object, and the evidence reference that supports the
    resolution.
    """

    proposal_id: str
    relationship_id: str
    resolved_object_id: str
    evidence_reference: str
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.proposal_id or not str(self.proposal_id).strip():
            raise ValueError("FrontierProposal.proposal_id is required.")
        if not self.relationship_id or not str(self.relationship_id).strip():
            raise ValueError("FrontierProposal.relationship_id is required.")
        if not self.resolved_object_id or not str(self.resolved_object_id).strip():
            raise ValueError("FrontierProposal.resolved_object_id is required.")
        if not self.evidence_reference or not str(self.evidence_reference).strip():
            raise ValueError("FrontierProposal.evidence_reference is required.")


@dataclass(frozen=True)
class ExpansionRequest:
    """A single deterministic expansion request in a world's queue.

    A request schedules the next maturity step of a knowledge object. It
    performs no learning itself. Identical requests (same object, same reason)
    collapse into one. The queue is FIFO — no priority heuristics exist.
    """

    request_id: str
    object_id: str
    reason: ExpansionReason
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.request_id or not str(self.request_id).strip():
            raise ValueError("ExpansionRequest.request_id is required.")
        if not self.object_id or not str(self.object_id).strip():
            raise ValueError("ExpansionRequest.object_id is required.")
        if not isinstance(self.reason, ExpansionReason):
            raise ValueError(f"ExpansionRequest.reason is invalid: {self.reason!r}.")


@dataclass(frozen=True)
class ChronosSummary:
    """Immutable, derived summary of a chronos world.

    Contains only derived information: object counts by state and sync state,
    and total versions. The summary is derived — never stored independently.
    """

    world_id: str = ""
    world_name: str = ""
    state: WorldState = WorldState.CREATED
    total_objects: int = 0
    active_objects: int = 0
    suspended_objects: int = 0
    retired_objects: int = 0
    unsynchronized_objects: int = 0
    clean_objects: int = 0
    dirty_objects: int = 0
    conflicted_objects: int = 0
    total_versions: int = 0
    pending_expansions: int = 0
    total_relationships: int = 0
    unresolved_relationships: int = 0
    total_events: int = 0
    unresolved_events: int = 0
    state_distribution: tuple[tuple[ObjectState, int], ...] = ()
    sync_distribution: tuple[tuple[ObjectSyncState, int], ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.state, WorldState):
            raise ValueError(f"ChronosSummary.state is invalid: {self.state!r}.")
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
            "pending_expansions",
            "total_relationships",
            "unresolved_relationships",
            "total_events",
            "unresolved_events",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"ChronosSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class ChronosWorld:
    """The persistent knowledge memory: an immutable collection of objects.

    A world holds knowledge objects, each with deterministic identity, a
    guarded lifecycle, and an explicit synchronization state. The world
    remembers; it never ingests, extracts, or discovers. Storage is decided by
    applications through the repository boundary.
    """

    world_id: str
    world_name: str
    state: WorldState = WorldState.CREATED
    objects: tuple[KnowledgeObject, ...] = ()
    relationships: tuple[Relationship, ...] = ()
    events: tuple[Event, ...] = ()
    expansion_requests: tuple[ExpansionRequest, ...] = ()
    summary: ChronosSummary = field(default_factory=ChronosSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.world_id


@dataclass(frozen=True)
class NounRecord:
    """A single noun entry in the noun registry.

    The noun registry is the first searchable knowledge surface. Each entry
    mirrors its canonical knowledge object: identity, canonical name, display
    name, ontology concept, occurrence count, maturity, evolution state,
    checksum, and synchronization state. Entries are derived — never stored
    independently.
    """

    noun_id: str
    canonical_name: str
    display_name: str = ""
    concept_id: str = ""
    primitive_category: PrimitiveCategory = PrimitiveCategory.THING
    occurrence_count: int = 0
    evidence_count: int = 0
    maturity: int = 1
    evolution_state: EvolutionState = EvolutionState.DORMANT
    advancement_count: int = 0
    materialization_state: MaterializationState = MaterializationState.EXISTENCE_ONLY
    materialization_reason: str = ""
    checksum: str = ""
    sync_state: ObjectSyncState = ObjectSyncState.UNSYNCHRONIZED

    def __post_init__(self) -> None:
        if not self.noun_id or not str(self.noun_id).strip():
            raise ValueError("NounRecord.noun_id is required.")
        if not self.canonical_name or not str(self.canonical_name).strip():
            raise ValueError("NounRecord.canonical_name is required.")
        if self.occurrence_count < 0:
            raise ValueError(
                f"NounRecord.occurrence_count must be >= 0, got {self.occurrence_count}."
            )
        if self.maturity < MATURITY_MIN or self.maturity > MATURITY_MAX:
            raise ValueError(
                f"NounRecord.maturity must be in "
                f"[{MATURITY_MIN}, {MATURITY_MAX}], got {self.maturity}."
            )
        if not isinstance(self.evolution_state, EvolutionState):
            raise ValueError(
                f"NounRecord.evolution_state is invalid: {self.evolution_state!r}."
            )
        if self.advancement_count < 0:
            raise ValueError(
                f"NounRecord.advancement_count must be >= 0, got {self.advancement_count}."
            )
        if self.evidence_count < 0:
            raise ValueError(
                f"NounRecord.evidence_count must be >= 0, got {self.evidence_count}."
            )
        if not isinstance(self.materialization_state, MaterializationState):
            raise ValueError(
                f"NounRecord.materialization_state is invalid: "
                f"{self.materialization_state!r}."
            )
        if not isinstance(self.primitive_category, PrimitiveCategory):
            raise ValueError(
                f"NounRecord.primitive_category is invalid: "
                f"{self.primitive_category!r}."
            )
        if not isinstance(self.sync_state, ObjectSyncState):
            raise ValueError(
                f"NounRecord.sync_state is invalid: {self.sync_state!r}."
            )


@dataclass(frozen=True)
class NounRegistrySummary:
    """Immutable, derived summary of a noun registry.

    Contains only derived information: noun counts, classification coverage,
    total occurrences, and distributions by concept, maturity, and evolution
    state.
    """

    registry_id: str = ""
    total_nouns: int = 0
    classified_nouns: int = 0
    unclassified_nouns: int = 0
    total_occurrences: int = 0
    total_evidence: int = 0
    dormant_nouns: int = 0
    evolving_nouns: int = 0
    stable_nouns: int = 0
    total_advancements: int = 0
    existence_only_nouns: int = 0
    materialized_nouns: int = 0
    person_nouns: int = 0
    place_nouns: int = 0
    thing_nouns: int = 0
    concept_distribution: tuple[tuple[str, int], ...] = ()
    maturity_distribution: tuple[tuple[int, int], ...] = ()
    evolution_distribution: tuple[tuple[EvolutionState, int], ...] = ()
    materialization_distribution: tuple[tuple[MaterializationState, int], ...] = ()
    primitive_distribution: tuple[tuple[PrimitiveCategory, int], ...] = ()

    def __post_init__(self) -> None:
        for name in (
            "total_nouns",
            "classified_nouns",
            "unclassified_nouns",
            "total_occurrences",
            "total_evidence",
            "dormant_nouns",
            "evolving_nouns",
            "stable_nouns",
            "total_advancements",
            "existence_only_nouns",
            "materialized_nouns",
            "person_nouns",
            "place_nouns",
            "thing_nouns",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"NounRegistrySummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class NounRegistry:
    """The deterministic noun registry of a chronos world.

    The registry is the derived lookup surface over the world's knowledge
    objects: every discovered noun is a canonical KnowledgeObject, and the
    registry records its existence, count, classification, and maturity.
    Entries are ordered deterministically by canonical name.
    """

    registry_id: str
    world_id: str
    entries: tuple[NounRecord, ...] = ()
    summary: NounRegistrySummary = field(default_factory=NounRegistrySummary)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.registry_id or not str(self.registry_id).strip():
            raise ValueError("NounRegistry.registry_id is required.")
        if not self.world_id or not str(self.world_id).strip():
            raise ValueError("NounRegistry.world_id is required.")


__all__ = [
    "ChangeKind",
    "ChangeRecord",
    "ChronosObjectIdentity",
    "ChronosSummary",
    "ChronosWorld",
    "ChronosWorldIdentity",
    "ConceptRefinement",
    "Event",
    "EventAction",
    "EventEvidence",
    "EventField",
    "EvolutionState",
    "ExpansionReason",
    "ExpansionRequest",
    "FrontierProposal",
    "KnowledgeObject",
    "MATURITY_MAX",
    "MATURITY_MIN",
    "MaterializationState",
    "NounRecord",
    "NounRegistry",
    "NounRegistrySummary",
    "ObjectState",
    "ObjectSyncState",
    "PLACEHOLDER",
    "PlaceholderProvenance",
    "PrimitiveCategory",
    "ProcessorKind",
    "ProcessorSchedule",
    "Relationship",
    "RelationshipEvidence",
    "RelationshipType",
    "WorldState",
    "is_placeholder",
]
