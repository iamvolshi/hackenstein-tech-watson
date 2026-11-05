"""Tests for chronos demand-driven expansion — requests, queue, one-step advancement."""

from __future__ import annotations

import pytest

from erie.chronos import (
    MATURITY_MAX,
    activate_world,
    advance_maturity,
    create_world,
    dematerialize,
    derive_noun_registry,
    discover_nouns,
    expand,
    get_object,
    lookup_noun,
    materialize,
    pause_world,
    process_expansion_queue,
    retire_object,
    seal_world,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.models import (
    EvolutionState,
    ExpansionReason,
    MaterializationState,
)


def _world(content: str = "Acme Corporation."):
    world = activate_world(create_world("acme"))
    world = sync_nouns(world, discover_nouns(content))
    return world


def _materialized_world(content: str = "Acme Corporation."):
    from erie.chronos.materialization import MaterializationReason

    world = _world(content)
    for obj in world.objects:
        world = materialize(world, obj.object_id, MaterializationReason.DEMAND)
    return world


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


def _acme_id(world) -> str:
    return _object_id(world, "acme corporation")


class TestExpand:
    def test_enqueues_request(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        assert world.summary.pending_expansions == 1
        request = world.expansion_requests[0]
        assert request.object_id == acme_id
        assert request.reason == ExpansionReason.INVESTIGATION
        assert request.request_id.startswith("request_")

    def test_default_reason_is_investigation(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        assert world.expansion_requests[0].reason == ExpansionReason.INVESTIGATION

    def test_idempotent(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        again = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        assert again is world
        assert world.summary.pending_expansions == 1

    def test_different_reasons_do_not_collapse(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        world = expand(world, acme_id, ExpansionReason.SYNCHRONIZATION)
        assert world.summary.pending_expansions == 2

    def test_unknown_reason_rejected(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        with pytest.raises(ChronosCompositionError, match="reason"):
            expand(world, acme_id, "bogus")  # type: ignore[arg-type]

    def test_unknown_object(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            expand(_materialized_world(), "object_missing")

    def test_existence_only_cannot_expand(self) -> None:
        world = _world()
        acme_id = _acme_id(world)
        with pytest.raises(ChronosStateError, match="not materialized"):
            expand(world, acme_id)

    def test_retired_cannot_expand(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = retire_object(world, acme_id)
        with pytest.raises(ChronosStateError, match="retired"):
            expand(world, acme_id)

    def test_already_evolving_cannot_expand(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = _begin_evolution(world, acme_id)
        with pytest.raises(ChronosStateError, match="already evolving"):
            expand(world, acme_id)

    def test_maturity_nine_cannot_expand(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = _begin_evolution(world, acme_id)
        for _ in range(MATURITY_MAX - 1):
            world = advance_maturity(world, acme_id)
        world = _stabilize(world, acme_id)
        with pytest.raises(ChronosStateError, match="maturity 9"):
            expand(world, acme_id)

    def test_paused_world_allows_scheduling(self) -> None:
        world = pause_world(_materialized_world())
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        assert world.summary.pending_expansions == 1

    def test_sealed_world_rejects_scheduling(self) -> None:
        world = seal_world(_materialized_world())
        acme_id = _acme_id(world)
        with pytest.raises(ChronosStateError, match="does not permit"):
            expand(world, acme_id)


def _begin_evolution(world, object_id: str):
    from erie.chronos.evolution import EvolutionReason as ER
    from erie.chronos.evolution import begin_evolution

    return begin_evolution(world, object_id, ER.INVESTIGATION)


def _stabilize(world, object_id: str):
    from erie.chronos.evolution import stabilize

    return stabilize(world, object_id)


class TestProcessExpansionQueue:
    def test_one_step_advancement_then_stabilize(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        assert get_object(world, acme_id).maturity == 1
        world = process_expansion_queue(world)
        obj = get_object(world, acme_id)
        assert obj.maturity == 2  # exactly one step, never 1 -> 6
        assert obj.evolution_state == EvolutionState.STABLE
        assert obj.advancement_count == 1
        assert obj.stable_runs == 1
        assert obj.evolution_generation == 1
        assert world.summary.pending_expansions == 0
        assert world.expansion_requests == ()

    def test_never_skips_levels(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        for _ in range(MATURITY_MAX - 1):
            world = expand(world, acme_id)
            world = process_expansion_queue(world)
        obj = get_object(world, acme_id)
        assert obj.maturity == MATURITY_MAX
        # At maximum maturity no further expansion is scheduled.
        with pytest.raises(ChronosStateError, match="maturity 9"):
            expand(world, acme_id)

    def test_fifo_order(self) -> None:
        world = _materialized_world("Acme Corporation and the Acme Policy.")
        acme_id = _object_id(world, "acme corporation")
        policy_id = _object_id(world, "acme policy")
        world = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        world = expand(world, policy_id, ExpansionReason.INVESTIGATION)
        world = process_expansion_queue(world)
        assert get_object(world, acme_id).maturity == 2
        assert get_object(world, policy_id).maturity == 2

    def test_stable_object_reawakens(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        world = process_expansion_queue(world)
        # Second investigation continues from where the first stopped.
        world = expand(world, acme_id)
        world = process_expansion_queue(world)
        obj = get_object(world, acme_id)
        assert obj.maturity == 3
        assert obj.evolution_generation == 2
        assert obj.stable_runs == 2

    def test_ineligible_request_dropped(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        world = dematerialize(world, acme_id)  # becomes ineligible after scheduling
        world = process_expansion_queue(world)
        obj = get_object(world, acme_id)
        assert obj.maturity == 1  # not expanded
        assert world.summary.pending_expansions == 0  # request dropped

    def test_missing_object_request_dropped(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        # Simulate a request whose object disappeared (removed manually).
        from erie.chronos.lifecycle import _finalize, _rebuild_world
        from erie.chronos.models import ChronosWorld

        pruned = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=(),
            expansion_requests=world.expansion_requests,
            metadata=world.metadata,
            schema_version=world.schema_version,
        )
        pruned = _finalize(_rebuild_world(pruned))
        processed = process_expansion_queue(pruned)
        assert processed.summary.pending_expansions == 0

    def test_empty_queue_is_noop(self) -> None:
        world = _materialized_world()
        assert process_expansion_queue(world) is world

    def test_paused_world_rejects_processing(self) -> None:
        world = pause_world(_materialized_world())
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        with pytest.raises(ChronosStateError, match="does not permit"):
            process_expansion_queue(world)

    def test_sealed_world_rejects_processing(self) -> None:
        world = seal_world(_materialized_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            process_expansion_queue(world)


class TestExpansionProvenance:
    def test_reason_recorded_on_object(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id, ExpansionReason.SYNCHRONIZATION)
        world = process_expansion_queue(world)
        obj = get_object(world, acme_id)
        assert obj.metadata["last_evolution_reason"] == "synchronization"

    def test_queue_persists_in_world(self) -> None:
        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id, ExpansionReason.NEIGHBOR_EVOLUTION)
        # Persistence boundary: the world carries its queue.
        from erie.chronos import get_world, upsert_world

        class _MemoryRepo:
            def __init__(self) -> None:
                self.worlds: dict[str, object] = {}

            def get_world(self, world_id: str):
                return self.worlds.get(world_id)

            def upsert_world(self, w):
                self.worlds[w.world_id] = w
                return w

            def get_object(self, world_id: str, object_id: str):
                return None

        repo = _MemoryRepo()
        upsert_world(repo, world)
        loaded = get_world(repo, world.world_id)
        assert loaded is not None
        assert loaded.summary.pending_expansions == 1
        assert loaded.expansion_requests[0].reason == ExpansionReason.NEIGHBOR_EVOLUTION


class TestExpansionValidation:
    def test_world_validates_with_queue(self) -> None:
        from erie.chronos import validate

        world = _materialized_world()
        acme_id = _acme_id(world)
        world = expand(world, acme_id)
        assert validate(world).valid

    def test_duplicate_queue_entries_invalid(self) -> None:
        from erie.chronos import canonical_request_id
        from erie.chronos.models import ChronosWorld, ExpansionRequest
        from erie.chronos.validation import validate_world

        world = _materialized_world()
        acme_id = _acme_id(world)
        request = ExpansionRequest(
            request_id=canonical_request_id(
                world.world_id, acme_id, ExpansionReason.INVESTIGATION
            ),
            object_id=acme_id,
            reason=ExpansionReason.INVESTIGATION,
        )
        duplicated = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=world.objects,
            expansion_requests=(request, request),
            summary=world.summary,
        )
        result = validate_world(duplicated)
        assert not result.valid
        assert any(i.code == "duplicate_request_id" for i in result.issues)

    def test_summary_pending_count(self) -> None:
        world = _materialized_world("Acme Corporation and the Acme Policy.")
        world = expand(world, _object_id(world, "acme corporation"))
        world = expand(world, _object_id(world, "acme policy"))
        assert world.summary.pending_expansions == 2
        registry = derive_noun_registry(world)  # registry unaffected by queue
        assert registry.summary.total_nouns == world.summary.total_objects


class TestIntegration:
    def test_coevolution_loop(self) -> None:

        world = _world("Acme Corporation runs the Enterprise Portal.")
        acme_id = _acme_id(world)
        portal_id = _object_id(world, "enterprise portal")

        # Materialize both (demand).
        from erie.chronos.materialization import MaterializationReason

        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        world = materialize(world, portal_id, MaterializationReason.DEMAND)

        # An investigation of Acme schedules and completes one step.
        world = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        world = process_expansion_queue(world)
        acme = lookup_noun(derive_noun_registry(world), "acme corporation")
        assert acme.maturity == 2
        assert acme.evolution_state == EvolutionState.STABLE
        assert acme.materialization_state == MaterializationState.MATERIALIZED

        # A later investigation continues from there — Chronos got smarter.
        world = expand(world, acme_id, ExpansionReason.INVESTIGATION)
        world = process_expansion_queue(world)
        acme = lookup_noun(derive_noun_registry(world), "acme corporation")
        assert acme.maturity == 3
        assert acme.advancement_count == 2

        # The portal stayed at existence-level depth until demanded.
        portal = lookup_noun(derive_noun_registry(world), "enterprise portal")
        assert portal.maturity == 1
