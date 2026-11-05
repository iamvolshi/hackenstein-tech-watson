"""Tests for the orchestration package — exports and integration."""

from __future__ import annotations

import erie.orchestration as orchestration_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(orchestration_pkg, "OrchestrationIdentity")
        assert hasattr(orchestration_pkg, "canonical_orchestration_id")
        assert hasattr(orchestration_pkg, "orchestration_identity")
        assert hasattr(orchestration_pkg, "is_orchestration_id")
        assert hasattr(orchestration_pkg, "is_runtime_id")
        assert hasattr(orchestration_pkg, "ORCHESTRATION_PREFIX")
        assert hasattr(orchestration_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(orchestration_pkg, "Orchestration")
        assert hasattr(orchestration_pkg, "OrchestrationStage")
        assert hasattr(orchestration_pkg, "OrchestrationParticipant")
        assert hasattr(orchestration_pkg, "OrchestrationTransition")
        assert hasattr(orchestration_pkg, "OrchestrationPolicy")
        assert hasattr(orchestration_pkg, "OrchestrationState")
        assert hasattr(orchestration_pkg, "OrchestrationSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(orchestration_pkg, "create_orchestration")
        assert hasattr(orchestration_pkg, "create_identity")
        assert hasattr(orchestration_pkg, "add_participant")
        assert hasattr(orchestration_pkg, "add_stage")
        assert hasattr(orchestration_pkg, "transition")
        assert hasattr(orchestration_pkg, "change_state")
        assert hasattr(orchestration_pkg, "derive_summary")
        assert hasattr(orchestration_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(orchestration_pkg, "ValidationIssue")
        assert hasattr(orchestration_pkg, "ValidationResult")
        assert hasattr(orchestration_pkg, "validate_orchestration")
        assert hasattr(orchestration_pkg, "validate_orchestration_transition")
        assert hasattr(orchestration_pkg, "validate_orchestration_stage")
        assert hasattr(orchestration_pkg, "validate_orchestration_participant")

    def test_contract_exports(self) -> None:
        assert hasattr(orchestration_pkg, "OrchestrationRegistry")
        assert hasattr(orchestration_pkg, "OrchestrationRepository")
        assert hasattr(orchestration_pkg, "OrchestrationValidator")
        assert hasattr(orchestration_pkg, "OrchestrationIdentityProvider")
        assert hasattr(orchestration_pkg, "create_orchestration_for_workflow")
        assert hasattr(orchestration_pkg, "get_orchestration")
        assert hasattr(orchestration_pkg, "upsert_orchestration")

    def test_exception_exports(self) -> None:
        assert hasattr(orchestration_pkg, "OrchestrationError")
        assert hasattr(orchestration_pkg, "OrchestrationValidationError")
        assert hasattr(orchestration_pkg, "OrchestrationIdentityError")
        assert hasattr(orchestration_pkg, "OrchestrationCompositionError")
        assert hasattr(orchestration_pkg, "OrchestrationNotFoundError")


class TestIntegration:
    def test_full_coordination_flow(self) -> None:
        from erie.agent import AgentRole, create_agent
        from erie.orchestration import (
            add_participant,
            add_stage,
            change_state,
            create_orchestration,
            derive_summary,
            transition,
            validate,
        )
        from erie.orchestration.models import (
            OrchestrationParticipant,
            OrchestrationPolicy,
            OrchestrationResponsibility,
            OrchestrationResponsibilityKind,
            OrchestrationStage,
            OrchestrationStageKind,
            OrchestrationState,
        )
        from erie.specialist import SpecialistProfile, create_specialist

        # Runtime objects the orchestration will reference.
        coordinator = create_agent("coordinator", AgentRole.COORDINATOR)
        analyst = create_specialist("analyst", SpecialistProfile.EVIDENCE_ANALYST)

        orchestration = create_orchestration(
            "runtime_1",
            "workflow_1",
            policy=OrchestrationPolicy.CONSENSUS,
        )
        orchestration = add_participant(
            orchestration,
            OrchestrationParticipant(
                coordinator.agent_id,
                role="coordinator",
                responsibilities=(
                    OrchestrationResponsibility(
                        "r_1",
                        OrchestrationResponsibilityKind.OBJECTIVE,
                        "objective_1",
                    ),
                ),
            ),
        )
        orchestration = add_participant(
            orchestration,
            OrchestrationParticipant(analyst.specialist_id, role="analyst"),
        )
        orchestration = add_stage(
            orchestration,
            OrchestrationStage("stage_init", OrchestrationStageKind.INITIALIZED),
        )
        orchestration = add_stage(
            orchestration,
            OrchestrationStage("stage_prep", OrchestrationStageKind.PREPARED),
        )
        orchestration = transition(
            orchestration, "stage_prep", "stage_init", "restart"
        )
        orchestration = transition(
            orchestration, "stage_init", "stage_prep", "proceed"
        )
        orchestration = change_state(orchestration, OrchestrationState.ACTIVE)

        assert validate(orchestration).valid
        assert orchestration.summary.participant_count == 2
        assert orchestration.summary.stage_count == 2
        assert orchestration.summary.transition_count == 2
        assert orchestration.summary.current_state == OrchestrationState.ACTIVE
        assert orchestration.summary.current_stage == "stage_prep"
        assert orchestration.summary.policy == OrchestrationPolicy.CONSENSUS

        summary = derive_summary(orchestration)
        assert summary == orchestration.summary

        # Orchestration coordinates only — nothing is executed or invoked.
        assert coordinator.state.value == "created"
        assert analyst.agent_id == "analyst"
