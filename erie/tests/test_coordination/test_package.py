"""Tests for the coordination package — exports and integration."""

from __future__ import annotations

import erie.coordination as coordination_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(coordination_pkg, "CoordinationIdentity")
        assert hasattr(coordination_pkg, "canonical_coordination_id")
        assert hasattr(coordination_pkg, "coordination_identity")
        assert hasattr(coordination_pkg, "is_coordination_id")
        assert hasattr(coordination_pkg, "COORDINATION_PREFIX")
        assert hasattr(coordination_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(coordination_pkg, "Coordination")
        assert hasattr(coordination_pkg, "CoordinationGroup")
        assert hasattr(coordination_pkg, "CoordinationMember")
        assert hasattr(coordination_pkg, "CoordinationMemberKind")
        assert hasattr(coordination_pkg, "CoordinationDependency")
        assert hasattr(coordination_pkg, "CoordinationDependencyKind")
        assert hasattr(coordination_pkg, "CoordinationObjective")
        assert hasattr(coordination_pkg, "CoordinationObjectiveKind")
        assert hasattr(coordination_pkg, "CoordinationRole")
        assert hasattr(coordination_pkg, "CoordinationState")
        assert hasattr(coordination_pkg, "CoordinationSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(coordination_pkg, "create_coordination")
        assert hasattr(coordination_pkg, "create_identity")
        assert hasattr(coordination_pkg, "add_member")
        assert hasattr(coordination_pkg, "add_dependency")
        assert hasattr(coordination_pkg, "change_state")
        assert hasattr(coordination_pkg, "update_member")
        assert hasattr(coordination_pkg, "derive_summary")
        assert hasattr(coordination_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(coordination_pkg, "STATE_TRANSITIONS")
        assert hasattr(coordination_pkg, "ValidationIssue")
        assert hasattr(coordination_pkg, "ValidationResult")
        assert hasattr(coordination_pkg, "validate_coordination")
        assert hasattr(coordination_pkg, "validate_coordination_member")
        assert hasattr(coordination_pkg, "validate_state_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(coordination_pkg, "CoordinationEngine")
        assert hasattr(coordination_pkg, "CoordinationRepository")
        assert hasattr(coordination_pkg, "CoordinationValidator")
        assert hasattr(coordination_pkg, "CoordinationIdentityProvider")
        assert hasattr(coordination_pkg, "create_coordination_for_objective")
        assert hasattr(coordination_pkg, "get_coordination")
        assert hasattr(coordination_pkg, "upsert_coordination")

    def test_exception_exports(self) -> None:
        assert hasattr(coordination_pkg, "CoordinationError")
        assert hasattr(coordination_pkg, "CoordinationValidationError")
        assert hasattr(coordination_pkg, "CoordinationIdentityError")
        assert hasattr(coordination_pkg, "CoordinationCompositionError")
        assert hasattr(coordination_pkg, "CoordinationStateError")
        assert hasattr(coordination_pkg, "CoordinationNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.coordination import (
            add_dependency,
            add_member,
            change_state,
            create_coordination,
            derive_summary,
            update_member,
            validate,
        )
        from erie.coordination.models import (
            CoordinationDependency,
            CoordinationDependencyKind,
            CoordinationMember,
            CoordinationMemberKind,
            CoordinationObjectiveKind,
            CoordinationRole,
            CoordinationState,
        )

        coordination = create_coordination(
            "objective_resolve",
            CoordinationObjectiveKind.RESOLVE_INVESTIGATION,
            description="Resolve the investigation.",
        )

        # Add members referencing engine objects.
        coordination = add_member(
            coordination,
            CoordinationMember(
                member_id="member_workflow",
                kind=CoordinationMemberKind.WORKFLOW,
                reference="workflow_1",
                role=CoordinationRole.PRIMARY,
            ),
        )
        coordination = add_member(
            coordination,
            CoordinationMember(
                member_id="member_plan",
                kind=CoordinationMemberKind.PLAN,
                reference="plan_1",
                role=CoordinationRole.SUPPORTING,
            ),
        )
        coordination = add_member(
            coordination,
            CoordinationMember(
                member_id="member_execution",
                kind=CoordinationMemberKind.EXECUTION,
                reference="execution_1",
                role=CoordinationRole.DEPENDENT,
            ),
        )

        # Semantic dependencies among members.
        coordination = add_dependency(
            coordination,
            CoordinationDependency(
                dependency_id="dep_plan",
                source_member_id="member_plan",
                target_member_id="member_workflow",
                kind=CoordinationDependencyKind.DEPENDS_ON,
            ),
        )
        coordination = add_dependency(
            coordination,
            CoordinationDependency(
                dependency_id="dep_exec",
                source_member_id="member_execution",
                target_member_id="member_plan",
                kind=CoordinationDependencyKind.REQUIRES,
            ),
        )

        # Drive the coordination to completion.
        coordination = change_state(coordination, CoordinationState.ACTIVE)
        for member in ("member_workflow", "member_plan", "member_execution"):
            coordination = update_member(
                coordination, member, state=CoordinationState.ACTIVE
            )
            coordination = update_member(
                coordination, member, state=CoordinationState.COMPLETE
            )
        coordination = change_state(coordination, CoordinationState.COMPLETE)

        summary = derive_summary(coordination)
        assert summary.member_count == 3
        assert summary.completed_members == 3
        assert summary.dependency_count == 2
        assert summary.overall_state == CoordinationState.COMPLETE
        assert validate(coordination).valid
