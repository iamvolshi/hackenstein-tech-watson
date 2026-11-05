"""Tests for the objective package — exports and integration."""

from __future__ import annotations

import erie.objective as objective_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(objective_pkg, "ObjectiveIdentity")
        assert hasattr(objective_pkg, "canonical_objective_id")
        assert hasattr(objective_pkg, "objective_identity")
        assert hasattr(objective_pkg, "is_objective_id")
        assert hasattr(objective_pkg, "OBJECTIVE_PREFIX")
        assert hasattr(objective_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(objective_pkg, "Objective")
        assert hasattr(objective_pkg, "ObjectiveKind")
        assert hasattr(objective_pkg, "ObjectiveState")
        assert hasattr(objective_pkg, "ObjectivePriority")
        assert hasattr(objective_pkg, "ObjectiveDependency")
        assert hasattr(objective_pkg, "ObjectiveDependencyKind")
        assert hasattr(objective_pkg, "ObjectiveReference")
        assert hasattr(objective_pkg, "ObjectiveReferenceKind")
        assert hasattr(objective_pkg, "ObjectiveSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(objective_pkg, "create_objective")
        assert hasattr(objective_pkg, "create_identity")
        assert hasattr(objective_pkg, "link_plan")
        assert hasattr(objective_pkg, "link_workflow")
        assert hasattr(objective_pkg, "link_decision")
        assert hasattr(objective_pkg, "link_investigation")
        assert hasattr(objective_pkg, "add_dependency")
        assert hasattr(objective_pkg, "change_state")
        assert hasattr(objective_pkg, "change_priority")
        assert hasattr(objective_pkg, "derive_summary")
        assert hasattr(objective_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(objective_pkg, "STATE_TRANSITIONS")
        assert hasattr(objective_pkg, "ValidationIssue")
        assert hasattr(objective_pkg, "ValidationResult")
        assert hasattr(objective_pkg, "validate_objective")
        assert hasattr(objective_pkg, "validate_objective_dependency")
        assert hasattr(objective_pkg, "validate_state_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(objective_pkg, "ObjectiveEngine")
        assert hasattr(objective_pkg, "ObjectiveRepository")
        assert hasattr(objective_pkg, "ObjectiveValidator")
        assert hasattr(objective_pkg, "ObjectiveIdentityProvider")
        assert hasattr(objective_pkg, "create_objective_for_investigation")
        assert hasattr(objective_pkg, "get_objective")
        assert hasattr(objective_pkg, "upsert_objective")

    def test_exception_exports(self) -> None:
        assert hasattr(objective_pkg, "ObjectiveError")
        assert hasattr(objective_pkg, "ObjectiveValidationError")
        assert hasattr(objective_pkg, "ObjectiveIdentityError")
        assert hasattr(objective_pkg, "ObjectiveCompositionError")
        assert hasattr(objective_pkg, "ObjectiveStateError")
        assert hasattr(objective_pkg, "ObjectiveNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.decision import (
            DecisionChoice,
            DecisionType,
            create_decision,
        )
        from erie.investigation import create_investigation
        from erie.objective import (
            add_dependency,
            change_state,
            create_objective,
            derive_summary,
            link_decision,
            link_plan,
            link_workflow,
            validate,
        )
        from erie.objective.models import (
            ObjectiveDependency,
            ObjectiveDependencyKind,
            ObjectiveKind,
            ObjectivePriority,
            ObjectiveState,
        )
        from erie.planning import build_plan

        inv = create_investigation("integration-objective")
        plan = build_plan(inv)
        decision = create_decision(
            DecisionChoice(
                choice_id="choice_1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="strategy_1",
                rationale="Highest score.",
            )
        )

        objective = create_objective(
            inv.investigation_id,
            ObjectiveKind.RESOLVE_INVESTIGATION,
            description="Resolve the investigation.",
            priority=ObjectivePriority.HIGH,
        )
        objective = link_plan(objective, plan.plan_id)
        objective = link_workflow(objective, "workflow_1")
        objective = link_decision(objective, decision.decision_id)
        objective = add_dependency(
            objective,
            ObjectiveDependency(
                dependency_id="dep_chrono",
                source_objective_id=objective.objective_id,
                target_objective_id=create_objective(
                    inv.investigation_id, ObjectiveKind.ESTABLISH_CHRONOLOGY
                ).objective_id,
                kind=ObjectiveDependencyKind.REQUIRES,
            ),
        )

        summary = derive_summary(objective)
        assert summary.linked_plan_count == 1
        assert summary.linked_workflow_count == 1
        assert summary.linked_decision_count == 1
        assert summary.dependency_count == 1
        assert summary.priority == ObjectivePriority.HIGH
        assert validate(objective).valid

        # Drive the objective to achieved.
        objective = change_state(objective, ObjectiveState.ACTIVE)
        objective = change_state(objective, ObjectiveState.ACHIEVED)
        assert objective.state == ObjectiveState.ACHIEVED
        assert validate(objective).valid
