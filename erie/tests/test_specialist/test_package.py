"""Tests for the specialist package — exports and integration."""

from __future__ import annotations

import erie.specialist as specialist_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(specialist_pkg, "SpecialistIdentity")
        assert hasattr(specialist_pkg, "canonical_specialist_id")
        assert hasattr(specialist_pkg, "specialist_identity")
        assert hasattr(specialist_pkg, "is_specialist_id")
        assert hasattr(specialist_pkg, "SPECIALIST_PREFIX")
        assert hasattr(specialist_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(specialist_pkg, "Specialist")
        assert hasattr(specialist_pkg, "SpecialistProfile")
        assert hasattr(specialist_pkg, "SpecialistAvailability")
        assert hasattr(specialist_pkg, "SpecialistExpertise")
        assert hasattr(specialist_pkg, "SpecialistAssignment")
        assert hasattr(specialist_pkg, "SpecialistAssignmentKind")
        assert hasattr(specialist_pkg, "SpecialistSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(specialist_pkg, "create_specialist")
        assert hasattr(specialist_pkg, "create_identity")
        assert hasattr(specialist_pkg, "attach_agent")
        assert hasattr(specialist_pkg, "add_expertise")
        assert hasattr(specialist_pkg, "assign")
        assert hasattr(specialist_pkg, "change_availability")
        assert hasattr(specialist_pkg, "derive_summary")
        assert hasattr(specialist_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(specialist_pkg, "ValidationIssue")
        assert hasattr(specialist_pkg, "ValidationResult")
        assert hasattr(specialist_pkg, "validate_specialist")
        assert hasattr(specialist_pkg, "validate_specialist_expertise")
        assert hasattr(specialist_pkg, "validate_specialist_assignment")

    def test_contract_exports(self) -> None:
        assert hasattr(specialist_pkg, "SpecialistRegistry")
        assert hasattr(specialist_pkg, "SpecialistRepository")
        assert hasattr(specialist_pkg, "SpecialistValidator")
        assert hasattr(specialist_pkg, "SpecialistIdentityProvider")
        assert hasattr(specialist_pkg, "create_specialist_for_agent")
        assert hasattr(specialist_pkg, "get_specialist")
        assert hasattr(specialist_pkg, "upsert_specialist")

    def test_exception_exports(self) -> None:
        assert hasattr(specialist_pkg, "SpecialistError")
        assert hasattr(specialist_pkg, "SpecialistValidationError")
        assert hasattr(specialist_pkg, "SpecialistIdentityError")
        assert hasattr(specialist_pkg, "SpecialistCompositionError")
        assert hasattr(specialist_pkg, "SpecialistNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.agent import AgentRole, create_agent
        from erie.capability import CapabilityKind, create_capability
        from erie.specialist import (
            add_expertise,
            assign,
            change_availability,
            create_specialist,
            derive_summary,
            validate,
        )
        from erie.specialist.models import (
            SpecialistAssignment,
            SpecialistAssignmentKind,
            SpecialistAvailability,
            SpecialistExpertise,
            SpecialistProfile,
        )

        # The runtime objects the specialist will reference.
        agent = create_agent("assessment-specialist", AgentRole.ANALYST)
        assessment_capability = create_capability(
            "assessment", CapabilityKind.ASSESSMENT
        )
        planning_capability = create_capability("planning", CapabilityKind.PLANNING)

        # Specialize the agent with declared expertise.
        specialist = create_specialist(
            agent.agent_id, SpecialistProfile.ASSESSMENT_SPECIALIST
        )
        specialist = add_expertise(
            specialist,
            SpecialistExpertise(
                expertise_id="exp_assessment",
                capability_reference=assessment_capability.capability_id,
                description="Assesses investigations.",
            ),
        )
        specialist = add_expertise(
            specialist,
            SpecialistExpertise(
                expertise_id="exp_planning",
                capability_reference=planning_capability.capability_id,
                description="Builds plans.",
            ),
        )
        specialist = assign(
            specialist,
            SpecialistAssignment(
                assignment_id="assign_objective",
                kind=SpecialistAssignmentKind.OBJECTIVE,
                reference="objective_1",
            ),
        )
        specialist = change_availability(specialist, SpecialistAvailability.BUSY)

        summary = derive_summary(specialist)
        assert summary.profile == SpecialistProfile.ASSESSMENT_SPECIALIST
        assert summary.expertise_count == 2
        assert summary.assignment_count == 1
        assert summary.availability == SpecialistAvailability.BUSY
        assert validate(specialist).valid

        # A specialist can be available while assigned — availability is
        # independent of assignments.
        specialist = change_availability(specialist, SpecialistAvailability.AVAILABLE)
        assert len(specialist.assignments) == 1
        assert validate(specialist).valid

        # Specialists consume the runtime — the agent is untouched.
        assert agent.state.value == "created"
        assert len(agent.capabilities) == 0
