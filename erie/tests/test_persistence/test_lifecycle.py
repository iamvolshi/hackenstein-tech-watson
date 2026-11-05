"""Tests for persistence lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.persistence.exceptions import PersistenceCompositionError
from erie.persistence.identity import (
    canonical_checkpoint_id,
    canonical_persistence_id,
    canonical_recovery_id,
    canonical_snapshot_id,
)
from erie.persistence.lifecycle import (
    add_snapshot,
    change_retention,
    create_checkpoint,
    create_persistence,
    derive_summary,
    record_recovery,
    validate,
)
from erie.persistence.models import (
    PersistenceRecoveryKind,
    PersistenceRetention,
)
from erie.runtime.models import RuntimeState


class TestCreatePersistence:
    def test_creates_deterministic(self) -> None:
        persistence = create_persistence("runtime_1")
        assert persistence.persistence_id == canonical_persistence_id("runtime_1")
        assert persistence.retention == PersistenceRetention.SESSION
        assert persistence.snapshots == ()
        assert persistence.checkpoints == ()
        assert persistence.recoveries == ()
        assert persistence.summary.snapshot_count == 0

    def test_requires_runtime(self) -> None:
        with pytest.raises(PersistenceCompositionError, match="runtime"):
            create_persistence("session_1")

    def test_optional_references(self) -> None:
        persistence = create_persistence(
            "runtime_1",
            session_id="session_1",
            context_id="context_1",
            retention=PersistenceRetention.PERSISTENT,
        )
        assert persistence.session_id == "session_1"
        assert persistence.context_id == "context_1"
        assert persistence.retention == PersistenceRetention.PERSISTENT
        assert persistence.summary.retention == PersistenceRetention.PERSISTENT

    def test_rejects_bad_session(self) -> None:
        with pytest.raises(PersistenceCompositionError, match="session"):
            create_persistence("runtime_1", session_id="context_1")

    def test_rejects_bad_context(self) -> None:
        with pytest.raises(PersistenceCompositionError, match="context"):
            create_persistence("runtime_1", context_id="runtime_1")

    def test_rejects_bad_retention(self) -> None:
        with pytest.raises(PersistenceCompositionError, match="retention"):
            create_persistence("runtime_1", retention="bogus")  # type: ignore[arg-type]

    def test_same_inputs_same_id(self) -> None:
        a = create_persistence("runtime_1")
        b = create_persistence("runtime_1")
        assert a.persistence_id == b.persistence_id
        assert a == b


class TestAddSnapshot:
    def test_adds_snapshot(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        assert len(persistence.snapshots) == 1
        assert persistence.snapshots[0].snapshot_id == canonical_snapshot_id("snapshot_1")
        assert persistence.summary.snapshot_count == 1

    def test_replaces_by_runtime_snapshot(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.READY)
        assert len(persistence.snapshots) == 1
        assert persistence.snapshots[0].runtime_state == RuntimeState.READY

    def test_requires_runtime_snapshot_reference(self) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="snapshot"):
            add_snapshot(persistence, "runtime_1", RuntimeState.RUNNING)

    def test_invalid_state(self) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="state"):
            add_snapshot(persistence, "snapshot_1", "bogus")  # type: ignore[arg-type]

    def test_original_unchanged(self) -> None:
        persistence = create_persistence("runtime_1")
        _ = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        assert persistence.snapshots == ()


class TestCreateCheckpoint:
    def test_creates_checkpoint(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot_id = persistence.snapshots[0].snapshot_id
        persistence = create_checkpoint(persistence, snapshot_id)
        assert len(persistence.checkpoints) == 1
        assert persistence.checkpoints[0].checkpoint_id == canonical_checkpoint_id(
            snapshot_id
        )
        assert persistence.checkpoints[0].sequence == 1
        assert persistence.summary.checkpoint_count == 1

    def test_sequences_increment(self) -> None:
        persistence = create_persistence("runtime_1")
        for n in ("1", "2"):
            persistence = add_snapshot(persistence, f"snapshot_{n}", RuntimeState.RUNNING)
        first = persistence.snapshots[0].snapshot_id
        second = persistence.snapshots[1].snapshot_id
        persistence = create_checkpoint(persistence, first)
        persistence = create_checkpoint(persistence, second)
        assert [c.sequence for c in persistence.checkpoints] == [1, 2]

    def test_requires_resolving_snapshot(self) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="resolve"):
            create_checkpoint(persistence, canonical_snapshot_id("snapshot_999"))

    def test_rejects_bad_orchestration(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot_id = persistence.snapshots[0].snapshot_id
        with pytest.raises(PersistenceCompositionError, match="orchestration"):
            create_checkpoint(
                persistence, snapshot_id, orchestration_id="runtime_1"
            )

    def test_rejects_bad_workflow(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot_id = persistence.snapshots[0].snapshot_id
        with pytest.raises(PersistenceCompositionError, match="workflow"):
            create_checkpoint(persistence, snapshot_id, workflow_id="session_1")

    def test_replaces_by_id_keeps_sequence(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot_id = persistence.snapshots[0].snapshot_id
        persistence = create_checkpoint(
            persistence, snapshot_id, orchestration_id="orchestration_1"
        )
        persistence = create_checkpoint(
            persistence, snapshot_id, orchestration_id="orchestration_2"
        )
        assert len(persistence.checkpoints) == 1
        assert persistence.checkpoints[0].sequence == 1
        assert persistence.checkpoints[0].orchestration_id == "orchestration_2"


class TestRecordRecovery:
    def test_records_recovery(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = record_recovery(
            persistence, PersistenceRecoveryKind.LATEST, "runtime"
        )
        assert len(persistence.recoveries) == 1
        assert persistence.recoveries[0].recovery_id == canonical_recovery_id(
            "latest", "runtime"
        )
        assert persistence.summary.recovery_count == 1

    def test_snapshot_recovery_must_resolve(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot_id = persistence.snapshots[0].snapshot_id
        persistence = record_recovery(
            persistence, PersistenceRecoveryKind.SNAPSHOT, snapshot_id
        )
        assert len(persistence.recoveries) == 1

    def test_rejects_unresolved_snapshot_target(self) -> None:
        from erie.persistence.exceptions import PersistenceValidationError

        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceValidationError, match="resolve"):
            record_recovery(
                persistence,
                PersistenceRecoveryKind.SNAPSHOT,
                canonical_snapshot_id("snapshot_999"),
            )

    def test_replaces_by_id(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = record_recovery(
            persistence, PersistenceRecoveryKind.LATEST, "runtime"
        )
        persistence = record_recovery(
            persistence, PersistenceRecoveryKind.LATEST, "runtime", description="updated"
        )
        assert len(persistence.recoveries) == 1
        assert persistence.recoveries[0].description == "updated"

    def test_requires_target(self) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="target"):
            record_recovery(persistence, PersistenceRecoveryKind.LATEST, "")

    def test_rejects_invalid_kind(self) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="kind"):
            record_recovery(persistence, "bogus", "runtime")  # type: ignore[arg-type]


class TestChangeRetention:
    def test_changes_retention(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = change_retention(persistence, PersistenceRetention.ARCHIVED)
        assert persistence.retention == PersistenceRetention.ARCHIVED
        assert persistence.summary.retention == PersistenceRetention.ARCHIVED

    def test_invalid_retention(self) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="retention"):
            change_retention(persistence, "bogus")  # type: ignore[arg-type]


class TestDeriveSummaryAndValidate:
    def test_derive_summary(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        summary = derive_summary(persistence)
        assert summary == persistence.summary
        assert summary.snapshot_count == 1

    def test_validate_wrapper(self) -> None:
        persistence = create_persistence("runtime_1")
        assert validate(persistence).valid
        assert validate(None).valid is False
        assert validate(make_snapshot()).valid


def make_snapshot():
    from erie.persistence.models import PersistenceSnapshot

    return PersistenceSnapshot(
        canonical_snapshot_id("snapshot_1"), "snapshot_1", RuntimeState.RUNNING
    )


class TestNoSideEffects:
    def test_pure_operations_do_not_mutate(self) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        before = persistence.snapshots
        p2 = change_retention(persistence, PersistenceRetention.PERSISTENT)
        p3 = record_recovery(persistence, PersistenceRecoveryKind.LATEST, "runtime")
        assert persistence.snapshots == before
        assert persistence.retention == PersistenceRetention.SESSION
        assert persistence.recoveries == ()
        assert p2.retention == PersistenceRetention.PERSISTENT
        assert len(p3.recoveries) == 1


class TestSchemaVersionRegression:
    def test_schema_version_two_changes_identity(self) -> None:
        v1 = create_persistence("runtime_1")
        v2 = create_persistence("runtime_1", schema_version=2)
        assert v1.persistence_id != v2.persistence_id
        assert v2.persistence_id == canonical_persistence_id(
            "runtime_1", schema_version=2
        )

    def test_schema_version_two_full_flow_validates(self) -> None:
        persistence = create_persistence("runtime_1", schema_version=2)
        assert persistence.schema_version == 2
        assert validate(persistence).valid

        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot = persistence.snapshots[0]
        assert snapshot.schema_version == 2
        assert snapshot.snapshot_id == canonical_snapshot_id(
            "snapshot_1", schema_version=2
        )
        assert validate(snapshot).valid

        persistence = create_checkpoint(persistence, snapshot.snapshot_id)
        checkpoint = persistence.checkpoints[0]
        assert checkpoint.schema_version == 2
        assert checkpoint.checkpoint_id == canonical_checkpoint_id(
            snapshot.snapshot_id, schema_version=2
        )
        assert validate(checkpoint).valid

        persistence = record_recovery(
            persistence, PersistenceRecoveryKind.LATEST, "runtime"
        )
        recovery = persistence.recoveries[0]
        assert recovery.schema_version == 2
        assert recovery.recovery_id == canonical_recovery_id(
            "latest", "runtime", schema_version=2
        )
        assert validate(recovery).valid
        assert validate(persistence).valid


class TestMetadataValidation:
    @pytest.mark.parametrize("metadata", [[], ["invalid"]])
    def test_create_persistence_rejects_non_dict_metadata(self, metadata) -> None:
        with pytest.raises(PersistenceCompositionError, match="(?i)metadata"):
            create_persistence("runtime_1", metadata=metadata)

    @pytest.mark.parametrize("metadata", [[], ["invalid"]])
    def test_snapshot_rejects_non_dict_metadata(self, metadata) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="(?i)metadata"):
            add_snapshot(
                persistence, "snapshot_1", RuntimeState.RUNNING, metadata=metadata
            )

    @pytest.mark.parametrize("metadata", [[], ["invalid"]])
    def test_checkpoint_rejects_non_dict_metadata(self, metadata) -> None:
        persistence = create_persistence("runtime_1")
        persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
        snapshot_id = persistence.snapshots[0].snapshot_id
        with pytest.raises(PersistenceCompositionError, match="(?i)metadata"):
            create_checkpoint(persistence, snapshot_id, metadata=metadata)

    @pytest.mark.parametrize("metadata", [[], ["invalid"]])
    def test_recovery_rejects_non_dict_metadata(self, metadata) -> None:
        persistence = create_persistence("runtime_1")
        with pytest.raises(PersistenceCompositionError, match="(?i)metadata"):
            record_recovery(
                persistence, PersistenceRecoveryKind.LATEST, "runtime",
                metadata=metadata,
            )
