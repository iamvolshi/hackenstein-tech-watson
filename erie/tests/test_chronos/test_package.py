"""Tests for the chronos package — exports, integration, repository boundary."""

from __future__ import annotations

import pytest

import erie.chronos as chronos_pkg
from erie.chronos import (
    ChronosRepository,
    activate_world,
    admit_object,
    create_world,
    get_object,
    get_world,
    mark_synced,
    update_object,
    upsert_world,
)
from erie.chronos.exceptions import ChronosIdentityError
from erie.chronos.models import ChangeKind, ObjectSyncState, WorldState


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(chronos_pkg, "WORLD_PREFIX")
        assert hasattr(chronos_pkg, "OBJECT_PREFIX")
        assert hasattr(chronos_pkg, "CHANGE_PREFIX")
        assert hasattr(chronos_pkg, "ChronosWorldIdentity")
        assert hasattr(chronos_pkg, "ChronosObjectIdentity")
        assert hasattr(chronos_pkg, "canonical_world_id")
        assert hasattr(chronos_pkg, "canonical_object_id")
        assert hasattr(chronos_pkg, "canonical_change_id")
        assert hasattr(chronos_pkg, "canonical_checksum")
        assert hasattr(chronos_pkg, "world_identity")
        assert hasattr(chronos_pkg, "object_identity")
        assert hasattr(chronos_pkg, "is_world_id")
        assert hasattr(chronos_pkg, "is_object_id")
        assert hasattr(chronos_pkg, "is_change_id")

    def test_model_exports(self) -> None:
        assert hasattr(chronos_pkg, "ChronosWorld")
        assert hasattr(chronos_pkg, "WorldState")
        assert hasattr(chronos_pkg, "KnowledgeObject")
        assert hasattr(chronos_pkg, "ObjectState")
        assert hasattr(chronos_pkg, "ObjectSyncState")
        assert hasattr(chronos_pkg, "ChangeRecord")
        assert hasattr(chronos_pkg, "ChangeKind")
        assert hasattr(chronos_pkg, "ChronosSummary")

    def test_ontology_exports(self) -> None:
        assert hasattr(chronos_pkg, "ONTOLOGY_NAME")
        assert hasattr(chronos_pkg, "CANONICAL_ONTOLOGY")
        assert hasattr(chronos_pkg, "Ontology")
        assert hasattr(chronos_pkg, "OntologyConcept")
        assert hasattr(chronos_pkg, "OntologySummary")
        assert hasattr(chronos_pkg, "canonical_ontology")
        assert hasattr(chronos_pkg, "get_concept")
        assert hasattr(chronos_pkg, "concepts")
        assert hasattr(chronos_pkg, "root_concepts")
        assert hasattr(chronos_pkg, "children")
        assert hasattr(chronos_pkg, "parent")
        assert hasattr(chronos_pkg, "ancestors")
        assert hasattr(chronos_pkg, "descendants")
        assert hasattr(chronos_pkg, "is_ancestor")
        assert hasattr(chronos_pkg, "organization_hierarchy")
        assert hasattr(chronos_pkg, "is_canonical_concept_id")
        assert hasattr(chronos_pkg, "canonical_concept_id")
        assert hasattr(chronos_pkg, "canonical_ontology_id")
        assert hasattr(chronos_pkg, "validate_ontology")

    def test_noun_discovery_exports(self) -> None:
        assert hasattr(chronos_pkg, "CONCEPT_KEYWORD_RULES")
        assert hasattr(chronos_pkg, "NounCandidate")
        assert hasattr(chronos_pkg, "classify_concept")
        assert hasattr(chronos_pkg, "discover_nouns")
        assert hasattr(chronos_pkg, "sync_nouns")
        assert hasattr(chronos_pkg, "record_occurrences")
        assert hasattr(chronos_pkg, "canonical_registry_id")
        assert hasattr(chronos_pkg, "is_registry_id")
        assert hasattr(chronos_pkg, "NounRecord")
        assert hasattr(chronos_pkg, "NounRegistry")
        assert hasattr(chronos_pkg, "NounRegistrySummary")
        assert hasattr(chronos_pkg, "derive_noun_registry")
        assert hasattr(chronos_pkg, "lookup_noun")
        assert hasattr(chronos_pkg, "nouns")
        assert hasattr(chronos_pkg, "validate_noun_record")
        assert hasattr(chronos_pkg, "validate_noun_registry")
        assert hasattr(chronos_pkg, "compute_noun_registry_summary")

    def test_evolution_exports(self) -> None:
        assert hasattr(chronos_pkg, "EvolutionState")
        assert hasattr(chronos_pkg, "EvolutionReason")
        assert hasattr(chronos_pkg, "MATURITY_MIN")
        assert hasattr(chronos_pkg, "MATURITY_MAX")
        assert hasattr(chronos_pkg, "begin_evolution")
        assert hasattr(chronos_pkg, "advance_maturity")
        assert hasattr(chronos_pkg, "stabilize")
        assert hasattr(chronos_pkg, "complete_investigation")
        assert hasattr(chronos_pkg, "EVOLUTION_STATE_TRANSITIONS")
        assert hasattr(chronos_pkg, "is_valid_evolution_state_transition")

    def test_materialization_exports(self) -> None:
        assert hasattr(chronos_pkg, "MaterializationState")
        assert hasattr(chronos_pkg, "MaterializationReason")
        assert hasattr(chronos_pkg, "materialize")
        assert hasattr(chronos_pkg, "dematerialize")
        assert hasattr(chronos_pkg, "qualify_for_materialization")
        assert hasattr(chronos_pkg, "MATERIALIZATION_STATE_TRANSITIONS")
        assert hasattr(chronos_pkg, "is_valid_materialization_state_transition")
        assert hasattr(chronos_pkg, "record_evidence")

    def test_expansion_exports(self) -> None:
        assert hasattr(chronos_pkg, "ExpansionReason")
        assert hasattr(chronos_pkg, "ExpansionRequest")
        assert hasattr(chronos_pkg, "expand")
        assert hasattr(chronos_pkg, "process_expansion_queue")
        assert hasattr(chronos_pkg, "canonical_request_id")
        assert hasattr(chronos_pkg, "is_request_id")

    def test_lifecycle_exports(self) -> None:
        for name in (
            "create_world",
            "change_world_state",
            "activate_world",
            "pause_world",
            "seal_world",
            "archive_world",
            "admit_object",
            "update_object",
            "change_object_state",
            "retire_object",
            "mark_synced",
            "mark_dirty",
            "mark_conflicted",
            "resolve_conflict",
            "get_object",
            "derive_summary",
            "validate",
        ):
            assert hasattr(chronos_pkg, name)

    def test_validation_exports(self) -> None:
        assert hasattr(chronos_pkg, "ValidationIssue")
        assert hasattr(chronos_pkg, "ValidationResult")
        assert hasattr(chronos_pkg, "validate_world")
        assert hasattr(chronos_pkg, "validate_knowledge_object")
        assert hasattr(chronos_pkg, "validate_change_record")
        assert hasattr(chronos_pkg, "compute_summary")

    def test_contract_exports(self) -> None:
        assert hasattr(chronos_pkg, "ChronosRepository")
        assert hasattr(chronos_pkg, "get_world")
        assert hasattr(chronos_pkg, "upsert_world")

    def test_exception_exports(self) -> None:
        for name in (
            "ChronosError",
            "ChronosValidationError",
            "ChronosIdentityError",
            "ChronosCompositionError",
            "ChronosNotFoundError",
            "ChronosStateError",
        ):
            assert hasattr(chronos_pkg, name)


class _MemoryRepository:
    """Minimal in-memory repository proving the persistence boundary."""

    def __init__(self) -> None:
        self._worlds: dict[str, object] = {}
        self._objects: dict[str, object] = {}

    def get_world(self, world_id: str):
        return self._worlds.get(world_id)

    def upsert_world(self, world):
        self._worlds[world.world_id] = world
        for obj in world.objects:
            self._objects[(world.world_id, obj.object_id)] = obj
        return world

    def get_object(self, world_id: str, object_id: str):
        return self._objects.get((world_id, object_id))


class TestRepositoryBoundary:
    def test_protocol_satisfied(self) -> None:
        repo = _MemoryRepository()
        assert isinstance(repo, ChronosRepository)

    def test_upsert_get_roundtrip(self) -> None:
        repo = _MemoryRepository()
        world = activate_world(create_world("acme"))
        world = admit_object(world, "bakery", content="the bakery")
        world = mark_synced(world, world.objects[0].object_id)

        stored = upsert_world(repo, world)
        assert stored == world

        loaded = get_world(repo, world.world_id)
        assert loaded == world
        assert loaded is not None
        assert loaded.summary.clean_objects == 1

        obj = repo.get_object(world.world_id, world.objects[0].object_id)
        assert obj is not None
        assert obj.object_key == "bakery"

    def test_get_world_rejects_non_world_id(self) -> None:
        repo = _MemoryRepository()
        with pytest.raises(ChronosIdentityError, match="world id"):
            get_world(repo, "not_a_world")

    def test_upsert_is_idempotent(self) -> None:
        repo = _MemoryRepository()
        world = create_world("acme")
        upsert_world(repo, world)
        upsert_world(repo, world)
        assert repo.get_world(world.world_id) == world


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        world = create_world("acme")
        assert world.state == WorldState.CREATED

        world = activate_world(world)
        world = admit_object(world, "bakery", content="the bakery exists")
        world = admit_object(world, "flour", content="flour exists")

        bakery = get_object(world, world.objects[0].object_id)
        flour = get_object(world, world.objects[1].object_id)

        # Synchronize both.
        world = mark_synced(world, bakery.object_id)
        world = mark_synced(world, flour.object_id)

        # Deepen the bakery's knowledge (demand-driven: the user asked).
        world = update_object(world, bakery.object_id, "the bakery makes bread")

        assert world.summary.total_objects == 2
        assert world.summary.clean_objects == 1
        assert world.summary.dirty_objects == 1
        assert world.summary.total_versions == 3

        # The bakery learned; flour stays at existence-only.
        bakery = get_object(world, bakery.object_id)
        flour = get_object(world, flour.object_id)
        assert bakery.version == 2
        assert bakery.changes[-1].kind == ChangeKind.UPDATED
        assert flour.version == 1
        assert flour.changes[0].kind == ChangeKind.ADMITTED

        # Seal the world: knowledge is final.
        from erie.chronos import seal_world

        world = seal_world(world)
        assert world.state == WorldState.SEALED
        assert chronos_pkg.validate(world).valid

    def test_sync_states_transition(self) -> None:
        world = activate_world(create_world("acme"))
        world = admit_object(world, "bakery")
        obj = get_object(world, world.objects[0].object_id)
        assert obj.sync_state == ObjectSyncState.UNSYNCHRONIZED

        world = mark_synced(world, obj.object_id)
        assert get_object(world, obj.object_id).sync_state == ObjectSyncState.CLEAN

        world = update_object(world, obj.object_id, "new content")
        assert get_object(world, obj.object_id).sync_state == ObjectSyncState.DIRTY

    def test_noun_discovery_integration(self) -> None:
        from erie.chronos import (
            derive_noun_registry,
            discover_nouns,
            lookup_noun,
            sync_nouns,
        )

        content = (
            "Acme Corporation operates the Enterprise Portal. "
            'The "Vendor Agreement #482" covers the Enterprise Portal.'
        )
        world = activate_world(create_world("acme"))
        world = sync_nouns(world, discover_nouns(content))

        registry = derive_noun_registry(world)
        assert registry.summary.total_nouns >= 3

        # "Does this organization know about X?"
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert acme.concept_id
        assert acme.maturity == 1
        assert acme.occurrence_count == 1

        portal = lookup_noun(registry, "enterprise portal")
        assert portal is not None
        assert portal.occurrence_count == 2

        assert lookup_noun(registry, "competitor") is None

        # Repeated synchronization changes nothing.
        again = sync_nouns(world, discover_nouns(content))
        assert again == world
        assert derive_noun_registry(again) == registry

    def test_evolution_integration(self) -> None:
        from erie.chronos import (
            advance_maturity,
            begin_evolution,
            complete_investigation,
            derive_noun_registry,
            discover_nouns,
            lookup_noun,
            stabilize,
            sync_nouns,
        )
        from erie.chronos.evolution import EvolutionReason
        from erie.chronos.models import EvolutionState

        world = activate_world(create_world("acme"))
        world = sync_nouns(world, discover_nouns("Acme Corporation."))

        # An investigation deepens understanding of the Acme Corporation.
        acme_id = world.objects[0].object_id
        world = begin_evolution(world, acme_id, EvolutionReason.INVESTIGATION)
        world = advance_maturity(world, acme_id)
        world = stabilize(world, acme_id)

        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert acme.evolution_state == EvolutionState.STABLE
        assert acme.maturity == 2

        # New evidence reawakens the stable noun; nothing is lost.
        world = begin_evolution(world, acme_id, EvolutionReason.NEW_EVIDENCE)
        world = complete_investigation(world, acme_id)
        acme = lookup_noun(derive_noun_registry(world), "acme corporation")
        assert acme.evolution_state == EvolutionState.STABLE
        assert acme.maturity == 3
        assert acme.advancement_count == 2

    def test_classified_world(self) -> None:
        from erie.chronos import (
            CANONICAL_ONTOLOGY,
            canonical_concept_id,
            descendants,
            validate_ontology,
        )

        assert validate_ontology(CANONICAL_ONTOLOGY).valid
        assert len(CANONICAL_ONTOLOGY.concepts) == 15

        world = activate_world(create_world("acme"))
        world = admit_object(
            world, "bakery", concept=canonical_concept_id("organization")
        )
        world = admit_object(world, "bread", concept=canonical_concept_id("product"))
        assert world.summary.total_objects == 2
        bread = get_object(world, world.objects[1].object_id)
        assert bread.concept == canonical_concept_id("product")

        # Traversal works over the canonical ontology.
        assert {
            c.name for c in descendants(CANONICAL_ONTOLOGY, canonical_concept_id("organization"))
        } == {
            "business_domain",
            "capability",
            "knowledge_domain",
            "system",
            "collection",
            "artifact",
            "person",
            "place",
            "asset",
            "product",
            "service",
            "process",
            "policy",
            "event",
        }
