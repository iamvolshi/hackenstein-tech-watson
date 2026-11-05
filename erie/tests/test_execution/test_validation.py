"""Tests for execution validation — engine invariants and state transitions."""

from __future__ import annotations

import pytest

from erie.execution import create_execution
from erie.execution.identity import canonical_execution_id
from erie.execution.models import (
    Execution,
    ExecutionIdentity,
    ExecutionOutcome,
    ExecutionResult,
    ExecutionState,
    ExecutionStep,
    ExecutionSummary,
)
from erie.execution.validation import (
    OUTCOMES_FOR_STATE,
    VALID_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_transition,
    validate_execution,
    validate_execution_identity,
    validate_execution_result,
    validate_execution_step,
    validate_execution_summary,
    validate_state_transition,
)
from erie.investigation import create_investigation
from erie.planning import build_plan


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestStateTransitions:
    def test_valid_transition(self) -> None:
        assert is_valid_transition(ExecutionState.PENDING, ExecutionState.READY)
        assert is_valid_transition(ExecutionState.READY, ExecutionState.RUNNING)
        assert is_valid_transition(ExecutionState.RUNNING, ExecutionState.COMPLETED)
        assert is_valid_transition(ExecutionState.RUNNING, ExecutionState.FAILED)

    def test_invalid_transition(self) -> None:
        assert not is_valid_transition(ExecutionState.PENDING, ExecutionState.COMPLETED)
        assert not is_valid_transition(ExecutionState.COMPLETED, ExecutionState.READY)
        assert not is_valid_transition(ExecutionState.FAILED, ExecutionState.RUNNING)
        assert not is_valid_transition(ExecutionState.CANCELLED, ExecutionState.READY)

    def test_terminal_states_have_no_transitions(self) -> None:
        for state in (ExecutionState.COMPLETED, ExecutionState.FAILED, ExecutionState.CANCELLED):
            assert VALID_TRANSITIONS[state] == frozenset()

    def test_validate_state_transition(self) -> None:
        result = validate_state_transition(ExecutionState.RUNNING, ExecutionState.COMPLETED)
        assert result.valid

    def test_validate_state_transition_invalid(self) -> None:
        result = validate_state_transition(ExecutionState.COMPLETED, ExecutionState.READY)
        assert not result.valid
        assert any(i.code == "invalid_transition" for i in result.issues)

    def test_every_state_has_outcome_map(self) -> None:
        for state in ExecutionState:
            assert state in OUTCOMES_FOR_STATE


class TestValidateStep:
    def test_valid_pending(self) -> None:
        step = ExecutionStep(step_id="s1", state=ExecutionState.PENDING)
        assert validate_execution_step(step).valid

    def test_valid_terminal(self) -> None:
        step = ExecutionStep(
            step_id="s1",
            state=ExecutionState.COMPLETED,
            outcome=ExecutionOutcome.SUCCESS,
        )
        assert validate_execution_step(step).valid

    def test_null(self) -> None:
        assert not validate_execution_step(None).valid

    def test_inconsistent_outcome(self) -> None:
        step = ExecutionStep(
            step_id="s1",
            state=ExecutionState.PENDING,
            outcome=ExecutionOutcome.SUCCESS,
        )
        result = validate_execution_step(step)
        assert not result.valid
        assert any(i.code == "inconsistent_outcome" for i in result.issues)

    def test_invalid_state_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="state"):
            ExecutionStep(step_id="s1", state="bogus")  # type: ignore[arg-type]


class TestValidateResult:
    def test_valid_partition(self) -> None:
        result = ExecutionResult(
            completed_steps=("s1",),
            remaining_steps=("s2",),
        )
        assert validate_execution_result(result, ("s1", "s2")).valid

    def test_null_ok(self) -> None:
        assert validate_execution_result(None).valid

    def test_overlapping_sets(self) -> None:
        result = ExecutionResult(
            completed_steps=("s1",),
            remaining_steps=("s1",),
        )
        val = validate_execution_result(result, ("s1",))
        assert not val.valid
        assert any(i.code == "duplicate_step_in_result" for i in val.issues)

    def test_partition_mismatch(self) -> None:
        result = ExecutionResult(completed_steps=("s1",))
        val = validate_execution_result(result, ("s1", "s2"))
        assert not val.valid
        assert any(i.code == "result_partition_mismatch" for i in val.issues)


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = ExecutionSummary(
            completion_percentage=50.0,
            current_state=ExecutionState.RUNNING,
            total_steps=2,
        )
        assert validate_execution_summary(summary).valid

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="completion_percentage"):
            ExecutionSummary(completion_percentage=150.0)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = ExecutionIdentity(
            execution_id=canonical_execution_id("plan_abc"),
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert validate_execution_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_execution_identity(None).valid

    def test_wrong_execution_id(self) -> None:
        identity = ExecutionIdentity(
            execution_id="execution_wrong",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        result = validate_execution_identity(identity)
        assert not result.valid
        assert any(i.code == "execution_id_mismatch" for i in result.issues)


class TestValidateExecution:
    def test_valid_execution(self) -> None:
        inv = create_investigation("case-valid")
        plan = build_plan(inv)
        execution = create_execution(plan)
        assert validate_execution(execution).valid

    def test_null(self) -> None:
        assert not validate_execution(None).valid

    def test_mismatched_execution_id(self) -> None:
        inv = create_investigation("case-mismatch")
        plan = build_plan(inv)
        execution = Execution(
            execution_id="execution_wrong",
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
        )
        result = validate_execution(execution)
        assert not result.valid
        assert any(i.code == "execution_id_mismatch" for i in result.issues)

    def test_duplicate_step_ids(self) -> None:
        inv = create_investigation("case-dupe")
        plan = build_plan(inv)
        step = ExecutionStep(step_id="step_dup", state=ExecutionState.PENDING)
        execution = Execution(
            execution_id=canonical_execution_id(plan.plan_id),
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            steps=(step, step),
        )
        result = validate_execution(execution)
        assert not result.valid
        assert any(i.code == "duplicate_step_id" for i in result.issues)
