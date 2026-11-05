"""Tests for delegation validation — invariants."""

from __future__ import annotations

import pytest

from erie.delegation import create_delegation
from erie.delegation.identity import canonical_delegation_id
from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationAssignmentKind,
    DelegationChain,
    DelegationIdentity,
    DelegationPolicy,
    DelegationState,
    DelegationSummary,
)
from erie.delegation.validation import (
    ValidationIssue,
    ValidationResult,
    validate_delegation,
    validate_delegation_assignment,
    validate_delegation_chain,
    validate_delegation_identity,
    validate_delegation_policy,
    validate_delegation_state,
    validate_delegation_summary,
)


def _assignment(reference: str = "objective_1") -> DelegationAssignment:
    return DelegationAssignment(
        assignment_id="assign_1",
        kind=DelegationAssignmentKind.OBJECTIVE,
        reference=reference,
    )


def _chain(
    origin: str = "agent_1",
    current_owner: str = "specialist_2",
) -> DelegationChain:
    return DelegationChain(origin=origin, current_owner=current_owner)


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = DelegationIdentity(
            delegation_id=canonical_delegation_id(
                "agent_1", "specialist_2", "objective_1"
            ),
            source_id="agent_1",
            target_id="specialist_2",
            assignment_reference="objective_1",
        )
        assert validate_delegation_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_delegation_identity(None).valid

    def test_invalid_source(self) -> None:
        identity = DelegationIdentity(
            delegation_id=canonical_delegation_id(
                "objective_1", "specialist_2", "objective_1"
            ),
            source_id="objective_1",
            target_id="specialist_2",
            assignment_reference="objective_1",
        )
        result = validate_delegation_identity(identity)
        assert not result.valid
        assert any(i.code == "invalid_source" for i in result.issues)

    def test_invalid_target(self) -> None:
        identity = DelegationIdentity(
            delegation_id=canonical_delegation_id(
                "agent_1", "objective_1", "objective_1"
            ),
            source_id="agent_1",
            target_id="objective_1",
            assignment_reference="objective_1",
        )
        result = validate_delegation_identity(identity)
        assert not result.valid
        assert any(i.code == "invalid_target" for i in result.issues)

    def test_source_equals_target(self) -> None:
        identity = DelegationIdentity(
            delegation_id=canonical_delegation_id(
                "agent_1", "agent_1", "objective_1"
            ),
            source_id="agent_1",
            target_id="agent_1",
            assignment_reference="objective_1",
        )
        result = validate_delegation_identity(identity)
        assert not result.valid
        assert any(i.code == "source_equals_target" for i in result.issues)

    def test_wrong_delegation_id(self) -> None:
        identity = DelegationIdentity(
            delegation_id="delegation_wrong",
            source_id="agent_1",
            target_id="specialist_2",
            assignment_reference="objective_1",
        )
        result = validate_delegation_identity(identity)
        assert not result.valid
        assert any(i.code == "delegation_id_mismatch" for i in result.issues)


class TestValidateAssignment:
    def test_valid(self) -> None:
        assert validate_delegation_assignment(_assignment()).valid

    def test_null(self) -> None:
        assert not validate_delegation_assignment(None).valid

    def test_empty_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            DelegationAssignment(
                assignment_id="a1",
                kind=DelegationAssignmentKind.OBJECTIVE,
                reference="",
            )


class TestValidateChain:
    def test_valid(self) -> None:
        assert validate_delegation_chain(_chain()).valid

    def test_valid_extended(self) -> None:
        chain = DelegationChain(
            origin="agent_1",
            current_owner="agent_3",
            previous_owners=("specialist_2",),
        )
        assert validate_delegation_chain(chain).valid

    def test_null(self) -> None:
        assert not validate_delegation_chain(None).valid

    def test_invalid_origin(self) -> None:
        chain = DelegationChain(origin="objective_1", current_owner="specialist_2")
        result = validate_delegation_chain(chain)
        assert not result.valid
        assert any(i.code == "invalid_origin" for i in result.issues)

    def test_invalid_current_owner(self) -> None:
        chain = DelegationChain(origin="agent_1", current_owner="objective_1")
        result = validate_delegation_chain(chain)
        assert not result.valid
        assert any(i.code == "invalid_current_owner" for i in result.issues)

    def test_duplicate_previous_owners(self) -> None:
        chain = DelegationChain(
            origin="agent_1",
            current_owner="agent_4",
            previous_owners=("specialist_2", "specialist_2"),
        )
        result = validate_delegation_chain(chain)
        assert not result.valid
        assert any(i.code == "duplicate_previous_owner" for i in result.issues)

    def test_current_owner_in_history(self) -> None:
        chain = DelegationChain(
            origin="agent_1",
            current_owner="specialist_2",
            previous_owners=("specialist_2",),
        )
        result = validate_delegation_chain(chain)
        assert not result.valid
        assert any(i.code == "current_owner_in_history" for i in result.issues)

    def test_origin_in_history(self) -> None:
        chain = DelegationChain(
            origin="agent_1",
            current_owner="agent_3",
            previous_owners=("agent_1",),
        )
        result = validate_delegation_chain(chain)
        assert not result.valid
        assert any(i.code == "origin_in_history" for i in result.issues)


class TestValidatePolicyAndState:
    def test_valid_policy(self) -> None:
        assert validate_delegation_policy(DelegationPolicy.RESTRICTED).valid

    def test_null_policy(self) -> None:
        assert not validate_delegation_policy(None).valid

    def test_valid_state(self) -> None:
        assert validate_delegation_state(DelegationState.ACCEPTED).valid

    def test_null_state(self) -> None:
        assert not validate_delegation_state(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = DelegationSummary(
            delegation_id="d1",
            assignment_kind=DelegationAssignmentKind.WORKFLOW,
            policy=DelegationPolicy.RESTRICTED,
            assignment_state=DelegationState.ACCEPTED,
            chain_depth=2,
        )
        assert validate_delegation_summary(summary).valid

    def test_non_positive_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="must be positive"):
            DelegationSummary(delegation_count=0)


class TestValidateDelegation:
    def test_valid_created(self) -> None:
        delegation = create_delegation("agent_1", "specialist_2", _assignment())
        assert validate_delegation(delegation).valid

    def test_null(self) -> None:
        assert not validate_delegation(None).valid

    def test_mismatched_delegation_id(self) -> None:
        delegation = Delegation(
            delegation_id="delegation_wrong",
            source_id="agent_1",
            target_id="specialist_2",
            assignment=_assignment(),
            chain=_chain(),
        )
        result = validate_delegation(delegation)
        assert not result.valid
        assert any(i.code == "delegation_id_mismatch" for i in result.issues)

    def test_invalid_source(self) -> None:
        delegation = Delegation(
            delegation_id=canonical_delegation_id(
                "objective_1", "specialist_2", "objective_1"
            ),
            source_id="objective_1",
            target_id="specialist_2",
            assignment=_assignment(),
            chain=_chain(),
        )
        result = validate_delegation(delegation)
        assert not result.valid
        assert any(i.code == "invalid_source" for i in result.issues)

    def test_source_equals_target(self) -> None:
        delegation = Delegation(
            delegation_id=canonical_delegation_id(
                "agent_1", "agent_1", "objective_1"
            ),
            source_id="agent_1",
            target_id="agent_1",
            assignment=_assignment(),
            chain=_chain(current_owner="agent_1"),
        )
        result = validate_delegation(delegation)
        assert not result.valid
        assert any(i.code == "source_equals_target" for i in result.issues)

    def test_current_owner_mismatch(self) -> None:
        delegation = Delegation(
            delegation_id=canonical_delegation_id(
                "agent_1", "specialist_2", "objective_1"
            ),
            source_id="agent_1",
            target_id="specialist_2",
            assignment=_assignment(),
            chain=_chain(current_owner="agent_3"),
        )
        result = validate_delegation(delegation)
        assert not result.valid
        assert any(i.code == "current_owner_mismatch" for i in result.issues)

    def test_missing_chain(self) -> None:
        delegation = Delegation(
            delegation_id=canonical_delegation_id(
                "agent_1", "specialist_2", "objective_1"
            ),
            source_id="agent_1",
            target_id="specialist_2",
            assignment=_assignment(),
            chain=None,
        )
        result = validate_delegation(delegation)
        assert not result.valid
        assert any(i.code == "missing_chain" for i in result.issues)

    def test_summary_consistency(self) -> None:
        delegation = create_delegation("agent_1", "specialist_2", _assignment())
        delegation = Delegation(
            delegation_id=delegation.delegation_id,
            source_id=delegation.source_id,
            target_id=delegation.target_id,
            assignment=delegation.assignment,
            policy=delegation.policy,
            state=delegation.state,
            chain=delegation.chain,
            summary=DelegationSummary(),
        )
        result = validate_delegation(delegation)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
