"""Tests for runtime models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.runtime.models import (
    Runtime,
    RuntimeContext,
    RuntimeExecution,
    RuntimeSnapshot,
    RuntimeState,
    RuntimeSummary,
)


class TestRuntimeState:
    def test_members(self) -> None:
        expected = {
            "initializing",
            "ready",
            "running",
            "paused",
            "stopping",
            "stopped",
            "failed",
        }
        assert {s.value for s in RuntimeState} == expected


class TestRuntimeContext:
    def test_construct(self) -> None:
        context = RuntimeContext(
            context_id="ctx_1",
            session_reference="session_1",
            workflow_ids=("workflow_1",),
            strategy_id="strategy_1",
            objective_ids=("objective_1",),
        )
        assert context.workflow_ids == ("workflow_1",)
        assert context.strategy_id == "strategy_1"

    def test_rejects_empty_context_id(self) -> None:
        with pytest.raises(ValueError, match="context_id is required"):
            RuntimeContext(context_id="")

    def test_frozen(self) -> None:
        context = RuntimeContext(context_id="ctx_1")
        with pytest.raises(AttributeError):
            context.workflow_ids = ()  # type: ignore[misc]


class TestRuntimeExecution:
    def test_construct(self) -> None:
        execution = RuntimeExecution(
            execution_id="execution_1",
            workflow_id="workflow_1",
            objective_id="objective_1",
            strategy_id="strategy_1",
            decision_id="decision_1",
        )
        assert execution.workflow_id == "workflow_1"
        assert execution.decision_id == "decision_1"

    def test_rejects_empty_execution_id(self) -> None:
        with pytest.raises(ValueError, match="execution_id is required"):
            RuntimeExecution(execution_id="")

    def test_frozen(self) -> None:
        execution = RuntimeExecution(execution_id="e1")
        with pytest.raises(AttributeError):
            execution.workflow_id = "w2"  # type: ignore[misc]


class TestRuntimeSnapshot:
    def test_construct(self) -> None:
        snapshot = RuntimeSnapshot(
            snapshot_id="snapshot_1",
            state=RuntimeState.READY,
            context=RuntimeContext(context_id="ctx_1"),
        )
        assert snapshot.state == RuntimeState.READY
        assert snapshot.execution is None

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="state"):
            RuntimeSnapshot(
                snapshot_id="s1",
                state="bogus",  # type: ignore[arg-type]
                context=RuntimeContext(context_id="ctx_1"),
            )

    def test_frozen(self) -> None:
        snapshot = RuntimeSnapshot(
            snapshot_id="s1",
            state=RuntimeState.INITIALIZING,
            context=RuntimeContext(context_id="ctx_1"),
        )
        with pytest.raises(AttributeError):
            snapshot.state = RuntimeState.READY  # type: ignore[misc]


class TestRuntimeSummary:
    def test_defaults(self) -> None:
        summary = RuntimeSummary()
        assert summary.state == RuntimeState.INITIALIZING
        assert summary.execution_count == 0

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            RuntimeSummary(snapshot_count=-1)

    def test_frozen(self) -> None:
        summary = RuntimeSummary()
        with pytest.raises(AttributeError):
            summary.execution_count = 2  # type: ignore[misc]


class TestRuntime:
    def test_construct(self) -> None:
        runtime = Runtime(
            runtime_id="runtime_abc",
            session_id="session_1",
        )
        assert runtime.state == RuntimeState.INITIALIZING
        assert runtime.executions == ()
        assert runtime.snapshots == ()

    def test_str(self) -> None:
        runtime = Runtime(runtime_id="runtime_abc", session_id="session_1")
        assert str(runtime) == "runtime_abc"

    def test_frozen(self) -> None:
        runtime = Runtime(runtime_id="runtime_abc", session_id="session_1")
        with pytest.raises(AttributeError):
            runtime.state = RuntimeState.READY  # type: ignore[misc]
