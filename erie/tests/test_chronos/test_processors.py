"""Tests for chronos cognitive processors — frontier, idempotency, parallelism."""

from __future__ import annotations

import pytest

from erie.chronos import (
    PLACEHOLDER,
    ProcessorKind,
    ProcessorSchedule,
    activate_world,
    available_processors,
    canonical_proposal_id,
    create_world,
    discover_nouns,
    execute_processors,
    frontier,
    frontier_processor,
    get_processor,
    is_placeholder,
    register_processor,
    run_processor,
    seal_world,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.models import (
    FrontierProposal,
    PlaceholderProvenance,
)
from erie.chronos.relationships import (
    RelationshipType,
    discover_relationship,
)


def _world(content: str = "Then Alice manages the bakery. Acme Corporation runs the Enterprise Portal."):
    world = activate_world(create_world("acme"))
    return sync_nouns(world, discover_nouns(content))


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


def _partial_world():
    """Alice works_for ________, an unresolved frontier."""
    world = _world()
    alice_id = _object_id(world, "alice")
    world = discover_relationship(
        world,
        alice_id,
        PLACEHOLDER,
        RelationshipType.WORKS_FOR,
        ("personnel file: alice works for an employer",),
    )
    return world, alice_id


def _proposal(world, relationship_id: str, resolved_key: str, reference: str):
    resolved_id = _object_id(world, resolved_key)
    return FrontierProposal(
        proposal_id=canonical_proposal_id(
            relationship_id, resolved_id, reference
        ),
        relationship_id=relationship_id,
        resolved_object_id=resolved_id,
        evidence_reference=reference,
    )


class TestVocabulary:
    def test_processor_kinds(self) -> None:
        assert ProcessorKind.DISCOVERY.value == "discovery"
        assert ProcessorKind.FRONTIER.value == "frontier"
        assert ProcessorKind.SUMMARY.value == "summary"
        assert ProcessorKind.RELATIONSHIP.value == "relationship"
        assert ProcessorKind.EVENT.value == "event"
        assert ProcessorKind.TIMELINE.value == "timeline"
        assert ProcessorKind.EVOLUTION.value == "evolution"
        assert ProcessorKind.SEMANTIC_NEIGHBORHOOD.value == "semantic_neighborhood"

    def test_schedules(self) -> None:
        assert ProcessorSchedule.IMMEDIATE.value == "immediate"
        assert ProcessorSchedule.AFTER_SYNCHRONIZATION.value == "after_synchronization"
        assert ProcessorSchedule.CONTINUOUS.value == "continuous"


class TestFrontier:
    def test_locates_unresolved_placeholders(self) -> None:
        world, _ = _partial_world()
        f = frontier(world)
        assert len(f) == 1
        assert is_placeholder(f[0].target_id)

    def test_empty_frontier_when_none(self) -> None:
        world = _world()
        acme_id = _object_id(world, "acme corporation")
        portal_id = _object_id(world, "enterprise portal")
        world = discover_relationship(
            world, acme_id, portal_id, RelationshipType.OWNS, ("e1",)
        )
        assert frontier(world) == ()

    def test_deterministic_order(self) -> None:
        world, alice_id = _partial_world()
        portal_id = _object_id(world, "enterprise portal")
        world = discover_relationship(
            world, PLACEHOLDER, portal_id, RelationshipType.MANAGED_BY, ("e2",)
        )
        ids = [r.relationship_id for r in frontier(world)]
        assert ids == sorted(ids)


class TestFrontierProcessor:
    def test_resolves_with_evidence(self) -> None:
        world, alice_id = _partial_world()
        relationship_id = world.relationships[0].relationship_id
        proposal = _proposal(world, relationship_id, "acme corporation", "org chart v2")
        processor = frontier_processor([proposal])
        world = run_processor(world, processor)
        relationship = world.relationships[0]
        assert relationship.target_id == _object_id(world, "acme corporation")
        assert relationship.resolution_provenance == "evidence"
        assert relationship.resolution_reference == "org chart v2"
        assert frontier(world) == ()

    def test_never_infers_without_proposal(self) -> None:
        world, _ = _partial_world()
        processor = frontier_processor()
        world = run_processor(world, processor)
        assert len(frontier(world)) == 1  # nothing was invented

    def test_idempotent(self) -> None:
        world, _ = _partial_world()
        relationship_id = world.relationships[0].relationship_id
        proposal = _proposal(world, relationship_id, "acme corporation", "org chart v2")
        processor = frontier_processor([proposal])
        first = run_processor(world, processor)
        second = run_processor(first, processor)
        assert second == first
        assert len(frontier(second)) == 0

    def test_skips_missing_relationship(self) -> None:
        world, _ = _partial_world()
        acme_id = _object_id(world, "acme corporation")
        proposal = FrontierProposal(
            proposal_id=canonical_proposal_id(
                "relationship_missing", acme_id, "ref"
            ),
            relationship_id="relationship_missing",
            resolved_object_id=acme_id,
            evidence_reference="ref",
        )
        world = run_processor(world, frontier_processor([proposal]))
        assert world == _partial_world()[0] or frontier(world)  # unchanged frontier

    def test_skips_unknown_resolved_object(self) -> None:
        world, _ = _partial_world()
        relationship_id = world.relationships[0].relationship_id
        proposal = FrontierProposal(
            proposal_id=canonical_proposal_id(
                relationship_id, "object_ghost", "ref"
            ),
            relationship_id=relationship_id,
            resolved_object_id="object_ghost",
            evidence_reference="ref",
        )
        world = run_processor(world, frontier_processor([proposal]))
        assert len(frontier(world)) == 1  # existence precedes resolution

    def test_skips_already_resolved(self) -> None:
        world, _ = _partial_world()
        relationship_id = world.relationships[0].relationship_id
        proposal = _proposal(world, relationship_id, "acme corporation", "org chart v2")
        world = run_processor(world, frontier_processor([proposal]))
        world = run_processor(world, frontier_processor([proposal]))
        assert len(frontier(world)) == 0

    def test_proposals_deduplicated(self) -> None:
        world, _ = _partial_world()
        relationship_id = world.relationships[0].relationship_id
        proposal = _proposal(world, relationship_id, "acme corporation", "org chart v2")
        processor = frontier_processor([proposal, proposal])
        world = run_processor(world, processor)
        assert len(frontier(world)) == 0

    def test_sealed_world_rejects(self) -> None:
        world, _ = _partial_world()
        world = seal_world(world)
        with pytest.raises(ChronosStateError, match="does not permit"):
            run_processor(world, frontier_processor())

    def test_processor_is_registered(self) -> None:
        processor = get_processor(ProcessorKind.FRONTIER)
        assert isinstance(processor.kind, ProcessorKind)
        assert processor.kind == ProcessorKind.FRONTIER


class TestScheduling:
    def test_execution_order_does_not_change_result(self) -> None:
        world, _ = _partial_world()
        portal_id = _object_id(world, "enterprise portal")
        world = discover_relationship(
            world, PLACEHOLDER, portal_id, RelationshipType.MANAGED_BY, ("e2",)
        )
        rel_alice = world.relationships[0].relationship_id
        rel_portal = world.relationships[1].relationship_id
        proposal_a = _proposal(world, rel_alice, "acme corporation", "org chart v2")
        proposal_p = _proposal(world, rel_portal, "alice", "personnel v3")
        forward = execute_processors(
            world,
            [
                frontier_processor([proposal_a]),
                frontier_processor([proposal_p]),
            ],
        )
        backward = execute_processors(
            world,
            [
                frontier_processor([proposal_p]),
                frontier_processor([proposal_a]),
            ],
        )
        assert forward == backward
        assert frontier(forward) == ()

    def test_parallel_safety_immutable_input(self) -> None:
        world, _ = _partial_world()
        snapshot = world
        relationship_id = world.relationships[0].relationship_id
        proposal = _proposal(world, relationship_id, "acme corporation", "org chart v2")
        result = run_processor(world, frontier_processor([proposal]))
        # The canonical world is never mutated; the result is a new world.
        assert result is not world
        assert world == snapshot
        assert frontier(world)  # original still has its frontier

    def test_empty_processor_set_is_noop(self) -> None:
        world, _ = _partial_world()
        assert execute_processors(world, []) is world

    def test_repeated_execution_identical(self) -> None:
        world, _ = _partial_world()
        processor = frontier_processor()
        first = run_processor(world, processor)
        second = run_processor(world, processor)
        assert first == second


class TestRegistry:
    def test_available_processors(self) -> None:
        kinds = available_processors()
        assert ProcessorKind.FRONTIER in kinds
        assert kinds == tuple(sorted(kinds, key=lambda kind: kind.value))

    def test_get_unknown_kind(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="No processor"):
            get_processor(ProcessorKind.DISCOVERY)

    def test_register_duplicate_refused(self) -> None:
        from erie.chronos import available_processors

        with pytest.raises(ChronosCompositionError, match="already registered"):
            register_processor(
                ProcessorKind.FRONTIER, lambda: frontier_processor()
            )
        assert ProcessorKind.FRONTIER in available_processors()

    def test_processor_independence(self) -> None:
        """Adding a new processor never requires changes to existing ones."""

        class ExistenceAuditProcessor:
            kind = ProcessorKind.DISCOVERY

            def process(self, world):
                return world

        try:
            register_processor(
                ProcessorKind.DISCOVERY, lambda: ExistenceAuditProcessor()
            )
        except ChronosCompositionError:
            pass  # already registered by a previous run in this session
        assert ProcessorKind.DISCOVERY in available_processors()
        # The Frontier Processor still works untouched.
        world, _ = _partial_world()
        world = run_processor(world, get_processor(ProcessorKind.DISCOVERY))
        assert run_processor(world, get_processor(ProcessorKind.FRONTIER)) == world


class TestContract:
    def test_run_processor_validates_world(self) -> None:
        world, _ = _partial_world()
        result = run_processor(world, frontier_processor())
        assert result == world

    def test_rejects_none_world(self) -> None:
        with pytest.raises(ChronosCompositionError, match="None world"):
            run_processor(None, frontier_processor())  # type: ignore[arg-type]

    def test_rejects_none_processor(self) -> None:
        world, _ = _partial_world()
        with pytest.raises(ChronosCompositionError, match="None processor"):
            run_processor(world, None)  # type: ignore[arg-type]

    def test_rejects_non_processor(self) -> None:
        world, _ = _partial_world()

        class NotAPhone:
            pass

        with pytest.raises(ChronosCompositionError, match="CognitiveProcessor"):
            run_processor(world, NotAPhone())  # type: ignore[arg-type]


class TestIntegration:
    def test_cooperative_processing(self) -> None:
        world, alice_id = _partial_world()
        acme_id = _object_id(world, "acme corporation")
        portal_id = _object_id(world, "enterprise portal")

        # Discovery supplied the connection; the frontier remains open.
        relationship_id = world.relationships[0].relationship_id
        assert frontier(world)

        # Synchronization produces evidence-backed proposals for the frontier.
        proposal = FrontierProposal(
            proposal_id=canonical_proposal_id(
                relationship_id, acme_id, "employment records v4"
            ),
            relationship_id=relationship_id,
            resolved_object_id=acme_id,
            evidence_reference="employment records v4",
        )

        # The Frontier Processor maintains the frontier through Chronos alone.
        world = run_processor(world, frontier_processor([proposal]))
        assert frontier(world) == ()
        relationship = world.relationships[0]
        assert relationship.target_id == acme_id
        assert relationship.resolution_provenance == PlaceholderProvenance.EVIDENCE.value

        # The completed structure is now queryable through Chronos.
        from erie.chronos.relationships import relationships_between

        between = relationships_between(world, alice_id, acme_id)
        assert len(between) == 1
        assert between[0].relationship_type == RelationshipType.WORKS_FOR

        # A new unresolved frontier can appear later; the same processor
        # handles it without changes.
        world = discover_relationship(
            world, PLACEHOLDER, portal_id, RelationshipType.MANAGED_BY, ("e2",)
        )
        assert frontier(world)
