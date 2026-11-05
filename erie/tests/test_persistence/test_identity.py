"""Tests for persistence identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.persistence.exceptions import PersistenceIdentityError
from erie.persistence.identity import (
    CHECKPOINT_PREFIX,
    CONTEXT_PREFIX,
    PERSISTENCE_PREFIX,
    SNAPSHOT_PREFIX,
    canonical_checkpoint_id,
    canonical_persistence_id,
    canonical_recovery_id,
    canonical_snapshot_id,
    is_checkpoint_id,
    is_context_id,
    is_orchestration_id,
    is_persistence_id,
    is_recovery_id,
    is_runtime_id,
    is_session_id,
    is_snapshot_id,
    is_workflow_id,
    normalize_runtime_id,
    persistence_identity,
)
from erie.persistence.models import PersistenceIdentity


class TestIsIds:
    def test_persistence(self) -> None:
        assert is_persistence_id("persistence_abc123")
        assert not is_persistence_id("runtime_abc")
        assert not is_persistence_id("")
        assert not is_persistence_id(None)

    def test_snapshot(self) -> None:
        assert is_snapshot_id("snapshot_abc123")
        assert not is_snapshot_id("checkpoint_abc")
        assert not is_snapshot_id(None)

    def test_checkpoint(self) -> None:
        assert is_checkpoint_id("checkpoint_abc123")
        assert not is_checkpoint_id("snapshot_abc")
        assert not is_checkpoint_id(None)

    def test_recovery(self) -> None:
        assert is_recovery_id("recovery_abc123")
        assert not is_recovery_id("checkpoint_abc")
        assert not is_recovery_id(None)


class TestReferencePrefixes:
    def test_runtime(self) -> None:
        assert is_runtime_id("runtime_1")
        assert not is_runtime_id("session_1")

    def test_session(self) -> None:
        assert is_session_id("session_1")
        assert not is_session_id("runtime_1")

    def test_context(self) -> None:
        assert is_context_id("context_1")
        assert not is_session_id("context_1")

    def test_orchestration(self) -> None:
        assert is_orchestration_id("orchestration_1")
        assert not is_orchestration_id("workflow_1")

    def test_workflow(self) -> None:
        assert is_workflow_id("workflow_1")
        assert not is_orchestration_id("workflow_1")

    def test_prefixes(self) -> None:
        assert PERSISTENCE_PREFIX == "persistence_"
        assert SNAPSHOT_PREFIX == "snapshot_"
        assert CHECKPOINT_PREFIX == "checkpoint_"
        assert CONTEXT_PREFIX == "context_"


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_runtime_id("  RUNTIME_ABC  ") == "runtime_abc"

    def test_empty(self) -> None:
        assert normalize_runtime_id(None) == ""
        assert normalize_runtime_id("") == ""


class TestCanonicalIds:
    def test_persistence_deterministic(self) -> None:
        assert canonical_persistence_id("runtime_1") == canonical_persistence_id(
            "runtime_1"
        )

    def test_persistence_differs_by_runtime(self) -> None:
        assert canonical_persistence_id("runtime_a") != canonical_persistence_id(
            "runtime_b"
        )

    def test_persistence_prefix(self) -> None:
        assert canonical_persistence_id("runtime_1").startswith(PERSISTENCE_PREFIX)

    def test_persistence_rejects_empty_runtime(self) -> None:
        with pytest.raises(PersistenceIdentityError, match="required"):
            canonical_persistence_id("")

    def test_snapshot_deterministic(self) -> None:
        assert canonical_snapshot_id("snapshot_1") == canonical_snapshot_id(
            "snapshot_1"
        )

    def test_snapshot_differs(self) -> None:
        assert canonical_snapshot_id("snapshot_1") != canonical_snapshot_id(
            "snapshot_2"
        )

    def test_snapshot_prefix(self) -> None:
        assert canonical_snapshot_id("snapshot_1").startswith(SNAPSHOT_PREFIX)

    def test_snapshot_rejects_empty(self) -> None:
        with pytest.raises(PersistenceIdentityError, match="required"):
            canonical_snapshot_id("")

    def test_checkpoint_deterministic(self) -> None:
        snapshot_id = canonical_snapshot_id("snapshot_1")
        assert canonical_checkpoint_id(snapshot_id) == canonical_checkpoint_id(
            snapshot_id
        )

    def test_checkpoint_prefix(self) -> None:
        snapshot_id = canonical_snapshot_id("snapshot_1")
        assert canonical_checkpoint_id(snapshot_id).startswith(CHECKPOINT_PREFIX)

    def test_checkpoint_differs_by_snapshot(self) -> None:
        assert canonical_checkpoint_id(
            canonical_snapshot_id("snapshot_1")
        ) != canonical_checkpoint_id(canonical_snapshot_id("snapshot_2"))

    def test_checkpoint_rejects_empty(self) -> None:
        with pytest.raises(PersistenceIdentityError, match="required"):
            canonical_checkpoint_id("")

    def test_recovery_deterministic(self) -> None:
        assert canonical_recovery_id("snapshot", "snapshot_1") == canonical_recovery_id(
            "snapshot", "snapshot_1"
        )

    def test_recovery_differs_by_kind(self) -> None:
        assert canonical_recovery_id("latest", "runtime") != canonical_recovery_id(
            "initial", "runtime"
        )

    def test_recovery_prefix(self) -> None:
        assert canonical_recovery_id("latest", "runtime").startswith("recovery_")

    def test_recovery_rejects_empty_kind(self) -> None:
        with pytest.raises(PersistenceIdentityError, match="required"):
            canonical_recovery_id("", "runtime")

    def test_recovery_rejects_empty_target(self) -> None:
        with pytest.raises(PersistenceIdentityError, match="required"):
            canonical_recovery_id("latest", "")


class TestPersistenceIdentity:
    def test_bundle_fields(self) -> None:
        identity = persistence_identity("runtime_1")
        assert isinstance(identity, PersistenceIdentity)
        assert identity.runtime_id == "runtime_1"
        assert identity.persistence_id == canonical_persistence_id("runtime_1")

    def test_reproducible(self) -> None:
        assert persistence_identity("runtime_1") == persistence_identity("runtime_1")

    def test_schema_version_is_preserved(self) -> None:
        identity = persistence_identity("runtime_1", schema_version=2)
        assert identity.schema_version == 2
        assert identity.persistence_id == canonical_persistence_id(
            "runtime_1", schema_version=2
        )
