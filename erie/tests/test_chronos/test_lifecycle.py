"""Tests for chronos lifecycle — worlds, objects, transitions, sync."""

from __future__ import annotations

import pytest

from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.lifecycle import (
    activate_world,
    admit_object,
    archive_world,
    change_object_state,
    change_world_state,
    create_world,
    derive_summary,
    get_object,
    mark_conflicted,
    mark_dirty,
    mark_synced,
    pause_world,
    record_occurrences,
    resolve_conflict,
    retire_object,
    seal_world,
    update_object,
    validate,
)
from erie.chronos.models import (
    ChangeKind,
    ObjectState,
    ObjectSyncState,
    WorldState,
)


def _active_world(name: str = "acme"):
    return activate_world(create_world(name))


class TestCreateWorld:
    def test_deterministic_identity(self) -> None:
        assert create_world("Acme").world_id == create_world("acme").world_id

    def test_name_normalized(self) -> None:
        assert create_world("  Acme Corp  ").world_name == "acme corp"

    def test_starts_created_and_empty(self) -> None:
        world = create_world("acme")
        assert world.state == WorldState.CREATED
        assert world.objects == ()
        assert world.summary.total_objects == 0
        assert validate(world).valid

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(ChronosCompositionError, match="world name"):
            create_world("")

    def test_rejects_none_name(self) -> None:
        with pytest.raises(ChronosCompositionError, match="world name"):
            create_world(None)  # type: ignore[arg-type]


class TestWorldLifecycle:
    def test_full_path(self) -> None:
        world = create_world("acme")
        world = activate_world(world)
        assert world.state == WorldState.ACTIVE
        world = pause_world(world)
        assert world.state == WorldState.PAUSED
        world = activate_world(world)
        assert world.state == WorldState.ACTIVE
        world = seal_world(world)
        assert world.state == WorldState.SEALED
        world = archive_world(world)
        assert world.state == WorldState.ARCHIVED
        assert validate(world).valid

    def test_created_can_archive(self) -> None:
        world = archive_world(create_world("acme"))
        assert world.state == WorldState.ARCHIVED

    def test_terminal_never_regressed(self) -> None:
        world = archive_world(_active_world())
        with pytest.raises(ChronosStateError, match="not a valid transition"):
            activate_world(world)

    def test_created_cannot_seal_directly(self) -> None:
        with pytest.raises(ChronosStateError, match="not a valid transition"):
            seal_world(create_world("acme"))

    def test_sealed_cannot_reactivate(self) -> None:
        world = seal_world(_active_world())
        with pytest.raises(ChronosStateError, match="not a valid transition"):
            activate_world(world)

    def test_generic_change_world_state(self) -> None:
        world = change_world_state(create_world("acme"), WorldState.ACTIVE)
        assert world.state == WorldState.ACTIVE

    def test_change_world_state_invalid(self) -> None:
        with pytest.raises(ChronosStateError):
            change_world_state(create_world("acme"), WorldState.PAUSED)


class TestAdmitObject:
    def test_admission(self) -> None:
        world = _active_world()
        world = admit_object(
            world, "Bakery", content="the bakery", description="Existence only."
        )
        obj = get_object(world, world.objects[0].object_id)
        assert obj.object_key == "bakery"
        assert obj.version == 1
        assert obj.state == ObjectState.ACTIVE
        assert obj.sync_state == ObjectSyncState.UNSYNCHRONIZED
        assert obj.changes[0].kind == ChangeKind.ADMITTED
        assert obj.changes[0].version == 1
        assert obj.checksum
        assert world.summary.total_objects == 1
        assert world.summary.unsynchronized_objects == 1
        assert validate(world).valid

    def test_deterministic_object_id(self) -> None:
        first = admit_object(_active_world(), "bakery")
        second = admit_object(_active_world(), "bakery")
        assert get_object(first, first.objects[0].object_id).object_id == get_object(
            second, second.objects[0].object_id
        ).object_id

    def test_duplicate_key_rejected(self) -> None:
        world = admit_object(_active_world(), "bakery")
        with pytest.raises(ChronosCompositionError, match="already exists"):
            admit_object(world, "Bakery")

    def test_empty_key_rejected(self) -> None:
        with pytest.raises(ChronosCompositionError, match="object key"):
            admit_object(_active_world(), "  ")

    def test_sealed_world_rejects_admission(self) -> None:
        world = seal_world(_active_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            admit_object(world, "bakery")

    def test_archived_world_rejects_admission(self) -> None:
        world = archive_world(_active_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            admit_object(world, "bakery")


class TestClassification:
    def test_admit_with_canonical_concept(self) -> None:
        from erie.chronos import canonical_concept_id

        world = admit_object(
            _active_world(), "bakery", concept=canonical_concept_id("organization")
        )
        obj = get_object(world, world.objects[0].object_id)
        assert obj.concept == canonical_concept_id("organization")
        assert validate(world).valid

    def test_admit_without_concept_is_unclassified(self) -> None:
        world = admit_object(_active_world(), "bakery")
        assert get_object(world, world.objects[0].object_id).concept == ""

    def test_admit_rejects_unknown_concept(self) -> None:
        with pytest.raises(ChronosCompositionError, match="canonical ontology concept"):
            admit_object(_active_world(), "bakery", concept="concept_missing")

    def test_concept_survives_updates(self) -> None:
        from erie.chronos import canonical_concept_id

        world = admit_object(
            _active_world(), "bakery", concept=canonical_concept_id("organization")
        )
        obj = get_object(world, world.objects[0].object_id)
        world = update_object(world, obj.object_id, "v2")
        assert get_object(world, obj.object_id).concept == canonical_concept_id(
            "organization"
        )

    def test_concept_survives_retirement(self) -> None:
        from erie.chronos import canonical_concept_id

        world = admit_object(
            _active_world(), "bakery", concept=canonical_concept_id("organization")
        )
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id)
        assert get_object(world, obj.object_id).concept == canonical_concept_id(
            "organization"
        )

    def test_admit_with_noun_fields(self) -> None:
        world = admit_object(
            _active_world(),
            "acme",
            display_name="Acme",
            occurrence_count=4,
            maturity=1,
        )
        obj = get_object(world, world.objects[0].object_id)
        assert obj.display_name == "Acme"
        assert obj.occurrence_count == 4
        assert obj.maturity == 1

    def test_admit_rejects_negative_occurrence_count(self) -> None:
        with pytest.raises(ChronosCompositionError, match="Occurrence count"):
            admit_object(_active_world(), "acme", occurrence_count=-1)

    def test_admit_rejects_maturity_below_one(self) -> None:
        with pytest.raises(ChronosCompositionError, match="Maturity"):
            admit_object(_active_world(), "acme", maturity=0)

    def test_admit_rejects_maturity_above_nine(self) -> None:
        with pytest.raises(ChronosCompositionError, match="Maturity"):
            admit_object(_active_world(), "acme", maturity=10)


class TestUpdateObject:
    def test_update_bumps_version_and_dirs(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = update_object(world, obj.object_id, "v2", note="Revised.")
        updated = get_object(world, obj.object_id)
        assert updated.version == 2
        assert updated.content == "v2"
        assert updated.checksum != obj.checksum
        assert updated.sync_state == ObjectSyncState.DIRTY
        assert updated.changes[-1].kind == ChangeKind.UPDATED
        assert updated.changes[-1].version == 2
        assert world.summary.dirty_objects == 1
        assert world.summary.total_versions == 2

    def test_identical_content_is_noop(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        unchanged = update_object(world, obj.object_id, "v1")
        assert unchanged is world
        assert unchanged.summary.total_versions == 1

    def test_update_unknown_object(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            update_object(_active_world(), "object_missing", "x")

    def test_retired_object_never_updated(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id)
        with pytest.raises(ChronosStateError, match="retired"):
            update_object(world, obj.object_id, "v2")

    def test_sealed_world_rejects_update(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        world = seal_world(world)
        obj = get_object(world, world.objects[0].object_id)
        with pytest.raises(ChronosStateError, match="does not permit"):
            update_object(world, obj.object_id, "v2")


class TestObjectState:
    def test_suspend_and_reactivate(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = change_object_state(world, obj.object_id, ObjectState.SUSPENDED)
        suspended = get_object(world, obj.object_id)
        assert suspended.state == ObjectState.SUSPENDED
        assert world.summary.suspended_objects == 1
        world = change_object_state(world, obj.object_id, ObjectState.ACTIVE)
        assert get_object(world, obj.object_id).state == ObjectState.ACTIVE

    def test_same_state_is_noop(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        assert change_object_state(world, obj.object_id, ObjectState.ACTIVE) is world

    def test_retired_never_regressed(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id)
        with pytest.raises(ChronosStateError, match="not a valid transition"):
            change_object_state(world, obj.object_id, ObjectState.ACTIVE)

    def test_suspension_is_not_a_content_change(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = change_object_state(world, obj.object_id, ObjectState.SUSPENDED)
        suspended = get_object(world, obj.object_id)
        assert suspended.version == 1
        assert len(suspended.changes) == 1


class TestRetireObject:
    def test_retirement(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id, note="Closed.")
        retired = get_object(world, obj.object_id)
        assert retired.state == ObjectState.RETIRED
        assert retired.changes[-1].kind == ChangeKind.RETIRED
        assert retired.changes[-1].version == 1
        assert world.summary.retired_objects == 1
        assert world.summary.total_objects == 1  # never deleted
        assert validate(world).valid

    def test_retirement_idempotent(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id)
        assert retire_object(world, obj.object_id) is world


class TestSynchronization:
    def test_mark_synced(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_synced(world, obj.object_id, note="Persisted.")
        synced = get_object(world, obj.object_id)
        assert synced.sync_state == ObjectSyncState.CLEAN
        assert synced.changes[-1].kind == ChangeKind.SYNCED
        assert synced.version == 1
        assert world.summary.clean_objects == 1

    def test_mark_synced_idempotent(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_synced(world, obj.object_id)
        assert mark_synced(world, obj.object_id) is world

    def test_update_after_sync_marks_dirty(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_synced(world, obj.object_id)
        world = update_object(world, obj.object_id, "v2")
        assert get_object(world, obj.object_id).sync_state == ObjectSyncState.DIRTY
        assert world.summary.dirty_objects == 1

    def test_mark_dirty(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_synced(world, obj.object_id)
        world = mark_dirty(world, obj.object_id)
        assert get_object(world, obj.object_id).sync_state == ObjectSyncState.DIRTY

    def test_mark_conflicted(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_conflicted(world, obj.object_id)
        assert get_object(world, obj.object_id).sync_state == ObjectSyncState.CONFLICTED
        assert world.summary.conflicted_objects == 1

    def test_resolve_conflict(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_conflicted(world, obj.object_id)
        world = resolve_conflict(world, obj.object_id, "resolved", note="Kept ours.")
        resolved = get_object(world, obj.object_id)
        assert resolved.sync_state == ObjectSyncState.CLEAN
        assert resolved.version == 2
        assert resolved.content == "resolved"
        assert resolved.changes[-1].kind == ChangeKind.CONFLICT_RESOLVED
        assert resolved.changes[-1].version == 2

    def test_resolve_conflict_preserves_fields(self) -> None:
        # Conflict resolution must only replace content/version/sync state;
        # all other knowledge must survive (occurrence, maturity, evidence,
        # display name, evolution/materialization state).
        world = admit_object(
            _active_world(), "project alpha",
            display_name="Project Alpha",
            occurrence_count=7,
            maturity=3,
            evidence_count=5,
            content="v1",
        )
        obj = get_object(world, world.objects[0].object_id)
        world = mark_conflicted(world, obj.object_id)
        world = resolve_conflict(world, obj.object_id, "resolved")
        resolved = get_object(world, obj.object_id)
        assert resolved.display_name == "Project Alpha"
        assert resolved.occurrence_count == 7
        assert resolved.maturity == 3
        assert resolved.evidence_count == 5
        assert resolved.content == "resolved"
        assert resolved.sync_state == ObjectSyncState.CLEAN

    def test_resolve_requires_conflict(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        with pytest.raises(ChronosStateError, match="not conflicted"):
            resolve_conflict(world, obj.object_id, "x")

    def test_conflicted_cannot_mark_dirty(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_conflicted(world, obj.object_id)
        with pytest.raises(ChronosStateError, match="not a valid transition"):
            mark_dirty(world, obj.object_id)

    def test_retired_never_syncs(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id)
        with pytest.raises(ChronosStateError, match="retired"):
            mark_synced(world, obj.object_id)

    def test_paused_world_allows_sync_but_not_knowledge(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = pause_world(world)
        world = mark_synced(world, obj.object_id)
        assert get_object(world, obj.object_id).sync_state == ObjectSyncState.CLEAN
        with pytest.raises(ChronosStateError, match="does not permit"):
            admit_object(world, "flour")

    def test_sealed_world_rejects_sync(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        world = seal_world(world)
        with pytest.raises(ChronosStateError, match="does not permit"):
            mark_synced(world, obj.object_id)


class TestRecordOccurrences:
    def test_increments_count(self) -> None:
        world = admit_object(_active_world(), "acme", occurrence_count=1)
        obj = get_object(world, world.objects[0].object_id)
        world = record_occurrences(world, obj.object_id, 2)
        counted = get_object(world, obj.object_id)
        assert counted.occurrence_count == 3

    def test_counting_is_not_a_content_change(self) -> None:
        world = admit_object(_active_world(), "acme", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = record_occurrences(world, obj.object_id, 1)
        counted = get_object(world, obj.object_id)
        assert counted.version == 1
        assert counted.checksum == obj.checksum
        assert counted.sync_state == obj.sync_state
        assert len(counted.changes) == len(obj.changes)

    def test_zero_delta_is_noop(self) -> None:
        world = admit_object(_active_world(), "acme", occurrence_count=1)
        obj = get_object(world, world.objects[0].object_id)
        assert record_occurrences(world, obj.object_id, 0) is world

    def test_rejects_negative_delta(self) -> None:
        world = admit_object(_active_world(), "acme")
        obj = get_object(world, world.objects[0].object_id)
        with pytest.raises(ChronosCompositionError, match="non-negative"):
            record_occurrences(world, obj.object_id, -1)

    def test_unknown_object(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            record_occurrences(_active_world(), "object_missing", 1)

    def test_retired_object_never_counts(self) -> None:
        world = admit_object(_active_world(), "acme")
        obj = get_object(world, world.objects[0].object_id)
        world = retire_object(world, obj.object_id)
        with pytest.raises(ChronosStateError, match="retired"):
            record_occurrences(world, obj.object_id, 1)

    def test_sealed_world_rejects_counting(self) -> None:
        world = admit_object(_active_world(), "acme")
        obj = get_object(world, world.objects[0].object_id)
        world = seal_world(world)
        with pytest.raises(ChronosStateError, match="does not permit"):
            record_occurrences(world, obj.object_id, 1)


class TestReads:
    def test_get_object(self) -> None:
        world = admit_object(_active_world(), "bakery")
        obj = get_object(world, world.objects[0].object_id)
        assert get_object(world, obj.object_id) == obj

    def test_get_object_not_found(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            get_object(_active_world(), "object_missing")

    def test_derive_summary(self) -> None:
        world = admit_object(_active_world(), "bakery", content="v1")
        obj = get_object(world, world.objects[0].object_id)
        world = mark_synced(world, obj.object_id)
        world = update_object(world, obj.object_id, "v2")
        summary = derive_summary(world)
        assert summary == world.summary
        assert summary.total_objects == 1
        assert summary.clean_objects == 0
        assert summary.dirty_objects == 1
        assert summary.total_versions == 2
