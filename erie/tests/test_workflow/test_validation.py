"""Tests for workflow validation — engine invariants and phase transitions."""

from __future__ import annotations

import pytest

from erie.execution import create_execution
from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.workflow import (
    attach_execution,
    create_workflow,
)
from erie.workflow.identity import canonical_workflow_id
from erie.workflow.models import (
    Workflow,
    WorkflowHistory,
    WorkflowIdentity,
    WorkflowPhase,
    WorkflowProgress,
    WorkflowState,
    WorkflowSummary,
)
from erie.workflow.validation import (
    PHASE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_phase_transition,
    validate_phase_transition,
    validate_workflow,
    validate_workflow_history,
    validate_workflow_identity,
    validate_workflow_progress,
    validate_workflow_summary,
)


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestPhaseTransitions:
    def test_valid_transitions(self) -> None:
        assert is_valid_phase_transition(WorkflowPhase.PLANNED, WorkflowPhase.READY)
        assert is_valid_phase_transition(WorkflowPhase.READY, WorkflowPhase.EXECUTING)
        assert is_valid_phase_transition(WorkflowPhase.EXECUTING, WorkflowPhase.COMPLETED)
        assert is_valid_phase_transition(WorkflowPhase.EXECUTING, WorkflowPhase.FAILED)

    def test_invalid_transitions(self) -> None:
        assert not is_valid_phase_transition(WorkflowPhase.PLANNED, WorkflowPhase.EXECUTING)
        assert not is_valid_phase_transition(WorkflowPhase.COMPLETED, WorkflowPhase.READY)
        assert not is_valid_phase_transition(WorkflowPhase.CANCELLED, WorkflowPhase.READY)

    def test_terminal_phases_have_no_transitions(self) -> None:
        for phase in (
            WorkflowPhase.COMPLETED,
            WorkflowPhase.FAILED,
            WorkflowPhase.CANCELLED,
        ):
            assert PHASE_TRANSITIONS[phase] == frozenset()

    def test_validate_phase_transition(self) -> None:
        assert validate_phase_transition(
            WorkflowPhase.READY, WorkflowPhase.EXECUTING
        ).valid

    def test_validate_phase_transition_invalid(self) -> None:
        result = validate_phase_transition(
            WorkflowPhase.COMPLETED, WorkflowPhase.READY
        )
        assert not result.valid
        assert any(i.code == "invalid_phase_transition" for i in result.issues)


class TestValidateHistory:
    def test_valid(self) -> None:
        entry = WorkflowHistory(
            entry_id="history_1",
            phase=WorkflowPhase.PLANNED,
            state=WorkflowState.CREATED,
        )
        assert validate_workflow_history(entry).valid

    def test_null(self) -> None:
        assert not validate_workflow_history(None).valid

    def test_empty_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="entry_id is required"):
            WorkflowHistory(
                entry_id="",
                phase=WorkflowPhase.PLANNED,
                state=WorkflowState.CREATED,
            )


class TestValidateProgress:
    def test_valid(self) -> None:
        progress = WorkflowProgress(
            completion_percentage=50.0,
            completed_steps=1,
            total_steps=2,
            remaining_steps=1,
        )
        assert validate_workflow_progress(progress).valid

    def test_remaining_mismatch(self) -> None:
        progress = WorkflowProgress(
            completion_percentage=50.0,
            completed_steps=1,
            total_steps=2,
            remaining_steps=0,
        )
        result = validate_workflow_progress(progress)
        assert not result.valid
        assert any(i.code == "remaining_steps_mismatch" for i in result.issues)

    def test_percentage_mismatch(self) -> None:
        progress = WorkflowProgress(
            completion_percentage=80.0,
            completed_steps=1,
            total_steps=2,
            remaining_steps=1,
        )
        result = validate_workflow_progress(progress)
        assert not result.valid
        assert any(i.code == "completion_percentage_mismatch" for i in result.issues)

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="completion_percentage"):
            WorkflowProgress(completion_percentage=150.0)


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = WorkflowSummary(
            phase=WorkflowPhase.READY,
            state=WorkflowState.READY_TO_EXECUTE,
            has_execution=True,
        )
        assert validate_workflow_summary(summary).valid

    def test_invalid_state_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="state"):
            WorkflowSummary(state="bogus")  # type: ignore[arg-type]


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = WorkflowIdentity(
            workflow_id=canonical_workflow_id("plan_abc"),
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert validate_workflow_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_workflow_identity(None).valid

    def test_wrong_workflow_id(self) -> None:
        identity = WorkflowIdentity(
            workflow_id="workflow_wrong",
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        result = validate_workflow_identity(identity)
        assert not result.valid
        assert any(i.code == "workflow_id_mismatch" for i in result.issues)


class TestValidateWorkflow:
    def test_valid_workflow(self) -> None:
        inv = create_investigation("case-valid")
        plan = build_plan(inv)
        workflow = create_workflow(plan)
        assert validate_workflow(workflow).valid

    def test_valid_with_execution(self) -> None:
        inv = create_investigation("case-valid")
        plan = build_plan(inv)
        workflow = attach_execution(create_workflow(plan), create_execution(plan))
        assert validate_workflow(workflow).valid

    def test_null(self) -> None:
        assert not validate_workflow(None).valid

    def test_mismatched_workflow_id(self) -> None:
        inv = create_investigation("case-mismatch")
        plan = build_plan(inv)
        workflow = Workflow(
            workflow_id="workflow_wrong",
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            plan=plan,
        )
        result = validate_workflow(workflow)
        assert not result.valid
        assert any(i.code == "workflow_id_mismatch" for i in result.issues)

    def test_phase_state_mismatch(self) -> None:
        inv = create_investigation("case-phase")
        plan = build_plan(inv)
        workflow = create_workflow(plan)
        workflow = Workflow(
            workflow_id=workflow.workflow_id,
            plan_id=workflow.plan_id,
            investigation_id=workflow.investigation_id,
            investigation_canonical_id=workflow.investigation_canonical_id,
            plan=workflow.plan,
            phase=WorkflowPhase.READY,
            state=WorkflowState.CREATED,
            history=workflow.history,
            progress=workflow.progress,
            summary=workflow.summary,
        )
        result = validate_workflow(workflow)
        assert not result.valid
        assert any(i.code == "phase_state_mismatch" for i in result.issues)

    def test_plan_id_mismatch(self) -> None:
        inv = create_investigation("case-plan-mismatch")
        plan = build_plan(inv)
        workflow = create_workflow(plan)
        workflow = Workflow(
            workflow_id=workflow.workflow_id,
            plan_id="plan_wrong",
            investigation_id=workflow.investigation_id,
            investigation_canonical_id=workflow.investigation_canonical_id,
            plan=workflow.plan,
            phase=workflow.phase,
            state=workflow.state,
            history=workflow.history,
            progress=workflow.progress,
            summary=workflow.summary,
        )
        result = validate_workflow(workflow)
        assert not result.valid
        assert any(i.code == "plan_id_mismatch" for i in result.issues)

    def test_history_out_of_sync(self) -> None:
        inv = create_investigation("case-history")
        plan = build_plan(inv)
        workflow = create_workflow(plan)
        entry = WorkflowHistory(
            entry_id="history_2",
            phase=WorkflowPhase.READY,
            state=WorkflowState.READY_TO_EXECUTE,
        )
        workflow = Workflow(
            workflow_id=workflow.workflow_id,
            plan_id=workflow.plan_id,
            investigation_id=workflow.investigation_id,
            investigation_canonical_id=workflow.investigation_canonical_id,
            plan=workflow.plan,
            phase=workflow.phase,
            state=workflow.state,
            history=workflow.history + (entry,),
            progress=workflow.progress,
            summary=workflow.summary,
        )
        result = validate_workflow(workflow)
        assert not result.valid
        assert any(i.code == "history_out_of_sync" for i in result.issues)
