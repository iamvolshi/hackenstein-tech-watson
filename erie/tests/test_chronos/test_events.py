"""Tests for chronos event ledger — change, evidence, placeholders, resolution."""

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
from erie.chronos.events import (
    EventAction,
    EventField,
    advance_event_maturity,
    begin_event_evolution,
    discover_event,
    events_between,
    events_of,
    resolve_event_placeholder,
    stabilize_event,
    unresolved_events,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.models import (
    EventEvidence,
    EvolutionState,
    PlaceholderProvenance,
)


def _world(content: str = "Then Alice manages the bakery. Acme Corporation runs the Enterprise Portal."):
    world = activate_world(create_world("acme"))
    return sync_nouns(world, discover_nouns(content))


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


def _alice(world) -> str:
    return _object_id(world, "alice")


def _acme(world) -> str:
    return _object_id(world, "acme corporation")


def _hired_event(world, when: str = "2024-03-01"):
    return discover_event(
        world,
        _alice(world),
        EventAction.HIRED,
        _acme(world),
        when=when,
        evidence=("personnel record: alice hired by acme",),
    )


class TestDiscovery:
    def test_records_event(self) -> None:
        world = _hired_event(_world())
        assert world.summary.total_events == 1
        event = world.events[0]
        assert event.subject_id == _alice(world)
        assert event.object_id == _acme(world)
        assert event.action == EventAction.HIRED
        assert event.when == "2024-03-01"
        assert event.maturity == 1
        assert event.evolution_state == EvolutionState.DORMANT
        assert len(event.checksum) == 64
        assert event.evidence[0].evidence_id.startswith("evidence_")

    def test_never_duplicates(self) -> None:
        world = _hired_event(_world())
        again = _hired_event(world)
        assert again is world
        assert world.summary.total_events == 1

    def test_enriches_with_new_evidence(self) -> None:
        world = _hired_event(_world())
        world = discover_event(
            world,
            _alice(world),
            EventAction.HIRED,
            _acme(world),
            when="2024-03-01",
            evidence=("personnel record: alice hired by acme", "offer letter 482"),
        )
        assert world.summary.total_events == 1
        assert len(world.events[0].evidence) == 2

    def test_requires_evidence(self) -> None:
        world = _world()
        with pytest.raises(ChronosCompositionError, match="evidence"):
            discover_event(
                world, _alice(world), EventAction.HIRED, _acme(world), evidence=()
            )

    def test_requires_existing_participants(self) -> None:
        world = _world()
        with pytest.raises(ChronosNotFoundError, match="not found"):
            discover_event(
                world, "object_missing", EventAction.HIRED, _acme(world), evidence=("e1",)
            )

    def test_unknown_action_rejected(self) -> None:
        world = _world()
        with pytest.raises(ChronosCompositionError, match="action"):
            discover_event(
                world, _alice(world), "bogus", _acme(world), evidence=("e1",)  # type: ignore[arg-type]
            )

    def test_evidence_accepts_evidence_objects(self) -> None:
        from erie.chronos import canonical_evidence_id

        world = _world()
        evidence = EventEvidence(
            evidence_id=canonical_evidence_id("doc-1"),
            reference="doc-1",
            description="hiring clause",
        )
        world = discover_event(
            world,
            _alice(world),
            EventAction.HIRED,
            _acme(world),
            when="2024-03-01",
            evidence=(evidence,),
        )
        assert world.events[0].evidence[0].description == "hiring clause"


class TestEventPlaceholders:
    def test_when_placeholder(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        assert is_placeholder(world.events[0].when)
        assert world.summary.unresolved_events == 1

    def test_subject_placeholder(self) -> None:
        world = _world()
        world = discover_event(
            world,
            PLACEHOLDER,
            EventAction.JOINED,
            _acme(world),
            when="2024-03-01",
            evidence=("personnel record",),
        )
        assert is_placeholder(world.events[0].subject_id)
        assert world.summary.unresolved_events == 1

    def test_object_placeholder(self) -> None:
        world = _world()
        world = discover_event(
            world,
            _alice(world),
            EventAction.JOINED,
            PLACEHOLDER,
            when="2024-03-01",
            evidence=("personnel record",),
        )
        assert is_placeholder(world.events[0].object_id)

    def test_double_participant_placeholder_rejected(self) -> None:
        world = _world()
        with pytest.raises(ChronosCompositionError, match="two unresolved"):
            discover_event(
                world,
                PLACEHOLDER,
                EventAction.JOINED,
                PLACEHOLDER,
                when="2024-03-01",
                evidence=("e1",),
            )

    def test_unresolved_events_search(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        unresolved = unresolved_events(world)
        assert len(unresolved) == 1
        assert is_placeholder(unresolved[0].when)

    def test_unresolved_events_filter_by_action(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        assert len(unresolved_events(world, EventAction.HIRED)) == 1
        assert unresolved_events(world, EventAction.JOINED) == ()


class TestResolution:
    def test_resolves_when_in_place(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        event_id = world.events[0].event_id
        world = resolve_event_placeholder(
            world,
            event_id,
            EventField.WHEN,
            "2024-03-01",
            PlaceholderProvenance.EVIDENCE,
            "offer letter dated 2024-03-01",
        )
        event = world.events[0]
        assert event.when == "2024-03-01"
        assert event.event_id == event_id  # identity preserved
        assert world.summary.unresolved_events == 0
        assert event.resolution_provenance == "evidence"
        assert event.resolution_reference == "offer letter dated 2024-03-01"
        assert event.resolution_field == "when"
        assert event.maturity == 2  # resolution advances understanding
        assert event.evolution_state == EvolutionState.STABLE

    def test_resolves_subject(self) -> None:
        world = _world()
        world = discover_event(
            world,
            PLACEHOLDER,
            EventAction.JOINED,
            _acme(world),
            when="2024-03-01",
            evidence=("personnel record",),
        )
        event_id = world.events[0].event_id
        world = resolve_event_placeholder(
            world,
            event_id,
            EventField.SUBJECT,
            _alice(world),
            PlaceholderProvenance.INVESTIGATOR,
            "investigator: j-smith",
        )
        event = world.events[0]
        assert event.subject_id == _alice(world)
        assert event.event_id == event_id
        assert event.resolution_provenance == "investigator"

    def test_resolves_object(self) -> None:
        world = _world()
        world = discover_event(
            world,
            _alice(world),
            EventAction.JOINED,
            PLACEHOLDER,
            when="2024-03-01",
            evidence=("personnel record",),
        )
        event_id = world.events[0].event_id
        world = resolve_event_placeholder(
            world,
            event_id,
            EventField.OBJECT,
            _acme(world),
            PlaceholderProvenance.EXTERNAL_SYNCHRONIZATION,
            "org chart sync v3",
        )
        assert world.events[0].object_id == _acme(world)
        assert world.events[0].resolution_provenance == "external_synchronization"

    def test_cannot_resolve_without_placeholder(self) -> None:
        world = _hired_event(_world())
        event_id = world.events[0].event_id
        with pytest.raises(ChronosStateError, match="no unresolved placeholder"):
            resolve_event_placeholder(
                world,
                event_id,
                EventField.WHEN,
                "2025-01-01",
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_participant_resolves_to_existing_object(self) -> None:
        world = _world()
        world = discover_event(
            world,
            PLACEHOLDER,
            EventAction.JOINED,
            _acme(world),
            when="2024-03-01",
            evidence=("personnel record",),
        )
        event_id = world.events[0].event_id
        with pytest.raises(ChronosNotFoundError, match="not found"):
            resolve_event_placeholder(
                world,
                event_id,
                EventField.SUBJECT,
                "object_ghost",
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_placeholder_to_placeholder_rejected(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        event_id = world.events[0].event_id
        with pytest.raises(ChronosCompositionError, match="another placeholder"):
            resolve_event_placeholder(
                world,
                event_id,
                EventField.WHEN,
                PLACEHOLDER,
                PlaceholderProvenance.EVIDENCE,
                "ref",
            )

    def test_provenance_and_reference_required(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        event_id = world.events[0].event_id
        with pytest.raises(ChronosCompositionError, match="provenance"):
            resolve_event_placeholder(
                world, event_id, EventField.WHEN, "2024-03-01", "bogus", "ref"  # type: ignore[arg-type]
            )
        with pytest.raises(ChronosCompositionError, match="reference"):
            resolve_event_placeholder(
                world,
                event_id,
                EventField.WHEN,
                "2024-03-01",
                PlaceholderProvenance.EVIDENCE,
                "",
            )

    def test_placeholder_born_identity_valid_after_resolution(self) -> None:
        from erie.chronos import validate

        world = _hired_event(_world(), when=PLACEHOLDER)
        event_id = world.events[0].event_id
        world = resolve_event_placeholder(
            world,
            event_id,
            EventField.WHEN,
            "2024-03-01",
            PlaceholderProvenance.EVIDENCE,
            "offer letter",
        )
        assert validate(world).valid


class TestEventEvolution:
    def test_independent_maturity_cycle(self) -> None:
        world = _hired_event(_world())
        event_id = world.events[0].event_id
        world = begin_event_evolution(world, event_id)
        world = advance_event_maturity(world, event_id)
        world = stabilize_event(world, event_id)
        event = world.events[0]
        assert event.maturity == 2
        assert event.evolution_state == EvolutionState.STABLE
        assert event.advancement_count == 1
        assert event.stable_runs == 1
        # The connected nouns are untouched.
        assert _alice(world) and _acme(world)

    def test_advance_requires_evolving(self) -> None:
        world = _hired_event(_world())
        event_id = world.events[0].event_id
        with pytest.raises(ChronosStateError, match="must be evolving"):
            advance_event_maturity(world, event_id)

    def test_reawakening_preserves(self) -> None:
        world = _hired_event(_world())
        event_id = world.events[0].event_id
        world = begin_event_evolution(world, event_id)
        world = advance_event_maturity(world, event_id)
        world = stabilize_event(world, event_id)
        world = begin_event_evolution(world, event_id)
        world = stabilize_event(world, event_id)
        event = world.events[0]
        assert event.maturity == 2
        assert event.stable_runs == 2
        assert len(event.evidence) == 1


class TestLookup:
    def test_events_between(self) -> None:
        world = _hired_event(_world())
        between = events_between(world, _alice(world), _acme(world))
        assert len(between) == 1
        assert between[0].action == EventAction.HIRED

    def test_events_between_absent(self) -> None:
        world = _hired_event(_world())
        portal_id = _object_id(world, "enterprise portal")
        assert events_between(world, _alice(world), portal_id) == ()

    def test_events_of(self) -> None:
        world = _hired_event(_world())
        assert len(events_of(world, _alice(world))) == 1
        assert len(events_of(world, _acme(world))) == 1

    def test_deterministic_order(self) -> None:
        world = _hired_event(_world())
        world = discover_event(
            world,
            _alice(world),
            EventAction.PROMOTED,
            _acme(world),
            when="2025-01-01",
            evidence=("promotion letter",),
        )
        ids = [e.event_id for e in events_between(world, _alice(world), _acme(world))]
        assert ids == sorted(ids)


class TestValidation:
    def test_world_validates_with_events(self) -> None:
        from erie.chronos import validate

        world = _hired_event(_world())
        assert validate(world).valid
        assert world.summary.total_events == 1

    def test_unknown_participant_rejected(self) -> None:
        from erie.chronos import canonical_event_id
        from erie.chronos.models import ChronosWorld, Event
        from erie.chronos.validation import validate_world

        world = _hired_event(_world())
        rogue = Event(
            event_id=canonical_event_id(
                world.world_id, "object_ghost", EventAction.JOINED, _acme(world), "2024"
            ),
            subject_id="object_ghost",
            action=EventAction.JOINED,
            object_id=_acme(world),
            when="2024",
            evidence=world.events[0].evidence,
            checksum=world.events[0].checksum,
        )
        invalid = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=world.objects,
            relationships=world.relationships,
            events=world.events + (rogue,),
            expansion_requests=world.expansion_requests,
            summary=world.summary,
        )
        result = validate_world(invalid)
        assert not result.valid
        assert any(i.code == "unknown_subject" for i in result.issues)

    def test_checksum_mismatch_rejected(self) -> None:
        from erie.chronos.models import Event
        from erie.chronos.validation import validate_event

        world = _hired_event(_world())
        event = world.events[0]
        bad = Event(
            event_id=event.event_id,
            subject_id=event.subject_id,
            action=event.action,
            object_id=event.object_id,
            when=event.when,
            evidence=event.evidence,
            maturity=event.maturity,
            checksum="0" * 64,
        )
        result = validate_event(bad)
        assert not result.valid
        assert any(i.code == "checksum_mismatch" for i in result.issues)

    def test_duplicate_event_ids_rejected(self) -> None:
        from erie.chronos.models import ChronosWorld
        from erie.chronos.validation import validate_world

        world = _hired_event(_world())
        duplicated = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=world.objects,
            relationships=world.relationships,
            events=world.events + world.events,
            expansion_requests=world.expansion_requests,
            summary=world.summary,
        )
        result = validate_world(duplicated)
        assert not result.valid
        assert any(i.code == "duplicate_event_id" for i in result.issues)


class TestGuards:
    def test_sealed_world_rejects(self) -> None:
        world = seal_world(_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            discover_event(
                world, _alice(world), EventAction.HIRED, _acme(world), evidence=("e1",)
            )

    def test_paused_world_rejects(self) -> None:
        world = pause_world(_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            discover_event(
                world, _alice(world), EventAction.HIRED, _acme(world), evidence=("e1",)
            )


class TestIntegration:
    def test_events_as_evidence_for_relationships(self) -> None:
        from erie.chronos.relationships import (
            RelationshipType,
            discover_relationship,
            relationships_between,
        )

        world = _hired_event(_world())

        # The event is the change — the evidence.
        event = world.events[0]
        assert event.action == EventAction.HIRED

        # The relationship is the state — a projection of event history.
        world = discover_relationship(
            world,
            _alice(world),
            _acme(world),
            RelationshipType.WORKS_FOR,
            (f"event {event.event_id}: alice hired by acme",),
        )
        between = relationships_between(world, _alice(world), _acme(world))
        assert len(between) == 1
        assert between[0].evidence[0].reference == (
            f"event {event.event_id}: alice hired by acme"
        )

        # The event ledger remains intact beneath the abstraction.
        assert world.summary.total_events == 1
        assert world.summary.total_relationships == 1

    def test_partial_event_resolves_over_time(self) -> None:
        world = _hired_event(_world(), when=PLACEHOLDER)
        event_id = world.events[0].event_id

        # At first only the fact is known: Alice hired by Acme, when unknown.
        assert unresolved_events(world, EventAction.HIRED)

        # Later evidence resolves the temporal reference in place.
        world = resolve_event_placeholder(
            world,
            event_id,
            EventField.WHEN,
            "2024-03-01",
            PlaceholderProvenance.EVIDENCE,
            "offer letter dated 2024-03-01",
        )
        assert unresolved_events(world) == ()
        assert world.events[0].when == "2024-03-01"
        assert world.events[0].event_id == event_id
