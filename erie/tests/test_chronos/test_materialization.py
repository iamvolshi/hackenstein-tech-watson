"""Tests for chronos knowledge materialization — existence, promotion, reversal."""

from __future__ import annotations

import pytest

from erie.chronos import (
    activate_world,
    create_world,
    dematerialize,
    derive_noun_registry,
    discover_nouns,
    get_object,
    lookup_noun,
    materialize,
    pause_world,
    qualify_for_materialization,
    retire_object,
    seal_world,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.materialization import MaterializationReason
from erie.chronos.models import MaterializationState


def _active_world(content: str = "Acme Corporation runs the Enterprise Portal."):
    world = activate_world(create_world("acme"))
    return sync_nouns(world, discover_nouns(content))


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


class TestExistenceLayer:
    def test_discovered_objects_are_existence_only(self) -> None:
        world = _active_world()
        for obj in world.objects:
            assert obj.materialization_state == MaterializationState.EXISTENCE_ONLY
            assert obj.materialization_reason == ""

    def test_existence_layer_preserves_required_fields(self) -> None:
        world = _active_world()
        registry = derive_noun_registry(world)
        for entry in registry.entries:
            assert entry.noun_id.startswith("object_")
            assert entry.canonical_name
            assert entry.occurrence_count >= 1
            assert entry.evidence_count == 1
            assert entry.maturity == 1
            assert entry.sync_state
        assert registry.summary.total_nouns == world.summary.total_objects

    def test_evidence_count_increments_per_observation(self) -> None:
        world = _active_world("Acme Corporation.")
        acme_id = _object_id(world, "acme corporation")
        assert get_object(world, acme_id).evidence_count == 1
        world = sync_nouns(
            world, discover_nouns("Acme Corporation and Acme Corporation again.")
        )
        assert get_object(world, acme_id).evidence_count == 2
        # Identical re-synchronization adds no evidence.
        world = sync_nouns(
            world, discover_nouns("Acme Corporation and Acme Corporation again.")
        )
        assert get_object(world, acme_id).evidence_count == 2


class TestMaterialize:
    def test_demand_promotion(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        obj = get_object(world, acme_id)
        assert obj.materialization_state == MaterializationState.MATERIALIZED
        assert obj.materialization_reason == "demand"

    def test_idempotent(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        again = materialize(world, acme_id, MaterializationReason.PROMINENCE)
        assert again is world
        obj = get_object(world, acme_id)
        assert obj.materialization_reason == "demand"  # provenance preserved

    def test_preserves_identity_and_knowledge(self) -> None:
        world = _active_world("Acme Corporation runs the Enterprise Portal.")
        acme_id = _object_id(world, "acme corporation")
        before = get_object(world, acme_id)
        before_total = world.summary.total_objects
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        after = get_object(world, acme_id)
        assert after.object_id == before.object_id
        assert after.object_key == before.object_key
        assert after.concept == before.concept
        assert after.maturity == before.maturity
        assert after.occurrence_count == before.occurrence_count
        assert after.evidence_count == before.evidence_count
        assert world.summary.total_objects == before_total

    def test_materialization_is_not_content(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        before = get_object(world, acme_id)
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        after = get_object(world, acme_id)
        assert after.version == before.version
        assert after.checksum == before.checksum
        assert len(after.changes) == len(before.changes)

    def test_unknown_reason_rejected(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        with pytest.raises(ChronosCompositionError, match="reason"):
            materialize(world, acme_id, "bogus")  # type: ignore[arg-type]

    def test_unknown_object(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            materialize(
                _active_world(), "object_missing", MaterializationReason.DEMAND
            )

    def test_retired_never_materializes(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        world = retire_object(world, acme_id)
        with pytest.raises(ChronosStateError, match="retired"):
            materialize(world, acme_id, MaterializationReason.DEMAND)

    def test_sealed_world_rejects(self) -> None:
        world = seal_world(_active_world())
        acme_id = _object_id(world, "acme corporation")
        with pytest.raises(ChronosStateError, match="does not permit"):
            materialize(world, acme_id, MaterializationReason.DEMAND)

    def test_paused_world_rejects(self) -> None:
        world = pause_world(_active_world())
        acme_id = _object_id(world, "acme corporation")
        with pytest.raises(ChronosStateError, match="does not permit"):
            materialize(world, acme_id, MaterializationReason.DEMAND)


class TestDematerialize:
    def test_reversible(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        world = dematerialize(world, acme_id)
        obj = get_object(world, acme_id)
        assert obj.materialization_state == MaterializationState.EXISTENCE_ONLY
        assert obj.materialization_reason == ""
        assert obj.object_id == acme_id  # identity preserved

    def test_existence_only_is_noop(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        assert dematerialize(world, acme_id) is world

    def test_rematerialize_sets_new_provenance(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        world = dematerialize(world, acme_id)
        world = materialize(world, acme_id, MaterializationReason.DISTINCTIVENESS)
        assert get_object(world, acme_id).materialization_reason == "distinctiveness"

    def test_dematerialize_preserves_accumulated_knowledge(self) -> None:
        world = _active_world("Acme Corporation runs the Enterprise Portal.")
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        world = dematerialize(world, acme_id)
        obj = get_object(world, acme_id)
        assert obj.maturity == 1
        assert obj.occurrence_count >= 1
        assert obj.concept


class TestQualification:
    def test_prominence_threshold(self) -> None:
        world = _active_world("Acme Corporation and Acme Corporation again.")
        acme_id = _object_id(world, "acme corporation")
        assert get_object(world, acme_id).occurrence_count == 2
        assert qualify_for_materialization(world, acme_id, prominence=2)
        assert not qualify_for_materialization(world, acme_id, prominence=3)

    def test_distinctiveness_threshold(self) -> None:
        world = _active_world("Acme Corporation.")
        acme_id = _object_id(world, "acme corporation")
        assert get_object(world, acme_id).evidence_count == 1
        assert qualify_for_materialization(world, acme_id, distinctiveness=1)
        assert not qualify_for_materialization(world, acme_id, distinctiveness=2)

    def test_combined_thresholds(self) -> None:
        world = _active_world("Acme Corporation.")
        acme_id = _object_id(world, "acme corporation")
        assert qualify_for_materialization(
            world, acme_id, prominence=1, distinctiveness=1
        )
        assert not qualify_for_materialization(
            world, acme_id, prominence=5, distinctiveness=1
        )

    def test_requires_at_least_one_threshold(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        with pytest.raises(ChronosCompositionError, match="threshold"):
            qualify_for_materialization(world, acme_id)

    def test_rejects_invalid_thresholds(self) -> None:
        world = _active_world()
        acme_id = _object_id(world, "acme corporation")
        with pytest.raises(ChronosCompositionError, match=">= 1"):
            qualify_for_materialization(world, acme_id, prominence=0)
        with pytest.raises(ChronosCompositionError, match=">= 1"):
            qualify_for_materialization(world, acme_id, distinctiveness=0)

    def test_independent_of_ontology_classification(self) -> None:
        world = _active_world()
        # "portal" is classified (system); "enterprise" is unclassified.
        portal_id = _object_id(world, "portal")
        enterprise_id = _object_id(world, "enterprise")
        assert qualify_for_materialization(world, portal_id, prominence=1)
        assert qualify_for_materialization(world, enterprise_id, prominence=1)

    def test_unknown_object(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            qualify_for_materialization(_active_world(), "object_missing", prominence=1)


class TestSyncCompatibility:
    def test_sync_preserves_materialization_state(self) -> None:
        world = _active_world("Acme Corporation.")
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        world = sync_nouns(
            world, discover_nouns("Acme Corporation and Acme Corporation again.")
        )
        obj = get_object(world, acme_id)
        assert obj.materialization_state == MaterializationState.MATERIALIZED
        assert obj.materialization_reason == "demand"
        assert obj.evidence_count == 2

    def test_new_nouns_are_existence_only(self) -> None:
        world = _active_world("Acme Corporation.")
        world = sync_nouns(world, discover_nouns("The Acme Policy is here."))
        policy = get_object(world, _object_id(world, "acme policy"))
        assert policy.materialization_state == MaterializationState.EXISTENCE_ONLY


class TestMaterializationInRegistry:
    def test_registry_records_materialization(self) -> None:
        world = _active_world("Acme Corporation.")
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.PROMINENCE)
        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert acme.materialization_state == MaterializationState.MATERIALIZED
        assert acme.materialization_reason == "prominence"
        assert acme.evidence_count == 1
        assert registry.summary.materialized_nouns == 1
        assert registry.summary.existence_only_nouns == 1
        assert registry.summary.total_evidence == 2
        assert registry.summary.materialization_distribution == (
            (MaterializationState.EXISTENCE_ONLY, 1),
            (MaterializationState.MATERIALIZED, 1),
        )


class TestMaterializationTransitions:
    def test_transition_table(self) -> None:
        from erie.chronos.validation import (
            MATERIALIZATION_STATE_TRANSITIONS,
            is_valid_materialization_state_transition,
        )

        assert set(MATERIALIZATION_STATE_TRANSITIONS) == set(MaterializationState)
        assert is_valid_materialization_state_transition(
            MaterializationState.EXISTENCE_ONLY, MaterializationState.MATERIALIZED
        )
        assert is_valid_materialization_state_transition(
            MaterializationState.MATERIALIZED, MaterializationState.EXISTENCE_ONLY
        )
        assert not is_valid_materialization_state_transition(
            MaterializationState.EXISTENCE_ONLY, MaterializationState.EXISTENCE_ONLY
        )
