"""Tests for chronos models — bounds checking, defaults, enum validity."""

from __future__ import annotations

import pytest

from erie.chronos.models import (
    ChangeKind,
    ChangeRecord,
    ChronosObjectIdentity,
    ChronosSummary,
    ChronosWorld,
    ChronosWorldIdentity,
    EvolutionState,
    ExpansionReason,
    ExpansionRequest,
    KnowledgeObject,
    MaterializationState,
    NounRecord,
    NounRegistry,
    NounRegistrySummary,
    ObjectState,
    ObjectSyncState,
    WorldState,
)


class TestChangeRecord:
    def test_defaults(self) -> None:
        record = ChangeRecord(
            change_id="change_1", object_id="object_1", version=1, kind=ChangeKind.ADMITTED
        )
        assert record.description == ""
        assert record.metadata == {}
        assert record.kind == ChangeKind.ADMITTED

    def test_requires_change_id(self) -> None:
        with pytest.raises(ValueError, match="change_id"):
            ChangeRecord(change_id="", object_id="object_1", version=1, kind=ChangeKind.ADMITTED)

    def test_requires_object_id(self) -> None:
        with pytest.raises(ValueError, match="object_id"):
            ChangeRecord(change_id="change_1", object_id="", version=1, kind=ChangeKind.ADMITTED)

    def test_rejects_version_below_one(self) -> None:
        with pytest.raises(ValueError, match="version"):
            ChangeRecord(change_id="change_1", object_id="object_1", version=0, kind=ChangeKind.ADMITTED)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ChangeRecord(change_id="change_1", object_id="object_1", version=1, kind="bogus")  # type: ignore[arg-type]


class TestKnowledgeObject:
    def test_defaults(self) -> None:
        obj = KnowledgeObject(object_id="object_1", object_key="bakery")
        assert obj.content == ""
        assert obj.checksum == ""
        assert obj.version == 1
        assert obj.state == ObjectState.ACTIVE
        assert obj.sync_state == ObjectSyncState.UNSYNCHRONIZED
        assert obj.changes == ()
        assert obj.schema_version == 1
        assert obj.concept == ""
        assert obj.display_name == ""
        assert obj.occurrence_count == 0
        assert obj.maturity == 1

    def test_noun_fields(self) -> None:
        obj = KnowledgeObject(
            object_id="object_1",
            object_key="acme",
            display_name="Acme",
            occurrence_count=3,
            maturity=1,
        )
        assert obj.display_name == "Acme"
        assert obj.occurrence_count == 3
        assert obj.maturity == 1

    def test_evolution_defaults(self) -> None:
        obj = KnowledgeObject(object_id="object_1", object_key="bakery")
        assert obj.evolution_state == EvolutionState.DORMANT
        assert obj.evolution_generation == 0
        assert obj.advancement_count == 0
        assert obj.stable_runs == 0

    def test_materialization_defaults(self) -> None:
        obj = KnowledgeObject(object_id="object_1", object_key="bakery")
        assert obj.materialization_state == MaterializationState.EXISTENCE_ONLY
        assert obj.materialization_reason == ""
        assert obj.evidence_count == 0

    def test_requires_object_id(self) -> None:
        with pytest.raises(ValueError, match="object_id"):
            KnowledgeObject(object_id="", object_key="bakery")

    def test_requires_object_key(self) -> None:
        with pytest.raises(ValueError, match="object_key"):
            KnowledgeObject(object_id="object_1", object_key="")

    def test_rejects_version_below_one(self) -> None:
        with pytest.raises(ValueError, match="version"):
            KnowledgeObject(object_id="object_1", object_key="bakery", version=0)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="state"):
            KnowledgeObject(object_id="object_1", object_key="bakery", state="bogus")  # type: ignore[arg-type]

    def test_rejects_invalid_sync_state(self) -> None:
        with pytest.raises(ValueError, match="sync_state"):
            KnowledgeObject(object_id="object_1", object_key="bakery", sync_state="bogus")  # type: ignore[arg-type]

    def test_rejects_negative_occurrence_count(self) -> None:
        with pytest.raises(ValueError, match="occurrence_count"):
            KnowledgeObject(object_id="object_1", object_key="bakery", occurrence_count=-1)

    def test_rejects_maturity_below_one(self) -> None:
        with pytest.raises(ValueError, match="maturity"):
            KnowledgeObject(object_id="object_1", object_key="bakery", maturity=0)

    def test_rejects_maturity_above_nine(self) -> None:
        with pytest.raises(ValueError, match="maturity"):
            KnowledgeObject(object_id="object_1", object_key="bakery", maturity=10)

    def test_rejects_invalid_evolution_state(self) -> None:
        with pytest.raises(ValueError, match="evolution_state"):
            KnowledgeObject(
                object_id="object_1", object_key="bakery", evolution_state="bogus"  # type: ignore[arg-type]
            )

    def test_rejects_negative_evolution_metrics(self) -> None:
        with pytest.raises(ValueError, match="evolution_generation"):
            KnowledgeObject(object_id="object_1", object_key="bakery", evolution_generation=-1)
        with pytest.raises(ValueError, match="advancement_count"):
            KnowledgeObject(object_id="object_1", object_key="bakery", advancement_count=-1)
        with pytest.raises(ValueError, match="stable_runs"):
            KnowledgeObject(object_id="object_1", object_key="bakery", stable_runs=-1)

    def test_rejects_invalid_materialization_state(self) -> None:
        with pytest.raises(ValueError, match="materialization_state"):
            KnowledgeObject(
                object_id="object_1",
                object_key="bakery",
                materialization_state="bogus",  # type: ignore[arg-type]
            )

    def test_rejects_negative_evidence_count(self) -> None:
        with pytest.raises(ValueError, match="evidence_count"):
            KnowledgeObject(object_id="object_1", object_key="bakery", evidence_count=-1)

    def test_str_is_object_key(self) -> None:
        obj = KnowledgeObject(object_id="object_1", object_key="bakery")
        assert str(obj) == "bakery"


class TestChronosSummary:
    def test_defaults(self) -> None:
        summary = ChronosSummary()
        assert summary.state == WorldState.CREATED
        assert summary.total_objects == 0
        assert summary.total_versions == 0

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="state"):
            ChronosSummary(state="bogus")  # type: ignore[arg-type]

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ChronosSummary(total_objects=-1)


class TestIdentityBundles:
    def test_world_identity_defaults(self) -> None:
        identity = ChronosWorldIdentity(world_id="world_1", world_name="acme")
        assert identity.schema_version == 1

    def test_object_identity_defaults(self) -> None:
        identity = ChronosObjectIdentity(
            world_id="world_1", object_id="object_1", object_key="bakery"
        )
        assert identity.schema_version == 1


class TestExpansionRequest:
    def test_defaults(self) -> None:
        request = ExpansionRequest(
            request_id="request_1", object_id="object_1", reason=ExpansionReason.INVESTIGATION
        )
        assert request.schema_version == 1

    def test_requires_request_id(self) -> None:
        with pytest.raises(ValueError, match="request_id"):
            ExpansionRequest(
                request_id="", object_id="object_1", reason=ExpansionReason.INVESTIGATION
            )

    def test_requires_object_id(self) -> None:
        with pytest.raises(ValueError, match="object_id"):
            ExpansionRequest(
                request_id="request_1", object_id="", reason=ExpansionReason.INVESTIGATION
            )

    def test_rejects_invalid_reason(self) -> None:
        with pytest.raises(ValueError, match="reason"):
            ExpansionRequest(request_id="request_1", object_id="object_1", reason="bogus")  # type: ignore[arg-type]


class TestChronosWorld:
    def test_defaults(self) -> None:
        world = ChronosWorld(world_id="world_1", world_name="acme")
        assert world.state == WorldState.CREATED
        assert world.objects == ()
        assert world.expansion_requests == ()
        assert world.schema_version == 1

    def test_str_is_world_id(self) -> None:
        world = ChronosWorld(world_id="world_1", world_name="acme")
        assert str(world) == "world_1"

    def test_immutable(self) -> None:
        world = ChronosWorld(world_id="world_1", world_name="acme")
        with pytest.raises(Exception):
            world.state = WorldState.ACTIVE  # type: ignore[misc]


class TestNounRecord:
    def test_defaults(self) -> None:
        record = NounRecord(noun_id="object_1", canonical_name="acme")
        assert record.display_name == ""
        assert record.concept_id == ""
        assert record.occurrence_count == 0
        assert record.maturity == 1
        assert record.evolution_state == EvolutionState.DORMANT
        assert record.advancement_count == 0
        assert record.checksum == ""
        assert record.sync_state == ObjectSyncState.UNSYNCHRONIZED

    def test_requires_noun_id(self) -> None:
        with pytest.raises(ValueError, match="noun_id"):
            NounRecord(noun_id="", canonical_name="acme")

    def test_requires_canonical_name(self) -> None:
        with pytest.raises(ValueError, match="canonical_name"):
            NounRecord(noun_id="object_1", canonical_name="")

    def test_rejects_negative_count(self) -> None:
        with pytest.raises(ValueError, match="occurrence_count"):
            NounRecord(noun_id="object_1", canonical_name="acme", occurrence_count=-1)

    def test_rejects_maturity_below_one(self) -> None:
        with pytest.raises(ValueError, match="maturity"):
            NounRecord(noun_id="object_1", canonical_name="acme", maturity=0)

    def test_rejects_invalid_evolution_state(self) -> None:
        with pytest.raises(ValueError, match="evolution_state"):
            NounRecord(
                noun_id="object_1",
                canonical_name="acme",
                evolution_state="bogus",  # type: ignore[arg-type]
            )

    def test_materialization_defaults(self) -> None:
        record = NounRecord(noun_id="object_1", canonical_name="acme")
        assert record.evidence_count == 0
        assert record.materialization_state == MaterializationState.EXISTENCE_ONLY
        assert record.materialization_reason == ""


class TestNounRegistry:
    def test_requires_registry_id(self) -> None:
        with pytest.raises(ValueError, match="registry_id"):
            NounRegistry(registry_id="", world_id="world_1")

    def test_requires_world_id(self) -> None:
        with pytest.raises(ValueError, match="world_id"):
            NounRegistry(registry_id="registry_1", world_id="")


class TestNounRegistrySummary:
    def test_defaults(self) -> None:
        summary = NounRegistrySummary()
        assert summary.total_nouns == 0
        assert summary.total_occurrences == 0

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            NounRegistrySummary(total_nouns=-1)
