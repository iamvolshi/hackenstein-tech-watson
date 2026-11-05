"""Tests for the agent package — exports and integration."""

from __future__ import annotations

import erie.agent as agent_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(agent_pkg, "AgentIdentity")
        assert hasattr(agent_pkg, "canonical_agent_id")
        assert hasattr(agent_pkg, "agent_identity")
        assert hasattr(agent_pkg, "is_agent_id")
        assert hasattr(agent_pkg, "AGENT_PREFIX")
        assert hasattr(agent_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(agent_pkg, "Agent")
        assert hasattr(agent_pkg, "AgentState")
        assert hasattr(agent_pkg, "AgentRole")
        assert hasattr(agent_pkg, "AgentCapability")
        assert hasattr(agent_pkg, "AgentAssignment")
        assert hasattr(agent_pkg, "AgentAssignmentKind")
        assert hasattr(agent_pkg, "AgentAssignmentStatus")
        assert hasattr(agent_pkg, "AgentSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(agent_pkg, "create_agent")
        assert hasattr(agent_pkg, "create_identity")
        assert hasattr(agent_pkg, "add_capability")
        assert hasattr(agent_pkg, "assign")
        assert hasattr(agent_pkg, "clear_assignment")
        assert hasattr(agent_pkg, "change_state")
        assert hasattr(agent_pkg, "derive_summary")
        assert hasattr(agent_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(agent_pkg, "STATE_TRANSITIONS")
        assert hasattr(agent_pkg, "ValidationIssue")
        assert hasattr(agent_pkg, "ValidationResult")
        assert hasattr(agent_pkg, "validate_agent")
        assert hasattr(agent_pkg, "validate_agent_assignment")
        assert hasattr(agent_pkg, "validate_state_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(agent_pkg, "AgentRegistry")
        assert hasattr(agent_pkg, "AgentRepository")
        assert hasattr(agent_pkg, "AgentValidator")
        assert hasattr(agent_pkg, "AgentIdentityProvider")
        assert hasattr(agent_pkg, "create_agent_for_role")
        assert hasattr(agent_pkg, "get_agent")
        assert hasattr(agent_pkg, "upsert_agent")

    def test_exception_exports(self) -> None:
        assert hasattr(agent_pkg, "AgentError")
        assert hasattr(agent_pkg, "AgentValidationError")
        assert hasattr(agent_pkg, "AgentIdentityError")
        assert hasattr(agent_pkg, "AgentCompositionError")
        assert hasattr(agent_pkg, "AgentStateError")
        assert hasattr(agent_pkg, "AgentNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.agent import (
            add_capability,
            assign,
            change_state,
            clear_assignment,
            create_agent,
            derive_summary,
            validate,
        )
        from erie.agent.models import (
            AgentAssignment,
            AgentAssignmentKind,
            AgentCapability,
            AgentRole,
            AgentState,
        )
        from erie.capability import CapabilityKind, create_capability
        from erie.investigation import create_investigation
        from erie.session import create_session

        # The engine objects the agent will reference.
        investigation = create_investigation("integration-agent")
        session = create_session(investigation)
        capability = create_capability("assessment", CapabilityKind.ASSESSMENT)

        # Create an investigator agent that advertises the assessment
        # capability and is assigned to a workflow within a session.
        agent = create_agent("lead-investigator", AgentRole.INVESTIGATOR)
        agent = add_capability(
            agent,
            AgentCapability(
                capability_id="cap_assessment",
                capability_reference=capability.capability_id,
                description="Can assess investigations.",
            ),
        )
        agent = change_state(agent, AgentState.IDLE)
        agent = assign(
            agent,
            AgentAssignment(
                assignment_id="assign_workflow",
                kind=AgentAssignmentKind.WORKFLOW,
                reference="workflow_1",
            ),
        )
        agent = change_state(agent, AgentState.WORKING)
        agent = change_state(agent, AgentState.COMPLETED)

        summary = derive_summary(agent)
        assert summary.current_state == AgentState.COMPLETED
        assert summary.capability_count == 1
        assert summary.assignment_status.value == "assigned"
        assert validate(agent).valid

        # A reviewer agent clears its assignment and returns to idle.
        reviewer = create_agent("reviewer", AgentRole.REVIEWER)
        reviewer = change_state(reviewer, AgentState.IDLE)
        reviewer = assign(
            reviewer,
            AgentAssignment(
                assignment_id="assign_review",
                kind=AgentAssignmentKind.DECISION,
                reference="decision_1",
            ),
        )
        reviewer = clear_assignment(reviewer)
        assert reviewer.state == AgentState.IDLE
        assert validate(reviewer).valid

        # Agents consume the engine — the session is untouched.
        assert session.participants
        assert len(investigation.references) == 0
