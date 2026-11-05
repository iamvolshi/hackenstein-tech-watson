"""Tests for the workflow package — exports and integration."""

from __future__ import annotations

import erie.workflow as workflow_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(workflow_pkg, "WorkflowIdentity")
        assert hasattr(workflow_pkg, "canonical_workflow_id")
        assert hasattr(workflow_pkg, "workflow_identity")
        assert hasattr(workflow_pkg, "is_workflow_id")
        assert hasattr(workflow_pkg, "WORKFLOW_PREFIX")
        assert hasattr(workflow_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(workflow_pkg, "Workflow")
        assert hasattr(workflow_pkg, "WorkflowPhase")
        assert hasattr(workflow_pkg, "WorkflowState")
        assert hasattr(workflow_pkg, "WorkflowHistory")
        assert hasattr(workflow_pkg, "WorkflowProgress")
        assert hasattr(workflow_pkg, "WorkflowSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(workflow_pkg, "create_workflow")
        assert hasattr(workflow_pkg, "create_identity")
        assert hasattr(workflow_pkg, "attach_execution")
        assert hasattr(workflow_pkg, "advance_phase")
        assert hasattr(workflow_pkg, "reflect_execution")
        assert hasattr(workflow_pkg, "derive_progress")
        assert hasattr(workflow_pkg, "derive_summary")
        assert hasattr(workflow_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(workflow_pkg, "PHASE_TRANSITIONS")
        assert hasattr(workflow_pkg, "STATE_TO_PHASE")
        assert hasattr(workflow_pkg, "ValidationIssue")
        assert hasattr(workflow_pkg, "ValidationResult")
        assert hasattr(workflow_pkg, "validate_workflow")
        assert hasattr(workflow_pkg, "validate_phase_transition")
        assert hasattr(workflow_pkg, "is_valid_phase_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(workflow_pkg, "WorkflowEngine")
        assert hasattr(workflow_pkg, "WorkflowRepository")
        assert hasattr(workflow_pkg, "WorkflowValidator")
        assert hasattr(workflow_pkg, "WorkflowIdentityProvider")
        assert hasattr(workflow_pkg, "create_workflow_for_plan")
        assert hasattr(workflow_pkg, "get_workflow")
        assert hasattr(workflow_pkg, "upsert_workflow")

    def test_exception_exports(self) -> None:
        assert hasattr(workflow_pkg, "WorkflowError")
        assert hasattr(workflow_pkg, "WorkflowValidationError")
        assert hasattr(workflow_pkg, "WorkflowIdentityError")
        assert hasattr(workflow_pkg, "WorkflowCompositionError")
        assert hasattr(workflow_pkg, "WorkflowStateError")
        assert hasattr(workflow_pkg, "WorkflowNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.execution import (
            complete_step,
            create_execution,
            start_step,
        )
        from erie.investigation import create_investigation
        from erie.planning import build_plan
        from erie.workflow import (
            attach_execution,
            create_workflow,
            derive_progress,
            derive_summary,
            reflect_execution,
            validate,
        )
        from erie.workflow.models import WorkflowPhase

        inv = create_investigation("integration-workflow")
        plan = build_plan(inv)

        # 1. Plan -> workflow.
        workflow = create_workflow(plan)
        assert workflow.phase == WorkflowPhase.PLANNED
        assert validate(workflow).valid

        # 2. Create execution and run it to completion.
        execution = create_execution(plan)
        for step in list(execution.steps):
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)

        # 3. Attach the completed execution and reflect it.
        workflow = attach_execution(workflow, execution)
        workflow = reflect_execution(workflow)

        assert workflow.phase == WorkflowPhase.COMPLETED
        assert workflow.progress.completion_percentage == 100.0
        assert workflow.progress.completed_objectives == workflow.progress.total_objectives
        assert derive_progress(workflow).completed_steps == len(plan.steps)
        assert derive_summary(workflow).overall_outcome is not None
        assert validate(workflow).valid

        # History grows monotonically and is never mutated.
        history_count = len(workflow.history)
        assert history_count >= 3
        assert [h.entry_id for h in workflow.history] == [
            f"history_{i}" for i in range(1, history_count + 1)
        ]

        # The composed plan is never mutated by the workflow.
        assert len(plan.steps) == len(execution.steps)
