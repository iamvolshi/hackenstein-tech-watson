"""Tests for chronos partial knowledge — placeholder, resolution, searchability."""

from __future__ import annotations

import pytest

from erie.chronos import (
    PLACEHOLDER,
    activate_world,
    create_world,
    discover_nouns,
    is_placeholder,
    pause_world,
    seal_world,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.models import EvolutionState, PlaceholderProvenance
from erie.chronos.relationships import (
    RelationshipType,
    discover_relationship,
    relationships_between,
    resolve_placeholder,
    unresolved_relationships,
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


def _works_for_unknown(world):
    """Alice (placeholder object) works_for ________."""
    world = sync_nouns(world, discover_nouns("Then Alice manages the bakery."))
    alice_id = _object_id(world, "alice")
    world = discover_relationship(
        world,
        alice_id,
        PLACEHOLDER,
        RelationshipType.WORKS_FOR,
        ("personnel file: alice works for an employer",),
    )
    return world, alice_id


class TestPlaceholder:
    def test_canonical_constant(self) -> None:
        assert PLACEHOLDER == "________"
        assert is_placeholder(PLACEHOLDER)
        assert not is_placeholder("")
        assert not is_placeholder("acme")
        assert not is_placeholder(None)


class TestPartialStructures:
    def test_placeholder_target_is_valid(self) -> None:
        world, alice_id = _works_for_unknown(world := _world())
        assert world.summary.total_relationships == 1
        relationship = world.relationships[0]
        assert relationship.source_id == alice_id
        assert is_placeholder(relationship.target_id)
        assert relationship.maturity == 1
        assert world.summary.unresolved_relationships == 1

    def test_placeholder_source_is_valid(self) -> None:
        world = _world()
        portal_id = _portal(world)
        world = discover_relationship(
            world, PLACEHOLDER, portal_id, RelationshipType.MANAGED_BY, ("e1",)
        )
        assert world.summary.unresolved_relationships == 1
        assert is_placeholder(world.relationships[0].source_id)

    def test_double_placeholder_rejected(self) -> None:
        world = _world()
        with pytest.raises(ChronosCompositionError, match="two unresolved"):
            discover_relationship(
                world, PLACEHOLDER, PLACEHOLDER, RelationshipType.OWNS, ("e1",)
            )

    def test_placeholder_identity_deterministic(self) -> None:
        world, alice_id = _works_for_unknown(_world())
        first_id = world.relationships[0].relationship_id
        second, _ = _works_for_unknown(_world())
        assert second.relationships[0].relationship_id == first_id

    def test_placeholder_never_duplicated(self) -> None:
        world, alice_id = _works_for_unknown(_world())
        again = discover_relationship(
            world,
            alice_id,
            PLACEHOLDER,
            RelationshipType.WORKS_FOR,
            ("personnel file: alice works for an employer",),
        )
        assert again is world
        assert world.summary.total_relationships == 1

    def test_real_endpoint_must_exist(self) -> None:
        world = _world()
        with pytest.raises(ChronosNotFoundError, match="not found"):
            discover_relationship(
                world, "object_missing", PLACEHOLDER, RelationshipType.WORKS_FOR, ("e1",)
            )


class TestSearchability:
    def test_unresolved_relationships(self) -> None:
        world, _ = _works_for_unknown(_world())
        unresolved = unresolved_relationships(world)
        assert len(unresolved) == 1
        assert is_placeholder(unresolved[0].target_id)

    def test_filter_by_type(self) -> None:
        world, alice_id = _works_for_unknown(_world())
        portal_id = _portal(world)
        world = discover_relationship(
            world, PLACEHOLDER, portal_id, RelationshipType.MANAGED_BY, ("e2",)
        )
        employers = unresolved_relationships(world, RelationshipType.WORKS_FOR)
        assert len(employers) == 1
        assert employers[0].relationship_type == RelationshipType.WORKS_FOR
        managers = unresolved_relationships(world, RelationshipType.MANAGED_BY)
        assert len(managers) == 1
        assert managers[0].relationship_type == RelationshipType.MANAGED_BY

    def test_empty_when_none(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert unresolved_relationships(world) == ()

    def test_deterministic_order(self) -> None:
        world, alice_id = _works_for_unknown(_world())
        portal_id = _portal(world)
        world = discover_relationship(
            world, PLACEHOLDER, portal_id, RelationshipType.MANAGED_BY, ("e2",)
        )
        ids = [r.relationship_id for r in unresolved_relationships(world)]
        assert ids == sorted(ids)

    def test_honest_response(self) -> None:
        world, alice_id = _works_for_unknown(_world())
        between = relationships_between(world, alice_id, PLACEHOLDER)
        assert len(between) == 1
        # The unresolved structure is returned directly — never hallucinated.
        assert is_placeholder(between[0].target_id)


class TestResolution:
    def test_resolves_in_place(self) -> None:
        world, alice_id = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EVIDENCE,
            "employment records: acme",
        )
        relationship = world.relationships[0]
        assert relationship.target_id == acme_id
        assert relationship.relationship_id == relationship_id  # identity preserved
        assert relationship.source_id == alice_id
        assert world.summary.unresolved_relationships == 0
        assert world.summary.total_relationships == 1  # never recreated

    def test_evidence_and_provenance_preserved(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EVIDENCE,
            "employment records: acme",
        )
        relationship = world.relationships[0]
        assert len(relationship.evidence) == 1  # evidence intact
        assert relationship.evidence[0].reference == (
            "personnel file: alice works for an employer"
        )
        assert relationship.resolution_provenance == "evidence"
        assert relationship.resolution_reference == "employment records: acme"

    def test_investigator_provenance(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.INVESTIGATOR,
            "investigator: j-smith",
        )
        assert world.relationships[0].resolution_provenance == "investigator"
        assert world.relationships[0].resolution_reference == "investigator: j-smith"

    def test_resolution_advances_understanding(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EVIDENCE,
            "employment records: acme",
        )
        relationship = world.relationships[0]
        assert relationship.maturity == 2  # resolution advances one stage
        assert relationship.advancement_count == 1
        assert relationship.evolution_state == EvolutionState.STABLE

    def test_checksum_recomputed(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        before = world.relationships[0].checksum
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EVIDENCE,
            "employment records: acme",
        )
        after = world.relationships[0].checksum
        assert after != before
        assert len(after) == 64

    def test_resolved_relationship_keeps_placeholder_identity(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EVIDENCE,
            "employment records: acme",
        )
        from erie.chronos import validate

        assert validate(world).valid  # placeholder-born id remains valid

    def test_cannot_resolve_without_placeholder(self) -> None:
        world = _world()
        acme_id = _acme(world)
        portal_id = _portal(world)
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        with pytest.raises(ChronosStateError, match="no unresolved placeholder"):
            resolve_placeholder(
                world,
                world.relationships[0].relationship_id,
                acme_id,
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_cannot_resolve_to_unknown_object(self) -> None:
        world, _ = _works_for_unknown(_world())
        relationship_id = world.relationships[0].relationship_id
        with pytest.raises(ChronosNotFoundError, match="not found"):
            resolve_placeholder(
                world,
                relationship_id,
                "object_ghost",
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_cannot_resolve_to_placeholder(self) -> None:
        world, _ = _works_for_unknown(_world())
        relationship_id = world.relationships[0].relationship_id
        with pytest.raises(ChronosCompositionError, match="another placeholder"):
            resolve_placeholder(
                world,
                relationship_id,
                PLACEHOLDER,
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_provenance_required(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        with pytest.raises(ChronosCompositionError, match="provenance"):
            resolve_placeholder(
                world, relationship_id, acme_id, "bogus", "ref"  # type: ignore[arg-type]
            )

    def test_reference_required(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        with pytest.raises(ChronosCompositionError, match="reference"):
            resolve_placeholder(
                world, relationship_id, acme_id, PlaceholderProvenance.EVIDENCE, ""
            )

    def test_evolves_after_resolution(self) -> None:
        from erie.chronos.relationships import (
            begin_relationship_evolution,
            stabilize_relationship,
        )

        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EXTERNAL_SYNCHRONIZATION,
            "org chart sync v3",
        )
        world = begin_relationship_evolution(world, relationship_id)
        world = stabilize_relationship(world, relationship_id)
        relationship = world.relationships[0]
        assert relationship.maturity == 2  # resolution advanced once; stabilize preserves
        assert relationship.stable_runs == 1
        assert relationship.resolution_provenance == "external_synchronization"

    def test_sealed_world_rejects(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = seal_world(world)
        with pytest.raises(ChronosStateError, match="does not permit"):
            resolve_placeholder(
                world,
                relationship_id,
                acme_id,
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_paused_world_rejects(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = pause_world(world)
        with pytest.raises(ChronosStateError, match="does not permit"):
            resolve_placeholder(
                world,
                relationship_id,
                acme_id,
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )


class TestIntegration:
    def test_partial_to_complete(self) -> None:
        world = _world()
        world = sync_nouns(world, discover_nouns("Then Alice manages the bakery."))
        alice_id = _object_id(world, "alice")

        # Partial knowledge: Alice works_for ________.
        world = discover_relationship(
            world,
            alice_id,
            PLACEHOLDER,
            RelationshipType.WORKS_FOR,
            ("personnel file",),
        )
        assert unresolved_relationships(world, RelationshipType.WORKS_FOR)

        # A later investigation finds Acme Corporation and resolves it.
        acme_id = _acme(world)
        relationship_id = world.relationships[0].relationship_id
        world = resolve_placeholder(
            world,
            relationship_id,
            acme_id,
            PlaceholderProvenance.EVIDENCE,
            "employment records confirm acme",
        )
        relationship = world.relationships[0]
        assert relationship.target_id == acme_id
        assert relationship.relationship_id == relationship_id
        assert unresolved_relationships(world) == ()

        # The complete structure is now queryable.
        between = relationships_between(world, alice_id, acme_id)
        assert len(between) == 1
        assert between[0].relationship_type == RelationshipType.WORKS_FOR
        assert world.summary.unresolved_relationships == 0

    def test_distinct_states_not_collapsed(self) -> None:
        world, _ = _works_for_unknown(_world())
        acme_id = _acme(world)
        portal_id = _portal(world)
        # Complete knowledge: acme owns the portal.
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert world.summary.total_relationships == 2
        assert world.summary.unresolved_relationships == 1
        # Complete and partial relationships coexist without collapsing.
        assert unresolved_relationships(world, RelationshipType.OWNS) == ()
        assert len(unresolved_relationships(world, RelationshipType.WORKS_FOR)) == 1
