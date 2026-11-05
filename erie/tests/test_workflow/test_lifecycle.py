"""Tests for workflow lifecycle — pure, immutable, composing."""

from __future__ import annotations

import pytest

from erie.execution import (
    complete_step,
    create_execution,
    fail_step,
    start_step,
)
from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.workflow import (
    advance_phase,
    attach_execution,
    create_identity,
    create_workflow,
    derive_progress,
    derive_summary,
    reflect_execution,
    validate,
)
from erie.workflow.exceptions import (
    WorkflowCompositionError,
    WorkflowIdentityError,
    WorkflowStateError,
)
from erie.workflow.models import (
    Workflow,
    WorkflowIdentity,
    WorkflowPhase,
    WorkflowProgress,
    WorkflowState,
    WorkflowSummary,
)
from erie.workflow.validation import validate_workflow


def _plan():
    inv = create_investigation("case-wf")
    return build_plan(inv)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        plan = _plan()
        assert create_identity(plan) == create_identity(plan)

    def test_prefix(self) -> None:
        plan = _plan()
        assert create_identity(plan).startswith("workflow_")

    def test_rejects_missing_plan_id(self) -> None:
        class _Broken:
            plan_id = ""

        with pytest.raises(WorkflowIdentityError, match="required"):
            create_identity(_Broken())  # type: ignore[arg-type]


class TestCreateWorkflow:
    def test_initial_phase_state(self) -> None:
        workflow = create_workflow(_plan())
        assert workflow.phase == WorkflowPhase.PLANNED
        assert workflow.state == WorkflowState.CREATED
        assert workflow.execution is None

    def test_initial_history(self) -> None:
        workflow = create_workflow(_plan())
        assert len(workflow.history) == 1
        assert workflow.history[0].entry_id == "history_1"
        assert workflow.history[0].phase == WorkflowPhase.PLANNED

    def test_deterministic(self) -> None:
        plan = _plan()
        w1 = create_workflow(plan)
        w2 = create_workflow(plan)
        assert w1.workflow_id == w2.workflow_id

    def test_does_not_mutate_plan(self) -> None:
        plan = _plan()
        before = [s.step_id for s in plan.steps]
        create_workflow(plan)
        assert [s.step_id for s in plan.steps] == before

    def test_rejects_none_plan(self) -> None:
        with pytest.raises(WorkflowCompositionError, match="None"):
            create_workflow(None)  # type: ignore[arg-type]

    def test_derived_progress(self) -> None:
        workflow = create_workflow(_plan())
        assert workflow.progress.total_steps == len(workflow.plan.steps)
        assert workflow.progress.total_objectives == len(workflow.plan.objectives)
        assert workflow.progress.completion_percentage == 0.0

    def test_schema_version_two_validation(self) -> None:
        workflow = create_workflow(_plan(), schema_version=2)
        assert workflow.schema_version == 2
        assert workflow.workflow_id != create_workflow(_plan()).workflow_id
        assert validate_workflow(workflow).valid


class TestAttachExecution:
    def test_transitions_to_ready(self) -> None:
        plan = _plan()
        workflow = attach_execution(create_workflow(plan), create_execution(plan))
        assert workflow.phase == WorkflowPhase.READY
        assert workflow.state == WorkflowState.READY_TO_EXECUTE
        assert workflow.execution is not None
        assert len(workflow.history) == 2

    def test_plan_mismatch(self) -> None:
        plan = _plan()
        other_plan = build_plan(create_investigation("other-case"))
        with pytest.raises(WorkflowCompositionError, match="plan"):
            attach_execution(create_workflow(plan), create_execution(other_plan))

    def test_immutable(self) -> None:
        plan = _plan()
        workflow = create_workflow(plan)
        attach_execution(workflow, create_execution(plan))
        assert workflow.execution is None
        assert workflow.phase == WorkflowPhase.PLANNED

    def test_rejects_none_execution(self) -> None:
        plan = _plan()
        with pytest.raises(WorkflowCompositionError, match="None"):
            attach_execution(create_workflow(plan), None)  # type: ignore[arg-type]


class TestAdvancePhase:
    def test_advance_to_cancelled(self) -> None:
        workflow = advance_phase(create_workflow(_plan()), WorkflowPhase.CANCELLED)
        assert workflow.phase == WorkflowPhase.CANCELLED
        assert workflow.state == WorkflowState.CANCELLED

    def test_requires_execution_for_ready(self) -> None:
        with pytest.raises(WorkflowStateError, match="execution"):
            advance_phase(create_workflow(_plan()), WorkflowPhase.READY)

    def test_requires_execution_for_executing(self) -> None:
        plan = _plan()
        # A READY-phase workflow without an execution must not advance to
        # EXECUTING (the execution-required guard is defensive).
        workflow = create_workflow(plan)
        workflow = Workflow(
            workflow_id=workflow.workflow_id,
            plan_id=workflow.plan_id,
            investigation_id=workflow.investigation_id,
            investigation_canonical_id=workflow.investigation_canonical_id,
            plan=workflow.plan,
            phase=WorkflowPhase.READY,
            state=WorkflowState.READY_TO_EXECUTE,
            history=workflow.history,
            progress=workflow.progress,
            summary=workflow.summary,
        )
        with pytest.raises(WorkflowStateError, match="execution"):
            advance_phase(workflow, WorkflowPhase.EXECUTING)

    def test_invalid_transition(self) -> None:
        with pytest.raises(WorkflowStateError, match="not a valid transition"):
            advance_phase(create_workflow(_plan()), WorkflowPhase.EXECUTING)

    def test_terminal_no_regress(self) -> None:
        workflow = create_workflow(_plan())
        workflow = advance_phase(workflow, WorkflowPhase.CANCELLED)
        with pytest.raises(WorkflowStateError, match="not a valid transition"):
            advance_phase(workflow, WorkflowPhase.READY)

    def test_immutable(self) -> None:
        plan = _plan()
        workflow = create_workflow(plan)
        advance_phase(workflow, WorkflowPhase.CANCELLED)
        assert workflow.phase == WorkflowPhase.PLANNED


class TestReflectExecution:
    def test_reflects_running(self) -> None:
        plan = _plan()
        execution = create_execution(plan)
        execution = start_step(execution, execution.steps[0].step_id)
        workflow = attach_execution(create_workflow(plan), execution)
        workflow = reflect_execution(workflow)
        assert workflow.phase == WorkflowPhase.EXECUTING
        assert workflow.state == WorkflowState.EXECUTION_RUNNING

    def test_reflects_completed(self) -> None:
        plan = _plan()
        execution = create_execution(plan)
        for step in list(execution.steps):
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)
        workflow = attach_execution(create_workflow(plan), execution)
        workflow = reflect_execution(workflow)
        assert workflow.phase == WorkflowPhase.COMPLETED
        assert workflow.state == WorkflowState.COMPLETED
        assert workflow.progress.completion_percentage == 100.0

    def test_reflects_failed(self) -> None:
        plan = _plan()
        execution = create_execution(plan)
        execution = start_step(execution, execution.steps[0].step_id)
        execution = fail_step(execution, execution.steps[0].step_id)
        workflow = attach_execution(create_workflow(plan), execution)
        workflow = reflect_execution(workflow)
        assert workflow.phase == WorkflowPhase.FAILED
        assert workflow.state == WorkflowState.FAILED

    def test_no_execution_is_noop(self) -> None:
        workflow = create_workflow(_plan())
        assert reflect_execution(workflow) is workflow

    def test_terminal_phase_not_regressed(self) -> None:
        plan = _plan()
        # Build a workflow whose phase is terminal but whose execution completed.
        # A completed execution would normally imply COMPLETED, but the
        # workflow's terminal CANCELLED phase must not be regressed.
        workflow = create_workflow(plan)
        execution = create_execution(plan)
        for step in list(execution.steps):
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)
        workflow = Workflow(
            workflow_id=workflow.workflow_id,
            plan_id=workflow.plan_id,
            investigation_id=workflow.investigation_id,
            investigation_canonical_id=workflow.investigation_canonical_id,
            plan=workflow.plan,
            execution=execution,
            phase=WorkflowPhase.CANCELLED,
            state=WorkflowState.CANCELLED,
            history=workflow.history,
            progress=workflow.progress,
            summary=workflow.summary,
        )
        reflected = reflect_execution(workflow)
        assert reflected.phase == WorkflowPhase.CANCELLED
        assert reflected.state == WorkflowState.CANCELLED


class TestDeriveProgress:
    def test_partial_progress(self) -> None:
        plan = _plan()
        execution = create_execution(plan)
        execution = start_step(execution, execution.steps[0].step_id)
        execution = complete_step(execution, execution.steps[0].step_id)
        workflow = attach_execution(create_workflow(plan), execution)
        progress = derive_progress(workflow)
        assert progress.completed_steps >= 1
        assert progress.completion_percentage > 0.0
        assert progress.total_steps == len(plan.steps)

    def test_rejects_none(self) -> None:
        with pytest.raises(WorkflowCompositionError, match="None"):
            derive_progress(None)  # type: ignore[arg-type]

    def test_returns_progress_model(self) -> None:
        progress = derive_progress(create_workflow(_plan()))
        assert isinstance(progress, WorkflowProgress)


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        plan = _plan()
        execution = create_execution(plan)
        workflow = attach_execution(create_workflow(plan), execution)
        summary = derive_summary(workflow)
        assert isinstance(summary, WorkflowSummary)
        assert summary.has_execution is True
        assert summary.phase == WorkflowPhase.READY

    def test_rejects_none(self) -> None:
        with pytest.raises(WorkflowCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_workflow(self) -> None:
        assert validate(create_workflow(_plan())).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        plan = _plan()
        workflow = create_workflow(plan)
        identity = WorkflowIdentity(
            workflow_id=workflow.workflow_id,
            plan_id=workflow.plan_id,
            investigation_id=workflow.investigation_id,
            investigation_canonical_id=workflow.investigation_canonical_id,
        )
        assert validate(identity).valid

    def test_history(self) -> None:
        workflow = create_workflow(_plan())
        assert validate(workflow.history[0]).valid

    def test_progress(self) -> None:
        workflow = create_workflow(_plan())
        assert validate(workflow.progress).valid
