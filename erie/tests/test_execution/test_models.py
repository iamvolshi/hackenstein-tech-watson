"""Tests for execution models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.execution.models import (
    Execution,
    ExecutionIdentity,
    ExecutionResult,
    ExecutionState,
    ExecutionStep,
    ExecutionSummary,
)


class TestExecutionStep:
    def test_construct(self) -> None:
        step = ExecutionStep(
            step_id="step_1",
            state=ExecutionState.RUNNING,
            attempt_count=1,
            started_at="caller-marker",
        )
        assert step.step_id == "step_1"
        assert step.state == ExecutionState.RUNNING
        assert step.attempt_count == 1

    def test_rejects_empty_step_id(self) -> None:
        with pytest.raises(ValueError, match="step_id is required"):
            ExecutionStep(step_id="", state=ExecutionState.PENDING)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="state"):
            ExecutionStep(step_id="s1", state="bogus")  # type: ignore[arg-type]

    def test_rejects_invalid_outcome(self) -> None:
        with pytest.raises(ValueError, match="outcome"):
            ExecutionStep(
                step_id="s1",
                state=ExecutionState.COMPLETED,
                outcome="bogus",  # type: ignore[arg-type]
            )

    def test_rejects_negative_attempt_count(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ExecutionStep(step_id="s1", state=ExecutionState.PENDING, attempt_count=-1)

    def test_frozen(self) -> None:
        step = ExecutionStep(step_id="s1", state=ExecutionState.PENDING)
        with pytest.raises(AttributeError):
            step.state = ExecutionState.READY  # type: ignore[misc]


class TestExecutionResult:
    def test_defaults(self) -> None:
        result = ExecutionResult()
        assert result.completed_steps == ()
        assert result.remaining_steps == ()

    def test_construct(self) -> None:
        result = ExecutionResult(
            completed_steps=("s1",),
            failed_steps=("s2",),
        )
        assert result.completed_steps == ("s1",)
        assert result.failed_steps == ("s2",)

    def test_frozen(self) -> None:
        result = ExecutionResult()
        with pytest.raises(AttributeError):
            result.completed_steps = ("s1",)  # type: ignore[misc]


class TestExecutionSummary:
    def test_defaults(self) -> None:
        summary = ExecutionSummary()
        assert summary.completion_percentage == 0.0
        assert summary.current_state == ExecutionState.PENDING

    def test_rejects_completion_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 100\\]"):
            ExecutionSummary(completion_percentage=101.0)
        with pytest.raises(ValueError, match="in \\[0, 100\\]"):
            ExecutionSummary(completion_percentage=-1.0)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="current_state"):
            ExecutionSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ExecutionSummary(successful_steps=-1)

    def test_frozen(self) -> None:
        summary = ExecutionSummary()
        with pytest.raises(AttributeError):
            summary.total_steps = 5  # type: ignore[misc]


class TestExecution:
    def test_construct(self) -> None:
        execution = Execution(
            execution_id="execution_abc",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert execution.execution_id == "execution_abc"
        assert execution.plan_id == "plan_abc"
        assert execution.state == ExecutionState.PENDING

    def test_defaults(self) -> None:
        execution = Execution(
            execution_id="execution_abc",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert execution.steps == ()
        assert execution.outcome is None

    def test_str(self) -> None:
        execution = Execution(
            execution_id="execution_abc",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert str(execution) == "execution_abc"

    def test_frozen(self) -> None:
        execution = Execution(
            execution_id="execution_abc",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        with pytest.raises(AttributeError):
            execution.state = ExecutionState.COMPLETED  # type: ignore[misc]


class TestExecutionIdentity:
    def test_construct(self) -> None:
        identity = ExecutionIdentity(
            execution_id="execution_abc",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert identity.plan_id == "plan_abc"
        assert identity.execution_id == "execution_abc"

    def test_frozen(self) -> None:
        identity = ExecutionIdentity(
            execution_id="execution_abc",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        with pytest.raises(AttributeError):
            identity.plan_id = "plan_xyz"  # type: ignore[misc]
