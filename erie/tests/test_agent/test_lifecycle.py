"""Tests for agent lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

from dataclasses import replace

import pytest

from erie.agent import (
    add_capability,
    assign,
    change_state,
    clear_assignment,
    create_agent,
    create_identity,
    derive_summary,
    validate,
)
from erie.agent.exceptions import (
    AgentCompositionError,
    AgentIdentityError,
    AgentStateError,
)
from erie.agent.validation import validate_state_transition
from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentAssignmentKind,
    AgentCapability,
    AgentIdentity,
    AgentRole,
    AgentState,
    AgentSummary,
)


def _agent() -> Agent:
    return create_agent("investigator", AgentRole.INVESTIGATOR)


def _assignment(assignment_id: str = "assign_1") -> AgentAssignment:
    return AgentAssignment(
        assignment_id=assignment_id,
        kind=AgentAssignmentKind.WORKFLOW,
        reference="workflow_1",
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("investigator") == create_identity("investigator")

    def test_prefix(self) -> None:
        assert create_identity("investigator").startswith("agent_")

    def test_rejects_empty(self) -> None:
        with pytest.raises(AgentIdentityError, match="required"):
            create_identity("")


class TestCreateAgent:
    def test_creates_agent(self) -> None:
        agent = _agent()
        assert isinstance(agent, Agent)
        assert agent.state == AgentState.CREATED
        assert agent.role == AgentRole.INVESTIGATOR

    def test_deterministic(self) -> None:
        a1 = create_agent("investigator", AgentRole.INVESTIGATOR)
        a2 = create_agent("investigator", AgentRole.INVESTIGATOR)
        assert a1.agent_id == a2.agent_id
        assert a1.summary == a2.summary

    def test_create_agent_detaches_nested_metadata(self) -> None:
        metadata = {"nested": {"values": ["initial"]}}
        agent = create_agent(
            "investigator",
            AgentRole.INVESTIGATOR,
            metadata=metadata,
        )
        metadata["nested"]["values"].append("caller mutation")
        assert agent.metadata == {"nested": {"values": ["initial"]}}

    def test_lifecycle_transition_detaches_nested_metadata(self) -> None:
        agent = create_agent(
            "investigator",
            AgentRole.INVESTIGATOR,
            metadata={"nested": {"values": ["initial"]}},
        )
        updated = change_state(agent, AgentState.IDLE)
        updated.metadata["nested"]["values"].append("new agent mutation")
        assert agent.metadata == {"nested": {"values": ["initial"]}}

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(AgentCompositionError, match="name is required"):
            create_agent("", AgentRole.INVESTIGATOR)

    def test_rejects_invalid_role(self) -> None:
        with pytest.raises(AgentCompositionError, match="Invalid agent role"):
            create_agent("investigator", "bogus")  # type: ignore[arg-type]

    def test_rejects_string_matching_role_value(self) -> None:
        with pytest.raises(AgentCompositionError, match="Invalid agent role"):
            create_agent("investigator", "investigator")  # type: ignore[arg-type]

    def test_assignment_model_rejects_string_matching_kind_value(self) -> None:
        with pytest.raises(ValueError, match="kind is invalid"):
            AgentAssignment(
                assignment_id="assign_1",
                kind="workflow",  # type: ignore[arg-type]
                reference="workflow_1",
            )

    def test_state_validation_handles_raw_string_values(self) -> None:
        result = validate_state_transition("created", "idle")  # type: ignore[arg-type]
        assert not result.valid
        assert any(issue.code == "invalid_state" for issue in result.issues)


    def test_rejects_non_capability_input(self) -> None:
        with pytest.raises(AgentCompositionError, match="Each capability"):
            create_agent("investigator", AgentRole.INVESTIGATOR, capabilities=("bad",))  # type: ignore[arg-type]

    def test_validate_rejects_unsupported_object(self) -> None:
        result = validate("not an agent model")  # type: ignore[arg-type]
        assert not result.valid
        assert result.issues[0].code == "unsupported_object"

class TestAddCapability:
    def test_rejects_non_capability_input(self) -> None:
        with pytest.raises(AgentCompositionError, match="AgentCapability"):
            add_capability(_agent(), "bad")  # type: ignore[arg-type]

    def test_added_capability_metadata_is_detached(self) -> None:
        capability = AgentCapability(
            capability_id="cap_1",
            capability_reference="capability_assessment",
            metadata={"nested": {"values": ["initial"]}},
        )
        agent = add_capability(_agent(), capability)
        capability.metadata["nested"]["values"].append("caller mutation")
        assert agent.capabilities[0].metadata == {
            "nested": {"values": ["initial"]}
        }

    def test_adds_capability(self) -> None:
        agent = _agent()
        updated = add_capability(agent, _capability())
        assert len(updated.capabilities) == 1
        assert updated.summary.capability_count == 1

    def test_replaces_existing(self) -> None:
        agent = _agent()
        agent = add_capability(agent, _capability())
        updated = add_capability(
            agent,
            AgentCapability(
                capability_id="cap_1",
                capability_reference="capability_planning",
            ),
        )
        assert len(updated.capabilities) == 1
        assert updated.capabilities[0].capability_reference == "capability_planning"

    def test_immutable(self) -> None:
        agent = _agent()
        add_capability(agent, _capability())
        assert len(agent.capabilities) == 0


class TestAssign:
    def test_rejects_non_assignment_input(self) -> None:
        with pytest.raises(AgentCompositionError, match="AgentAssignment"):
            assign(_agent(), "bad")  # type: ignore[arg-type]

    def test_assigns(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        updated = assign(agent, _assignment())
        assert updated.state == AgentState.ASSIGNED
        assert updated.assignment is not None
        assert updated.summary.assignment_status.value == "assigned"

    def test_assign_from_created(self) -> None:
        updated = assign(_agent(), _assignment())
        assert updated.state == AgentState.ASSIGNED

    def test_invalid_from_working(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        agent = assign(agent, _assignment())
        agent = change_state(agent, AgentState.WORKING)
        with pytest.raises(AgentStateError, match="not a valid transition"):
            assign(agent, _assignment("assign_2"))

    def test_immutable(self) -> None:
        agent = _agent()
        assign(agent, _assignment())
        assert agent.assignment is None
        assert agent.state == AgentState.CREATED


class TestClearAssignment:
    def test_clears_assignment(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        agent = assign(agent, _assignment())
        updated = clear_assignment(agent)
        assert updated.assignment is None
        assert updated.state == AgentState.IDLE
        assert updated.summary.assignment_status.value == "unassigned"

    def test_no_assignment(self) -> None:
        with pytest.raises(AgentCompositionError, match="no assignment"):
            clear_assignment(_agent())

    def test_immutable(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        agent = assign(agent, _assignment())
        clear_assignment(agent)
        assert agent.assignment is not None


class TestChangeState:
    def test_advances_state(self) -> None:
        agent = _agent()
        updated = change_state(agent, AgentState.IDLE)
        assert updated.state == AgentState.IDLE
        assert updated.summary.current_state == AgentState.IDLE

    def test_invalid_transition(self) -> None:
        agent = _agent()
        with pytest.raises(AgentStateError, match="not a valid transition"):
            change_state(agent, AgentState.WORKING)

    def test_terminal_no_regress(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        agent = change_state(agent, AgentState.OFFLINE)
        agent = change_state(agent, AgentState.FAILED)
        with pytest.raises(AgentStateError, match="not a valid transition"):
            change_state(agent, AgentState.IDLE)

    def test_offline_recovers_to_idle(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        agent = change_state(agent, AgentState.OFFLINE)
        updated = change_state(agent, AgentState.IDLE)
        assert updated.state == AgentState.IDLE

    def test_immutable(self) -> None:
        agent = _agent()
        change_state(agent, AgentState.IDLE)
        assert agent.state == AgentState.CREATED


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        agent = change_state(_agent(), AgentState.IDLE)
        agent = add_capability(agent, _capability())
        agent = assign(agent, _assignment())
        summary = derive_summary(agent)
        assert isinstance(summary, AgentSummary)
        assert summary.current_state == AgentState.ASSIGNED
        assert summary.capability_count == 1
        assert summary.assignment_status.value == "assigned"

    def test_rejects_none(self) -> None:
        with pytest.raises(AgentCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_agent(self) -> None:
        assert validate(_agent()).valid

    def test_agent_rejects_string_matching_enum_value(self) -> None:
        invalid = replace(_agent(), role="investigator")  # type: ignore[arg-type]
        result = validate(invalid)
        assert not result.valid
        assert any(issue.code == "invalid_role" for issue in result.issues)

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = AgentIdentity(
            agent_id=create_identity("investigator"),
            agent_name="investigator",
        )
        assert validate(identity).valid

    def test_capability(self) -> None:
        assert validate(_capability()).valid

    def test_assignment(self) -> None:
        assert validate(_assignment()).valid


def _capability() -> AgentCapability:
    return AgentCapability(
        capability_id="cap_1",
        capability_reference="capability_assessment",
    )
