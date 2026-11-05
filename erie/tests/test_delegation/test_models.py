"""Tests for delegation models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationAssignmentKind,
    DelegationChain,
    DelegationPolicy,
    DelegationState,
    DelegationSummary,
)


class TestDelegationState:
    def test_members(self) -> None:
        assert DelegationState.CREATED.value == "created"
        assert DelegationState.OFFERED.value == "offered"
        assert DelegationState.ACCEPTED.value == "accepted"
        assert DelegationState.DECLINED.value == "declined"
        assert DelegationState.WITHDRAWN.value == "withdrawn"
        assert DelegationState.COMPLETED.value == "completed"
        assert DelegationState.CANCELLED.value == "cancelled"
        assert len(DelegationState) >= 7


class TestDelegationPolicy:
    def test_members(self) -> None:
        assert DelegationPolicy.ALLOWED.value == "allowed"
        assert DelegationPolicy.RESTRICTED.value == "restricted"
        assert DelegationPolicy.PROHIBITED.value == "prohibited"
        assert DelegationPolicy.REQUIRED_APPROVAL.value == "required_approval"
        assert len(DelegationPolicy) >= 4


class TestDelegationAssignment:
    def test_construct(self) -> None:
        assignment = DelegationAssignment(
            assignment_id="assign_1",
            kind=DelegationAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )
        assert assignment.kind == DelegationAssignmentKind.OBJECTIVE

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="assignment_id is required"):
            DelegationAssignment(
                assignment_id="",
                kind=DelegationAssignmentKind.OBJECTIVE,
                reference="r1",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            DelegationAssignment(
                assignment_id="a1",
                kind="bogus",  # type: ignore[arg-type]
                reference="r1",
            )

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            DelegationAssignment(
                assignment_id="a1",
                kind=DelegationAssignmentKind.WORKFLOW,
                reference="",
            )

    def test_frozen(self) -> None:
        assignment = DelegationAssignment(
            assignment_id="a1",
            kind=DelegationAssignmentKind.SESSION,
            reference="s1",
        )
        with pytest.raises(AttributeError):
            assignment.reference = "s2"  # type: ignore[misc]


class TestDelegationChain:
    def test_construct(self) -> None:
        chain = DelegationChain(
            origin="agent_1",
            current_owner="specialist_2",
        )
        assert chain.previous_owners == ()
        assert chain.chain_depth == 2
        assert chain.delegation_count == 1

    def test_extended_chain(self) -> None:
        chain = DelegationChain(
            origin="agent_1",
            current_owner="agent_3",
            previous_owners=("specialist_2",),
        )
        assert chain.chain_depth == 3
        assert chain.delegation_count == 2

    def test_rejects_empty_origin(self) -> None:
        with pytest.raises(ValueError, match="origin is required"):
            DelegationChain(origin="", current_owner="agent_2")

    def test_rejects_empty_current_owner(self) -> None:
        with pytest.raises(ValueError, match="current_owner is required"):
            DelegationChain(origin="agent_1", current_owner="")

    def test_frozen(self) -> None:
        chain = DelegationChain(origin="agent_1", current_owner="agent_2")
        with pytest.raises(AttributeError):
            chain.current_owner = "agent_3"  # type: ignore[misc]


class TestDelegationSummary:
    def test_defaults(self) -> None:
        summary = DelegationSummary()
        assert summary.policy == DelegationPolicy.ALLOWED
        assert summary.assignment_state == DelegationState.CREATED
        assert summary.chain_depth == 1

    def test_rejects_non_positive_counts(self) -> None:
        with pytest.raises(ValueError, match="must be positive"):
            DelegationSummary(chain_depth=0)

    def test_rejects_invalid_policy(self) -> None:
        with pytest.raises(ValueError, match="policy"):
            DelegationSummary(policy="bogus")  # type: ignore[arg-type]

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="assignment_state"):
            DelegationSummary(assignment_state="bogus")  # type: ignore[arg-type]

    def test_rejects_invalid_assignment_kind(self) -> None:
        with pytest.raises(ValueError, match="assignment_kind"):
            DelegationSummary(assignment_kind="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = DelegationSummary()
        with pytest.raises(AttributeError):
            summary.chain_depth = 2  # type: ignore[misc]


class TestDelegation:
    def test_construct(self) -> None:
        assignment = DelegationAssignment(
            assignment_id="a1",
            kind=DelegationAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )
        delegation = Delegation(
            delegation_id="delegation_abc",
            source_id="agent_1",
            target_id="specialist_2",
            assignment=assignment,
        )
        assert delegation.policy == DelegationPolicy.ALLOWED
        assert delegation.state == DelegationState.CREATED

    def test_str(self) -> None:
        assignment = DelegationAssignment(
            assignment_id="a1",
            kind=DelegationAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )
        delegation = Delegation(
            delegation_id="delegation_abc",
            source_id="agent_1",
            target_id="specialist_2",
            assignment=assignment,
        )
        assert str(delegation) == "delegation_abc"

    def test_frozen(self) -> None:
        assignment = DelegationAssignment(
            assignment_id="a1",
            kind=DelegationAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )
        delegation = Delegation(
            delegation_id="delegation_abc",
            source_id="agent_1",
            target_id="specialist_2",
            assignment=assignment,
        )
        with pytest.raises(AttributeError):
            delegation.state = DelegationState.ACCEPTED  # type: ignore[misc]
