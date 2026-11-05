"""Tests for chronos knowledge evolution — states, rules, advancement, reawakening."""

from __future__ import annotations

import pytest

from erie.chronos import (
    MATURITY_MAX,
    activate_world,
    advance_maturity,
    begin_evolution,
    complete_investigation,
    create_world,
    derive_noun_registry,
    discover_nouns,
    get_object,
    lookup_noun,
    pause_world,
    retire_object,
    seal_world,
    stabilize,
    sync_nouns,
)
from erie.chronos.evolution import EvolutionReason
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.models import EvolutionState


def _world_with_object(key: str = "acme"):
    world = activate_world(create_world("acme"))
    from erie.chronos import admit_object

    return admit_object(world, key)


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


class TestBeginEvolution:
    def test_dormant_to_evolving(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        obj = get_object(world, obj_id)
        assert obj.evolution_state == EvolutionState.EVOLVING
        assert obj.evolution_generation == 1
        assert obj.maturity == 1
        assert obj.metadata["last_evolution_reason"] == "investigation"

    def test_discovered_nouns_start_dormant(self) -> None:
        world = sync_nouns(activate_world(create_world("acme")), discover_nouns("Acme Corporation."))
        obj = world.objects[0]
        assert obj.evolution_state == EvolutionState.DORMANT
        assert obj.evolution_generation == 0
        assert obj.advancement_count == 0
        assert obj.stable_runs == 0

    def test_already_evolving_is_noop(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        again = begin_evolution(world, obj_id, EvolutionReason.NEW_EVIDENCE)
        assert again is world
        assert get_object(again, obj_id).evolution_generation == 1

    def test_unknown_reason_rejected(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        with pytest.raises(ChronosCompositionError, match="reason"):
            begin_evolution(world, obj_id, "bogus")  # type: ignore[arg-type]

    def test_unknown_object(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            begin_evolution(
                _world_with_object(), "object_missing", EvolutionReason.INVESTIGATION
            )

    def test_retired_never_evolves(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = retire_object(world, obj_id)
        with pytest.raises(ChronosStateError, match="retired"):
            begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)

    def test_sealed_world_rejects_evolution(self) -> None:
        world = seal_world(_world_with_object())
        obj_id = _object_id(world, "acme")
        with pytest.raises(ChronosStateError, match="does not permit"):
            begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)

    def test_paused_world_rejects_evolution(self) -> None:
        world = pause_world(_world_with_object())
        obj_id = _object_id(world, "acme")
        with pytest.raises(ChronosStateError, match="does not permit"):
            begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)


class TestAdvanceMaturity:
    def test_advances_exactly_one_stage(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = advance_maturity(world, obj_id)
        obj = get_object(world, obj_id)
        assert obj.maturity == 2
        assert obj.advancement_count == 1
        assert obj.evolution_state == EvolutionState.EVOLVING

    def test_requires_evolving(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        with pytest.raises(ChronosStateError, match="must be evolving"):
            advance_maturity(world, obj_id)

    def test_never_skips_levels(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        for expected in range(2, MATURITY_MAX + 1):
            world = advance_maturity(world, obj_id)
            assert get_object(world, obj_id).maturity == expected

    def test_refuses_beyond_maximum(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        for _ in range(MATURITY_MAX - 1):
            world = advance_maturity(world, obj_id)
        assert get_object(world, obj_id).maturity == MATURITY_MAX
        with pytest.raises(ChronosStateError, match="maximum maturity"):
            advance_maturity(world, obj_id)


class TestStabilize:
    def test_evolving_to_stable(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = advance_maturity(world, obj_id)
        world = stabilize(world, obj_id)
        obj = get_object(world, obj_id)
        assert obj.evolution_state == EvolutionState.STABLE
        assert obj.stable_runs == 1
        assert obj.maturity == 2  # understanding preserved

    def test_requires_evolving(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        with pytest.raises(ChronosStateError, match="must be evolving"):
            stabilize(world, obj_id)


class TestCompleteInvestigation:
    def test_advances_then_stabilizes(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = complete_investigation(world, obj_id)
        obj = get_object(world, obj_id)
        assert obj.evolution_state == EvolutionState.STABLE
        assert obj.maturity == 2
        assert obj.advancement_count == 1
        assert obj.stable_runs == 1

    def test_without_advance(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = complete_investigation(world, obj_id, advance=False)
        obj = get_object(world, obj_id)
        assert obj.evolution_state == EvolutionState.STABLE
        assert obj.maturity == 1
        assert obj.advancement_count == 0

    def test_at_maximum_maturity_still_stabilizes(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        for _ in range(MATURITY_MAX - 1):
            world = advance_maturity(world, obj_id)
        world = complete_investigation(world, obj_id)
        obj = get_object(world, obj_id)
        assert obj.evolution_state == EvolutionState.STABLE
        assert obj.maturity == MATURITY_MAX
        assert obj.stable_runs == 1

    def test_requires_evolving(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        with pytest.raises(ChronosStateError, match="must be evolving"):
            complete_investigation(world, obj_id)


class TestReawakening:
    def test_stable_resumes_evolution(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = complete_investigation(world, obj_id)

        # New evidence justifies resuming — knowledge is never permanently complete.
        world = begin_evolution(world, obj_id, EvolutionReason.NEW_EVIDENCE)
        obj = get_object(world, obj_id)
        assert obj.evolution_state == EvolutionState.EVOLVING
        assert obj.evolution_generation == 2
        assert obj.maturity == 2  # all prior understanding preserved

        world = advance_maturity(world, obj_id)
        world = stabilize(world, obj_id)
        obj = get_object(world, obj_id)
        assert obj.maturity == 3
        assert obj.advancement_count == 2
        assert obj.stable_runs == 2

    def test_second_cycle_metrics_accumulate(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        for reason in (
            EvolutionReason.INVESTIGATION,
            EvolutionReason.SYNCHRONIZATION,
            EvolutionReason.CONTRADICTION,
        ):
            world = begin_evolution(world, obj_id, reason)
            world = complete_investigation(world, obj_id)
        obj = get_object(world, obj_id)
        assert obj.evolution_generation == 3
        assert obj.stable_runs == 3
        assert obj.advancement_count == 3
        assert obj.maturity == 4


class TestEvolutionIsNotContent:
    def test_evolution_never_bumps_version_or_checksum(self) -> None:
        world = _world_with_object()
        obj_id = _object_id(world, "acme")
        before = get_object(world, obj_id)
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = advance_maturity(world, obj_id)
        world = stabilize(world, obj_id)
        after = get_object(world, obj_id)
        assert after.version == before.version
        assert after.checksum == before.checksum
        assert len(after.changes) == len(before.changes)


class TestEvolutionInRegistry:
    def test_registry_records_evolution_state(self) -> None:
        world = sync_nouns(
            activate_world(create_world("acme")), discover_nouns("Acme Corporation.")
        )
        obj_id = _object_id(world, "acme corporation")
        world = begin_evolution(world, obj_id, EvolutionReason.INVESTIGATION)
        world = complete_investigation(world, obj_id)

        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert acme.evolution_state == EvolutionState.STABLE
        assert acme.advancement_count == 1
        assert acme.maturity == 2

        assert registry.summary.stable_nouns == 1
        assert registry.summary.dormant_nouns == 1  # "corporation" stays dormant
        assert registry.summary.evolving_nouns == 0
        assert registry.summary.total_advancements == 1
        assert registry.summary.evolution_distribution == (
            (EvolutionState.DORMANT, 1),
            (EvolutionState.EVOLVING, 0),
            (EvolutionState.STABLE, 1),
        )

    def test_mixed_evolution_states_in_registry(self) -> None:
        world = sync_nouns(
            activate_world(create_world("acme")),
            discover_nouns("Acme Corporation and the Acme Policy."),
        )
        acme_id = _object_id(world, "acme corporation")
        world = begin_evolution(world, acme_id, EvolutionReason.INVESTIGATION)
        world = stabilize(world, acme_id)

        registry = derive_noun_registry(world)
        assert registry.summary.stable_nouns == 1
        assert registry.summary.dormant_nouns >= 1


class TestEvolutionTransitions:
    def test_transition_table(self) -> None:
        from erie.chronos.validation import (
            EVOLUTION_STATE_TRANSITIONS,
            is_valid_evolution_state_transition,
        )

        assert set(EVOLUTION_STATE_TRANSITIONS) == set(EvolutionState)
        assert is_valid_evolution_state_transition(
            EvolutionState.DORMANT, EvolutionState.EVOLVING
        )
        assert is_valid_evolution_state_transition(
            EvolutionState.STABLE, EvolutionState.EVOLVING
        )
        assert is_valid_evolution_state_transition(
            EvolutionState.EVOLVING, EvolutionState.STABLE
        )
        assert not is_valid_evolution_state_transition(
            EvolutionState.DORMANT, EvolutionState.STABLE
        )
        assert not is_valid_evolution_state_transition(
            EvolutionState.STABLE, EvolutionState.DORMANT
        )
        assert not is_valid_evolution_state_transition(
            EvolutionState.EVOLVING, EvolutionState.DORMANT
        )
