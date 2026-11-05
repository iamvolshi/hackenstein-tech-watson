"""Tests for chronos relationship discovery — model, evidence, maturity, lookup."""

from __future__ import annotations

import pytest

from erie.chronos import (
    activate_world,
    create_world,
    discover_nouns,
    get_object,
    materialize,
    pause_world,
    seal_world,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.models import EvolutionState, RelationshipEvidence
from erie.chronos.relationships import (
    RelationshipType,
    advance_relationship_maturity,
    begin_relationship_evolution,
    discover_relationship,
    relationships_between,
    relationships_of,
    stabilize_relationship,
)


def _world(content: str = "Acme Corporation runs the Enterprise Portal."):
    world = activate_world(create_world("acme"))
    return sync_nouns(world, discover_nouns(content))


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


def _acme(world) -> str:
    return _object_id(world, "acme corporation")


def _portal(world) -> str:
    return _object_id(world, "enterprise portal")


class TestDiscovery:
    def test_creates_relationship(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("acme owns portal",)
        )
        assert world.summary.total_relationships == 1
        relationship = world.relationships[0]
        assert relationship.source_id == acme_id
        assert relationship.target_id == portal_id
        assert relationship.relationship_type == RelationshipType.OWNS
        assert relationship.maturity == 1
        assert relationship.evolution_state == EvolutionState.DORMANT
        assert len(relationship.checksum) == 64
        assert len(relationship.evidence) == 1
        assert relationship.evidence[0].evidence_id.startswith("evidence_")

    def test_never_duplicates(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert world.summary.total_relationships == 1

    def test_identical_discovery_is_noop(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        again = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert again is world

    def test_enriches_with_new_evidence(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1", "e2")
        )
        relationship = world.relationships[0]
        assert len(relationship.evidence) == 2
        assert world.summary.total_relationships == 1

    def test_evidence_ids_are_deterministic(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        first = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("contract #4",)
        )
        second = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("contract #4",)
        )
        assert first.relationships[0].evidence[0].evidence_id == (
            second.relationships[0].evidence[0].evidence_id
        )

    def test_evidence_accepts_evidence_objects(self) -> None:
        from erie.chronos import canonical_evidence_id

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        evidence = RelationshipEvidence(
            evidence_id=canonical_evidence_id("doc-42"),
            reference="doc-42",
            description="ownership clause",
        )
        world = discover_relationship(
            world,
            acme_id,
            portal_id,
            RelationshipType.MANAGED_BY,
            (evidence,),
        )
        relationship = world.relationships[0]
        assert relationship.evidence[0].reference == "doc-42"
        assert relationship.evidence[0].description == "ownership clause"

    def test_requires_evidence(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        with pytest.raises(ChronosCompositionError, match="evidence"):
            discover_relationship(world, acme_id, portal_id, RelationshipType.OWNS, ())

    def test_requires_existing_source(self) -> None:
        world = _world()
        portal_id = _portal(world)
        with pytest.raises(ChronosNotFoundError, match="not found"):
            discover_relationship(
                world, "object_missing", portal_id, RelationshipType.OWNS, ("e1",)
            )

    def test_requires_existing_target(self) -> None:
        world = _world()
        acme_id = _acme(world)
        with pytest.raises(ChronosNotFoundError, match="not found"):
            discover_relationship(
                world, acme_id, "object_missing", RelationshipType.OWNS, ("e1",)
            )

    def test_invalid_type_rejected(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        with pytest.raises(ChronosCompositionError, match="type"):
            discover_relationship(
                world, acme_id, portal_id, "bogus", ("e1",)  # type: ignore[arg-type]
            )

    def test_sealed_world_rejects(self) -> None:
        world = seal_world(_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            discover_relationship(
                world, _acme(world), _portal(world), RelationshipType.OWNS, ("e1",)
            )

    def test_paused_world_rejects(self) -> None:
        world = pause_world(_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            discover_relationship(
                world, _acme(world), _portal(world), RelationshipType.OWNS, ("e1",)
            )

    def test_direction_is_semantic(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        world = discover_relationship(
            world, portal_id, acme_id, RelationshipType.BELONGS_TO, ("e2",)
        )
        assert world.summary.total_relationships == 2


class TestRelationshipEvolution:
    def test_independent_maturity_cycle(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        rel_id = world.relationships[0].relationship_id
        world = begin_relationship_evolution(world, rel_id)
        world = advance_relationship_maturity(world, rel_id)
        world = stabilize_relationship(world, rel_id)
        relationship = world.relationships[0]
        assert relationship.maturity == 2
        assert relationship.evolution_state == EvolutionState.STABLE
        assert relationship.advancement_count == 1
        assert relationship.stable_runs == 1

    def test_connected_objects_unaffected(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        rel_id = world.relationships[0].relationship_id
        world = begin_relationship_evolution(world, rel_id)
        world = advance_relationship_maturity(world, rel_id)
        world = stabilize_relationship(world, rel_id)
        acme = get_object(world, acme_id)
        portal = get_object(world, portal_id)
        assert acme.maturity == 1
        assert portal.maturity == 1
        assert acme.evolution_state == EvolutionState.DORMANT

    def test_advance_requires_evolving(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        rel_id = world.relationships[0].relationship_id
        with pytest.raises(ChronosStateError, match="must be evolving"):
            advance_relationship_maturity(world, rel_id)

    def test_never_skips_levels(self) -> None:
        from erie.chronos import MATURITY_MAX

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        rel_id = world.relationships[0].relationship_id
        world = begin_relationship_evolution(world, rel_id)
        for expected in range(2, MATURITY_MAX + 1):
            world = advance_relationship_maturity(world, rel_id)
            assert world.relationships[0].maturity == expected

    def test_stable_resumes(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        rel_id = world.relationships[0].relationship_id
        world = begin_relationship_evolution(world, rel_id)
        world = advance_relationship_maturity(world, rel_id)
        world = stabilize_relationship(world, rel_id)
        world = begin_relationship_evolution(world, rel_id)
        world = advance_relationship_maturity(world, rel_id)
        world = stabilize_relationship(world, rel_id)
        relationship = world.relationships[0]
        assert relationship.maturity == 3
        assert relationship.stable_runs == 2
        assert len(relationship.evidence) == 1  # evidence preserved


class TestLookup:
    def test_relationships_between(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        world = discover_relationship(
            world, portal_id, acme_id, RelationshipType.BELONGS_TO, ("e2",)
        )
        between = relationships_between(world, acme_id, portal_id)
        assert len(between) == 2
        assert {r.relationship_type for r in between} == {
            RelationshipType.OWNS,
            RelationshipType.BELONGS_TO,
        }

    def test_relationships_between_direction_agnostic(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert relationships_between(world, portal_id, acme_id) == (
            world.relationships[0],
        )

    def test_relationships_between_absent(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        assert relationships_between(world, acme_id, portal_id) == ()

    def test_relationships_of(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert len(relationships_of(world, acme_id)) == 1
        assert len(relationships_of(world, portal_id)) == 1

    def test_deterministic_order(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.MANAGED_BY, ("e2",)
        )
        ids = [r.relationship_id for r in relationships_between(world, acme_id, portal_id)]
        assert ids == sorted(ids)


class TestValidation:
    def test_world_validates_with_relationships(self) -> None:
        from erie.chronos import validate

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert validate(world).valid
        assert world.summary.total_relationships == 1

    def test_unknown_endpoint_rejected(self) -> None:
        from erie.chronos import canonical_relationship_id
        from erie.chronos.models import ChronosWorld, Relationship
        from erie.chronos.validation import validate_world

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        # A relationship to an unknown object violates existence-precedes-
        # relationships.
        rogue = Relationship(
            relationship_id=canonical_relationship_id(
                world.world_id, acme_id, "object_ghost", RelationshipType.OWNS
            ),
            source_id=acme_id,
            target_id="object_ghost",
            relationship_type=RelationshipType.OWNS,
            evidence=world.relationships[0].evidence,
            checksum=world.relationships[0].checksum,
        )
        invalid = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=world.objects,
            relationships=world.relationships + (rogue,),
            expansion_requests=world.expansion_requests,
            summary=world.summary,
        )
        result = validate_world(invalid)
        assert not result.valid
        assert any(i.code == "unknown_target" for i in result.issues)

    def test_duplicate_relationship_ids_rejected(self) -> None:
        from erie.chronos.models import ChronosWorld
        from erie.chronos.validation import validate_world

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        duplicated = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=world.objects,
            relationships=world.relationships + world.relationships,
            expansion_requests=world.expansion_requests,
            summary=world.summary,
        )
        result = validate_world(duplicated)
        assert not result.valid
        assert any(i.code == "duplicate_relationship_id" for i in result.issues)

    def test_checksum_mismatch_rejected(self) -> None:
        from erie.chronos.validation import validate_relationship

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        tampered = world.relationships[0]
        from erie.chronos.models import Relationship

        bad = Relationship(
            relationship_id=tampered.relationship_id,
            source_id=tampered.source_id,
            target_id=tampered.target_id,
            relationship_type=tampered.relationship_type,
            evidence=tampered.evidence,
            maturity=tampered.maturity,
            checksum="0" * 64,
        )
        result = validate_relationship(bad)
        assert not result.valid
        assert any(i.code == "checksum_mismatch" for i in result.issues)


class TestIntegration:
    def test_coevolution_with_expansion(self) -> None:
        from erie.chronos import expand, process_expansion_queue
        from erie.chronos.materialization import MaterializationReason

        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)

        # Materialize both, then an investigation expands Acme.
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        world = materialize(world, portal_id, MaterializationReason.DEMAND)
        world = expand(world, acme_id)
        world = process_expansion_queue(world)
        assert get_object(world, acme_id).maturity == 2

        # The same investigation discovers the connection with evidence.
        world = discover_relationship(
            world,
            acme_id,
            portal_id,
            RelationshipType.MANAGED_BY,
            ("corporate records: acme runs the enterprise portal",),
        )
        between = relationships_between(world, acme_id, portal_id)
        assert len(between) == 1
        assert between[0].relationship_type == RelationshipType.MANAGED_BY
        assert between[0].evidence[0].reference == (
            "corporate records: acme runs the enterprise portal"
        )

        # A later investigation enriches the same relationship — never a copy.
        world = discover_relationship(
            world,
            acme_id,
            portal_id,
            RelationshipType.MANAGED_BY,
            ("later audit confirms management",),
        )
        assert world.summary.total_relationships == 1
        relationship = world.relationships[0]
        assert len(relationship.evidence) == 2
        assert relationship.checksum != between[0].checksum

        # Relationships evolve independently of the objects.
        rel_id = relationship.relationship_id
        world = begin_relationship_evolution(world, rel_id)
        world = advance_relationship_maturity(world, rel_id)
        world = stabilize_relationship(world, rel_id)
        assert world.relationships[0].maturity == 2
        assert get_object(world, acme_id).maturity == 2  # unaffected
        assert world.summary.total_relationships == 1
