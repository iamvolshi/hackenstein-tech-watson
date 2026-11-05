"""Tests for the runtime package — exports and integration."""

from __future__ import annotations

import erie.runtime as runtime_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(runtime_pkg, "RuntimeIdentity")
        assert hasattr(runtime_pkg, "canonical_runtime_id")
        assert hasattr(runtime_pkg, "runtime_identity")
        assert hasattr(runtime_pkg, "is_runtime_id")
        assert hasattr(runtime_pkg, "RUNTIME_PREFIX")
        assert hasattr(runtime_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(runtime_pkg, "Runtime")
        assert hasattr(runtime_pkg, "RuntimeState")
        assert hasattr(runtime_pkg, "RuntimeContext")
        assert hasattr(runtime_pkg, "RuntimeExecution")
        assert hasattr(runtime_pkg, "RuntimeSnapshot")
        assert hasattr(runtime_pkg, "RuntimeSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(runtime_pkg, "create_runtime")
        assert hasattr(runtime_pkg, "create_identity")
        assert hasattr(runtime_pkg, "attach_session")
        assert hasattr(runtime_pkg, "attach_context")
        assert hasattr(runtime_pkg, "attach_workflow")
        assert hasattr(runtime_pkg, "attach_strategy")
        assert hasattr(runtime_pkg, "attach_objective")
        assert hasattr(runtime_pkg, "create_execution")
        assert hasattr(runtime_pkg, "change_state")
        assert hasattr(runtime_pkg, "create_snapshot")
        assert hasattr(runtime_pkg, "derive_summary")
        assert hasattr(runtime_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(runtime_pkg, "STATE_TRANSITIONS")
        assert hasattr(runtime_pkg, "ValidationIssue")
        assert hasattr(runtime_pkg, "ValidationResult")
        assert hasattr(runtime_pkg, "validate_runtime")
        assert hasattr(runtime_pkg, "validate_runtime_snapshot")
        assert hasattr(runtime_pkg, "validate_state_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(runtime_pkg, "RuntimeEngine")
        assert hasattr(runtime_pkg, "RuntimeRepository")
        assert hasattr(runtime_pkg, "RuntimeValidator")
        assert hasattr(runtime_pkg, "RuntimeIdentityProvider")
        assert hasattr(runtime_pkg, "create_runtime_for_session")
        assert hasattr(runtime_pkg, "get_runtime")
        assert hasattr(runtime_pkg, "upsert_runtime")

    def test_exception_exports(self) -> None:
        assert hasattr(runtime_pkg, "RuntimeError")
        assert hasattr(runtime_pkg, "RuntimeValidationError")
        assert hasattr(runtime_pkg, "RuntimeIdentityError")
        assert hasattr(runtime_pkg, "RuntimeCompositionError")
        assert hasattr(runtime_pkg, "RuntimeStateError")
        assert hasattr(runtime_pkg, "RuntimeNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.investigation import create_investigation
        from erie.runtime import (
            attach_context,
            attach_objective,
            attach_session,
            attach_strategy,
            attach_workflow,
            change_state,
            create_execution,
            create_runtime,
            create_snapshot,
            derive_summary,
            validate,
        )
        from erie.runtime.models import RuntimeState
        from erie.session import create_session

        inv = create_investigation("integration-runtime")
        session = create_session(inv)

        # Open a runtime for the session and compose the active engine objects.
        runtime = create_runtime(session.session_id)
        runtime = attach_session(runtime, session.session_id)
        runtime = attach_context(runtime, "context_1")
        runtime = attach_workflow(runtime, "workflow_1")
        runtime = attach_workflow(runtime, "workflow_2")
        runtime = attach_strategy(runtime, "strategy_1")
        runtime = attach_objective(runtime, "objective_1")

        # Drive the runtime through its lifecycle.
        runtime = change_state(runtime, RuntimeState.READY)
        runtime = create_execution(
            runtime, workflow_id="workflow_1", objective_id="objective_1"
        )
        runtime = create_snapshot(runtime)
        snapshot_before = runtime
        runtime = change_state(runtime, RuntimeState.RUNNING)
        runtime = create_snapshot(runtime)

        summary = derive_summary(runtime)
        assert summary.execution_count == 1
        assert summary.snapshot_count == 2
        assert summary.active_workflow == "workflow_1"
        assert summary.active_objective == "objective_1"
        assert summary.state == RuntimeState.RUNNING
        assert validate(runtime).valid

        # Snapshots are immutable captures of prior states.
        assert snapshot_before.snapshots[0].state == RuntimeState.READY
        assert runtime.snapshots[1].state == RuntimeState.RUNNING

        # The Runtime composes the engine — the frozen session is untouched.
        assert session.participants
        assert len(inv.references) == 0
