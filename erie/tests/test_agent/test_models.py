"""Tests for agent models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentAssignmentKind,
    AgentAssignmentStatus,
    AgentCapability,
    AgentRole,
    AgentState,
    AgentSummary,
)


class TestAgentState:
    def test_members(self) -> None:
        expected = {
            "created",
            "idle",
            "assigned",
            "working",
            "waiting",
            "paused",
            "completed",
            "failed",
            "offline",
        }
        assert {s.value for s in AgentState} == expected


class TestAgentCapability:
    def test_construct(self) -> None:
        capability = AgentCapability(
            capability_id="cap_1",
            capability_reference="capability_assessment",
        )
        assert capability.capability_reference == "capability_assessment"

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="capability_id is required"):
            AgentCapability(capability_id="", capability_reference="r1")

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="capability_reference is required"):
            AgentCapability(capability_id="c1", capability_reference="")

    def test_frozen(self) -> None:
        capability = AgentCapability(
            capability_id="c1", capability_reference="r1"
        )
        with pytest.raises(AttributeError):
            capability.capability_reference = "r2"  # type: ignore[misc]


class TestAgentAssignment:
    def test_construct(self) -> None:
        assignment = AgentAssignment(
            assignment_id="assign_1",
            kind=AgentAssignmentKind.WORKFLOW,
            reference="workflow_1",
        )
        assert assignment.kind == AgentAssignmentKind.WORKFLOW

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="assignment_id is required"):
            AgentAssignment(
                assignment_id="",
                kind=AgentAssignmentKind.OBJECTIVE,
                reference="r1",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            AgentAssignment(
                assignment_id="a1",
                kind="bogus",  # type: ignore[arg-type]
                reference="r1",
            )

    def test_frozen(self) -> None:
        assignment = AgentAssignment(
            assignment_id="a1",
            kind=AgentAssignmentKind.SESSION,
            reference="s1",
        )
        with pytest.raises(AttributeError):
            assignment.reference = "s2"  # type: ignore[misc]


class TestAgentSummary:
    def test_defaults(self) -> None:
        summary = AgentSummary()
        assert summary.current_state == AgentState.CREATED
        assert summary.assignment_status == AgentAssignmentStatus.UNASSIGNED

    def test_rejects_negative_count(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            AgentSummary(capability_count=-1)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="current_state"):
            AgentSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = AgentSummary()
        with pytest.raises(AttributeError):
            summary.capability_count = 2  # type: ignore[misc]


class TestAgent:
    def test_construct(self) -> None:
        agent = Agent(
            agent_id="agent_abc",
            agent_name="investigator",
            role=AgentRole.INVESTIGATOR,
        )
        assert agent.state == AgentState.CREATED
        assert agent.assignment is None

    def test_str(self) -> None:
        agent = Agent(
            agent_id="agent_abc",
            agent_name="investigator",
            role=AgentRole.INVESTIGATOR,
        )
        assert str(agent) == "agent_abc"

    def test_frozen(self) -> None:
        agent = Agent(
            agent_id="agent_abc",
            agent_name="investigator",
            role=AgentRole.INVESTIGATOR,
        )
        with pytest.raises(AttributeError):
            agent.state = AgentState.IDLE  # type: ignore[misc]
