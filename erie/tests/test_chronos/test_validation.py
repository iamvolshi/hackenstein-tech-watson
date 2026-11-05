"""Tests for chronos validation — invariants, transitions, consistency."""

from __future__ import annotations

from dataclasses import replace

from erie.chronos.identity import (
    canonical_change_id,
    canonical_object_id,
    canonical_world_id,
)
from erie.chronos.lifecycle import (
    activate_world,
    admit_object,
    create_world,
    mark_synced,
    retire_object,
    update_object,
)
from erie.chronos.models import (
    ChangeKind,
    ChangeRecord,
    ChronosObjectIdentity,
    ChronosSummary,
    ChronosWorld,
    ChronosWorldIdentity,
    KnowledgeObject,
    NounRecord,
    NounRegistry,
    ObjectState,
    ObjectSyncState,
    WorldState,
)
from erie.chronos.validation import (
    OBJECT_STATE_TRANSITIONS,
    SYNC_STATE_TRANSITIONS,
    WORLD_STATE_TRANSITIONS,
    compute_summary,
    is_valid_object_state_transition,
    is_valid_sync_state_transition,
    is_valid_world_state_transition,
    validate_change_record,
    validate_chronos_summary,
    validate_knowledge_object,
    validate_noun_record,
    validate_noun_registry,
    validate_object_identity,
    validate_state_transition,
    validate_world,
    validate_world_identity,
)


def _build_world():
    world = create_world("acme")
    world = activate_world(world)
    world = admit_object(world, "bakery", content="the bakery")
    return world


class TestTransitions:
    def test_world_valid_paths(self) -> None:
        assert is_valid_world_state_transition(WorldState.CREATED, WorldState.ACTIVE)
        assert is_valid_world_state_transition(WorldState.CREATED, WorldState.ARCHIVED)
        assert is_valid_world_state_transition(WorldState.ACTIVE, WorldState.PAUSED)
        assert is_valid_world_state_transition(WorldState.ACTIVE, WorldState.SEALED)
        assert is_valid_world_state_transition(WorldState.PAUSED, WorldState.ACTIVE)
        assert is_valid_world_state_transition(WorldState.SEALED, WorldState.ARCHIVED)

    def test_world_invalid_paths(self) -> None:
        assert not is_valid_world_state_transition(WorldState.CREATED, WorldState.SEALED)
        assert not is_valid_world_state_transition(WorldState.ARCHIVED, WorldState.ACTIVE)
        assert not is_valid_world_state_transition(WorldState.SEALED, WorldState.ACTIVE)
        assert not is_valid_world_state_transition(WorldState.ARCHIVED, WorldState.ARCHIVED)

    def test_object_valid_paths(self) -> None:
        assert is_valid_object_state_transition(ObjectState.ACTIVE, ObjectState.SUSPENDED)
        assert is_valid_object_state_transition(ObjectState.ACTIVE, ObjectState.RETIRED)
        assert is_valid_object_state_transition(ObjectState.SUSPENDED, ObjectState.ACTIVE)
        assert is_valid_object_state_transition(ObjectState.SUSPENDED, ObjectState.RETIRED)

    def test_object_terminal_never_regressed(self) -> None:
        assert not is_valid_object_state_transition(ObjectState.RETIRED, ObjectState.ACTIVE)
        assert not is_valid_object_state_transition(ObjectState.RETIRED, ObjectState.SUSPENDED)
        assert not is_valid_object_state_transition(ObjectState.RETIRED, ObjectState.RETIRED)

    def test_sync_valid_paths(self) -> None:
        assert is_valid_sync_state_transition(
            ObjectSyncState.UNSYNCHRONIZED, ObjectSyncState.CLEAN
        )
        assert is_valid_sync_state_transition(
            ObjectSyncState.UNSYNCHRONIZED, ObjectSyncState.DIRTY
        )
        assert is_valid_sync_state_transition(
            ObjectSyncState.CLEAN, ObjectSyncState.DIRTY
        )
        assert is_valid_sync_state_transition(
            ObjectSyncState.DIRTY, ObjectSyncState.CLEAN
        )
        assert is_valid_sync_state_transition(
            ObjectSyncState.CONFLICTED, ObjectSyncState.CLEAN
        )

    def test_sync_invalid_paths(self) -> None:
        assert not is_valid_sync_state_transition(
            ObjectSyncState.CLEAN, ObjectSyncState.UNSYNCHRONIZED
        )
        assert not is_valid_sync_state_transition(
            ObjectSyncState.CONFLICTED, ObjectSyncState.DIRTY
        )
        assert not is_valid_sync_state_transition(
            ObjectSyncState.DIRTY, ObjectSyncState.UNSYNCHRONIZED
        )

    def test_validate_state_transition_unknown(self) -> None:
        result = validate_state_transition(
            "bogus", WorldState.ACTIVE, transitions=WORLD_STATE_TRANSITIONS
        )
        assert not result.valid

    def test_transition_tables_complete(self) -> None:
        assert set(WORLD_STATE_TRANSITIONS) == set(WorldState)
        assert set(OBJECT_STATE_TRANSITIONS) == set(ObjectState)
        assert set(SYNC_STATE_TRANSITIONS) == set(ObjectSyncState)


class TestWorldIdentityValidation:
    def test_valid(self) -> None:
        identity = ChronosWorldIdentity(
            world_id=canonical_world_id("acme"), world_name="acme"
        )
        assert validate_world_identity(identity).valid

    def test_mismatch(self) -> None:
        identity = ChronosWorldIdentity(world_id="world_wrong", world_name="acme")
        result = validate_world_identity(identity)
        assert not result.valid
        assert any(i.code == "world_id_mismatch" for i in result.issues)

    def test_wrong_prefix(self) -> None:
        identity = ChronosWorldIdentity(world_id="memory_abc", world_name="acme")
        assert not validate_world_identity(identity).valid

    def test_none(self) -> None:
        assert not validate_world_identity(None).valid


class TestObjectIdentityValidation:
    def test_valid(self) -> None:
        world_id = canonical_world_id("acme")
        identity = ChronosObjectIdentity(
            world_id=world_id,
            object_id=canonical_object_id(world_id, "bakery"),
            object_key="bakery",
        )
        assert validate_object_identity(identity).valid

    def test_mismatch(self) -> None:
        world_id = canonical_world_id("acme")
        identity = ChronosObjectIdentity(
            world_id=world_id, object_id="object_wrong", object_key="bakery"
        )
        result = validate_object_identity(identity)
        assert not result.valid
        assert any(i.code == "object_id_mismatch" for i in result.issues)

    def test_none(self) -> None:
        assert not validate_object_identity(None).valid


class TestChangeRecordValidation:
    def test_valid(self) -> None:
        obj = _build_world().objects[0]
        record = ChangeRecord(
            change_id=canonical_change_id(obj.object_id, 1, ChangeKind.ADMITTED),
            object_id=obj.object_id,
            version=1,
            kind=ChangeKind.ADMITTED,
        )
        assert validate_change_record(record).valid

    def test_id_mismatch(self) -> None:
        obj = _build_world().objects[0]
        record = ChangeRecord(
            change_id="change_wrong",
            object_id=obj.object_id,
            version=1,
            kind=ChangeKind.ADMITTED,
        )
        result = validate_change_record(record)
        assert not result.valid
        assert any(i.code == "change_id_mismatch" for i in result.issues)

    def test_none(self) -> None:
        assert not validate_change_record(None).valid


class TestKnowledgeObjectValidation:
    def test_valid(self) -> None:
        obj = _build_world().objects[0]
        assert validate_knowledge_object(obj).valid

    def test_checksum_mismatch(self) -> None:
        obj = _build_world().objects[0]
        corrupted = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            content="different content",
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
        )
        result = validate_knowledge_object(corrupted)
        assert not result.valid
        assert any(i.code == "checksum_mismatch" for i in result.issues)

    def test_first_change_must_be_admission(self) -> None:
        obj = _build_world().objects[0]
        record = ChangeRecord(
            change_id=canonical_change_id(obj.object_id, 1, ChangeKind.SYNCED),
            object_id=obj.object_id,
            version=1,
            kind=ChangeKind.SYNCED,
        )
        bad = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=(record,),
        )
        result = validate_knowledge_object(bad)
        assert not result.valid
        assert any(i.code == "invalid_first_change" for i in result.issues)

    def test_version_history_mismatch(self) -> None:
        obj = _build_world().objects[0]
        result = validate_knowledge_object(obj)
        assert result.valid
        missing = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            content=obj.content,
            checksum=obj.checksum,
            version=2,
            changes=obj.changes,
        )
        assert not validate_knowledge_object(missing).valid

    def test_missing_history(self) -> None:
        obj = _build_world().objects[0]
        bare = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            content=obj.content,
            checksum=obj.checksum,
        )
        result = validate_knowledge_object(bare)
        assert not result.valid
        assert any(i.code == "missing_changes" for i in result.issues)

    def test_change_object_mismatch(self) -> None:
        obj = _build_world().objects[0]
        record = ChangeRecord(
            change_id=canonical_change_id("object_other", 1, ChangeKind.ADMITTED),
            object_id="object_other",
            version=1,
            kind=ChangeKind.ADMITTED,
        )
        bad = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=(record,),
        )
        assert not validate_knowledge_object(bad).valid

    def test_unknown_concept_rejected(self) -> None:
        obj = _build_world().objects[0]
        bad = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            concept="concept_missing",
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
        )
        result = validate_knowledge_object(bad)
        assert not result.valid
        assert any(i.code == "unknown_concept" for i in result.issues)

    def test_canonical_concept_accepted(self) -> None:
        from erie.chronos import canonical_concept_id

        obj = _build_world().objects[0]
        classified = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            concept=canonical_concept_id("person"),
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
        )
        assert validate_knowledge_object(classified).valid

    def test_unclassified_accepted(self) -> None:
        obj = _build_world().objects[0]
        assert obj.concept == ""
        assert validate_knowledge_object(obj).valid

    def test_negative_occurrence_count_rejected(self) -> None:
        obj = _build_world().objects[0]
        bad = object.__new__(KnowledgeObject)
        bad.__dict__.update(
            object_id=obj.object_id,
            object_key=obj.object_key,
            occurrence_count=-1,
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
            concept=obj.concept,
        )
        result = validate_knowledge_object(bad)
        assert not result.valid
        assert any(i.code == "negative_occurrence_count" for i in result.issues)

    def test_maturity_below_one_rejected(self) -> None:
        obj = _build_world().objects[0]
        bad = object.__new__(KnowledgeObject)
        bad.__dict__.update(
            object_id=obj.object_id,
            object_key=obj.object_key,
            maturity=0,
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
            concept=obj.concept,
        )
        result = validate_knowledge_object(bad)
        assert not result.valid
        assert any(i.code == "invalid_maturity" for i in result.issues)


class TestSummaryValidation:
    def test_valid(self) -> None:
        assert validate_chronos_summary(ChronosSummary()).valid

    def test_negative_count(self) -> None:
        summary = object.__new__(ChronosSummary)
        summary.__dict__.update(total_objects=-1)  # type: ignore[attr-defined]
        assert not validate_chronos_summary(summary).valid

    def test_invalid_state(self) -> None:
        summary = object.__new__(ChronosSummary)
        summary.__dict__.update(state="bogus")  # type: ignore[attr-defined]
        assert not validate_chronos_summary(summary).valid


class TestWorldValidation:
    def test_valid(self) -> None:
        assert validate_world(_build_world()).valid

    def test_summary_consistency(self) -> None:
        world = _build_world()
        stale = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            state=world.state,
            objects=world.objects,
            summary=ChronosSummary(),  # stale: derived summary differs
        )
        result = validate_world(stale)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)

    def test_world_id_mismatch(self) -> None:
        world = _build_world()
        bad = ChronosWorld(
            world_id="world_wrong",
            world_name=world.world_name,
            objects=world.objects,
            summary=world.summary,
        )
        assert not validate_world(bad).valid

    def test_duplicate_object_keys(self) -> None:
        world = _build_world()
        obj = world.objects[0]
        other_obj = KnowledgeObject(
            object_id=canonical_object_id(world.world_id, "bakery"),
            object_key="bakery",
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
        )
        duplicated = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            objects=(obj, other_obj),
        )
        result = validate_world(duplicated)
        assert not result.valid
        assert any(i.code == "duplicate_object_key" for i in result.issues)

    def test_object_not_bound_to_world(self) -> None:
        world = _build_world()
        foreign = create_world("globex")
        foreign = activate_world(foreign)
        foreign = admit_object(foreign, "bakery")
        foreign_obj = foreign.objects[0]
        bad = ChronosWorld(
            world_id=world.world_id,
            world_name=world.world_name,
            objects=world.objects + (foreign_obj,),
        )
        result = validate_world(bad)
        assert not result.valid
        assert any(i.code == "object_world_binding" for i in result.issues)


class TestComputeSummary:
    def test_counts(self) -> None:
        world = _build_world()
        obj = world.objects[0]
        world = mark_synced(world, obj.object_id)
        world = update_object(world, obj.object_id, "the bakery v2")
        world = retire_object(world, obj.object_id)
        summary = compute_summary(world)
        assert summary.total_objects == 1
        assert summary.retired_objects == 1
        assert summary.active_objects == 0
        assert summary.dirty_objects == 1
        assert summary.total_versions == 2
        assert summary.state_distribution == (
            (ObjectState.ACTIVE, 0),
            (ObjectState.RETIRED, 1),
            (ObjectState.SUSPENDED, 0),
        )
        assert summary.sync_distribution == (
            (ObjectSyncState.CLEAN, 0),
            (ObjectSyncState.CONFLICTED, 0),
            (ObjectSyncState.DIRTY, 1),
            (ObjectSyncState.UNSYNCHRONIZED, 0),
        )


class TestNounRecordValidation:
    def test_valid(self) -> None:
        from erie.chronos import canonical_concept_id

        record = NounRecord(
            noun_id="object_1",
            canonical_name="acme",
            concept_id=canonical_concept_id("organization"),
            occurrence_count=2,
            maturity=1,
            checksum="a" * 64,
            sync_state=ObjectSyncState.CLEAN,
        )
        assert validate_noun_record(record).valid

    def test_unknown_concept(self) -> None:
        record = NounRecord(
            noun_id="object_1",
            canonical_name="acme",
            concept_id="concept_missing",
            checksum="a" * 64,
        )
        result = validate_noun_record(record)
        assert not result.valid
        assert any(i.code == "unknown_concept" for i in result.issues)

    def test_bad_checksum(self) -> None:
        record = NounRecord(noun_id="object_1", canonical_name="acme", checksum="short")
        result = validate_noun_record(record)
        assert not result.valid
        assert any(i.code == "invalid_checksum" for i in result.issues)

    def test_none(self) -> None:
        assert not validate_noun_record(None).valid


class TestNounRegistryValidation:
    def test_valid(self) -> None:
        world = _build_world()
        from erie.chronos import canonical_registry_id, derive_noun_registry

        registry = derive_noun_registry(world)
        assert validate_noun_registry(registry).valid
        assert registry.registry_id == canonical_registry_id(world.world_id)

    def test_registry_id_mismatch(self) -> None:
        registry = NounRegistry(
            registry_id="registry_wrong",
            world_id="world_1",
        )
        result = validate_noun_registry(registry)
        assert not result.valid
        assert any(i.code == "registry_id_mismatch" for i in result.issues)

    def test_duplicate_entries(self) -> None:
        record = NounRecord(noun_id="object_1", canonical_name="acme", checksum="a" * 64)
        registry = NounRegistry(
            registry_id="registry_1",
            world_id="world_1",
            entries=(record, record),
        )
        result = validate_noun_registry(registry)
        assert not result.valid
        assert any(i.code == "duplicate_noun_id" for i in result.issues)

    def test_non_deterministic_order(self) -> None:
        registry = NounRegistry(
            registry_id="registry_1",
            world_id="world_1",
            entries=(
                NounRecord(noun_id="object_b", canonical_name="b", checksum="a" * 64),
                NounRecord(noun_id="object_a", canonical_name="a", checksum="a" * 64),
            ),
        )
        result = validate_noun_registry(registry)
        assert not result.valid
        assert any(i.code == "non_deterministic_order" for i in result.issues)

    def test_none(self) -> None:
        assert not validate_noun_registry(None).valid


class TestMalformedWorldValidation:
    def test_none_children_return_issues_without_crashing(self) -> None:
        world = _build_world()
        for field, issue_code in (
            ("expansion_requests", "missing_request"),
            ("objects", "missing_object"),
            ("relationships", "missing_relationship"),
            ("events", "missing_event"),
        ):
            result = validate_world(replace(world, **{field: (None,)}))
            assert not result.valid
            assert any(issue.code == issue_code for issue in result.issues)

    def test_invalid_collections_return_issues_without_crashing(self) -> None:
        world = _build_world()
        for field, issue_code in (
            ("expansion_requests", "invalid_expansion_requests"),
            ("objects", "invalid_objects"),
            ("relationships", "invalid_relationships"),
            ("events", "invalid_events"),
        ):
            result = validate_world(replace(world, **{field: None}))
            assert not result.valid
            assert any(issue.code == issue_code for issue in result.issues)

    def test_non_world_value_returns_issue(self) -> None:
        result = validate_world("invalid")  # type: ignore[arg-type]
        assert not result.valid
        assert any(issue.code == "invalid_world_type" for issue in result.issues)
