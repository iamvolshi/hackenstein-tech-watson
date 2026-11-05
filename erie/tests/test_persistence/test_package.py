"""Tests for the persistence package — exports and integration."""

from __future__ import annotations

import erie.persistence as persistence_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(persistence_pkg, "PersistenceIdentity")
        assert hasattr(persistence_pkg, "canonical_persistence_id")
        assert hasattr(persistence_pkg, "canonical_snapshot_id")
        assert hasattr(persistence_pkg, "canonical_checkpoint_id")
        assert hasattr(persistence_pkg, "canonical_recovery_id")
        assert hasattr(persistence_pkg, "is_persistence_id")
        assert hasattr(persistence_pkg, "is_snapshot_id")
        assert hasattr(persistence_pkg, "PERSISTENCE_PREFIX")
        assert hasattr(persistence_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(persistence_pkg, "Persistence")
        assert hasattr(persistence_pkg, "PersistenceSnapshot")
        assert hasattr(persistence_pkg, "PersistenceCheckpoint")
        assert hasattr(persistence_pkg, "PersistenceRecovery")
        assert hasattr(persistence_pkg, "PersistenceRecoveryKind")
        assert hasattr(persistence_pkg, "PersistenceRetention")
        assert hasattr(persistence_pkg, "PersistenceSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(persistence_pkg, "create_persistence")
        assert hasattr(persistence_pkg, "create_identity")
        assert hasattr(persistence_pkg, "add_snapshot")
        assert hasattr(persistence_pkg, "create_checkpoint")
        assert hasattr(persistence_pkg, "record_recovery")
        assert hasattr(persistence_pkg, "change_retention")
        assert hasattr(persistence_pkg, "derive_summary")
        assert hasattr(persistence_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(persistence_pkg, "ValidationIssue")
        assert hasattr(persistence_pkg, "ValidationResult")
        assert hasattr(persistence_pkg, "validate_persistence")
        assert hasattr(persistence_pkg, "validate_persistence_snapshot")
        assert hasattr(persistence_pkg, "validate_persistence_checkpoint")
        assert hasattr(persistence_pkg, "validate_persistence_recovery")

    def test_contract_exports(self) -> None:
        assert hasattr(persistence_pkg, "PersistenceRegistry")
        assert hasattr(persistence_pkg, "PersistenceRepository")
        assert hasattr(persistence_pkg, "PersistenceValidator")
        assert hasattr(persistence_pkg, "PersistenceIdentityProvider")
        assert hasattr(persistence_pkg, "create_persistence_for_runtime")
        assert hasattr(persistence_pkg, "get_persistence")
        assert hasattr(persistence_pkg, "upsert_persistence")

    def test_exception_exports(self) -> None:
        assert hasattr(persistence_pkg, "PersistenceError")
        assert hasattr(persistence_pkg, "PersistenceValidationError")
        assert hasattr(persistence_pkg, "PersistenceIdentityError")
        assert hasattr(persistence_pkg, "PersistenceCompositionError")
        assert hasattr(persistence_pkg, "PersistenceNotFoundError")


class TestIntegration:
    def test_full_persistence_flow(self) -> None:
        from erie.context import create_context
        from erie.persistence import (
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
        from erie.runtime import (
            RuntimeState,
            change_state,
            create_runtime,
            create_snapshot,
        )

        # Runtime objects the persistence will reference.
        runtime = create_runtime("session_1")
        runtime = change_state(runtime, RuntimeState.READY)
        runtime = create_snapshot(runtime)
        context = create_context("investigation_1")

        persistence = create_persistence(
            runtime.runtime_id,
            session_id=runtime.session_id,
            context_id=context.context_id,
        )
        persistence = add_snapshot(
            persistence,
            runtime.snapshots[0].snapshot_id,
            runtime.state,
        )
        snapshot_id = persistence.snapshots[0].snapshot_id
        persistence = create_checkpoint(
            persistence,
            snapshot_id,
            orchestration_id="orchestration_1",
            workflow_id="workflow_1",
        )
        persistence = record_recovery(
            persistence,
            PersistenceRecoveryKind.CHECKPOINT,
            persistence.checkpoints[0].checkpoint_id,
        )
        persistence = change_retention(persistence, PersistenceRetention.PERSISTENT)

        assert validate(persistence).valid
        assert persistence.summary.snapshot_count == 1
        assert persistence.summary.checkpoint_count == 1
        assert persistence.summary.recovery_count == 1
        assert persistence.summary.retention == PersistenceRetention.PERSISTENT

        summary = derive_summary(persistence)
        assert summary == persistence.summary

        # Persistence models preservation only — nothing is stored or serialized.
        assert runtime.snapshots[0].snapshot_id == "snapshot_1"
        assert runtime.state.value == "ready"
        assert context.context_id.startswith("context_")
