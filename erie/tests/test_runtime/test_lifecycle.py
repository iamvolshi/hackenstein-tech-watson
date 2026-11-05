"""Tests for runtime lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.runtime import (
    attach_context,
    attach_objective,
    attach_session,
    attach_strategy,
    attach_workflow,
    change_state,
    create_execution,
    create_identity,
    create_runtime,
    create_snapshot,
    derive_summary,
    validate,
)
from erie.runtime.exceptions import (
    RuntimeCompositionError,
    RuntimeIdentityError,
    RuntimeStateError,
)
from erie.runtime.models import (
    Runtime,
    RuntimeIdentity,
    RuntimeState,
    RuntimeSummary,
)
from erie.runtime.validation import validate_runtime


def _runtime() -> Runtime:
    return create_runtime("session_1")


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("session_1") == create_identity("session_1")

    def test_prefix(self) -> None:
        assert create_identity("session_1").startswith("runtime_")

    def test_rejects_empty(self) -> None:
        with pytest.raises(RuntimeIdentityError, match="required"):
            create_identity("")


class TestCreateRuntime:
    def test_creates_runtime(self) -> None:
        runtime = _runtime()
        assert isinstance(runtime, Runtime)
        assert runtime.state == RuntimeState.INITIALIZING
        assert runtime.session_id == "session_1"

    def test_deterministic(self) -> None:
        r1 = create_runtime("session_1")
        r2 = create_runtime("session_1")
        assert r1.runtime_id == r2.runtime_id
        assert r1.summary == r2.summary

    def test_rejects_empty_session(self) -> None:
        with pytest.raises(RuntimeCompositionError, match="session id"):
            create_runtime("")

    def test_schema_version_two_validation(self) -> None:
        runtime = create_runtime("session_1", schema_version=2)
        assert runtime.schema_version == 2
        assert runtime.runtime_id != _runtime().runtime_id
        assert validate_runtime(runtime).valid


class TestAttachSession:
    def test_sets_session_reference(self) -> None:
        runtime = attach_session(_runtime(), "session_1")
        assert runtime.context.session_reference == "session_1"

    def test_rejects_empty(self) -> None:
        with pytest.raises(RuntimeCompositionError, match="session reference"):
            attach_session(_runtime(), "")


class TestAttachContext:
    def test_sets_context_reference(self) -> None:
        runtime = attach_context(_runtime(), "context_1")
        assert runtime.context.context_reference == "context_1"


class TestAttachWorkflow:
    def test_adds_workflow(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        assert runtime.context.workflow_ids == ("workflow_1",)

    def test_no_duplicate(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        updated = attach_workflow(runtime, "workflow_1")
        assert updated.context.workflow_ids == ("workflow_1",)

    def test_multiple(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        updated = attach_workflow(runtime, "workflow_2")
        assert updated.context.workflow_ids == ("workflow_1", "workflow_2")


class TestAttachStrategy:
    def test_sets_strategy(self) -> None:
        runtime = attach_strategy(_runtime(), "strategy_1")
        assert runtime.context.strategy_id == "strategy_1"

    def test_replaces(self) -> None:
        runtime = attach_strategy(_runtime(), "strategy_1")
        updated = attach_strategy(runtime, "strategy_2")
        assert updated.context.strategy_id == "strategy_2"


class TestAttachObjective:
    def test_adds_objective(self) -> None:
        runtime = attach_objective(_runtime(), "objective_1")
        assert runtime.context.objective_ids == ("objective_1",)

    def test_no_duplicate(self) -> None:
        runtime = attach_objective(_runtime(), "objective_1")
        updated = attach_objective(runtime, "objective_1")
        assert updated.context.objective_ids == ("objective_1",)


class TestCreateExecution:
    def test_records_execution(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        updated = create_execution(
            runtime, workflow_id="workflow_1", objective_id="objective_1"
        )
        assert len(updated.executions) == 1
        assert updated.executions[0].execution_id == "execution_1"
        assert updated.summary.execution_count == 1

    def test_deterministic_ids(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        runtime = create_execution(runtime, workflow_id="workflow_1")
        updated = create_execution(runtime, workflow_id="workflow_1")
        assert [e.execution_id for e in updated.executions] == [
            "execution_1",
            "execution_2",
        ]

    def test_rejects_workflow_not_in_context(self) -> None:
        runtime = _runtime()
        with pytest.raises(RuntimeCompositionError, match="referenced by the runtime context"):
            create_execution(runtime, workflow_id="workflow_ghost")


class TestChangeState:
    def test_advances_state(self) -> None:
        runtime = _runtime()
        updated = change_state(runtime, RuntimeState.READY)
        assert updated.state == RuntimeState.READY
        assert updated.summary.state == RuntimeState.READY

    def test_invalid_transition(self) -> None:
        runtime = _runtime()
        with pytest.raises(RuntimeStateError, match="not a valid transition"):
            change_state(runtime, RuntimeState.RUNNING)

    def test_terminal_no_regress(self) -> None:
        runtime = _runtime()
        runtime = change_state(runtime, RuntimeState.READY)
        runtime = change_state(runtime, RuntimeState.STOPPING)
        runtime = change_state(runtime, RuntimeState.STOPPED)
        with pytest.raises(RuntimeStateError, match="not a valid transition"):
            change_state(runtime, RuntimeState.READY)

    def test_immutable(self) -> None:
        runtime = _runtime()
        change_state(runtime, RuntimeState.READY)
        assert runtime.state == RuntimeState.INITIALIZING


class TestCreateSnapshot:
    def test_captures_snapshot(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        runtime = create_execution(runtime, workflow_id="workflow_1")
        updated = create_snapshot(runtime)
        assert len(updated.snapshots) == 1
        assert updated.snapshots[0].snapshot_id == "snapshot_1"
        assert updated.snapshots[0].execution is not None
        assert updated.summary.snapshot_count == 1

    def test_captures_current_state(self) -> None:
        runtime = change_state(_runtime(), RuntimeState.READY)
        updated = create_snapshot(runtime)
        assert updated.snapshots[0].state == RuntimeState.READY

    def test_deterministic_ids(self) -> None:
        runtime = _runtime()
        runtime = create_snapshot(runtime)
        updated = create_snapshot(runtime)
        assert [s.snapshot_id for s in updated.snapshots] == [
            "snapshot_1",
            "snapshot_2",
        ]

    def test_immutable(self) -> None:
        runtime = _runtime()
        create_snapshot(runtime)
        assert len(runtime.snapshots) == 0


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        runtime = create_execution(
            runtime, workflow_id="workflow_1", objective_id="objective_1"
        )
        runtime = create_snapshot(runtime)
        summary = derive_summary(runtime)
        assert isinstance(summary, RuntimeSummary)
        assert summary.execution_count == 1
        assert summary.snapshot_count == 1
        assert summary.active_workflow == "workflow_1"
        assert summary.active_objective == "objective_1"

    def test_rejects_none(self) -> None:
        with pytest.raises(RuntimeCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_runtime(self) -> None:
        assert validate(_runtime()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = RuntimeIdentity(
            runtime_id=create_identity("session_1"),
            session_id="session_1",
        )
        assert validate(identity).valid

    def test_context(self) -> None:
        runtime = attach_workflow(_runtime(), "workflow_1")
        assert validate(runtime.context).valid

    def test_snapshot(self) -> None:
        runtime = create_snapshot(_runtime())
        assert validate(runtime.snapshots[0]).valid
