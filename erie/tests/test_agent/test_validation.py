"""Tests for agent validation — invariants."""

from __future__ import annotations

import pytest

from erie.agent import create_agent
from erie.agent.identity import canonical_agent_id
from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentAssignmentKind,
    AgentAssignmentStatus,
    AgentCapability,
    AgentIdentity,
    AgentRole,
    AgentState,
    AgentSummary,
)
from erie.agent.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_state_transition,
    validate_agent,
    validate_agent_assignment,
    validate_agent_capability,
    validate_agent_identity,
    validate_agent_summary,
    validate_state_transition,
)


def _capability() -> AgentCapability:
    return AgentCapability(
        capability_id="cap_1",
        capability_reference="capability_assessment",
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


class TestStateTransitions:
    def test_valid_transitions(self) -> None:
        assert is_valid_state_transition(AgentState.CREATED, AgentState.IDLE)
        assert is_valid_state_transition(AgentState.IDLE, AgentState.ASSIGNED)
        assert is_valid_state_transition(AgentState.ASSIGNED, AgentState.WORKING)
        assert is_valid_state_transition(AgentState.WORKING, AgentState.COMPLETED)
        assert is_valid_state_transition(AgentState.OFFLINE, AgentState.IDLE)

    def test_invalid_transitions(self) -> None:
        assert not is_valid_state_transition(AgentState.CREATED, AgentState.COMPLETED)
        assert not is_valid_state_transition(AgentState.COMPLETED, AgentState.IDLE)
        assert not is_valid_state_transition(AgentState.FAILED, AgentState.IDLE)

    def test_terminal_states_have_no_transitions(self) -> None:
        for state in (AgentState.COMPLETED, AgentState.FAILED):
            assert STATE_TRANSITIONS[state] == frozenset()

    def test_validate_state_transition_invalid(self) -> None:
        result = validate_state_transition(AgentState.COMPLETED, AgentState.IDLE)
        assert not result.valid
        assert any(i.code == "invalid_transition" for i in result.issues)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = AgentIdentity(
            agent_id=canonical_agent_id("investigator"),
            agent_name="investigator",
        )
        assert validate_agent_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_agent_identity(None).valid

    def test_wrong_agent_id(self) -> None:
        identity = AgentIdentity(
            agent_id="agent_wrong",
            agent_name="investigator",
        )
        result = validate_agent_identity(identity)
        assert not result.valid
        assert any(i.code == "agent_id_mismatch" for i in result.issues)


class TestValidateCapability:
    def test_valid(self) -> None:
        assert validate_agent_capability(_capability()).valid

    def test_null(self) -> None:
        assert not validate_agent_capability(None).valid


class TestValidateAssignment:
    def test_valid(self) -> None:
        assignment = AgentAssignment(
            assignment_id="a1",
            kind=AgentAssignmentKind.WORKFLOW,
            reference="workflow_1",
        )
        assert validate_agent_assignment(assignment).valid

    def test_null_ok(self) -> None:
        assert validate_agent_assignment(None).valid

    def test_empty_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            AgentAssignment(
                assignment_id="a1",
                kind=AgentAssignmentKind.WORKFLOW,
                reference="",
            )


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = AgentSummary(
            agent_id="a1",
            current_state=AgentState.WORKING,
            current_role=AgentRole.REVIEWER,
            assignment_status=AgentAssignmentStatus.ASSIGNED,
        )
        assert validate_agent_summary(summary).valid

    def test_invalid_assignment_status_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="assignment_status"):
            AgentSummary(assignment_status="bogus")  # type: ignore[arg-type]


class TestValidateAgent:
    def test_valid_created(self) -> None:
        agent = create_agent("investigator", AgentRole.INVESTIGATOR)
        assert validate_agent(agent).valid

    def test_valid_with_capability(self) -> None:
        agent = create_agent("investigator", AgentRole.INVESTIGATOR)
        from erie.agent import add_capability

        agent = add_capability(agent, _capability())
        assert validate_agent(agent).valid

    def test_null(self) -> None:
        assert not validate_agent(None).valid

    def test_mismatched_agent_id(self) -> None:
        agent = Agent(
            agent_id="agent_wrong",
            agent_name="investigator",
            role=AgentRole.INVESTIGATOR,
        )
        result = validate_agent(agent)
        assert not result.valid
        assert any(i.code == "agent_id_mismatch" for i in result.issues)

    def test_duplicate_capabilities(self) -> None:
        capability = _capability()
        agent = Agent(
            agent_id=canonical_agent_id("investigator"),
            agent_name="investigator",
            role=AgentRole.INVESTIGATOR,
            capabilities=(capability, capability),
        )
        result = validate_agent(agent)
        assert not result.valid
        assert any(i.code == "duplicate_capability_id" for i in result.issues)

    def test_assigned_without_assignment(self) -> None:
        agent = create_agent("investigator", AgentRole.INVESTIGATOR)
        agent = Agent(
            agent_id=agent.agent_id,
            agent_name=agent.agent_name,
            role=agent.role,
            state=AgentState.ASSIGNED,
            capabilities=agent.capabilities,
            assignment=None,
            summary=agent.summary,
        )
        result = validate_agent(agent)
        assert not result.valid
        assert any(i.code == "assigned_without_assignment" for i in result.issues)

    def test_assignment_without_active_state(self) -> None:
        agent = create_agent("investigator", AgentRole.INVESTIGATOR)
        agent = Agent(
            agent_id=agent.agent_id,
            agent_name=agent.agent_name,
            role=agent.role,
            state=AgentState.CREATED,
            capabilities=agent.capabilities,
            assignment=AgentAssignment(
                assignment_id="a1",
                kind=AgentAssignmentKind.WORKFLOW,
                reference="workflow_1",
            ),
            summary=agent.summary,
        )
        result = validate_agent(agent)
        assert not result.valid
        assert any(i.code == "assignment_without_active_state" for i in result.issues)

    def test_summary_consistency(self) -> None:
        agent = create_agent("investigator", AgentRole.INVESTIGATOR)
        agent = Agent(
            agent_id=agent.agent_id,
            agent_name=agent.agent_name,
            role=agent.role,
            state=agent.state,
            capabilities=agent.capabilities,
            assignment=agent.assignment,
            summary=AgentSummary(),
        )
        result = validate_agent(agent)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
