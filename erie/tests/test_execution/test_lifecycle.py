"""Tests for execution lifecycle — pure, immutable, state-recording."""

from __future__ import annotations

import pytest

from erie.execution import (
    cancel_execution,
    complete_step,
    create_execution,
    create_identity,
    derive_result,
    derive_summary,
    fail_step,
    start_step,
    update_step,
    validate,
)
from erie.execution.exceptions import (
    ExecutionCompositionError,
    ExecutionIdentityError,
    ExecutionNotFoundError,
    ExecutionStateError,
)
from erie.execution.identity import execution_identity
from erie.execution.models import (
    Execution,
    ExecutionIdentity,
    ExecutionOutcome,
    ExecutionState,
)
from erie.investigation import create_investigation
from erie.planning import build_plan


def _execution():
    inv = create_investigation("case-exec")
    plan = build_plan(inv)
    return create_execution(plan)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        inv = create_investigation("case-id")
        plan = build_plan(inv)
        assert create_identity(plan) == create_identity(plan)

    def test_prefix(self) -> None:
        inv = create_investigation("case-id")
        plan = build_plan(inv)
        assert create_identity(plan).startswith("execution_")

    def test_rejects_missing_plan_id(self) -> None:
        class _Broken:
            plan_id = ""

        with pytest.raises(ExecutionIdentityError, match="required"):
            create_identity(_Broken())  # type: ignore[arg-type]


class TestCreateExecution:
    def test_creates_step_per_plan_step(self) -> None:
        inv = create_investigation("case-create")
        plan = build_plan(inv)
        execution = create_execution(plan)
        assert isinstance(execution, Execution)
        assert len(execution.steps) == len(plan.steps)
        assert {s.step_id for s in execution.steps} == {s.step_id for s in plan.steps}

    def test_initial_state_pending(self) -> None:
        execution = _execution()
        assert execution.state == ExecutionState.PENDING
        assert all(s.state == ExecutionState.PENDING for s in execution.steps)
        assert all(s.attempt_count == 0 for s in execution.steps)

    def test_deterministic(self) -> None:
        inv = create_investigation("case-create")
        plan = build_plan(inv)
        e1 = create_execution(plan)
        e2 = create_execution(plan)
        assert e1.execution_id == e2.execution_id

    def test_does_not_mutate_plan(self) -> None:
        inv = create_investigation("case-create")
        plan = build_plan(inv)
        before = [s.step_id for s in plan.steps]
        create_execution(plan)
        assert [s.step_id for s in plan.steps] == before

    def test_rejects_none_plan(self) -> None:
        with pytest.raises(ExecutionCompositionError, match="None"):
            create_execution(None)  # type: ignore[arg-type]


class TestSchemaVersion:
    def test_v2_execution_validates(self) -> None:
        inv = create_investigation("case-exec-v2")
        plan = build_plan(inv)
        execution = create_execution(plan, schema_version=2)
        assert execution.schema_version == 2
        assert validate(execution).valid

    def test_v2_identity_bundle_validates(self) -> None:
        inv = create_investigation("case-exec-v2")
        plan = build_plan(inv)
        identity = execution_identity(plan, schema_version=2)
        assert identity.schema_version == 2
        assert validate(identity).valid


class TestUpdateStep:
    def test_transition_pending_to_ready(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        updated = update_step(execution, step_id, state=ExecutionState.READY)
        target = next(s for s in updated.steps if s.step_id == step_id)
        assert target.state == ExecutionState.READY
        assert target.outcome is None

    def test_immutable(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        update_step(execution, step_id, state=ExecutionState.READY)
        target = next(s for s in execution.steps if s.step_id == step_id)
        assert target.state == ExecutionState.PENDING

    def test_complete_requires_outcome(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = update_step(execution, step_id, state=ExecutionState.RUNNING)
        with pytest.raises(ExecutionStateError, match="outcome"):
            update_step(execution, step_id, state=ExecutionState.COMPLETED)

    def test_invalid_transition(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = update_step(execution, step_id, state=ExecutionState.RUNNING)
        execution = update_step(
            execution, step_id, state=ExecutionState.COMPLETED,
            outcome=ExecutionOutcome.SUCCESS,
        )
        with pytest.raises(ExecutionStateError, match="not a valid transition"):
            update_step(execution, step_id, state=ExecutionState.READY)

    def test_terminal_not_regressed(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = update_step(execution, step_id, state=ExecutionState.RUNNING)
        execution = update_step(
            execution, step_id, state=ExecutionState.COMPLETED,
            outcome=ExecutionOutcome.SUCCESS,
        )
        with pytest.raises(ExecutionStateError, match="not a valid transition"):
            update_step(execution, step_id, state=ExecutionState.RUNNING)

    def test_notes_and_markers(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        updated = update_step(
            execution,
            step_id,
            state=ExecutionState.READY,
            started_at="caller-start",
            notes="ready to go",
        )
        target = next(s for s in updated.steps if s.step_id == step_id)
        assert target.started_at == "caller-start"
        assert target.notes == "ready to go"

    def test_step_not_found(self) -> None:
        execution = _execution()
        with pytest.raises(ExecutionNotFoundError, match="not found"):
            update_step(execution, "step_missing", state=ExecutionState.READY)


class TestStartStep:
    def test_increments_attempt_count(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        updated = start_step(execution, step_id)
        target = next(s for s in updated.steps if s.step_id == step_id)
        assert target.state == ExecutionState.RUNNING
        assert target.attempt_count == 1

    def test_from_pending(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        updated = start_step(execution, step_id)
        assert updated.state == ExecutionState.RUNNING

    def test_invalid_from_completed(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = update_step(execution, step_id, state=ExecutionState.RUNNING)
        execution = update_step(
            execution, step_id, state=ExecutionState.COMPLETED,
            outcome=ExecutionOutcome.SUCCESS,
        )
        with pytest.raises(ExecutionStateError, match="not a valid transition"):
            start_step(execution, step_id)


class TestCompleteStep:
    def test_completes_with_success(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = start_step(execution, step_id)
        updated = complete_step(
            execution, step_id, outcome=ExecutionOutcome.SUCCESS,
            completed_at="caller-end",
        )
        target = next(s for s in updated.steps if s.step_id == step_id)
        assert target.state == ExecutionState.COMPLETED
        assert target.outcome == ExecutionOutcome.SUCCESS
        assert target.completed_at == "caller-end"

    def test_completion_percentage_derived(self) -> None:
        execution = _execution()
        total = len(execution.steps)
        for index, step in enumerate(execution.steps):
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)
            expected = round((index + 1) / total * 100.0, 1)
            assert execution.summary.completion_percentage == expected

    def test_all_completed_is_complete(self) -> None:
        execution = _execution()
        for step in execution.steps:
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)
        assert execution.state == ExecutionState.COMPLETED
        assert execution.outcome == ExecutionOutcome.SUCCESS

    def test_invalid_outcome(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = start_step(execution, step_id)
        with pytest.raises(ExecutionStateError, match="not valid for completed"):
            complete_step(execution, step_id, outcome=ExecutionOutcome.CANCELLED)


class TestFailStep:
    def test_fails_step(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = start_step(execution, step_id)
        updated = fail_step(execution, step_id)
        target = next(s for s in updated.steps if s.step_id == step_id)
        assert target.state == ExecutionState.FAILED
        assert target.outcome == ExecutionOutcome.FAILURE
        assert updated.state == ExecutionState.FAILED
        assert updated.outcome == ExecutionOutcome.FAILURE

    def test_cannot_fail_pending(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        with pytest.raises(ExecutionStateError, match="not a valid transition"):
            fail_step(execution, step_id)


class TestCancelExecution:
    def test_cancels_in_progress_steps(self) -> None:
        execution = _execution()
        step_id = execution.steps[0].step_id
        execution = start_step(execution, step_id)
        execution = complete_step(execution, step_id)
        updated = cancel_execution(execution)
        assert updated.state == ExecutionState.CANCELLED
        assert updated.outcome == ExecutionOutcome.CANCELLED
        terminal = [s for s in updated.steps if s.state == ExecutionState.COMPLETED]
        cancelled = [s for s in updated.steps if s.state == ExecutionState.CANCELLED]
        assert terminal and cancelled

    def test_immutable(self) -> None:
        execution = _execution()
        cancel_execution(execution)
        assert execution.state == ExecutionState.PENDING


class TestDeriveResult:
    def test_partitions_steps(self) -> None:
        execution = _execution()
        first = execution.steps[0].step_id
        execution = start_step(execution, first)
        execution = complete_step(execution, first)
        result = derive_result(execution)
        assert result.completed_steps == (first,)
        assert len(result.remaining_steps) == len(execution.steps) - 1
        assert not result.failed_steps
        assert not result.blocked_steps

    def test_rejects_none(self) -> None:
        with pytest.raises(ExecutionCompositionError, match="None"):
            derive_result(None)  # type: ignore[arg-type]


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        execution = _execution()
        for step in list(execution.steps)[:1]:
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)
        summary = derive_summary(execution)
        assert summary.successful_steps >= 1
        assert summary.total_steps == len(execution.steps)

    def test_rejects_none(self) -> None:
        with pytest.raises(ExecutionCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_execution(self) -> None:
        assert validate(_execution()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        execution = _execution()
        identity = ExecutionIdentity(
            execution_id=execution.execution_id,
            plan_id=execution.plan_id,
            investigation_id=execution.investigation_id,
            investigation_canonical_id=execution.investigation_canonical_id,
        )
        assert validate(identity).valid

    def test_step(self) -> None:
        execution = _execution()
        assert validate(execution.steps[0]).valid
