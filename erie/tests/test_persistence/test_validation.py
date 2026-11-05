"""Tests for persistence validation — invariants, integrity, consistency."""

from __future__ import annotations

from dataclasses import replace

import pytest

from erie.persistence.identity import (
    canonical_checkpoint_id,
    canonical_persistence_id,
    canonical_recovery_id,
    canonical_snapshot_id,
)
from erie.persistence.lifecycle import (
    add_snapshot,
    create_checkpoint,
    create_persistence,
    record_recovery,
)
from erie.persistence.models import (
    Persistence,
    PersistenceCheckpoint,
    PersistenceIdentity,
    PersistenceRecovery,
    PersistenceRecoveryKind,
    PersistenceRetention,
    PersistenceSnapshot,
)
from erie.persistence.validation import (
    ValidationResult,
    validate_persistence,
    validate_persistence_checkpoint,
    validate_persistence_identity,
    validate_persistence_recovery,
    validate_persistence_retention,
    validate_persistence_snapshot,
    validate_persistence_summary,
)
from erie.runtime.models import RuntimeState


def make_snapshot(runtime_snapshot_id: str = "snapshot_1") -> PersistenceSnapshot:
    return PersistenceSnapshot(
        canonical_snapshot_id(runtime_snapshot_id),
        runtime_snapshot_id,
        RuntimeState.RUNNING,
    )


def make_checkpoint(snapshot_id: str | None = None) -> PersistenceCheckpoint:
    snapshot = snapshot_id or canonical_snapshot_id("snapshot_1")
    return PersistenceCheckpoint(canonical_checkpoint_id(snapshot), snapshot)


def make_recovery(
    kind: PersistenceRecoveryKind = PersistenceRecoveryKind.LATEST,
    target: str = "runtime",
) -> PersistenceRecovery:
    return PersistenceRecovery(
        canonical_recovery_id(kind, target),
        kind,
        target,
    )


def make_persistence() -> object:
    persistence = create_persistence(
        "runtime_1", session_id="session_1", context_id="context_1"
    )
    persistence = add_snapshot(persistence, "snapshot_1", RuntimeState.RUNNING)
    snapshot_id = persistence.snapshots[0].snapshot_id
    persistence = create_checkpoint(
        persistence, snapshot_id, orchestration_id="orchestration_1"
    )
    persistence = record_recovery(
        persistence, PersistenceRecoveryKind.LATEST, "runtime"
    )
    return persistence


class TestSnapshotValidation:
    def test_valid(self) -> None:
        assert validate_persistence_snapshot(make_snapshot()).valid

    def test_null(self) -> None:
        result = validate_persistence_snapshot(None)
        assert not result.valid
        assert result.issues[0].code == "missing_snapshot"

    def test_invalid_runtime_snapshot_reference(self) -> None:
        snapshot = PersistenceSnapshot(
            "snapshot_x", "runtime_1", RuntimeState.RUNNING
        )
        result = validate_persistence_snapshot(snapshot)
        assert any(i.code == "invalid_runtime_snapshot" for i in result.issues)

    def test_invalid_runtime_state_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            PersistenceSnapshot("snapshot_x", "snapshot_1", "bogus")  # type: ignore[arg-type]

    def test_id_mismatch(self) -> None:
        snapshot = PersistenceSnapshot(
            "snapshot_wrong", "snapshot_1", RuntimeState.RUNNING
        )
        result = validate_persistence_snapshot(snapshot)
        assert any(i.code == "snapshot_id_mismatch" for i in result.issues)


class TestCheckpointValidation:
    def test_valid(self) -> None:
        assert validate_persistence_checkpoint(make_checkpoint()).valid

    def test_null(self) -> None:
        assert not validate_persistence_checkpoint(None).valid

    def test_invalid_snapshot_reference(self) -> None:
        checkpoint = PersistenceCheckpoint("checkpoint_x", "runtime_1")
        result = validate_persistence_checkpoint(checkpoint)
        assert any(i.code == "invalid_snapshot_reference" for i in result.issues)

    def test_invalid_orchestration_reference(self) -> None:
        checkpoint = PersistenceCheckpoint(
            "checkpoint_x", canonical_snapshot_id("snapshot_1"), orchestration_id="runtime_1"
        )
        result = validate_persistence_checkpoint(checkpoint)
        assert any(i.code == "invalid_orchestration" for i in result.issues)

    def test_invalid_workflow_reference(self) -> None:
        checkpoint = PersistenceCheckpoint(
            "checkpoint_x", canonical_snapshot_id("snapshot_1"), workflow_id="session_1"
        )
        result = validate_persistence_checkpoint(checkpoint)
        assert any(i.code == "invalid_workflow" for i in result.issues)

    def test_id_mismatch(self) -> None:
        checkpoint = PersistenceCheckpoint(
            "checkpoint_wrong", canonical_snapshot_id("snapshot_1")
        )
        result = validate_persistence_checkpoint(checkpoint)
        assert any(i.code == "checkpoint_id_mismatch" for i in result.issues)


class TestRecoveryValidation:
    def test_valid(self) -> None:
        assert validate_persistence_recovery(make_recovery()).valid

    def test_null(self) -> None:
        assert not validate_persistence_recovery(None).valid

    def test_invalid_kind_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            PersistenceRecovery("recovery_x", "bogus", "runtime")  # type: ignore[arg-type]

    def test_missing_target_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceRecovery("recovery_x", PersistenceRecoveryKind.LATEST, "")

    def test_id_mismatch(self) -> None:
        recovery = PersistenceRecovery("recovery_wrong", PersistenceRecoveryKind.LATEST, "runtime")
        result = validate_persistence_recovery(recovery)
        assert any(i.code == "recovery_id_mismatch" for i in result.issues)


class TestRetentionValidation:
    def test_valid(self) -> None:
        assert validate_persistence_retention(PersistenceRetention.PERSISTENT).valid

    def test_null(self) -> None:
        assert not validate_persistence_retention(None).valid

    def test_invalid(self) -> None:
        result = validate_persistence_retention("bogus")  # type: ignore[arg-type]
        assert not result.valid
        assert result.issues[0].code == "invalid_retention"


class TestSummaryValidation:
    def test_valid_empty(self) -> None:
        assert validate_persistence_summary(None).valid

    def test_negative_count_raises_at_construction(self) -> None:
        from erie.persistence.models import PersistenceSummary

        with pytest.raises(ValueError, match="non-negative"):
            PersistenceSummary(recovery_count=-1)


class TestIdentityValidation:
    def test_valid_identity(self) -> None:
        from erie.persistence.identity import persistence_identity

        assert validate_persistence_identity(
            persistence_identity("runtime_1")
        ).valid

    def test_null(self) -> None:
        assert not validate_persistence_identity(None).valid

    def test_wrong_prefix(self) -> None:
        identity = PersistenceIdentity("runtime_x", "runtime_1")
        result = validate_persistence_identity(identity)
        assert any(i.code == "invalid_persistence_id" for i in result.issues)

    def test_bad_runtime(self) -> None:
        identity = PersistenceIdentity("persistence_x", "agent_1")
        result = validate_persistence_identity(identity)
        assert any(i.code == "invalid_runtime" for i in result.issues)

    def test_id_mismatch(self) -> None:
        identity = PersistenceIdentity("persistence_wrong", "runtime_1")
        result = validate_persistence_identity(identity)
        assert any(i.code == "persistence_id_mismatch" for i in result.issues)


class TestPersistenceValidation:
    def test_valid(self) -> None:
        result = validate_persistence(make_persistence())  # type: ignore[arg-type]
        assert isinstance(result, ValidationResult)
        assert result.valid

    def test_null(self) -> None:
        assert not validate_persistence(None).valid

    def test_id_mismatch(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        result = validate_persistence(replace(persistence, persistence_id="persistence_wrong"))
        assert any(i.code == "persistence_id_mismatch" for i in result.issues)

    def test_invalid_retention_returns_validation_result(self) -> None:
        persistence = Persistence(
            "persistence_wrong",
            "runtime_1",
            retention="bogus",  # type: ignore[arg-type]
        )
        result = validate_persistence(persistence)
        assert not result.valid
        assert any(i.code == "invalid_retention" for i in result.issues)

    def test_bad_session_reference(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        result = validate_persistence(replace(persistence, session_id="runtime_1"))
        assert any(i.code == "invalid_session" for i in result.issues)

    def test_bad_context_reference(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        result = validate_persistence(replace(persistence, context_id="session_1"))
        assert any(i.code == "invalid_context" for i in result.issues)

    def test_duplicate_snapshot(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        duplicated = persistence.snapshots + (persistence.snapshots[0],)
        result = validate_persistence(replace(persistence, snapshots=duplicated))
        assert any(i.code == "duplicate_snapshot_id" for i in result.issues)

    def test_snapshot_id_mismatch_in_aggregate(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        bad = replace(persistence.snapshots[0], snapshot_id="snapshot_wrong")
        result = validate_persistence(replace(persistence, snapshots=(bad,)))
        assert any(i.code == "snapshot_id_mismatch" for i in result.issues)

    def test_checkpoint_snapshot_unresolved(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        bad_checkpoint = PersistenceCheckpoint(
            "checkpoint_x", canonical_snapshot_id("snapshot_999")
        )
        result = validate_persistence(
            replace(persistence, checkpoints=(bad_checkpoint,))
        )
        assert any(i.code == "checkpoint_snapshot_unresolved" for i in result.issues)

    def test_checkpoint_ordering(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        first = persistence.checkpoints[0]
        misplaced = [
            PersistenceCheckpoint(
                canonical_checkpoint_id(canonical_snapshot_id("snapshot_9")),
                canonical_snapshot_id("snapshot_9"),
                sequence=1,
            ),
            PersistenceCheckpoint(
                first.checkpoint_id,
                first.snapshot_id,
                sequence=1,
            ),
        ]
        result = validate_persistence(replace(persistence, checkpoints=tuple(misplaced)))
        assert any(i.code == "checkpoint_ordering" for i in result.issues)

    def test_recovery_snapshot_unresolved(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        recovery = PersistenceRecovery(
            canonical_recovery_id("snapshot", "snapshot_999"),
            PersistenceRecoveryKind.SNAPSHOT,
            "snapshot_999",
        )
        result = validate_persistence(
            replace(persistence, recoveries=(recovery,))
        )
        assert any(i.code == "recovery_snapshot_unresolved" for i in result.issues)

    def test_duplicate_recovery(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        duplicated = persistence.recoveries + (persistence.recoveries[0],)
        result = validate_persistence(replace(persistence, recoveries=duplicated))
        assert any(i.code == "duplicate_recovery_id" for i in result.issues)

    def test_summary_inconsistency(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        stale = replace(persistence.summary, snapshot_count=999)
        result = validate_persistence(replace(persistence, summary=stale))
        assert any(i.code == "summary_consistency" for i in result.issues)

    def test_stale_retention_in_summary(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        stale = replace(
            persistence.summary,
            retention=PersistenceRetention.ARCHIVED,
        )
        result = validate_persistence(replace(persistence, summary=stale))
        assert any(i.code == "summary_consistency" for i in result.issues)

    def test_canonical_id_reproducible(self) -> None:
        persistence = make_persistence()  # type: ignore[assignment]
        assert persistence.persistence_id == canonical_persistence_id("runtime_1")


class TestMetadataValidation:
    def test_snapshot_rejects_non_dict_metadata(self) -> None:
        snapshot = replace(make_snapshot(), metadata=[])
        result = validate_persistence_snapshot(snapshot)
        assert not result.valid
        assert any(issue.code == "invalid_metadata" for issue in result.issues)

    def test_checkpoint_rejects_non_dict_metadata(self) -> None:
        checkpoint = replace(make_checkpoint(), metadata=[])
        result = validate_persistence_checkpoint(checkpoint)
        assert not result.valid
        assert any(issue.code == "invalid_metadata" for issue in result.issues)

    def test_recovery_rejects_non_dict_metadata(self) -> None:
        recovery = replace(make_recovery(), metadata=[])
        result = validate_persistence_recovery(recovery)
        assert not result.valid
        assert any(issue.code == "invalid_metadata" for issue in result.issues)

    def test_summary_rejects_non_dict_metadata(self) -> None:
        from erie.persistence.models import PersistenceSummary

        summary = replace(PersistenceSummary(), metadata=[])
        result = validate_persistence_summary(summary)
        assert not result.valid
        assert any(issue.code == "invalid_metadata" for issue in result.issues)

    def test_aggregate_rejects_non_dict_metadata(self) -> None:
        persistence = replace(make_persistence(), metadata=[])
        result = validate_persistence(persistence)
        assert not result.valid
        assert any(issue.code == "invalid_metadata" for issue in result.issues)


class TestMalformedAggregateValidation:
    @pytest.mark.parametrize(
        ("field", "value", "issue_code"),
        [
            ("snapshots", (None,), "missing_snapshot"),
            ("checkpoints", (None,), "missing_checkpoint"),
            ("recoveries", (None,), "missing_recovery"),
            ("snapshots", None, "invalid_snapshots"),
            ("checkpoints", None, "invalid_checkpoints"),
            ("recoveries", None, "invalid_recoveries"),
            ("summary", "invalid", "invalid_summary_type"),
        ],
    )
    def test_malformed_children_return_issues(
        self, field: str, value: object, issue_code: str
    ) -> None:
        persistence = replace(make_persistence(), **{field: value})
        result = validate_persistence(persistence)
        assert not result.valid
        assert any(issue.code == issue_code for issue in result.issues)

    def test_non_persistence_value_returns_issue(self) -> None:
        result = validate_persistence("invalid")  # type: ignore[arg-type]
        assert not result.valid
        assert any(issue.code == "invalid_persistence_type" for issue in result.issues)
