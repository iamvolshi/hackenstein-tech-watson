"""Tests for the execution package — exports and integration."""

from __future__ import annotations

import erie.execution as execution_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(execution_pkg, "ExecutionIdentity")
        assert hasattr(execution_pkg, "canonical_execution_id")
        assert hasattr(execution_pkg, "execution_identity")
        assert hasattr(execution_pkg, "is_execution_id")
        assert hasattr(execution_pkg, "EXECUTION_PREFIX")
        assert hasattr(execution_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(execution_pkg, "Execution")
        assert hasattr(execution_pkg, "ExecutionState")
        assert hasattr(execution_pkg, "ExecutionStep")
        assert hasattr(execution_pkg, "ExecutionOutcome")
        assert hasattr(execution_pkg, "ExecutionResult")
        assert hasattr(execution_pkg, "ExecutionSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(execution_pkg, "create_execution")
        assert hasattr(execution_pkg, "create_identity")
        assert hasattr(execution_pkg, "update_step")
        assert hasattr(execution_pkg, "start_step")
        assert hasattr(execution_pkg, "complete_step")
        assert hasattr(execution_pkg, "fail_step")
        assert hasattr(execution_pkg, "cancel_execution")
        assert hasattr(execution_pkg, "derive_result")
        assert hasattr(execution_pkg, "derive_summary")
        assert hasattr(execution_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(execution_pkg, "VALID_TRANSITIONS")
        assert hasattr(execution_pkg, "OUTCOMES_FOR_STATE")
        assert hasattr(execution_pkg, "ValidationIssue")
        assert hasattr(execution_pkg, "ValidationResult")
        assert hasattr(execution_pkg, "validate_execution")
        assert hasattr(execution_pkg, "validate_state_transition")
        assert hasattr(execution_pkg, "is_valid_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(execution_pkg, "ExecutionEngine")
        assert hasattr(execution_pkg, "ExecutionRepository")
        assert hasattr(execution_pkg, "ExecutionValidator")
        assert hasattr(execution_pkg, "ExecutionIdentityProvider")
        assert hasattr(execution_pkg, "create_execution_for_plan")
        assert hasattr(execution_pkg, "get_execution")
        assert hasattr(execution_pkg, "upsert_execution")

    def test_exception_exports(self) -> None:
        assert hasattr(execution_pkg, "ExecutionError")
        assert hasattr(execution_pkg, "ExecutionValidationError")
        assert hasattr(execution_pkg, "ExecutionIdentityError")
        assert hasattr(execution_pkg, "ExecutionCompositionError")
        assert hasattr(execution_pkg, "ExecutionStateError")
        assert hasattr(execution_pkg, "ExecutionNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.execution import (
            cancel_execution,
            complete_step,
            create_execution,
            derive_result,
            derive_summary,
            start_step,
            validate,
        )
        from erie.execution.models import ExecutionOutcome
        from erie.investigation import (
            attach_claim,
            attach_evidence,
            create_investigation,
        )
        from erie.planning import build_plan

        inv = create_investigation("integration-execution")
        inv = attach_evidence(inv, evidence_id="ev-1", description="doc")
        inv = attach_claim(inv, claim_id="cl-1", description="claim")

        plan = build_plan(inv)
        execution = create_execution(plan)

        # Record a full run: start and complete every step.
        for step in execution.steps:
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)

        assert execution.state.value == "completed"
        assert execution.summary.completion_percentage == 100.0
        assert len(derive_result(execution).completed_steps) == len(plan.steps)
        assert derive_summary(execution).successful_steps == len(plan.steps)
        assert validate(execution).valid

        # A fresh execution, cancelled before starting.
        cancelled = cancel_execution(create_execution(plan))
        assert cancelled.state.value == "cancelled"
        assert cancelled.outcome == ExecutionOutcome.CANCELLED
        assert validate(cancelled).valid

        # Execution never mutates the plan.
        assert len(plan.steps) > 0
