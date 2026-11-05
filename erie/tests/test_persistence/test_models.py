"""Tests for persistence models — immutability, bounds, defaults."""

from __future__ import annotations

import pytest

from erie.persistence.models import (
    Persistence,
    PersistenceCheckpoint,
    PersistenceRecovery,
    PersistenceRecoveryKind,
    PersistenceRetention,
    PersistenceSnapshot,
    PersistenceSummary,
)
from erie.runtime.models import RuntimeState


class TestPersistenceSnapshot:
    def test_defaults(self) -> None:
        snapshot = PersistenceSnapshot(
            "snapshot_x", "snapshot_1", RuntimeState.RUNNING
        )
        assert snapshot.metadata == {}

    def test_requires_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceSnapshot("", "snapshot_1", RuntimeState.RUNNING)

    def test_requires_runtime_snapshot_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceSnapshot("snapshot_x", "", RuntimeState.RUNNING)

    def test_invalid_runtime_state(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            PersistenceSnapshot("snapshot_x", "snapshot_1", "bogus")  # type: ignore[arg-type]

    def test_immutable(self) -> None:
        snapshot = PersistenceSnapshot(
            "snapshot_x", "snapshot_1", RuntimeState.RUNNING
        )
        with pytest.raises(AttributeError):
            snapshot.runtime_state = RuntimeState.READY  # type: ignore[misc]


class TestPersistenceCheckpoint:
    def test_defaults(self) -> None:
        checkpoint = PersistenceCheckpoint("checkpoint_x", "snapshot_x")
        assert checkpoint.sequence == 1
        assert checkpoint.orchestration_id is None
        assert checkpoint.workflow_id is None

    def test_requires_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceCheckpoint("", "snapshot_x")

    def test_requires_snapshot_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceCheckpoint("checkpoint_x", "")

    def test_sequence_must_be_positive(self) -> None:
        with pytest.raises(ValueError, match=">= 1"):
            PersistenceCheckpoint("checkpoint_x", "snapshot_x", sequence=0)


class TestPersistenceRecovery:
    def test_requires_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceRecovery("", PersistenceRecoveryKind.LATEST, "runtime")

    def test_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            PersistenceRecovery("r1", "bogus", "runtime")  # type: ignore[arg-type]

    def test_requires_target(self) -> None:
        with pytest.raises(ValueError, match="required"):
            PersistenceRecovery("r1", PersistenceRecoveryKind.LATEST, "")


class TestPersistenceSummary:
    def test_defaults(self) -> None:
        summary = PersistenceSummary()
        assert summary.retention == PersistenceRetention.SESSION
        assert summary.snapshot_count == 0

    def test_invalid_retention(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            PersistenceSummary(retention="bogus")  # type: ignore[arg-type]

    def test_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            PersistenceSummary(snapshot_count=-1)


class TestPersistenceAggregate:
    def test_defaults(self) -> None:
        persistence = Persistence("persistence_x", "runtime_1")
        assert persistence.session_id is None
        assert persistence.context_id is None
        assert persistence.retention == PersistenceRetention.SESSION
        assert persistence.snapshots == ()
        assert persistence.checkpoints == ()
        assert persistence.recoveries == ()

    def test_immutable(self) -> None:
        persistence = Persistence("persistence_x", "runtime_1")
        with pytest.raises(AttributeError):
            persistence.retention = PersistenceRetention.PERSISTENT  # type: ignore[misc]

    def test_str_is_id(self) -> None:
        persistence = Persistence("persistence_x", "runtime_1")
        assert str(persistence) == "persistence_x"
